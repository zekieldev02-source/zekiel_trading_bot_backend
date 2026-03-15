from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.core.enums.close_reason import CloseReason
from app.schemas.paper_trading_schema import ClosePositionRequest, SimulateBuyRequest


class TestSimulateBuyRequest:
    def test_valid_minimal(self):
        r = SimulateBuyRequest(token_address="MOON123", entry_price=Decimal("0.00012"))
        assert r.entry_price == Decimal("0.00012")
        assert r.token_symbol is None
        assert r.market_cap is None

    def test_valid_all_fields(self):
        r = SimulateBuyRequest(
            token_address="MOON123",
            token_symbol="MOON",
            entry_price=Decimal("0.00012"),
            market_cap=Decimal("300000"),
        )
        assert r.token_symbol == "MOON"
        assert r.market_cap == Decimal("300000")

    def test_negative_price_rejected(self):
        with pytest.raises(ValidationError):
            SimulateBuyRequest(token_address="MOON", entry_price=Decimal("-1"))

    def test_zero_price_rejected(self):
        with pytest.raises(ValidationError):
            SimulateBuyRequest(token_address="MOON", entry_price=Decimal("0"))

    def test_very_small_positive_price_accepted(self):
        r = SimulateBuyRequest(token_address="MOON", entry_price=Decimal("0.000000000001"))
        assert r.entry_price > 0

    def test_token_address_exact_max_length(self):
        r = SimulateBuyRequest(token_address="A" * 64, entry_price=Decimal("0.001"))
        assert len(r.token_address) == 64

    def test_token_address_too_long_rejected(self):
        with pytest.raises(ValidationError):
            SimulateBuyRequest(token_address="A" * 65, entry_price=Decimal("0.001"))

    def test_token_symbol_exact_max_length(self):
        r = SimulateBuyRequest(
            token_address="MOON",
            token_symbol="A" * 50,
            entry_price=Decimal("0.001"),
        )
        assert len(r.token_symbol) == 50

    def test_token_symbol_too_long_rejected(self):
        with pytest.raises(ValidationError):
            SimulateBuyRequest(
                token_address="MOON",
                token_symbol="A" * 51,
                entry_price=Decimal("0.001"),
            )

    def test_negative_market_cap_rejected(self):
        with pytest.raises(ValidationError):
            SimulateBuyRequest(
                token_address="MOON",
                entry_price=Decimal("0.001"),
                market_cap=Decimal("-1"),
            )

    def test_zero_market_cap_rejected(self):
        with pytest.raises(ValidationError):
            SimulateBuyRequest(
                token_address="MOON",
                entry_price=Decimal("0.001"),
                market_cap=Decimal("0"),
            )


class TestClosePositionRequest:
    def test_valid_minimal(self):
        r = ClosePositionRequest(exit_price=Decimal("0.0002"))
        assert r.close_reason == CloseReason.MANUAL_CLOSE
        assert r.exit_market_cap is None

    def test_default_reason_is_manual_close(self):
        r = ClosePositionRequest(exit_price=Decimal("0.001"))
        assert r.close_reason == CloseReason.MANUAL_CLOSE

    def test_tp_hit_reason(self):
        r = ClosePositionRequest(exit_price=Decimal("0.001"), close_reason=CloseReason.TP_HIT)
        assert r.close_reason == CloseReason.TP_HIT

    def test_exit_mc_hit_reason(self):
        r = ClosePositionRequest(
            exit_price=Decimal("0.001"),
            close_reason=CloseReason.EXIT_MC_HIT,
            exit_market_cap=Decimal("1000000"),
        )
        assert r.close_reason == CloseReason.EXIT_MC_HIT

    def test_negative_exit_price_rejected(self):
        with pytest.raises(ValidationError):
            ClosePositionRequest(exit_price=Decimal("-1"))

    def test_zero_exit_price_rejected(self):
        with pytest.raises(ValidationError):
            ClosePositionRequest(exit_price=Decimal("0"))

    def test_negative_exit_market_cap_rejected(self):
        with pytest.raises(ValidationError):
            ClosePositionRequest(exit_price=Decimal("0.001"), exit_market_cap=Decimal("-1"))

    def test_zero_exit_market_cap_rejected(self):
        with pytest.raises(ValidationError):
            ClosePositionRequest(exit_price=Decimal("0.001"), exit_market_cap=Decimal("0"))

    def test_valid_with_exit_market_cap(self):
        r = ClosePositionRequest(
            exit_price=Decimal("0.001"),
            exit_market_cap=Decimal("850000"),
        )
        assert r.exit_market_cap == Decimal("850000")
