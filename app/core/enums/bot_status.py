from enum import Enum


class BotStatus(str, Enum):
    """Operational state of the trading bot for a user."""

    IDLE = "idle"
    ACTIVE = "active"
    STOPPED = "stopped"
    ERROR = "error"
