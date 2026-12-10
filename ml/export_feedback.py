"""
Turn reviewer-verified feedback into a training manifest.

    python -m ml.export_feedback

Reads the app database (DATABASE_URL, default backend/kisanai.db) and the
uploaded photos (UPLOAD_DIR, default data/uploads). Writes
data/manifests/feedback.json in the same format as the other manifests:
{"path": ..., "label": <class id>, "dataset": "feedback", "group": ..., "district_id": ...}.

Only feedback a reviewer verified with backend/review.py is exported, labelled
with the reviewer's disease, not the farmer's or the model's. Needs
sqlalchemy from backend/requirements.txt.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from ml.classes import CLASSES
from ml.prepare_data import REPO_ROOT, rel

QUERY = text("""
    SELECT f.id, f.verified_disease_id, s.id AS submission_id, s.image_path, s.district_id
    FROM feedback f
    JOIN diagnoses d ON d.id = f.diagnosis_id
    JOIN submissions s ON s.id = d.submission_id
    WHERE f.verified AND f.verified_disease_id IS NOT NULL
    ORDER BY f.id
""")


def sync_url(url: str) -> str:
    # The app uses async drivers; this script reads with the plain ones.
    return url.replace("+aiosqlite", "").replace("+asyncpg", "")


def export(db_url: str, upload_dir: Path) -> tuple[list, list]:
    entries, missing = [], []
    engine = create_engine(sync_url(db_url))
    with engine.connect() as conn:
        for row in conn.execute(QUERY):
            if not 0 <= row.verified_disease_id < len(CLASSES):
                sys.exit(f"Feedback {row.id} has label {row.verified_disease_id}, outside the class list.")
            # image_path is stored as "uploads/<file>"; the file lives in UPLOAD_DIR.
            photo = upload_dir / Path(row.image_path).name
            if not photo.is_file():
                missing.append(f"feedback {row.id}: {photo}")
                continue
            entries.append({
                "path": rel(photo.resolve()),
                "label": row.verified_disease_id,
                "dataset": "feedback",
                "group": f"feedback/{row.submission_id}",
                "district_id": row.district_id,
            })
    engine.dispose()
    return entries, missing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--db", default=os.environ.get(
        "DATABASE_URL", f"sqlite:///{(REPO_ROOT / 'backend' / 'kisanai.db').as_posix()}"))
    parser.add_argument("--uploads", type=Path,
                        default=Path(os.environ.get("UPLOAD_DIR", REPO_ROOT / "data" / "uploads")))
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "data" / "manifests" / "feedback.json")
    args = parser.parse_args()

    entries, missing = export(args.db, args.uploads)
    for line in missing:
        print(f"Photo not found, skipped: {line}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(entries, indent=1), encoding="utf-8")

    counts = {}
    for e in entries:
        counts[CLASSES[e["label"]]] = counts.get(CLASSES[e["label"]], 0) + 1
    for slug, n in sorted(counts.items()):
        print(f"{slug:30}{n:>6}")
    print(f"{len(entries)} verified photos written to {args.out}")


if __name__ == "__main__":
    main()
