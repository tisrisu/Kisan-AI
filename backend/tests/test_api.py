import re

from conftest import StubEngine, uploads

from app.config import settings

API = "/api/v1"


def post_diagnose(client, image, **form):
    data = {"crop_variety_id": "1", "district_id": "1", "season": "kharif",
            "symptom_text": "brown spots on leaves", **form}
    files = {"image": ("../../etc/leaf photo.jpg", image, "image/jpeg")}
    return client.post(f"{API}/diagnose", data=data, files=files)


def test_diagnose_without_model_returns_503_and_saves_nothing(client, use_engine, leaf_jpeg):
    use_engine(None)
    before = uploads()
    res = post_diagnose(client, leaf_jpeg)
    assert res.status_code == 503
    assert uploads() == before


def test_diagnose_saves_and_can_be_fetched(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(0, "Rice Blast"))
    res = post_diagnose(client, leaf_jpeg)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["disease_name"] == "Rice Blast"
    assert body["diagnosis_id"] > 0
    assert body["medications"], "rice blast has medications in the knowledge base"
    assert body["precautions"]
    assert body["prevention_tips"]
    assert body["model_type"] == "fusion_base"
    assert "diamond-shaped" in body["description"]
    for lang in ("hi", "te", "ta"):
        assert body["description_translations"][lang]
        advice = body["advice_translations"][lang]
        assert len(advice["prevention_tips"]) == len(body["prevention_tips"])
        assert len(advice["precautions"]) == len(body["precautions"])

    # The client's filename never reaches the disk.
    assert all(re.fullmatch(r"[0-9a-f]{32}\.(jpg|png)", name) for name in uploads())

    fetched = client.get(f"{API}/diagnoses/{body['diagnosis_id']}")
    assert fetched.status_code == 200
    again = fetched.json()
    assert again["disease_name"] == "Rice Blast"
    assert again["severity"]["level"] == "Moderate"
    assert [m["id"] for m in again["medications"]] == [m["id"] for m in body["medications"]]
    # No dose has been reviewed yet, so the page must show the warning.
    assert not any(m["verified"] for m in body["medications"])


def test_too_many_checks_from_one_address(client, use_engine, leaf_jpeg, monkeypatch):
    use_engine(StubEngine(0, "Rice Blast"))
    monkeypatch.setattr(settings, "DIAGNOSES_PER_HOUR", 2)
    assert post_diagnose(client, leaf_jpeg).status_code == 200
    assert post_diagnose(client, leaf_jpeg).status_code == 200
    assert post_diagnose(client, leaf_jpeg).status_code == 429


def test_oversized_upload_is_refused(client, use_engine):
    use_engine(StubEngine(0, "Rice Blast"))
    big = b"x" * (settings.MAX_REQUEST_SIZE + 1)
    assert post_diagnose(client, big).status_code == 413


def test_healthy_leaf_gets_no_treatment(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(5, "Healthy (Rice)"))
    body = post_diagnose(client, leaf_jpeg).json()
    assert body["medications"] == []
    assert body["precautions"] == []


def test_model_without_severity(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(0, "Rice Blast", severity=None))
    body = post_diagnose(client, leaf_jpeg).json()
    assert body["severity"] is None
    again = client.get(f"{API}/diagnoses/{body['diagnosis_id']}").json()
    assert again["severity"] is None


def test_low_confidence_flag(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(0, "Rice Blast", confidence=91.5))
    assert post_diagnose(client, leaf_jpeg).json()["low_confidence"] is False
    use_engine(StubEngine(0, "Rice Blast", confidence=40.0))
    body = post_diagnose(client, leaf_jpeg).json()
    assert body["low_confidence"] is True
    assert client.get(f"{API}/diagnoses/{body['diagnosis_id']}").json()["low_confidence"] is True


def test_unknown_diagnosis_is_404(client, use_engine):
    use_engine(None)
    assert client.get(f"{API}/diagnoses/999999").status_code == 404


def test_rejects_bad_input(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(0, "Rice Blast"))
    assert post_diagnose(client, b"not an image").status_code == 400
    assert post_diagnose(client, leaf_jpeg, season="monsoon").status_code == 400
    assert post_diagnose(client, leaf_jpeg, district_id="500").status_code == 400
    assert post_diagnose(client, leaf_jpeg, crop_variety_id="-1").status_code == 400


def test_history_lists_names(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(0, "Rice Blast"))
    assert post_diagnose(client, leaf_jpeg, device_id="history-test-device").status_code == 200
    assert post_diagnose(client, leaf_jpeg, device_id="someone-else-device").status_code == 200
    res = client.get(f"{API}/history", params={"device_id": "history-test-device"})
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["disease_name"] == "Rice Blast"
    assert item["crop_name"] and item["district_name"]
    assert item["feedback_given"] is False


def test_feedback(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(0, "Rice Blast"))
    diag = post_diagnose(client, leaf_jpeg).json()["diagnosis_id"]

    def send(**body):
        return client.post(f"{API}/feedback", json={"diagnosis_id": diag, **body})

    assert send(is_correct=False, corrected_disease_id=999).status_code == 400
    assert send(is_correct=True, corrected_disease_id=2).status_code == 400
    assert send(is_correct=False, corrected_disease_id=2).status_code == 200
    assert send(is_correct=True).status_code == 409


def test_cors_allows_a_phone_on_the_local_network(client):
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    ok = client.options(f"{API}/feedback", headers={"Origin": "http://192.168.1.20:3000", **preflight})
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == "http://192.168.1.20:3000"
    bad = client.options(f"{API}/feedback", headers={"Origin": "http://evil.example", **preflight})
    assert bad.status_code == 400


def test_disease_list(client, use_engine):
    use_engine(None)
    diseases = client.get(f"{API}/diseases").json()
    assert [d["id"] for d in diseases] == list(range(12))
    assert diseases[9]["affected_crops"] == ["Potato"]


def test_health_reports_missing_model(client, use_engine):
    use_engine(None)
    body = client.get(f"{API}/health").json()
    assert body["ml_model"] == "not_loaded"
    assert body["status"] == "degraded"
