from enum import Enum


class BotStatus(str, Enum):
    """État opérationnel du bot de trading pour un utilisateur."""

    IDLE = "idle"
    ACTIVE = "active"
    STOPPED = "stopped"
    ERROR = "error"
