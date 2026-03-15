"""Tests d'intégration — endpoints utilisateurs.

Teste POST /users, GET /users/{id}, DELETE /users/{id} contre une vraie DB PostgreSQL.
"""

import pytest

_TID = 7_000_000_001  # correspond au _TELEGRAM_ID du conftest


class TestCreateUser:
    def test_success_returns_201(self, client):
        resp = client.post("/users", json={
            "telegram_id": _TID,
            "telegram_username": "testuser",
            "first_name": "Test",
            "last_name": "User",
        })
        assert resp.status_code == 201

    def test_response_contains_telegram_id(self, client):
        resp = client.post("/users", json={
            "telegram_id": _TID,
            "telegram_username": "testuser",
            "first_name": "Test",
            "last_name": "User",
        })
        assert resp.json()["data"]["telegram_id"] == _TID

    def test_response_contains_username(self, client):
        resp = client.post("/users", json={
            "telegram_id": _TID,
            "telegram_username": "testuser",
            "first_name": "Test",
            "last_name": "User",
        })
        assert resp.json()["data"]["telegram_username"] == "testuser"

    def test_duplicate_returns_409(self, client, existing_user):
        resp = client.post("/users", json={
            "telegram_id": _TID,
            "telegram_username": "other",
            "first_name": "X",
            "last_name": "Y",
        })
        assert resp.status_code == 409

    def test_auto_creates_default_config(self, client, existing_user):
        """La création d'un utilisateur initialise automatiquement sa configuration."""
        resp = client.get(f"/users/{_TID}/config")
        assert resp.status_code == 200


class TestGetUser:
    def test_success_returns_200(self, client, existing_user):
        resp = client.get(f"/users/{_TID}")
        assert resp.status_code == 200

    def test_success_contains_correct_id(self, client, existing_user):
        resp = client.get(f"/users/{_TID}")
        assert resp.json()["data"]["telegram_id"] == _TID

    def test_not_found_returns_404(self, client):
        resp = client.get("/users/9999999999")
        assert resp.status_code == 404


class TestDeleteUser:
    def test_success_returns_200(self, client, existing_user):
        resp = client.delete(f"/users/{_TID}")
        assert resp.status_code == 200

    def test_after_delete_get_returns_404(self, client, existing_user):
        client.delete(f"/users/{_TID}")
        resp = client.get(f"/users/{_TID}")
        assert resp.status_code == 404

    def test_not_found_returns_404(self, client):
        resp = client.delete("/users/9999999999")
        assert resp.status_code == 404
