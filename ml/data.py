"""Manifest dataset and image transforms shared by training, evaluation and inference."""

import json
from pathlib import Path

import torch
from PIL import Image
from torch.utils.data import Dataset
from torchvision import transforms

REPO_ROOT = Path(__file__).resolve().parents[1]
IMAGE_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]


def train_transforms():
    # Field photos vary in framing, light and angle much more than the datasets do.
    return transforms.Compose([
        transforms.RandomResizedCrop(IMAGE_SIZE, scale=(0.4, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(30),
        transforms.ColorJitter(brightness=0.4, contrast=0.4, saturation=0.3, hue=0.05),
        transforms.RandomApply([transforms.GaussianBlur(5, sigma=(0.1, 2.0))], p=0.3),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])


def eval_transforms():
    return transforms.Compose([
        transforms.Resize(int(IMAGE_SIZE * 256 / 224)),
        transforms.CenterCrop(IMAGE_SIZE),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])


def read_manifest(path: Path) -> list:
    return json.loads(Path(path).read_text(encoding="utf-8"))


class ManifestDataset(Dataset):
    def __init__(self, entries: list, transform):
        self.entries = entries
        self.transform = transform

    def __len__(self):
        return len(self.entries)

    def __getitem__(self, idx):
        entry = self.entries[idx]
        image = Image.open(REPO_ROOT / entry["path"])
        # Some source photos are 6000x4000; decoding JPEGs at reduced scale keeps the GPU fed.
        image.draft("RGB", (2 * IMAGE_SIZE, 2 * IMAGE_SIZE))
        image = image.convert("RGB")
        return self.transform(image), torch.tensor(entry["label"], dtype=torch.long)
