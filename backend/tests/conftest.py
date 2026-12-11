import io
import os
import sys
import tempfile
from pathlib import Path

import pytest
from PIL import Image

# Settings are read at import time, so point them at temp locations first.
_tmp = Path(tempfile.mkdtemp(prefix="kisanai-test-"))
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["MODEL_DIR"] = str(_tmp / "models")
os.environ["UPLOAD_DIR"] = str(_tmp / "uploads")
# The daily cleanup is tested by calling it directly; a background run per test app only adds noise.
os.environ["RETENTION_DAYS"] = "0"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.api.routes import diagnosis  # noqa: E402
from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402
from app.services.ml_service import MLService, get_ml_service  # noqa: E402


class StubEngine:
    """Stands in for ml.inference.InferenceEngine and always predicts one disease."""

    MODERATE = {"level": "Moderate", "level_id": 1, "confidence": 70.0,
                "distribution": {"Mild": 20.0, "Moderate": 70.0, "Severe": 10.0}}

    def __init__(self, disease_id: int, name: str, severity=MODERATE, confidence=91.5):
        self.disease_id = disease_id
        self.confidence = confidence
        self.name = name
        self.severity = severity

    def predict_from_bytes(self, image_bytes, symptom_text, district_id, season_id, crop_id, top_k):
        pred = {"rank": 1, "disease_id": self.disease_id, "disease_name": self.name,
                "scientific_name": None if "Healthy" in self.name else "", "confidence": self.confidence}
        return {
            "predictions": [pred],
            "primary_diagnosis": pred,
            "severity": self.severity,
            "model_info": {"type": "fusion_base", "device": "cpu", "district_id": district_id},
        }


def make_service(engine=None) -> MLService:
    service = MLService(settings.MODEL_DIR, settings.KNOWLEDGE_BASE_DIR)
    service._engine = engine
    return service


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    diagnosis._recent_checks.clear()


@pytest.fixture
def use_engine():
    """Call with a StubEngine (or None for no model) to set the service the routes get."""
    def _use(engine):
        app.dependency_overrides[get_ml_service] = lambda: make_service(engine)
    return _use


@pytest.fixture
def leaf_jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (40, 120, 40)).save(buf, format="JPEG")
    return buf.getvalue()


def uploads() -> list:
    path = Path(settings.UPLOAD_DIR)
    return sorted(p.name for p in path.iterdir()) if path.exists() else []
