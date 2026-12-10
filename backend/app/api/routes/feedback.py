"""
KisanAI — Feedback API Route
POST /api/v1/feedback — Submit diagnosis feedback
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.database import get_db
from app.models.models import Feedback, Diagnosis, Disease, Submission, District
from app.schemas.schemas import FeedbackRequest, FeedbackResponse
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(
    request: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Submit feedback on a diagnosis.
    The farmer confirms or corrects the diagnosis. A reviewer checks the
    label later with backend/review.py before it can be used for training.
    """
    # Verify diagnosis exists
    result = await db.execute(select(Diagnosis).where(Diagnosis.id == request.diagnosis_id))
    diagnosis = result.scalar_one_or_none()

    if not diagnosis:
        raise HTTPException(status_code=404, detail="Diagnosis not found")

    # Check if feedback already exists
    existing = await db.execute(
        select(Feedback).where(Feedback.diagnosis_id == request.diagnosis_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Feedback already submitted for this diagnosis")

    if request.corrected_disease_id is not None:
        if request.is_correct:
            raise HTTPException(status_code=400, detail="A correct diagnosis has no corrected disease.")
        if not await db.get(Disease, request.corrected_disease_id):
            raise HTTPException(status_code=400, detail="Unknown disease.")

    # Create feedback
    feedback = Feedback(
        diagnosis_id=request.diagnosis_id,
        is_correct=request.is_correct,
        corrected_disease_id=request.corrected_disease_id,
        corrected_severity=request.corrected_severity,
        notes=request.notes,
    )
    db.add(feedback)

    # The district count only grows when a reviewer verifies the label (backend/review.py).
    sub = await db.get(Submission, diagnosis.submission_id)
    dist = await db.get(District, sub.district_id) if sub and sub.district_id else None
    district_count = (dist.submission_count or 0) if dist else 0
    fine_tune_eligible = district_count >= settings.MIN_SUBMISSIONS_FOR_FINETUNE

    await db.commit()
    await db.refresh(feedback)

    message = "Thank you for your feedback."

    return FeedbackResponse(
        id=feedback.id,
        diagnosis_id=request.diagnosis_id,
        is_correct=request.is_correct,
        message=message,
        district_submission_count=district_count,
        fine_tune_eligible=fine_tune_eligible,
    )
