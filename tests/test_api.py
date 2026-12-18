from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import main as main


@pytest.fixture
def api(tmp_path):
    application = main.create_app(f"sqlite:///{tmp_path / 'test.db'}")
    with TestClient(application) as client:
        yield client


def register_client(api):
    response = api.post(
        "/clients",
        json={"name": "Иван", "phone": "+79991234567"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def buy(api, client_id, plan_id):
    return api.post(
        f"/clients/{client_id}/memberships",
        json={"plan_id": plan_id},
    )


def test_duplicate_phone(api):
    register_client(api)

    response = api.post(
        "/clients",
        json={"name": "Пётр", "phone": "+79991234567"},
    )

    assert response.status_code == 409


def test_visits_debit_and_run_out(api):
    client_id = register_client(api)
    assert buy(api, client_id, 1).status_code == 201

    response = api.post(f"/clients/{client_id}/visits")

    assert response.status_code == 201
    assert response.json()["remaining_visits"] == 0

    response = api.post(f"/clients/{client_id}/visits")

    assert response.status_code == 400
    assert response.json()["detail"] == "Нет активного абонемента"


def test_unlimited(api):
    client_id = register_client(api)
    assert buy(api, client_id, 3).status_code == 201

    for _ in range(2):
        response = api.post(f"/clients/{client_id}/visits")

        assert response.status_code == 201
        assert response.json()["remaining_visits"] is None


def test_second_active_membership_conflict(api):
    client_id = register_client(api)

    assert buy(api, client_id, 2).status_code == 201
    assert buy(api, client_id, 3).status_code == 409


def test_expired_membership(api, monkeypatch):
    client_id = register_client(api)
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)

    monkeypatch.setattr(main, "utc_now", lambda: now)
    assert buy(api, client_id, 1).status_code == 201

    monkeypatch.setattr(
        main, "utc_now", lambda: now + timedelta(days=8)
    )

    response = api.post(f"/clients/{client_id}/visits")
    assert response.status_code == 400


def test_visit_history(api):
    client_id = register_client(api)
    assert buy(api, client_id, 3).status_code == 201

    first = api.post(f"/clients/{client_id}/visits")
    second = api.post(f"/clients/{client_id}/visits")

    assert first.status_code == 201
    assert second.status_code == 201

    response = api.get(f"/clients/{client_id}/visits")

    assert response.status_code == 200
    assert [visit["id"] for visit in response.json()] == [
        second.json()["id"],
        first.json()["id"],
    ]