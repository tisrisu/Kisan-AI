import json
import subprocess
import sys
from pathlib import Path

from conftest import StubEngine, settings
from test_api import API, post_diagnose

BACKEND = Path(__file__).resolve().parent.parent


def review(*args):
    # Runs the real script against the test DB (DATABASE_URL is set in conftest).
    return subprocess.run([sys.executable, "review.py", *map(str, args)], cwd=BACKEND,
                          capture_output=True, text=True, encoding="utf-8")


def district_count(client):
    return next(d for d in client.get(f"{API}/districts").json() if d["id"] == 1)["submission_count"]


def give_feedback(client, **body):
    diag = post_diagnose(client, client.leaf).json()["diagnosis_id"]
    return client.post(f"{API}/feedback", json={"diagnosis_id": diag, **body}).json()["id"]


def test_review_verify_and_reject(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(0, "Rice Blast"))
    client.leaf = leaf_jpeg
    before = district_count(client)
    a = give_feedback(client, is_correct=False, corrected_disease_id=2)
    b = give_feedback(client, is_correct=True)
    assert district_count(client) == before  # farmer answers alone do not count

    listed = review("list").stdout
    assert f"#{a} " in listed and "Brown Spot (2)" in listed and f"#{b} " in listed

    assert "not a disease of Rice" in review("verify", a, 9).stderr  # potato label on rice
    assert "No disease" in review("verify", a, 99).stderr
    assert review("verify", a, 1, "--note", "blight, not spot").returncode == 0
    assert "already reviewed" in review("reject", a).stderr
    assert review("reject", b).returncode == 0

    listed = review("list").stdout
    assert f"#{a} " not in listed and f"#{b} " not in listed
    assert district_count(client) == before + 1

    # Only the verified one is exported, with the reviewer's label.
    out = Path(settings.UPLOAD_DIR).parent / "feedback.json"
    run = subprocess.run([sys.executable, "-m", "ml.export_feedback", "--out", str(out)],
                         cwd=BACKEND.parent, capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    entries = json.loads(out.read_text(encoding="utf-8"))
    assert [e["label"] for e in entries] == [1]
    assert (BACKEND.parent / entries[0]["path"]).is_file()
