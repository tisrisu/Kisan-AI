"""Deletes checks older than RETENTION_DAYS: the photo file and its database rows."""

import asyncio
import datetime
import logging
import os

from sqlalchemy import delete, select

from app.config import settings
from app.db.database import AsyncSessionLocal
from app.models.models import Diagnosis, Feedback, Submission, utcnow

logger = logging.getLogger(__name__)


async def delete_old_checks(days: int) -> int:
    """Delete submissions older than `days`, with their diagnosis, feedback and photo.
    Returns how many submissions were removed."""
    cutoff = utcnow() - datetime.timedelta(days=days)
    async with AsyncSessionLocal() as db:
        old = (await db.execute(
            select(Submission.id, Submission.image_path).where(Submission.created_at < cutoff)
        )).all()
        if not old:
            return 0
        sub_ids = [row.id for row in old]
        diag_ids = select(Diagnosis.id).where(Diagnosis.submission_id.in_(sub_ids))
        await db.execute(delete(Feedback).where(Feedback.diagnosis_id.in_(diag_ids)))
        await db.execute(delete(Diagnosis).where(Diagnosis.submission_id.in_(sub_ids)))
        await db.execute(delete(Submission).where(Submission.id.in_(sub_ids)))
        await db.commit()

    # Files go after the commit, so a failed commit never leaves rows without photos.
    for row in old:
        path = os.path.join(settings.UPLOAD_DIR, os.path.basename(row.image_path))
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
    return len(old)


async def run_daily():
    """Background loop started with the app: one pass at startup, then once a day."""
    while True:
        try:
            removed = await delete_old_checks(settings.RETENTION_DAYS)
            if removed:
                logger.info(f"Deleted {removed} checks older than {settings.RETENTION_DAYS} days")
        except Exception:
            logger.exception("Deleting old checks failed")
        await asyncio.sleep(24 * 3600)
