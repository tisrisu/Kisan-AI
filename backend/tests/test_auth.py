from conftest import StubEngine
from test_api import API, post_diagnose


def register(client, phone, pin="1234", **extra):
    body = {"name": "Ramesh", "phone": phone, "pin": pin, "village": "Rampur",
            "district_id": 1, "crop_variety_id": 1, **extra}
    return client.post(f"{API}/auth/register", json=body)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_login_profile_and_logout(client):
    res = register(client, "9876500001")
    assert res.status_code == 200, res.text
    farmer = res.json()["farmer"]
    assert farmer["name"] == "Ramesh" and farmer["village"] == "Rampur"
    assert farmer["district_name"] and farmer["crop_name"]

    assert register(client, "9876500001").status_code == 409
    assert register(client, "12345").status_code == 422
    assert register(client, "9876500002", pin="12a4").status_code == 422
    assert register(client, "9876500003", district_id=9999).status_code == 400

    login = client.post(f"{API}/auth/login", json={"phone": "9876500001", "pin": "1234"})
    assert login.status_code == 200
    token = login.json()["token"]

    me = client.get(f"{API}/me", headers=auth(token))
    assert me.status_code == 200 and me.json()["phone"] == "9876500001"

    changed = client.put(f"{API}/me", headers=auth(token),
                         json={"name": "Ramesh Kumar", "village": "", "district_id": 2, "crop_variety_id": None})
    assert changed.status_code == 200
    assert changed.json()["name"] == "Ramesh Kumar"
    assert changed.json()["village"] is None and changed.json()["crop_variety_id"] is None

    assert client.post(f"{API}/auth/logout", headers=auth(token)).status_code == 200
    assert client.get(f"{API}/me", headers=auth(token)).status_code == 401
    assert client.get(f"{API}/me").status_code == 401


def test_wrong_pin_locks_after_five_tries(client):
    register(client, "9876500010")
    wrong = {"phone": "9876500010", "pin": "0000"}
    for _ in range(5):
        assert client.post(f"{API}/auth/login", json=wrong).status_code == 401
    right = {"phone": "9876500010", "pin": "1234"}
    assert client.post(f"{API}/auth/login", json=right).status_code == 429
    assert client.post(f"{API}/auth/login", json={"phone": "9876500099", "pin": "1234"}).status_code == 401


def test_parallel_wrong_pins_get_only_five_tries(client):
    from concurrent.futures import ThreadPoolExecutor

    register(client, "9876500011")
    wrong = {"phone": "9876500011", "pin": "0000"}
    with ThreadPoolExecutor(max_workers=10) as pool:
        codes = list(pool.map(lambda _: client.post(f"{API}/auth/login", json=wrong).status_code, range(20)))
    assert codes.count(401) == 5 and codes.count(429) == 15, codes


def test_checks_are_saved_to_the_account(client, use_engine, leaf_jpeg):
    use_engine(StubEngine(0, "Rice Blast"))
    token = register(client, "9876500020").json()["token"]

    def diagnose_signed_in():
        res = client.post(
            f"{API}/diagnose", headers=auth(token),
            data={"crop_variety_id": "1", "district_id": "1", "season": "kharif", "device_id": "account-device-1"},
            files={"image": ("leaf.jpg", leaf_jpeg, "image/jpeg")},
        )
        assert res.status_code == 200, res.text
        return res.json()["diagnosis_id"]

    first, second = diagnose_signed_in(), diagnose_signed_in()
    post_diagnose(client, leaf_jpeg, device_id="account-device-1")  # same browser, signed out
    client.post(f"{API}/feedback", json={"diagnosis_id": first, "is_correct": True})
    client.post(f"{API}/feedback", json={"diagnosis_id": second, "is_correct": False})

    summary = client.get(f"{API}/me/summary", headers=auth(token)).json()
    assert summary["total_checks"] == 2
    assert summary["confirmed_right"] == 1 and summary["marked_wrong"] == 1
    assert summary["last_check_at"]

    mine = client.get(f"{API}/history", headers=auth(token)).json()
    assert mine["total"] == 2
    assert client.get(f"{API}/history").status_code == 422
