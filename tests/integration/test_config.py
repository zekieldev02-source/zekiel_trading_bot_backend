"""Tests d'intégration — endpoints configuration + reset.

Teste GET/PUT /users/{id}/config et POST /users/{id}/reset.
"""

_TID = 7_000_000_001


class TestGetConfig:
    def test_success_returns_200(self, client, existing_user):
        resp = client.get(f"/users/{_TID}/config")
        assert resp.status_code == 200

    def test_default_config_bot_inactive(self, client, existing_user):
        """La config par défaut a bot_active = False."""
        resp = client.get(f"/users/{_TID}/config")
        assert resp.json()["data"]["bot_active"] is False

    def test_user_not_found_returns_404(self, client):
        resp = client.get("/users/9999999999/config")
        assert resp.status_code == 404


class TestUpdateConfig:
    def test_update_wallet_returns_200(self, client, existing_user):
        resp = client.put(f"/users/{_TID}/config", json={
            "wallet_address": "So1Watcher11111111111111111111111111111111",
        })
        assert resp.status_code == 200

    def test_updated_wallet_persisted(self, client, existing_user):
        client.put(f"/users/{_TID}/config", json={
            "wallet_address": "So1Watcher11111111111111111111111111111111",
        })
        resp = client.get(f"/users/{_TID}/config")
        assert resp.json()["data"]["wallet_address"] == "So1Watcher11111111111111111111111111111111"

    def test_update_trade_amount(self, client, existing_user):
        resp = client.put(f"/users/{_TID}/config", json={"trade_amount": "1.5"})
        assert resp.status_code == 200
        assert float(resp.json()["data"]["trade_amount"]) == 1.5

    def test_update_tp_multiplier(self, client, existing_user):
        resp = client.put(f"/users/{_TID}/config", json={"tp_multiplier": "3.0"})
        assert resp.status_code == 200
        assert float(resp.json()["data"]["tp_multiplier"]) == 3.0

    def test_update_mode_to_live(self, client, existing_user):
        resp = client.put(f"/users/{_TID}/config", json={"mode": "live"})
        assert resp.status_code == 200
        assert resp.json()["data"]["mode"] == "live"

    def test_activate_bot(self, client, existing_user):
        resp = client.put(f"/users/{_TID}/config", json={"bot_active": True})
        assert resp.status_code == 200
        assert resp.json()["data"]["bot_active"] is True

    def test_update_entry_market_cap(self, client, existing_user):
        resp = client.put(f"/users/{_TID}/config", json={"entry_market_cap": "500000"})
        assert resp.status_code == 200
        assert float(resp.json()["data"]["entry_market_cap"]) == 500000.0

    def test_user_not_found_returns_404(self, client):
        resp = client.put("/users/9999999999/config", json={"bot_active": True})
        assert resp.status_code == 404

    def test_invalid_tp_multiplier_rejected(self, client, existing_user):
        """tp_multiplier < 1.01 est refusé par la validation Pydantic → 422."""
        resp = client.put(f"/users/{_TID}/config", json={"tp_multiplier": "1.00"})
        assert resp.status_code == 422

    def test_negative_trade_amount_rejected(self, client, existing_user):
        resp = client.put(f"/users/{_TID}/config", json={"trade_amount": "-1"})
        assert resp.status_code == 422


class TestResetUser:
    def test_success_returns_200(self, client, active_paper_user):
        resp = client.post(f"/users/{_TID}/reset")
        assert resp.status_code == 200

    def test_reset_deactivates_bot(self, client, active_paper_user):
        client.post(f"/users/{_TID}/reset")
        resp = client.get(f"/users/{_TID}/config")
        assert resp.json()["data"]["bot_active"] is False

    def test_reset_clears_positions(self, client, active_paper_user):
        """Après reset, les positions paper doivent être supprimées."""
        # Ouvrir une position
        client.post(f"/paper-trading/users/{_TID}/simulate-buy", json={
            "token_address": "MOONTOKEN1234567890ABCDEF",
            "token_symbol": "MOON",
            "entry_price": "0.00010",
        })
        # Réinitialiser
        client.post(f"/users/{_TID}/reset")
        # Vérifier que les positions sont vides
        resp = client.get(f"/users/{_TID}/positions/summary")
        data = resp.json()["data"]
        assert data["summary"]["open_count"] == 0

    def test_user_not_found_returns_404(self, client):
        resp = client.post("/users/9999999999/reset")
        assert resp.status_code == 404
