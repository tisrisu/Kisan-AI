"""
The v1 model: an image-only EfficientNet-B0 classifier at 224px.

ImageNet weights are downloaded only when training starts (pretrained=True).
Inference builds the bare network and loads our own checkpoint, so a request
never triggers a download.
"""

from pathlib import Path

import torch
import torch.nn as nn
from torchvision import models

from ml.classes import CLASSES

ARCH = "efficientnet_b0"


def build_classifier(num_classes: int, pretrained: bool = False) -> nn.Module:
    weights = models.EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained else None
    model = models.efficientnet_b0(weights=weights)
    model.classifier[1] = nn.Linear(model.classifier[1].in_features, num_classes)
    return model


def load_classifier(path: Path, device: torch.device) -> tuple[nn.Module, dict]:
    """Load a checkpoint written by ml/train.py. Fails if it does not match ml/classes.py."""
    checkpoint = torch.load(path, map_location=device, weights_only=True)
    if checkpoint.get("arch") != ARCH:
        raise ValueError(f"{path} is not an {ARCH} checkpoint (got {checkpoint.get('arch')})")
    if checkpoint.get("classes") != CLASSES:
        raise ValueError(f"{path} was trained on a different class list than ml/classes.py")
    model = build_classifier(len(CLASSES))
    model.load_state_dict(checkpoint["model_state_dict"])
    model.to(device).eval()
    return model, checkpoint
