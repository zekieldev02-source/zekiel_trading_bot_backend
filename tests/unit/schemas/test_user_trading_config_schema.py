from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.core.enums.trading_mode import TradingMode
from app.schemas.user_trading_config_schema import UserTradingConfigUpdateRequest


class TestUserTradingConfigUpdateRequest:
    def test_empty_request_valid(self):
        r = UserTradingConfigUpdateRequest()
        assert r.wallet_address is None
        assert r.trade_amount is None
        assert r.tp_multiplier is None
        assert r.bot_active is None

    def test_valid_full_update(self):
        r = UserTradingConfigUpdateRequest(
            wallet_address="So1111111111111111111111111111111111111112",
            trade_amount=Decimal("0.5"),
            tp_multiplier=Decimal("2.0"),
            entry_market_cap=Decimal("300000"),
            exit_market_cap=Decimal("1000000"),
            mode=TradingMode.PAPER,
            bot_active=True,
        )
        assert r.trade_amount == Decimal("0.5")
        assert r.mode == TradingMode.PAPER
        assert r.bot_active is True

    def test_negative_trade_amount_rejected(self):
        with pytest.raises(ValidationError):
            UserTradingConfigUpdateRequest(trade_amount=Decimal("-1"))

    def test_zero_trade_amount_rejected(self):
        with pytest.raises(ValidationError):
            UserTradingConfigUpdateRequest(trade_amount=Decimal("0"))

    def test_positive_trade_amount_accepted(self):
        r = UserTradingConfigUpdateRequest(trade_amount=Decimal("0.001"))
        assert r.trade_amount == Decimal("0.001")

    def test_tp_multiplier_below_minimum_rejected(self):
        with pytest.raises(ValidationError):
            UserTradingConfigUpdateRequest(tp_multiplier=Decimal("1.00"))

    def test_tp_multiplier_at_minimum_accepted(self):
        r = UserTradingConfigUpdateRequest(tp_multiplier=Decimal("1.01"))
        assert r.tp_multiplier == Decimal("1.01")

    def test_tp_multiplier_large_accepted(self):
        r = UserTradingConfigUpdateRequest(tp_multiplier=Decimal("10.0"))
        assert r.tp_multiplier == Decimal("10.0")

    def test_negative_entry_market_cap_rejected(self):
        with pytest.raises(ValidationError):
            UserTradingConfigUpdateRequest(entry_market_cap=Decimal("-1"))

    def test_zero_entry_market_cap_rejected(self):
        with pytest.raises(ValidationError):
            UserTradingConfigUpdateRequest(entry_market_cap=Decimal("0"))

    def test_valid_entry_market_cap(self):
        r = UserTradingConfigUpdateRequest(entry_market_cap=Decimal("500000"))
        assert r.entry_market_cap == Decimal("500000")

    def test_wallet_address_exact_max_length(self):
        r = UserTradingConfigUpdateRequest(wallet_address="A" * 64)
        assert len(r.wallet_address) == 64

    def test_wallet_address_too_long_rejected(self):
        with pytest.raises(ValidationError):
            UserTradingConfigUpdateRequest(wallet_address="A" * 65)

    def test_mode_paper(self):
        r = UserTradingConfigUpdateRequest(mode=TradingMode.PAPER)
        assert r.mode == TradingMode.PAPER

    def test_mode_live(self):
        r = UserTradingConfigUpdateRequest(mode=TradingMode.LIVE)
        assert r.mode == TradingMode.LIVE

    def test_invalid_mode_string_rejected(self):
        with pytest.raises(ValidationError):
            UserTradingConfigUpdateRequest(mode="invalid_mode")
