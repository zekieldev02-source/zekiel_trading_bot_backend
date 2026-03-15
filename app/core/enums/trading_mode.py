from enum import Enum


class TradingMode(str, Enum):
    """Mode de trading : simulation (paper) ou réel (live)."""

    PAPER = "paper"
    LIVE = "live"
