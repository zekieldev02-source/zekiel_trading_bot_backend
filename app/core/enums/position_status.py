from enum import Enum


class PositionStatus(str, Enum):
    """Statut du cycle de vie d'une position paper."""

    OPEN = "open"
    CLOSED = "closed"
    CANCELLED = "cancelled"
