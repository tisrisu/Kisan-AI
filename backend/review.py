"""
Review farmer feedback before it is used for retraining.

Run from backend/:
    python review.py list                     feedback not reviewed yet
    python review.py verify FEEDBACK_ID DISEASE_ID [--note TEXT]
    python review.py reject FEEDBACK_ID [--note TEXT]

verify stores the disease the reviewer sees in the photo, which may differ from
both the model and the farmer. reject marks a photo as unusable (blurred, wrong
crop, not a leaf). Disease ids are the ones in data/knowledge_base/diseases.json.
"""

import argparse
import asyncio
import sys

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.database import AsyncSessionLocal, init_db
from app.models.models import Diagnosis, Disease, District, Feedback, Submission, utcnow


def farmer_answer(fb: Feedback) -> str:
    if fb.is_correct:
        return "says correct"
    if fb.corrected_disease:
        return f"says {fb.corrected_disease.name} ({fb.corrected_disease_id})"
    return "says wrong, does not know"


async def list_pending(db) -> list[str]:
    rows = await db.execute(
        select(Feedback)
        .where(Feedback.reviewed_at.is_(None))
        .options(
            selectinload(Feedback.corrected_disease),
            selectinload(Feedback.diagnosis).selectinload(Diagnosis.submission),
        )
        .order_by(Feedback.id)
    )
    lines = []
    for fb in rows.scalars():
        diag = fb.diagnosis
        lines.append(
            f"#{fb.id}  model: {diag.disease_name} ({diag.disease_id}, {diag.confidence:.0f}%)  "
            f"farmer {farmer_answer(fb)}\n      photo: {diag.submission.image_path}"
        )
    return lines


async def load(db, feedback_id: int) -> Feedback:
    fb = await db.get(Feedback, feedback_id, options=[selectinload(Feedback.diagnosis)])
    if fb is None:
        raise SystemExit(f"No feedback with id {feedback_id}.")
    if fb.reviewed_at is not None:
        raise SystemExit(f"Feedback {feedback_id} was already reviewed.")
    return fb


async def verify(db, feedback_id: int, disease_id: int, note: str | None = None) -> str:
    fb = await load(db, feedback_id)
    disease = await db.get(Disease, disease_id)
    if disease is None:
        raise SystemExit(f"No disease with id {disease_id}.")
    predicted = await db.get(Disease, fb.diagnosis.disease_id)
    # The classifier only picks within the farmer's crop, so a label for another crop is a typo.
    if predicted and set(disease.affected_crops or []).isdisjoint(predicted.affected_crops or []):
        raise SystemExit(f"{disease.name} is not a disease of {', '.join(predicted.affected_crops)}.")

    fb.verified, fb.verified_disease_id = True, disease_id
    fb.review_note, fb.reviewed_at = note, utcnow()

    sub = await db.get(Submission, fb.diagnosis.submission_id)
    if sub and sub.district_id:
        district = await db.get(District, sub.district_id)
        if district:
            district.submission_count = (district.submission_count or 0) + 1
    await db.commit()
    return f"Feedback {feedback_id} verified as {disease.name}."


async def reject(db, feedback_id: int, note: str | None = None) -> str:
    fb = await load(db, feedback_id)
    fb.verified, fb.verified_disease_id = False, None
    fb.review_note, fb.reviewed_at = note, utcnow()
    await db.commit()
    return f"Feedback {feedback_id} rejected."


async def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(description="Review farmer feedback.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    v = sub.add_parser("verify")
    v.add_argument("feedback_id", type=int)
    v.add_argument("disease_id", type=int)
    v.add_argument("--note")
    r = sub.add_parser("reject")
    r.add_argument("feedback_id", type=int)
    r.add_argument("--note")
    args = parser.parse_args(argv)

    await init_db()
    async with AsyncSessionLocal() as db:
        if args.cmd == "list":
            lines = await list_pending(db)
            print("\n".join(lines) if lines else "Nothing to review.")
        elif args.cmd == "verify":
            print(await verify(db, args.feedback_id, args.disease_id, args.note))
        else:
            print(await reject(db, args.feedback_id, args.note))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
