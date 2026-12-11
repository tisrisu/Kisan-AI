"""
KisanAI - diagnosis routes

POST /diagnose          upload a leaf photo with context, get a diagnosis
GET  /diagnoses/{id}    fetch a saved diagnosis
"""

import io
import logging
import os
import time
import uuid
from collections import defaultdict, deque
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.database import get_db
from app.models.models import Diagnosis, Farmer, Submission
from app.schemas.schemas import DiagnoseResponse, MedicationItem, PredictionItem, SeverityInfo
from app.services.auth import optional_farmer
from app.services.ml_service import MLService, ModelUnavailable, get_ml_service

logger = logging.getLogger(__name__)
router = APIRouter()

SEASONS = {"kharif": 0, "rabi": 1, "zaid": 2}
IMAGE_EXTENSIONS = {"JPEG": ".jpg", "PNG": ".png"}
# Embedding table sizes in ml/models/fusion_model.py
NUM_DISTRICTS = 100
NUM_CROPS = 50


# shortcut: kept in process memory, so it resets on restart and is not shared between
# workers; move it to Redis if the API ever runs more than one worker.
_recent_checks: dict = defaultdict(deque)


def limit_checks(request: Request):
    """Allow DIAGNOSES_PER_HOUR checks per client address in any rolling hour, else 429."""
    now = time.monotonic()
    hits = _recent_checks[request.client.host if request.client else "unknown"]
    while hits and now - hits[0] > 3600:
        hits.popleft()
    if len(hits) >= settings.DIAGNOSES_PER_HOUR:
        raise HTTPException(status_code=429, detail="Too many checks from this connection. Try again in an hour.")
    hits.append(now)


def _check_image(image_bytes: bytes) -> str:
    """Return the file extension for a real JPEG or PNG, else raise 400."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            fmt = img.format
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise HTTPException(status_code=400, detail="The file is not a readable image.")
    if fmt not in IMAGE_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only JPG and PNG images are accepted.")
    return IMAGE_EXTENSIONS[fmt]


def _build_response(submission: Submission, diagnosis: Diagnosis, severity: Optional[dict],
                    ml: MLService) -> DiagnoseResponse:
    disease_id = diagnosis.disease_id
    disease_info = ml.get_disease(disease_id)
    return DiagnoseResponse(
        submission_id=submission.id,
        diagnosis_id=diagnosis.id,
        disease_name=diagnosis.disease_name,
        scientific_name=diagnosis.scientific_name or "",
        confidence=diagnosis.confidence,
        low_confidence=diagnosis.confidence < settings.CONFIDENCE_THRESHOLD,
        severity=SeverityInfo(**severity) if severity else None,
        description=disease_info.get("description"),
        description_translations=disease_info.get("description_translations", {}),
        predictions=[PredictionItem(**p) for p in diagnosis.top_predictions or []],
        medications=[
            MedicationItem(
                id=m["id"],
                name=m["name"],
                dosage=m["dosage"],
                application=m.get("application"),
                frequency=m.get("frequency"),
                translations=m.get("translations", {}),
                verified=bool(m.get("verified")),
            )
            for m in ml.get_medications(disease_id)
        ],
        precautions=ml.get_precautions(disease_id),
        prevention_tips=ml.get_prevention_tips(disease_id),
        advice_translations=ml.get_advice_translations(disease_id),
        model_type=diagnosis.model_type or "",
        translations=disease_info.get("translations", {}),
        created_at=diagnosis.created_at,
    )


@router.post("/diagnose", response_model=DiagnoseResponse, dependencies=[Depends(limit_checks)])
async def diagnose(
    image: UploadFile = File(..., description="Leaf photo (JPG/PNG, max 10MB)"),
    crop_variety_id: int = Form(default=0, description="Crop variety ID"),
    district_id: int = Form(default=0, description="District ID"),
    season: str = Form(default="kharif", description="Season: kharif/rabi/zaid"),
    symptom_text: str = Form(default="", description="Symptom description (any language)"),
    device_id: Optional[str] = Form(default=None, max_length=64, description="Anonymous browser id"),
    farmer: Optional[Farmer] = Depends(optional_farmer),
    db: AsyncSession = Depends(get_db),
    ml: MLService = Depends(get_ml_service),
):
    """Run the model on a leaf photo and save the result."""
    season = season.lower()
    if season not in SEASONS:
        raise HTTPException(status_code=400, detail="Season must be kharif, rabi or zaid.")
    if not 0 <= district_id < NUM_DISTRICTS:
        raise HTTPException(status_code=400, detail="Unknown district.")
    if not 0 <= crop_variety_id < NUM_CROPS:
        raise HTTPException(status_code=400, detail="Unknown crop.")

    image_bytes = await image.read(settings.MAX_IMAGE_SIZE + 1)
    if len(image_bytes) > settings.MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="Image too large. Maximum size is 10MB.")
    extension = _check_image(image_bytes)

    try:
        result = await ml.diagnose(
            image_bytes=image_bytes,
            symptom_text=symptom_text or "",
            district_id=district_id,
            season_id=SEASONS[season],
            crop_id=crop_variety_id,
        )
    except ModelUnavailable as e:
        logger.error(f"Diagnosis refused: {e}")
        raise HTTPException(status_code=503, detail="The diagnosis model is not available right now.")

    primary = result["primary_diagnosis"]
    severity = result["severity"]

    # The client's filename is never used on disk.
    image_filename = f"{uuid.uuid4().hex}{extension}"
    disk_path = os.path.join(settings.UPLOAD_DIR, image_filename)
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    with open(disk_path, "wb") as f:
        f.write(image_bytes)

    try:
        submission = Submission(
            farmer_id=farmer.id if farmer else None,
            device_id=device_id,
            image_path=f"uploads/{image_filename}",
            crop_variety_id=crop_variety_id or None,
            district_id=district_id or None,
            season=season,
            symptom_text=symptom_text,
        )
        db.add(submission)
        await db.flush()
        diagnosis = Diagnosis(
            submission_id=submission.id,
            disease_id=primary["disease_id"],
            disease_name=primary["disease_name"],
            scientific_name=primary.get("scientific_name", ""),
            confidence=primary["confidence"],
            severity=severity["level"].lower() if severity else None,
            severity_confidence=severity["confidence"] if severity else None,
            top_predictions=result["predictions"],
            model_type=result["model_info"]["type"],
        )
        db.add(diagnosis)
        await db.commit()
    except Exception:
        logger.exception("Could not save the diagnosis")
        await db.rollback()
        os.remove(disk_path)
        raise HTTPException(status_code=500, detail="The diagnosis could not be saved.")

    return _build_response(submission, diagnosis, severity, ml)


@router.get("/diagnoses/{diagnosis_id}", response_model=DiagnoseResponse)
async def get_diagnosis(
    diagnosis_id: int,
    db: AsyncSession = Depends(get_db),
    ml: MLService = Depends(get_ml_service),
):
    """Fetch a saved diagnosis with its treatment advice."""
    row = (await db.execute(
        select(Diagnosis, Submission)
        .join(Submission, Diagnosis.submission_id == Submission.id)
        .where(Diagnosis.id == diagnosis_id)
    )).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Diagnosis not found")
    diagnosis, submission = row

    # Only the level and its confidence are stored, not the full distribution.
    severity = None
    if diagnosis.severity:
        level = diagnosis.severity.capitalize()
        severity = {
            "level": level,
            "level_id": ["Mild", "Moderate", "Severe"].index(level),
            "confidence": diagnosis.severity_confidence or 0.0,
            "distribution": {},
        }
    return _build_response(submission, diagnosis, severity, ml)
