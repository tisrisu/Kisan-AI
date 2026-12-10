"""
Train the v1 image classifier.

    python -m ml.prepare_data          # once, builds data/manifests/
    python -m ml.train                 # writes models/base/best_model.pth

The best epoch by validation macro F1 is kept. The checkpoint stores the class
list and architecture, and classes.json and training_history.json are written
next to it. Use --epochs 1 --limit 64 for a quick check that everything runs.
"""

import argparse
import json
import logging
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import f1_score
from torch.utils.data import DataLoader, WeightedRandomSampler

from ml.classes import CLASSES
from ml.data import IMAGE_SIZE, REPO_ROOT, ManifestDataset, eval_transforms, read_manifest, train_transforms
from ml.models.classifier import ARCH, build_classifier, load_classifier

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logger = logging.getLogger(__name__)


def balanced_sampler(entries: list) -> WeightedRandomSampler:
    """Draw each class about equally often, so small classes are not drowned out."""
    labels = np.array([e["label"] for e in entries])
    counts = np.bincount(labels, minlength=len(CLASSES))
    weights = 1.0 / counts[labels]
    return WeightedRandomSampler(torch.as_tensor(weights, dtype=torch.double), len(labels))


def run_epoch(model, loader, criterion, device, optimizer=None, scaler=None):
    training = optimizer is not None
    model.train(training)
    total_loss, preds, labels = 0.0, [], []
    with torch.set_grad_enabled(training):
        for images, targets in loader:
            images, targets = images.to(device), targets.to(device)
            with torch.autocast(device.type, enabled=scaler is not None):
                logits = model(images)
                loss = criterion(logits, targets)
            if training:
                optimizer.zero_grad()
                if scaler:
                    scaler.scale(loss).backward()
                    scaler.step(optimizer)
                    scaler.update()
                else:
                    loss.backward()
                    optimizer.step()
            total_loss += loss.item() * images.size(0)
            preds.extend(logits.argmax(1).tolist())
            labels.extend(targets.tolist())
    return {
        "loss": total_loss / len(labels),
        "acc": float(np.mean(np.array(preds) == np.array(labels))),
        "macro_f1": float(f1_score(labels, preds, average="macro", zero_division=0)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the v1 image classifier.")
    parser.add_argument("--manifests", default=REPO_ROOT / "data" / "manifests", type=Path)
    parser.add_argument("--out-dir", default=REPO_ROOT / "models" / "base", type=Path)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--weight-decay", type=float, default=1e-4)
    parser.add_argument("--patience", type=int, default=6)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=0, help="use only the first N images of each split")
    parser.add_argument("--no-pretrained", action="store_true", help="skip the ImageNet weights download")
    parser.add_argument("--init", type=Path, help="start from this checkpoint instead of ImageNet weights")
    args = parser.parse_args()

    train_entries = read_manifest(args.manifests / "train.json")
    val_entries = read_manifest(args.manifests / "val.json")
    if args.limit:
        train_entries, val_entries = train_entries[:args.limit], val_entries[:args.limit]
    missing = [CLASSES[i] for i in range(len(CLASSES)) if not any(e["label"] == i for e in train_entries)]
    if missing:
        logger.warning(f"No training images for: {', '.join(missing)}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    train_loader = DataLoader(
        ManifestDataset(train_entries, train_transforms()), batch_size=args.batch_size,
        sampler=balanced_sampler(train_entries), num_workers=args.workers, pin_memory=device.type == "cuda",
    )
    val_loader = DataLoader(
        ManifestDataset(val_entries, eval_transforms()), batch_size=args.batch_size,
        shuffle=False, num_workers=args.workers, pin_memory=device.type == "cuda",
    )

    if args.init:
        model, _ = load_classifier(args.init, device)
    else:
        model = build_classifier(len(CLASSES), pretrained=not args.no_pretrained).to(device)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.1)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler("cuda") if device.type == "cuda" else None

    args.out_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Training on {device}: {len(train_entries)} train, {len(val_entries)} val images")

    history, best_f1, stale = [], -1.0, 0
    for epoch in range(1, args.epochs + 1):
        start = time.time()
        train_m = run_epoch(model, train_loader, criterion, device, optimizer, scaler)
        val_m = run_epoch(model, val_loader, criterion, device)
        scheduler.step()
        history.append({"epoch": epoch, "train": train_m, "val": val_m})
        logger.info(
            f"epoch {epoch}/{args.epochs}  train loss {train_m['loss']:.4f}  "
            f"val loss {val_m['loss']:.4f}  val acc {val_m['acc']:.4f}  "
            f"val macro F1 {val_m['macro_f1']:.4f}  ({time.time() - start:.0f}s)"
        )

        if val_m["macro_f1"] > best_f1:
            best_f1, stale = val_m["macro_f1"], 0
            torch.save({
                "arch": ARCH,
                "image_size": IMAGE_SIZE,
                "classes": CLASSES,
                "epoch": epoch,
                "val_metrics": val_m,
                "model_state_dict": model.state_dict(),
            }, args.out_dir / "best_model.pth")
            logger.info(f"  saved new best model (val macro F1 {best_f1:.4f})")
        else:
            stale += 1
            if stale >= args.patience:
                logger.info(f"No improvement for {args.patience} epochs, stopping")
                break

    (args.out_dir / "classes.json").write_text(json.dumps(CLASSES, indent=1), encoding="utf-8")
    (args.out_dir / "training_history.json").write_text(json.dumps(history, indent=1), encoding="utf-8")
    logger.info(f"Done. Best val macro F1 {best_f1:.4f}. Run python -m ml.evaluate next.")


if __name__ == "__main__":
    main()
