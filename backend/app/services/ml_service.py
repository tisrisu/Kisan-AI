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

# The same advice, line for line, in the other UI languages.
SPRAY_PRECAUTIONS_TRANSLATIONS = {
    "hi": [
        "दवा के लेबल को पढ़ें। उसमें लिखी मात्रा और कटाई से पहले के इंतज़ार के दिनों का पालन करें।",
        "दवा घोलते और छिड़कते समय दस्ताने, मास्क और पूरी बाँह के कपड़े पहनें।",
        "तेज़ हवा में या बारिश से ठीक पहले छिड़काव न करें।",
        "छिड़काव को तालाब, नहर और कुएँ से दूर रखें।",
        "छिड़काव के बाद हाथ और कपड़े धोएँ। दवाएँ बच्चों और खाने से दूर रखें।",
        "रोग फैलता रहे तो नज़दीकी कृषि विज्ञान केंद्र या कृषि अधिकारी से संपर्क करें।",
    ],
    "te": [
        "మందు లేబుల్ చదవండి. అందులో చెప్పిన మోతాదును, కోతకు ముందు ఆగాల్సిన రోజులను పాటించండి.",
        "మందు కలిపేటప్పుడు, పిచికారీ చేసేటప్పుడు చేతి తొడుగులు, మాస్క్, పొడవు చేతుల బట్టలు వేసుకోండి.",
        "గాలి బలంగా ఉన్నప్పుడు లేదా వర్షం పడే ముందు పిచికారీ చేయవద్దు.",
        "చెరువులు, కాలువలు, బావులకు మందు తగలకుండా చూడండి.",
        "పిచికారీ తర్వాత చేతులు, బట్టలు ఉతుక్కోండి. మందులను పిల్లలకు, ఆహారానికి దూరంగా ఉంచండి.",
        "తెగులు వ్యాపిస్తూనే ఉంటే దగ్గరి కృషి విజ్ఞాన కేంద్రాన్ని లేదా వ్యవసాయ అధికారిని సంప్రదించండి.",
    ],
    "ta": [
        "மருந்தின் லேபிளைப் படியுங்கள். அதில் உள்ள அளவையும் அறுவடைக்கு முன் காத்திருக்க வேண்டிய நாட்களையும் பின்பற்றுங்கள்.",
        "மருந்து கலக்கும்போதும் தெளிக்கும்போதும் கையுறை, முகக்கவசம், முழுக்கை ஆடை அணியுங்கள்.",
        "பலத்த காற்றிலோ மழைக்குச் சற்று முன்போ தெளிக்காதீர்கள்.",
        "குளம், கால்வாய், கிணறு ஆகியவற்றில் மருந்து படாமல் பாருங்கள்.",
        "தெளித்த பின் கைகளையும் ஆடைகளையும் கழுவுங்கள். மருந்துகளைக் குழந்தைகளுக்கும் உணவுக்கும் எட்டாத இடத்தில் வையுங்கள்.",
        "நோய் தொடர்ந்து பரவினால் அருகிலுள்ள வேளாண் அறிவியல் நிலையம் அல்லது வேளாண் அலுவலரைத் தொடர்பு கொள்ளுங்கள்.",
    ],
}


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

    def get_advice_translations(self, disease_id: int) -> dict:
        """Prevention tips and precautions per language code, in the same order as the English lists."""
        prevention = self._diseases.get(disease_id, {}).get("prevention_translations", {})
        has_meds = bool(self.get_medications(disease_id))
        return {
            lang: {
                "prevention_tips": list(prevention.get(lang, [])),
                "precautions": list(lines) if has_meds else [],
            }
            for lang, lines in SPRAY_PRECAUTIONS_TRANSLATIONS.items()
        }


_service = None


def get_ml_service() -> MLService:
    """Process-wide service instance, also used as a FastAPI dependency."""
    global _service
    if _service is None:
        _service = MLService(settings.MODEL_DIR, settings.KNOWLEDGE_BASE_DIR)
    return _service
