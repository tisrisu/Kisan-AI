"""
Evaluate a trained classifier on the held-out test split and the field set.

    python -m ml.evaluate

For each manifest it prints per-class precision and recall, a confusion
matrix, and how accuracy and coverage change with a confidence cut-off. It
reports two settings:

- all classes: the raw model output;
- within crop: only the classes of the photo's own crop are allowed, which is
  what the app does once the farmer has picked a crop.

The full results go to models/base/eval_<split>.json.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import classification_report, confusion_matrix
from torch.utils.data import DataLoader

from ml.classes import CLASSES
from ml.data import REPO_ROOT, ManifestDataset, eval_transforms, read_manifest
from ml.models.classifier import load_classifier

THRESHOLDS = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9]
CROPS = sorted({slug.split("_")[0] for slug in CLASSES})


def crop_masks() -> np.ndarray:
    """mask[c, k] is True when class k belongs to crop c."""
    return np.array([[slug.split("_")[0] == crop for slug in CLASSES] for crop in CROPS])


@torch.no_grad()
def predict(model, entries: list, device, batch_size: int, workers: int) -> np.ndarray:
    loader = DataLoader(ManifestDataset(entries, eval_transforms()), batch_size=batch_size,
                        shuffle=False, num_workers=workers)
    probs = []
    for images, _ in loader:
        probs.append(torch.softmax(model(images.to(device)), dim=1).cpu().numpy())
    return np.concatenate(probs)


def within_crop(probs: np.ndarray, labels: np.ndarray) -> np.ndarray:
    masks = crop_masks()
    crop_of_class = np.array([CROPS.index(slug.split("_")[0]) for slug in CLASSES])
    masked = probs * masks[crop_of_class[labels]]
    return masked / masked.sum(axis=1, keepdims=True)


def summarise(probs: np.ndarray, labels: np.ndarray) -> dict:
    preds = probs.argmax(1)
    conf = probs.max(1)
    present = sorted(set(labels.tolist()) | set(preds.tolist()))
    report = classification_report(labels, preds, labels=present,
                                   target_names=[CLASSES[i] for i in present],
                                   zero_division=0, output_dict=True)
    thresholds = []
    for t in THRESHOLDS:
        kept = conf >= t
        thresholds.append({
            "threshold": t,
            "coverage": float(kept.mean()),
            "accuracy": float((preds[kept] == labels[kept]).mean()) if kept.any() else None,
        })
    return {
        "accuracy": float((preds == labels).mean()),
        "report": report,
        "labels": [CLASSES[i] for i in present],
        "confusion_matrix": confusion_matrix(labels, preds, labels=present).tolist(),
        "thresholds": thresholds,
    }


def print_summary(title: str, result: dict) -> None:
    print(f"\n-- {title}: accuracy {result['accuracy']:.3f}")
    print(f"{'class':30}{'precision':>10}{'recall':>10}{'f1':>8}{'n':>6}")
    for name in result["labels"]:
        r = result["report"][name]
        print(f"{name:30}{r['precision']:>10.3f}{r['recall']:>10.3f}{r['f1-score']:>8.3f}{int(r['support']):>6}")
    print("\nconfusion matrix (rows: true, columns: predicted, same order as above)")
    for name, row in zip(result["labels"], result["confusion_matrix"]):
        print(f"{name:30}" + "".join(f"{v:>5}" for v in row))
    print("\nconfidence cut-off: share of photos answered, accuracy on those")
    for t in result["thresholds"]:
        acc = "-" if t["accuracy"] is None else f"{t['accuracy']:.3f}"
        print(f"  >= {t['threshold']:.1f}   coverage {t['coverage']:.3f}   accuracy {acc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the v1 image classifier.")
    parser.add_argument("--checkpoint", default=REPO_ROOT / "models" / "base" / "best_model.pth", type=Path)
    parser.add_argument("--manifests", default=REPO_ROOT / "data" / "manifests", type=Path)
    parser.add_argument("--splits", nargs="+", default=["test", "field"])
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, checkpoint = load_classifier(args.checkpoint, device)
    print(f"Checkpoint {args.checkpoint} (epoch {checkpoint['epoch']})")

    for split in args.splits:
        path = args.manifests / f"{split}.json"
        if not path.exists():
            print(f"\n== {split}: no manifest at {path}, skipped")
            continue
        entries = read_manifest(path)
        if not entries:
            print(f"\n== {split}: empty, skipped")
            continue
        labels = np.array([e["label"] for e in entries])
        probs = predict(model, entries, device, args.batch_size, args.workers)

        print(f"\n== {split}: {len(entries)} images")
        results = {"all_classes": summarise(probs, labels),
                   "within_crop": summarise(within_crop(probs, labels), labels)}
        print_summary("all classes", results["all_classes"])
        print_summary("within crop", results["within_crop"])

        out = args.checkpoint.parent / f"eval_{split}.json"
        out.write_text(json.dumps(results, indent=1), encoding="utf-8")
        print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
