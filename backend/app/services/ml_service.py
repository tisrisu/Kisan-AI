"""
KisanAI - ML service

Wraps the inference engine and adds medications and advice from the
knowledge base. There is no fallback result: if the model is missing or
inference fails, the caller gets an exception.
"""

import asyncio
import json
import logging
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

# Safe-use advice shown with any chemical recommendation.
SPRAY_PRECAUTIONS = [
    "Read the product label and follow its dose and its waiting period before harvest.",
    "Wear gloves, a mask and full sleeves while mixing and spraying.",
    "Do not spray in strong wind or just before rain.",
    "Keep spray away from ponds, canals and wells.",
    "Wash hands and clothes after spraying. Store chemicals away from children and food.",
    "Contact your nearest KVK or agriculture officer if the disease keeps spreading.",
]


class ModelUnavailable(RuntimeError):
    """The model checkpoint is missing or could not be loaded."""


class MLService:
    def __init__(self, model_dir: str, knowledge_base_dir: str):
        self.model_dir = Path(model_dir)
        self.knowledge_base_dir = Path(knowledge_base_dir)
        self._engine = None
        self._diseases = {}
        self._medications = {}
        self._load_knowledge_base()

    def _load_knowledge_base(self):
        with open(self.knowledge_base_dir / "diseases.json", encoding="utf-8") as f:
            self._diseases = {d["id"]: d for d in json.load(f)}
        with open(self.knowledge_base_dir / "medications.json", encoding="utf-8") as f:
            for med in json.load(f):
                self._medications.setdefault(med["disease_id"], []).append(med)

    @property
    def checkpoint_path(self) -> Path:
        return self.model_dir / "base" / "best_model.pth"

    def is_ready(self) -> bool:
        return self._engine is not None

    def get_engine(self):
        """Build the inference engine and load the base model. Raises ModelUnavailable."""
        if self._engine is not None:
            return self._engine
        # Checked here so a missing model costs nothing per request.
        if not self.checkpoint_path.exists():
            raise ModelUnavailable(f"No model checkpoint at {self.checkpoint_path}")
        try:
            from ml.inference import InferenceEngine
            engine = InferenceEngine(
                model_dir=str(self.model_dir),
                disease_names_file=str(self.knowledge_base_dir / "diseases.json"),
            )
            engine.load_model()
        except Exception as e:
            raise ModelUnavailable(f"Model failed to load: {e}") from e
        self._engine = engine
        logger.info("Inference engine loaded")
        return engine

    async def diagnose(self, image_bytes: bytes, symptom_text: str,
                       district_id: int = 0, season_id: int = 0,
                       crop_id: int = 0) -> dict:
        """Run the model and add medications and advice for the top prediction."""
        engine = await asyncio.to_thread(self.get_engine)
        # Inference is CPU/GPU bound; keep it off the event loop.
        result = await asyncio.to_thread(
            engine.predict_from_bytes,
            image_bytes=image_bytes,
            symptom_text=symptom_text,
            district_id=district_id,
            season_id=season_id,
            crop_id=crop_id,
            top_k=3,
        )
        disease_id = result["primary_diagnosis"]["disease_id"]
        result["medications"] = self.get_medications(disease_id)
        result["precautions"] = self.get_precautions(disease_id)
        result["prevention_tips"] = self.get_prevention_tips(disease_id)
        result["disease_info"] = self._diseases.get(disease_id, {})
        return result

    def get_disease(self, disease_id: int) -> dict:
        return self._diseases.get(disease_id, {})

    def get_medications(self, disease_id: int) -> list:
        return self._medications.get(disease_id, [])

    def get_precautions(self, disease_id: int) -> list:
        """Spray safety advice, only when there is something to spray."""
        return list(SPRAY_PRECAUTIONS) if self.get_medications(disease_id) else []

    def get_prevention_tips(self, disease_id: int) -> list:
        """Per-disease prevention advice from diseases.json, empty until it is sourced."""
        return list(self._diseases.get(disease_id, {}).get("prevention", []))


_service = None


def get_ml_service() -> MLService:
    """Process-wide service instance, also used as a FastAPI dependency."""
    global _service
    if _service is None:
        _service = MLService(settings.MODEL_DIR, settings.KNOWLEDGE_BASE_DIR)
    return _service
