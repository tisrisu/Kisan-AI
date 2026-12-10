"""
KisanAI — History & Reference Data API Routes
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from app.db.database import get_db
from app.models.models import (
    Submission, Diagnosis, Disease, Medication, District,
    CropVariety, Farmer, Feedback
)
from app.services.auth import optional_farmer
from app.schemas.schemas import (
    HistoryItem, HistoryResponse, DistrictItem, CropItem,
    DiseaseItem, DiseaseDetailResponse, MedicationItem, HealthResponse
)
from app.config import settings
from app.services.ml_service import MLService, get_ml_service

logger = logging.getLogger(__name__)
router = APIRouter()


# ────────────────────────────────────────────
# History
# ────────────────────────────────────────────

@router.get("/history", response_model=HistoryResponse)
async def get_history(
    device_id: Optional[str] = Query(default=None, min_length=8, max_length=64),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    farmer: Optional[Farmer] = Depends(optional_farmer),
    db: AsyncSession = Depends(get_db),
):
    """Past diagnoses of the signed-in farmer, or else of one browser."""
    if farmer:
        owner = Submission.farmer_id == farmer.id
    elif device_id:
        owner = Submission.device_id == device_id
    else:
        raise HTTPException(status_code=422, detail="device_id is needed when not signed in.")
    offset = (page - 1) * per_page

    # Count total
    count_q = select(func.count()).select_from(Submission).where(owner)
    total_result = await db.execute(count_q)
    total = total_result.scalar() or 0

    # One query: each submission with its diagnosis, crop, district and feedback flag
    has_feedback = (
        select(Feedback.id).where(Feedback.diagnosis_id == Diagnosis.id).exists()
    )
    query = (
        select(Submission, Diagnosis, CropVariety.name, District.name, has_feedback)
        .outerjoin(Diagnosis, Diagnosis.submission_id == Submission.id)
        .outerjoin(CropVariety, CropVariety.id == Submission.crop_variety_id)
        .outerjoin(District, District.id == Submission.district_id)
        .where(owner)
        .order_by(desc(Submission.created_at))
        .offset(offset)
        .limit(per_page)
    )
    rows = (await db.execute(query)).all()

    items = []
    for sub, diag, crop_name, district_name, feedback_given in rows:
        items.append(HistoryItem(
            submission_id=sub.id,
            diagnosis_id=diag.id if diag else None,
            image_url=sub.image_url or sub.image_path,
            disease_name=diag.disease_name if diag else None,
            confidence=diag.confidence if diag else None,
            severity=diag.severity if diag and diag.severity else None,
            crop_name=crop_name,
            district_name=district_name,
            season=sub.season if sub.season else None,
            feedback_given=bool(feedback_given),
            created_at=sub.created_at,
        ))

    return HistoryResponse(items=items, total=total, page=page, per_page=per_page)


# ────────────────────────────────────────────
# Districts
# ────────────────────────────────────────────

@router.get("/districts", response_model=list[DistrictItem])
async def get_districts(db: AsyncSession = Depends(get_db)):
    """List all available districts."""
    result = await db.execute(select(District).order_by(District.state, District.name))
    districts = result.scalars().all()

    return [
        DistrictItem(
            id=d.id,
            name=d.name,
            state=d.state,
            code=d.code,
            major_crops=d.major_crops or [],
            climate=d.climate,
            submission_count=d.submission_count or 0,
            has_custom_model=d.model_version is not None,
        )
        for d in districts
    ]


# ────────────────────────────────────────────
# Crops
# ────────────────────────────────────────────

@router.get("/crops", response_model=list[CropItem])
async def get_crops(
    category: str = Query(default=None, description="Filter by crop category"),
    db: AsyncSession = Depends(get_db),
):
    """List all crop varieties."""
    query = select(CropVariety).order_by(CropVariety.category, CropVariety.name)
    if category:
        query = query.where(CropVariety.category == category)

    result = await db.execute(query)
    crops = result.scalars().all()

    return [
        CropItem(
            id=c.id,
            name=c.name,
            category=c.category,
            translations=c.translations or {},
        )
        for c in crops
    ]


# ────────────────────────────────────────────
# Diseases
# ────────────────────────────────────────────

@router.get("/diseases", response_model=list[DiseaseItem])
async def list_diseases(db: AsyncSession = Depends(get_db)):
    """Every disease the model knows, for the correction picker."""
    result = await db.execute(select(Disease).order_by(Disease.id))
    return [
        DiseaseItem(id=d.id, name=d.name, affected_crops=d.affected_crops or [],
                    translations=d.translations or {})
        for d in result.scalars().all()
    ]


@router.get("/diseases/{disease_id}", response_model=DiseaseDetailResponse)
async def get_disease_detail(disease_id: int, db: AsyncSession = Depends(get_db)):
    """Get full disease details with medications."""
    result = await db.execute(select(Disease).where(Disease.id == disease_id))
    disease = result.scalar_one_or_none()

    if not disease:
        raise HTTPException(status_code=404, detail="Disease not found")

    # Get medications
    med_result = await db.execute(
        select(Medication).where(Medication.disease_id == disease_id)
    )
    meds = med_result.scalars().all()

    return DiseaseDetailResponse(
        id=disease.id,
        name=disease.name,
        scientific_name=disease.scientific_name,
        description=disease.description,
        affected_crops=disease.affected_crops or [],
        common_in=disease.common_in or [],
        medications=[
            MedicationItem(
                id=m.id,
                name=m.name,
                dosage=m.dosage,
                application=m.application,
                frequency=m.frequency,
                translations=m.translations or {},
            )
            for m in meds
        ],
        translations=disease.translations or {},
    )


# ────────────────────────────────────────────
# Health
# ────────────────────────────────────────────

@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db),
                       ml: MLService = Depends(get_ml_service)):
    """System health check."""
    # Check database
    db_status = "healthy"
    try:
        await db.execute(select(func.count()).select_from(Disease))
    except Exception:
        db_status = "unhealthy"

    ml_status = "loaded" if ml.is_ready() else "not_loaded"

    return HealthResponse(
        status="healthy" if db_status == "healthy" and ml.is_ready() else "degraded",
        version=settings.APP_VERSION,
        database=db_status,
        ml_model=ml_status,
        timestamp=datetime.now(timezone.utc),
    )
