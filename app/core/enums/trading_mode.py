from enum import Enum


class TradingMode(str, Enum):
    """Trading mode: paper simulation or live."""

    PAPER = "paper"
    LIVE = "live"
