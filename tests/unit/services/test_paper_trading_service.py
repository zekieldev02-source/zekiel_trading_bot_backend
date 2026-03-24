import uuid
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.core.enums.close_reason import CloseReason
from app.core.enums.position_status import PositionStatus
from app.core.enums.trading_mode import TradingMode
from app.schemas.paper_trading_schema import ClosePositionRequest, SimulateBuyRequest
from app.services.paper_trading_service import PaperTradingService

_SVCPATH = "app.services.paper_trading_service"


def _user(**kw) -> MagicMock:
    u = MagicMock()
    u.id = kw.get("id", uuid.uuid4())
    return u


def _config(**kw) -> MagicMock:
    c = MagicMock()
    c.bot_active = kw.get("bot_active", True)
    c.mode = kw.get("mode", TradingMode.PAPER)
    c.wallet_address = kw.get("wallet_address", "SoWatcherWallet1")
    c.trade_amount = kw.get("trade_amount", Decimal("0.5"))
    c.tp_multiplier = kw.get("tp_multiplier", Decimal("2.0"))
    c.stop_loss_multiplier = kw.get("stop_loss_multiplier", None)
    c.entry_market_cap = kw.get("entry_market_cap", None)
    c.exit_market_cap = kw.get("exit_market_cap", None)
    return c


def _position(**kw) -> MagicMock:
    p = MagicMock()
    p.id = kw.get("id", uuid.uuid4())
    p.user_id = kw.get("user_id", uuid.uuid4())
    p.entry_price = kw.get("entry_price", Decimal("0.00010"))
    p.quantity = kw.get("quantity", Decimal("5000"))
    p.amount = kw.get("amount", Decimal("0.5"))
    p.take_profit_multiplier = kw.get("tp_multiplier", Decimal("2.0"))
    p.exit_market_cap = kw.get("exit_market_cap", None)
    p.status = kw.get("status", PositionStatus.OPEN)
    p.token_symbol = kw.get("token_symbol", "MOON")
    p.token_address = kw.get("token_address", "MOONTOKEN123")
    return p


def _buy_request(**kw) -> SimulateBuyRequest:
    return SimulateBuyRequest(
        token_address=kw.get("token_address", "MOONTOKEN1234567890"),
        token_symbol=kw.get("token_symbol", "MOON"),
        entry_price=kw.get("entry_price", Decimal("0.00012")),
        market_cap=kw.get("market_cap", None),
    )


def _call_simulate_buy(
    *,
    user=None,
    config=None,
    existing_position=None,
    request=None,
    db=None,
    telegram_id=111,
):
    db = db or MagicMock()
    request = request or _buy_request()
    with (
        patch(f"{_SVCPATH}.UserRepository.get_by_telegram_id", return_value=user),
        patch(f"{_SVCPATH}.UserTradingConfigRepository.get_by_user_id", return_value=config),
        patch(
            f"{_SVCPATH}.PaperPositionRepository.get_open_by_user_and_token",
            return_value=existing_position,
        ),
        patch(f"{_SVCPATH}.PaperPositionRepository.create"),
        patch(f"{_SVCPATH}.EventService.log"),
        patch(
            f"{_SVCPATH}.PaperPositionMapper.to_simulate_buy_response",
            return_value=MagicMock(),
        ),
    ):
        return PaperTradingService.simulate_buy(db, telegram_id, request)


class TestSimulateBuyValidations:
    def test_user_not_found_raises_404(self):
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(user=None, config=_config())
        assert exc.value.status_code == 404

    def test_config_not_found_raises_404(self):
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(user=_user(), config=None)
        assert exc.value.status_code == 404

    def test_bot_inactive_raises_409(self):
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(user=_user(), config=_config(bot_active=False))
        assert exc.value.status_code == 409

    def test_mode_live_raises_409(self):
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(user=_user(), config=_config(mode=TradingMode.LIVE))
        assert exc.value.status_code == 409

    def test_no_wallet_raises_422(self):
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(user=_user(), config=_config(wallet_address=None))
        assert exc.value.status_code == 422

    def test_empty_wallet_raises_422(self):
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(user=_user(), config=_config(wallet_address=""))
        assert exc.value.status_code == 422

    def test_no_trade_amount_raises_422(self):
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(user=_user(), config=_config(trade_amount=None))
        assert exc.value.status_code == 422

    def test_duplicate_open_position_raises_409(self):
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(
                user=_user(),
                config=_config(),
                existing_position=_position(),
            )
        assert exc.value.status_code == 409

    def test_entry_mc_exceeded_raises_409(self):
        config = _config(entry_market_cap=Decimal("500000"))
        req = _buy_request(market_cap=Decimal("700000"))
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(user=_user(), config=config, existing_position=None, request=req)
        assert exc.value.status_code == 409

    def test_entry_mc_exactly_at_limit_raises_409(self):
        config = _config(entry_market_cap=Decimal("500000"))
        req = _buy_request(market_cap=Decimal("500001"))
        with pytest.raises(HTTPException) as exc:
            _call_simulate_buy(user=_user(), config=config, existing_position=None, request=req)
        assert exc.value.status_code == 409

    def test_entry_mc_below_limit_allowed(self):
        config = _config(entry_market_cap=Decimal("1000000"))
        req = _buy_request(market_cap=Decimal("300000"))
        result = _call_simulate_buy(user=_user(), config=config, existing_position=None, request=req)
        assert result is not None

    def test_no_mc_signal_bypasses_filter(self):
        config = _config(entry_market_cap=Decimal("100"))
        req = _buy_request(market_cap=None)
        result = _call_simulate_buy(user=_user(), config=config, existing_position=None, request=req)
        assert result is not None

    def test_no_entry_mc_config_bypasses_filter(self):
        config = _config(entry_market_cap=None)
        req = _buy_request(market_cap=Decimal("99999999"))
        result = _call_simulate_buy(user=_user(), config=config, existing_position=None, request=req)
        assert result is not None

    def test_success_returns_response(self):
        result = _call_simulate_buy(
            user=_user(),
            config=_config(),
            existing_position=None,
        )
        assert result is not None


class TestIsTPHit:
    def test_price_above_tp_returns_true(self):
        pos = _position(entry_price=Decimal("0.00010"), tp_multiplier=Decimal("2.0"))
        assert PaperTradingService.is_tp_hit(pos, Decimal("0.00021")) is True

    def test_price_exactly_at_tp_returns_true(self):
        pos = _position(entry_price=Decimal("0.00010"), tp_multiplier=Decimal("2.0"))
        assert PaperTradingService.is_tp_hit(pos, Decimal("0.00020")) is True

    def test_price_below_tp_returns_false(self):
        pos = _position(entry_price=Decimal("0.00010"), tp_multiplier=Decimal("2.0"))
        assert PaperTradingService.is_tp_hit(pos, Decimal("0.00019")) is False

    def test_no_multiplier_returns_false(self):
        pos = _position()
        pos.take_profit_multiplier = None
        assert PaperTradingService.is_tp_hit(pos, Decimal("9999")) is False

    def test_no_entry_price_returns_false(self):
        pos = _position()
        pos.entry_price = None
        assert PaperTradingService.is_tp_hit(pos, Decimal("9999")) is False

    def test_tp_1_5x_hit(self):
        pos = _position(entry_price=Decimal("0.00100"), tp_multiplier=Decimal("1.5"))
        assert PaperTradingService.is_tp_hit(pos, Decimal("0.00150")) is True

    def test_tp_1_5x_not_hit(self):
        pos = _position(entry_price=Decimal("0.00100"), tp_multiplier=Decimal("1.5"))
        assert PaperTradingService.is_tp_hit(pos, Decimal("0.00149")) is False


class TestCloseMultiplePositions:
    def test_empty_items_returns_empty_list(self):
        db = MagicMock()
        result = PaperTradingService.close_multiple_positions(db, [])
        assert result == []
        db.commit.assert_not_called()
