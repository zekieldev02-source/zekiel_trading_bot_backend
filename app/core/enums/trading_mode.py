from enum import Enum


class TradingMode(str, Enum):
    PAPER = "paper"
    MANUAL = "manual"
    AUTO = "auto"
    LIVE = "live"
