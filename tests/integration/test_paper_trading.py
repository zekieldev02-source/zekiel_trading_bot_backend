"""Tests d'intégration — moteur paper trading.

Teste POST /paper-trading/users/{id}/simulate-buy
     PATCH /paper-trading/positions/{position_id}/close
"""

import pytest
from decimal import Decimal

_TID = 7_000_000_001

_BUY_PAYLOAD = {
    "token_address": "MOONTOKEN1234567890ABCDEF",
    "token_symbol": "MOON",
    "entry_price": "0.00010",
}


# ------------------------------------------------------------------ #
#  Helpers
# ------------------------------------------------------------------ #


def _simulate_buy(client, payload: dict | None = None) -> dict:
    """Ouvre une position et retourne le JSON de réponse."""
    resp = client.post(
        f"/paper-trading/users/{_TID}/simulate-buy",
        json=payload or _BUY_PAYLOAD,
    )
    return resp


def _close_position(client, position_id: str, exit_price: str = "0.00020") -> dict:
    return client.patch(
        f"/paper-trading/positions/{position_id}/close",
        json={"exit_price": exit_price},
    )


# ------------------------------------------------------------------ #
#  simulate_buy — succès
# ------------------------------------------------------------------ #


class TestSimulateBuySuccess:
    def test_returns_201(self, client, active_paper_user):
        resp = _simulate_buy(client)
        assert resp.status_code == 201

    def test_response_has_position_id(self, client, active_paper_user):
        resp = _simulate_buy(client)
        assert "position_id" in resp.json()["data"]

    def test_response_status_is_open(self, client, active_paper_user):
        resp = _simulate_buy(client)
        assert resp.json()["data"]["status"] == "open"

    def test_response_amount_matches_config(self, client, active_paper_user):
        """amount doit être égal au trade_amount configuré (0.5 SOL)."""
        resp = _simulate_buy(client)
        assert float(resp.json()["data"]["amount"]) == 0.5

    def test_response_entry_price(self, client, active_paper_user):
        resp = _simulate_buy(client)
        assert float(resp.json()["data"]["entry_price"]) == 0.00010

    def test_response_token_symbol(self, client, active_paper_user):
        resp = _simulate_buy(client)
        assert resp.json()["data"]["token_symbol"] == "MOON"

    def test_take_profit_price_calculated(self, client, active_paper_user):
        """TP = entry_price × tp_multiplier = 0.00010 × 2.0 = 0.00020."""
        resp = _simulate_buy(client)
        assert float(resp.json()["data"]["take_profit_price"]) == pytest.approx(0.00020, rel=1e-6)


# ------------------------------------------------------------------ #
#  simulate_buy — erreurs de validation
# ------------------------------------------------------------------ #


class TestSimulateBuyValidations:
    def test_user_not_found_returns_404(self, client):
        resp = client.post("/paper-trading/users/9999999999/simulate-buy", json=_BUY_PAYLOAD)
        assert resp.status_code == 404

    def test_bot_inactive_returns_409(self, client, existing_user):
        """Bot non activé → 409."""
        resp = _simulate_buy(client)
        assert resp.status_code == 409

    def test_wrong_mode_returns_409(self, client, existing_user):
        """Mode LIVE → 409 pour simulate-buy."""
        client.put(f"/users/{_TID}/config", json={
            "wallet_address": "So1Watcher11111111111111111111111111111111",
            "trade_amount": "0.5",
            "tp_multiplier": "2.0",
            "mode": "live",
            "bot_active": True,
        })
        resp = _simulate_buy(client)
        assert resp.status_code == 409

    def test_no_wallet_returns_422(self, client, existing_user):
        """Sans wallet configuré → 422."""
        client.put(f"/users/{_TID}/config", json={
            "trade_amount": "0.5",
            "tp_multiplier": "2.0",
            "mode": "paper",
            "bot_active": True,
        })
        resp = _simulate_buy(client)
        assert resp.status_code == 422

    def test_no_trade_amount_returns_422(self, client, existing_user):
        """Sans trade_amount configuré → 422."""
        client.put(f"/users/{_TID}/config", json={
            "wallet_address": "So1Watcher11111111111111111111111111111111",
            "tp_multiplier": "2.0",
            "mode": "paper",
            "bot_active": True,
        })
        resp = _simulate_buy(client)
        assert resp.status_code == 422

    def test_duplicate_open_position_returns_409(self, client, active_paper_user):
        """Ouvrir deux positions sur le même token → 409."""
        _simulate_buy(client)
        resp = _simulate_buy(client)
        assert resp.status_code == 409

    def test_entry_mc_filter_blocks_buy(self, client, existing_user):
        """market_cap > entry_market_cap configuré → 409."""
        client.put(f"/users/{_TID}/config", json={
            "wallet_address": "So1Watcher11111111111111111111111111111111",
            "trade_amount": "0.5",
            "tp_multiplier": "2.0",
            "entry_market_cap": "300000",
            "mode": "paper",
            "bot_active": True,
        })
        resp = client.post(f"/paper-trading/users/{_TID}/simulate-buy", json={
            "token_address": "MOONTOKEN1234567890ABCDEF",
            "entry_price": "0.00010",
            "market_cap": "500000",
        })
        assert resp.status_code == 409

    def test_entry_mc_filter_allows_buy_below_limit(self, client, existing_user):
        """market_cap < entry_market_cap → achat accepté."""
        client.put(f"/users/{_TID}/config", json={
            "wallet_address": "So1Watcher11111111111111111111111111111111",
            "trade_amount": "0.5",
            "tp_multiplier": "2.0",
            "entry_market_cap": "1000000",
            "mode": "paper",
            "bot_active": True,
        })
        resp = client.post(f"/paper-trading/users/{_TID}/simulate-buy", json={
            "token_address": "MOONTOKEN1234567890ABCDEF",
            "entry_price": "0.00010",
            "market_cap": "300000",
        })
        assert resp.status_code == 201


# ------------------------------------------------------------------ #
#  close_position
# ------------------------------------------------------------------ #


class TestClosePosition:
    def test_success_returns_200(self, client, active_paper_user):
        position_id = _simulate_buy(client).json()["data"]["position_id"]
        resp = _close_position(client, position_id)
        assert resp.status_code == 200

    def test_response_status_is_closed(self, client, active_paper_user):
        position_id = _simulate_buy(client).json()["data"]["position_id"]
        resp = _close_position(client, position_id)
        assert resp.json()["data"]["status"] == "closed"

    def test_positive_pnl_at_2x(self, client, active_paper_user):
        """Exit = 2× entry → pnl_percent ≈ 100%."""
        position_id = _simulate_buy(client).json()["data"]["position_id"]
        resp = _close_position(client, position_id, exit_price="0.00020")
        pnl = float(resp.json()["data"]["pnl_percent"])
        assert pnl == pytest.approx(100.0, rel=0.01)

    def test_negative_pnl_at_half_price(self, client, active_paper_user):
        """Exit = 0.5× entry → pnl_percent ≈ -50%."""
        position_id = _simulate_buy(client).json()["data"]["position_id"]
        resp = _close_position(client, position_id, exit_price="0.00005")
        pnl = float(resp.json()["data"]["pnl_percent"])
        assert pnl == pytest.approx(-50.0, rel=0.01)

    def test_response_has_close_reason(self, client, active_paper_user):
        position_id = _simulate_buy(client).json()["data"]["position_id"]
        resp = _close_position(client, position_id)
        assert "close_reason" in resp.json()["data"]

    def test_close_with_tp_hit_reason(self, client, active_paper_user):
        position_id = _simulate_buy(client).json()["data"]["position_id"]
        resp = client.patch(
            f"/paper-trading/positions/{position_id}/close",
            json={"exit_price": "0.00025", "close_reason": "tp_hit"},
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["close_reason"] == "tp_hit"

    def test_already_closed_returns_409(self, client, active_paper_user):
        position_id = _simulate_buy(client).json()["data"]["position_id"]
        _close_position(client, position_id)
        resp = _close_position(client, position_id)
        assert resp.status_code == 409

    def test_unknown_position_returns_404(self, client, active_paper_user):
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = _close_position(client, fake_id)
        assert resp.status_code == 404


