"""
Inference for the v1 image classifier (ml/models/classifier.py).

Loads models/base/best_model.pth written by ml/train.py and refuses to start
without it. The model sees only the photo. The symptom text, district, season
arguments are accepted so callers do not change, but are not used yet. The
crop is used: when it is a known crop variety, only that crop's classes can
be predicted. There is no severity output: the result's "severity" is None.
"""

import io
import json
import logging
import os
from pathlib import Path
from typing import Optional

# Anaconda and pip both ship an OpenMP runtime on Windows.
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import torch
from PIL import Image

from ml.classes import CLASSES
from ml.data import eval_transforms
from ml.models.classifier import load_classifier

logger = logging.getLogger(__name__)


class InferenceEngine:
    def __init__(
        self,
        model_dir: str = "models",
        disease_names_file: str = "data/knowledge_base/diseases.json",
        device: Optional[str] = None,
    ):
        self.model_dir = Path(model_dir)
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.disease_names = self._load_disease_names(disease_names_file)
        self.crop_of_variety = self._load_crops(Path(disease_names_file).with_name("crops.json"))
        self.transform = eval_transforms()
        self._model = None

    def _load_disease_names(self, path: str) -> dict:
        with open(path, "r", encoding="utf-8") as f:
            return {d["id"]: d for d in json.load(f)}

    def _load_crops(self, path: Path) -> dict:
        """Crop variety id -> crop name as used in class slugs, e.g. 12 -> "wheat"."""
        if not path.exists():
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return {c["id"]: c["category"].lower() for c in json.load(f)}

    def load_model(self):
        """Load the checkpoint once. Raises if it is missing or does not match ml/classes.py."""
        if self._model is None:
            path = self.model_dir / "base" / "best_model.pth"
            if not path.exists():
                raise FileNotFoundError(f"No model checkpoint at {path}")
            self._model, checkpoint = load_classifier(path, self.device)
            logger.info(f"Loaded {path} (epoch {checkpoint['epoch']}) on {self.device}")
        return self._model

    def predict_from_bytes(
        self,
        image_bytes: bytes,
        symptom_text: str = "",
        district_id: int = 0,
        season_id: int = 0,
        crop_id: int = 0,
        top_k: int = 3,
    ) -> dict:
        """Return the top_k diseases for one photo. Confidences are percentages."""
        model = self.load_model()
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        batch = self.transform(image).unsqueeze(0).to(self.device)

        with torch.no_grad():
            probs = torch.softmax(model(batch), dim=1)[0]

        crop = self.crop_of_variety.get(crop_id)
        if crop:
            mask = torch.tensor([slug.split("_")[0] == crop for slug in CLASSES], device=probs.device)
            probs = probs * mask
            probs = probs / probs.sum()

        k = min(top_k, probs.numel())
        top_probs, top_idx = torch.topk(probs, k)
        predictions = []
        for rank, (p, idx) in enumerate(zip(top_probs.tolist(), top_idx.tolist()), start=1):
            info = self.disease_names.get(idx, {})
            predictions.append({
                "rank": rank,
                "disease_id": idx,
                "disease_name": info.get("name", f"Disease_{idx}"),
                "scientific_name": info.get("scientific_name", ""),
                "confidence": round(p * 100, 2),
            })

        return {
            "predictions": predictions,
            "primary_diagnosis": predictions[0],
            "severity": None,
            "model_info": {"type": "image_base", "device": str(self.device), "district_id": district_id, "crop": crop},
        }

    def predict(self, image_path: str, **kwargs) -> dict:
        with open(image_path, "rb") as f:
            return self.predict_from_bytes(f.read(), **kwargs)
