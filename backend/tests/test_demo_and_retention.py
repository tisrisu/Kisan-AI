import datetime

from sqlalchemy import update
from test_api import API, post_diagnose

from conftest import StubEngine, uploads

from app.config import settings
from app.db.database import AsyncSessionLocal
from app.models.models import Diagnosis, Submission, utcnow
from app.services.retention import delete_old_checks


def test_demo_password_locks_the_api(client, use_engine, monkeypatch):
    use_engine(None)
    monkeypatch.setattr(settings, "DEMO_PASSWORD", "mango")
    assert client.get(f"{API}/demo-check").status_code == 401
    assert client.get(f"{API}/districts", headers={"X-Demo-Key": "wrong"}).status_code == 401
    assert client.get(f"{API}/demo-check", headers={"X-Demo-Key": "mango"}).status_code == 200
    # The root page and the docs stay open.
    assert client.get("/").status_code == 200


def test_no_demo_password_means_open(client, use_engine):
    use_engine(None)
    assert client.get(f"{API}/demo-check").status_code == 200


def test_old_checks_are_deleted_with_their_photo(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(0, "Rice Blast"))
    old_id = post_diagnose(client, leaf_jpeg).json()["diagnosis_id"]
    client.post(f"{API}/feedback", json={"diagnosis_id": old_id, "is_correct": True})
    new_id = post_diagnose(client, leaf_jpeg).json()["diagnosis_id"]
    before = len(uploads())

    async def age_first_check():
        async with AsyncSessionLocal() as db:
            sub_id = (await db.get(Diagnosis, old_id)).submission_id
            await db.execute(update(Submission).where(Submission.id == sub_id)
                             .values(created_at=utcnow() - datetime.timedelta(days=400)))
            await db.commit()

    client.portal.call(age_first_check)
    assert client.portal.call(delete_old_checks, 365) == 1
    assert len(uploads()) == before - 1
    assert client.get(f"{API}/diagnoses/{old_id}").status_code == 404
    assert client.get(f"{API}/diagnoses/{new_id}").status_code == 200
