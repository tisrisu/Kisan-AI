"""
Retrain the classifier with verified field photos and replace the live model
only if it does not get worse.

    python -m ml.export_feedback      # first, writes data/manifests/feedback.json
    python -m ml.retrain              # trains a candidate, compares, maybe swaps

Steps:
1. A fixed share of the verified feedback photos (by submission, chosen by a
   hash so it never moves between runs) is held out. The field check set is
   data/manifests/field.json plus that held-out share.
2. A candidate is trained from the live checkpoint on the base training set
   plus the rest of the feedback photos, repeated so a few hundred field photos
   are not drowned by the datasets. It is written to models/candidate/.
3. Live and candidate are scored on the field check set and the test split,
   within crop (what the app does). The candidate replaces the live model only
   if neither accuracy drops. The old live model is kept as previous_model.pth.

Without any field photos there is nothing to judge by, and the script stops.
Extra options (--epochs, --batch-size, --lr, --workers, --limit) go to ml.train.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import torch

from ml.data import REPO_ROOT, read_manifest
from ml.evaluate import predict, within_crop
from ml.models.classifier import load_classifier


def held_out(entry: dict, share: float) -> bool:
    digest = hashlib.sha1(entry["group"].encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") / 2**32 < share


def load(path: Path) -> list:
    return read_manifest(path) if path.exists() else []


def accuracy(checkpoint: Path, entries: list, device, batch_size: int, workers: int) -> float:
    model, _ = load_classifier(checkpoint, device)
    labels = np.array([e["label"] for e in entries])
    probs = within_crop(predict(model, entries, device, batch_size, workers), labels)
    return float((probs.argmax(1) == labels).mean())


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrain with verified field photos.")
    parser.add_argument("--manifests", default=REPO_ROOT / "data" / "manifests", type=Path)
    parser.add_argument("--live-dir", default=REPO_ROOT / "models" / "base", type=Path)
    parser.add_argument("--candidate-dir", default=REPO_ROOT / "models" / "candidate", type=Path)
    parser.add_argument("--holdout", type=float, default=0.2, help="share of feedback kept for checking")
    parser.add_argument("--repeat", type=int, default=5, help="times each feedback photo is used per epoch")
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--workers", type=int, default=4)
    args, train_args = parser.parse_known_args()

    live = args.live_dir / "best_model.pth"
    if not live.exists():
        sys.exit(f"No live model at {live}. Train one with python -m ml.train first.")

    feedback = load(args.manifests / "feedback.json")
    check_fb = [e for e in feedback if held_out(e, args.holdout)]
    train_fb = [e for e in feedback if not held_out(e, args.holdout)]
    field = load(args.manifests / "field.json") + check_fb
    test = load(args.manifests / "test.json")
    if not field:
        sys.exit("No field photos to check against (data/manifests/field.json or held-out feedback). "
                 "Verify more feedback and run python -m ml.export_feedback.")
    print(f"Feedback: {len(train_fb)} for training, {len(check_fb)} held out. "
          f"Field check set: {len(field)}. Test set: {len(test)}.")

    # Train the candidate on a temporary manifest set; the live model is not touched.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        train = load(args.manifests / "train.json") + train_fb * args.repeat
        (tmp / "train.json").write_text(json.dumps(train), encoding="utf-8")
        shutil.copy(args.manifests / "val.json", tmp / "val.json")
        cmd = [sys.executable, "-m", "ml.train", "--manifests", str(tmp), "--out-dir", str(args.candidate_dir),
               "--init", str(live), "--epochs", str(args.epochs), "--batch-size", str(args.batch_size),
               "--workers", str(args.workers), *train_args]
        subprocess.run(cmd, check=True, cwd=REPO_ROOT)

    candidate = args.candidate_dir / "best_model.pth"
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    report = {"feedback_train": len(train_fb), "feedback_held_out": len(check_fb), "field": len(field)}
    for name, entries in [("field", field), ("test", test)]:
        if entries:
            report[name] = {m: accuracy(p, entries, device, args.batch_size, args.workers)
                            for m, p in [("live", live), ("candidate", candidate)]}
            print(f"{name:6} live {report[name]['live']:.3f}   candidate {report[name]['candidate']:.3f}")

    report["replaced"] = all(r["candidate"] >= r["live"] for k, r in report.items() if k in ("field", "test"))
    (args.candidate_dir / "retrain_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")

    if not report["replaced"]:
        print(f"Candidate is worse, live model kept. Candidate left in {args.candidate_dir}.")
        return
    shutil.copy(live, args.live_dir / "previous_model.pth")
    for name in ["best_model.pth", "training_history.json", "retrain_report.json"]:
        shutil.copy(args.candidate_dir / name, args.live_dir / name)
    print(f"Candidate is not worse, now live in {args.live_dir}. Old model kept as previous_model.pth. "
          "Restart the API to load it.")


if __name__ == "__main__":
    main()
