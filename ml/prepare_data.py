"""
Build the training manifests from the raw datasets.

    python -m ml.prepare_data

Reads:
    data/raw/<dataset>/...      one folder per dataset listed in ml/datasets.json
    data/field/<class slug>/    the field test set (optional), folders named as in ml/classes.py

Writes data/manifests/{train,val,test,field}.json. Each entry is
{"path": "data/raw/...", "label": <class id>, "dataset": ..., "group": ...}.

An image's label comes from the nearest folder above it whose name matches an
alias for that dataset's crop in ml/datasets.json. Folders in the skip list are
dropped. Any image that matches neither is reported and the script stops, so a
renamed folder never silently loses a class. Edit ml/datasets.json and rerun.
A dataset entry can carry its own "aliases" for folder names that only make
sense inside that dataset (the IARI set calls healthy leaves "control").

Splits are made per class and by group, so augmented copies of one photo
always land in the same split. A dataset can set "group_pattern", a regex
that is removed from the file name to get the source photo's name. Exact
duplicate files (same bytes) are kept only once across all datasets.
"""

import argparse
import hashlib
import io
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

from ml.classes import CLASSES, CLASS_IDS

REPO_ROOT = Path(__file__).resolve().parents[1]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def rel(path: Path) -> str:
    """Repo-relative path when possible, so manifests work on any machine."""
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def normalise(name: str) -> str:
    return " ".join(re.sub(r"[_\-.]+", " ", name.lower()).split())


def find_label(path: Path, root: Path, crop: str, aliases: dict, skip: set):
    """Return a class id, "skip", or None when no folder matches.

    A skip folder anywhere in the path wins, so "Augmented/Blast" is skipped.
    """
    names = []
    for folder in path.relative_to(root).parent.parts[::-1]:
        name = normalise(folder)
        # Some datasets prefix the crop, e.g. "Potato___Early_blight".
        names += [name, " ".join(w for w in name.split() if w != crop)]
    if any(n in skip for n in names):
        return "skip"
    for n in names:
        if n in aliases:
            return CLASS_IDS[aliases[n]]
    return None


def scan_dataset(name: str, cfg: dict, config: dict, raw_dir: Path) -> tuple[list, list]:
    root = raw_dir / name
    crop = cfg["crop"]
    # A dataset may add its own aliases for names too generic to share, e.g. "control".
    merged = {**config["aliases"][crop], **cfg.get("aliases", {})}
    aliases = {normalise(k): v for k, v in merged.items()}
    skip = {normalise(s) for s in config["skip"]}
    pattern = re.compile(cfg["group_pattern"]) if cfg.get("group_pattern") else None

    items, unmatched = [], []
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in IMAGE_EXTS:
            continue
        label = find_label(path, root, crop, aliases, skip)
        if label == "skip":
            continue
        if label is None:
            unmatched.append(path)
            continue
        stem = pattern.sub("", path.stem) if pattern else path.stem
        items.append({
            "path": rel(path),
            "label": label,
            "dataset": name,
            "group": f"{name}/{label}/{stem}",
        })
    return items, unmatched


def cap_per_class(items: list, limit: int, rng: random.Random) -> list:
    """Keep at most `limit` images per class, taking whole groups."""
    by_label = defaultdict(lambda: defaultdict(list))
    for it in items:
        by_label[it["label"]][it["group"]].append(it)
    kept = []
    for groups in by_label.values():
        keys = sorted(groups)
        rng.shuffle(keys)
        count = 0
        for k in keys:
            if count >= limit:
                break
            kept.extend(groups[k])
            count += len(groups[k])
    return kept


def drop_duplicates_and_broken(items: list) -> tuple[list, int, int]:
    """Drop files whose bytes were already seen, and files PIL cannot read."""
    seen, kept = set(), []
    dupes = broken = 0
    for it in items:
        data = (REPO_ROOT / it["path"]).read_bytes()
        digest = hashlib.sha1(data).hexdigest()
        if digest in seen:
            dupes += 1
            continue
        seen.add(digest)
        try:
            Image.open(io.BytesIO(data)).verify()
        except Exception:
            broken += 1
            continue
        kept.append(it)
    return kept, dupes, broken


def split(items: list, val_frac: float, test_frac: float, rng: random.Random) -> dict:
    """Stratified by class, whole groups only."""
    out = {"train": [], "val": [], "test": []}
    by_label = defaultdict(lambda: defaultdict(list))
    for it in items:
        by_label[it["label"]][it["group"]].append(it)
    for groups in by_label.values():
        total = sum(len(g) for g in groups.values())
        targets = {"test": total * test_frac, "val": total * val_frac}
        counts = Counter()
        keys = sorted(groups)
        rng.shuffle(keys)
        for k in keys:
            if counts["test"] < targets["test"]:
                name = "test"
            elif counts["val"] < targets["val"]:
                name = "val"
            else:
                name = "train"
            out[name].extend(groups[k])
            counts[name] += len(groups[k])
    return out


def scan_field(field_dir: Path) -> list:
    items = []
    for folder in sorted(p for p in field_dir.iterdir() if p.is_dir()):
        if folder.name not in CLASS_IDS:
            sys.exit(f"Field folder {folder} is not a class name. Use one of: {', '.join(CLASSES)}")
        for path in sorted(folder.rglob("*")):
            if path.suffix.lower() in IMAGE_EXTS:
                items.append({
                    "path": rel(path),
                    "label": CLASS_IDS[folder.name],
                    "dataset": "field",
                    "group": path.relative_to(field_dir).as_posix(),
                })
    return items


def print_counts(splits: dict) -> None:
    names = list(splits)
    print(f"{'class':30}" + "".join(f"{n:>8}" for n in names))
    for i, slug in enumerate(CLASSES):
        row = [sum(1 for it in splits[n] if it["label"] == i) for n in names]
        print(f"{slug:30}" + "".join(f"{c:>8}" for c in row))
    print(f"{'total':30}" + "".join(f"{len(splits[n]):>8}" for n in names))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--config", default=REPO_ROOT / "ml" / "datasets.json", type=Path)
    parser.add_argument("--raw-dir", default=REPO_ROOT / "data" / "raw", type=Path)
    parser.add_argument("--field-dir", default=REPO_ROOT / "data" / "field", type=Path)
    parser.add_argument("--out-dir", default=REPO_ROOT / "data" / "manifests", type=Path)
    parser.add_argument("--val-frac", type=float, default=0.15)
    parser.add_argument("--test-frac", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    raw_dir = args.raw_dir.resolve()

    config = json.loads(args.config.read_text(encoding="utf-8"))
    rng = random.Random(args.seed)

    present = {p.name for p in raw_dir.iterdir() if p.is_dir()} if raw_dir.exists() else set()
    unknown = present - set(config["datasets"])
    if unknown:
        sys.exit(f"Folders in {raw_dir} not listed in {args.config}: {', '.join(sorted(unknown))}")
    if not present:
        sys.exit(f"No datasets found in {raw_dir}")

    items, unmatched = [], []
    for name in sorted(present):
        cfg = config["datasets"][name]
        found, missed = scan_dataset(name, cfg, config, raw_dir)
        if cfg.get("max_per_class"):
            found = cap_per_class(found, cfg["max_per_class"], rng)
        print(f"{name}: {len(found)} images, {len(missed)} unmatched")
        items.extend(found)
        unmatched.extend(missed)

    if unmatched:
        folders = Counter(str(p.parent.relative_to(raw_dir)) for p in unmatched)
        print("\nNo label for these folders. Add an alias or a skip entry in ml/datasets.json:")
        for folder, n in sorted(folders.items()):
            print(f"  {folder}  ({n} images)")
        sys.exit(1)

    items, dupes, broken = drop_duplicates_and_broken(items)
    print(f"Dropped {dupes} duplicate files and {broken} unreadable files")

    splits = split(items, args.val_frac, args.test_frac, rng)
    field_dir = args.field_dir.resolve()
    if field_dir.exists():
        splits["field"] = scan_field(field_dir)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, entries in splits.items():
        (args.out_dir / f"{name}.json").write_text(json.dumps(entries, indent=1), encoding="utf-8")
    print()
    print_counts(splits)
    print(f"\nManifests written to {args.out_dir}")


if __name__ == "__main__":
    main()
