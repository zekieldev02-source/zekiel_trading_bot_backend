"""Tests d'intégration — endpoints positions.

Teste GET /users/{id}/positions/summary
     GET /paper-trading/positions/open
"""

_TID = 7_000_000_001

_BUY_PAYLOAD = {
    "token_address": "MOONTOKEN1234567890ABCDEF",
    "token_symbol": "MOON",
    "entry_price": "0.00010",
}


# ------------------------------------------------------------------ #
#  GET /users/{telegram_id}/positions/summary
# ------------------------------------------------------------------ #


class TestPositionsSummary:
    def test_empty_returns_200(self, client, existing_user):
        resp = client.get(f"/users/{_TID}/positions/summary")
        assert resp.status_code == 200

    def test_empty_open_positions(self, client, existing_user):
        resp = client.get(f"/users/{_TID}/positions/summary")
        assert resp.json()["data"]["open_positions"] == []

    def test_empty_closed_positions(self, client, existing_user):
        resp = client.get(f"/users/{_TID}/positions/summary")
        assert resp.json()["data"]["closed_positions"] == []

    def test_empty_summary_counts_are_zero(self, client, existing_user):
        data = client.get(f"/users/{_TID}/positions/summary").json()["data"]
        assert data["summary"]["open_count"] == 0
        assert data["summary"]["closed_count"] == 0

    def test_open_position_appears_in_summary(self, client, active_paper_user):
        client.post(f"/paper-trading/users/{_TID}/simulate-buy", json=_BUY_PAYLOAD)
        data = client.get(f"/users/{_TID}/positions/summary").json()["data"]
        assert data["summary"]["open_count"] == 1
        assert len(data["open_positions"]) == 1

    def test_open_position_token_symbol(self, client, active_paper_user):
        client.post(f"/paper-trading/users/{_TID}/simulate-buy", json=_BUY_PAYLOAD)
        data = client.get(f"/users/{_TID}/positions/summary").json()["data"]
        assert data["open_positions"][0]["token_symbol"] == "MOON"

    def test_closed_position_appears_after_close(self, client, active_paper_user):
        buy_resp = client.post(f"/paper-trading/users/{_TID}/simulate-buy", json=_BUY_PAYLOAD)
        position_id = buy_resp.json()["data"]["position_id"]
        client.patch(
            f"/paper-trading/positions/{position_id}/close",
            json={"exit_price": "0.00020"},
        )
        data = client.get(f"/users/{_TID}/positions/summary").json()["data"]
        assert data["summary"]["closed_count"] == 1
        assert len(data["closed_positions"]) == 1

    def test_user_not_found_returns_404(self, client):
        resp = client.get("/users/9999999999/positions/summary")
        assert resp.status_code == 404


# ------------------------------------------------------------------ #
#  GET /paper-trading/positions/open
# ------------------------------------------------------------------ #


class TestOpenPositionsForWorker:
    def test_empty_returns_200(self, client):
        resp = client.get("/paper-trading/positions/open")
        assert resp.status_code == 200

    def test_empty_positions_list(self, client):
        resp = client.get("/paper-trading/positions/open")
        assert resp.json()["data"]["positions"] == []

    def test_open_position_appears(self, client, active_paper_user):
        client.post(f"/paper-trading/users/{_TID}/simulate-buy", json=_BUY_PAYLOAD)
        resp = client.get("/paper-trading/positions/open")
        assert len(resp.json()["data"]["positions"]) == 1

    def test_position_has_required_worker_fields(self, client, active_paper_user):
        """Les champs nécessaires au worker externe doivent tous être présents."""
        client.post(f"/paper-trading/users/{_TID}/simulate-buy", json=_BUY_PAYLOAD)
        pos = client.get("/paper-trading/positions/open").json()["data"]["positions"][0]
        required = {
            "id", "user_id", "token_address", "entry_price",
            "amount", "take_profit_multiplier", "status", "opened_at",
        }
        assert required.issubset(pos.keys())

    def test_position_status_is_open(self, client, active_paper_user):
        client.post(f"/paper-trading/users/{_TID}/simulate-buy", json=_BUY_PAYLOAD)
        pos = client.get("/paper-trading/positions/open").json()["data"]["positions"][0]
        assert pos["status"] == "open"

    def test_exit_market_cap_target_from_config(self, client, active_paper_user):
        """exit_market_cap_target doit refléter la valeur de la config (2000000)."""
        client.post(f"/paper-trading/users/{_TID}/simulate-buy", json=_BUY_PAYLOAD)
        pos = client.get("/paper-trading/positions/open").json()["data"]["positions"][0]
        assert float(pos["exit_market_cap_target"]) == 2_000_000.0

    def test_take_profit_multiplier_from_config(self, client, active_paper_user):
        """take_profit_multiplier doit refléter la config (2.0)."""
        client.post(f"/paper-trading/users/{_TID}/simulate-buy", json=_BUY_PAYLOAD)
        pos = client.get("/paper-trading/positions/open").json()["data"]["positions"][0]
        assert float(pos["take_profit_multiplier"]) == 2.0

    def test_closed_position_not_in_open_list(self, client, active_paper_user):
        """Une position fermée ne doit pas apparaître dans la liste des positions OPEN."""
        buy_resp = client.post(f"/paper-trading/users/{_TID}/simulate-buy", json=_BUY_PAYLOAD)
        position_id = buy_resp.json()["data"]["position_id"]
        client.patch(
            f"/paper-trading/positions/{position_id}/close",
            json={"exit_price": "0.00020"},
        )
        resp = client.get("/paper-trading/positions/open")
        assert resp.json()["data"]["positions"] == []
