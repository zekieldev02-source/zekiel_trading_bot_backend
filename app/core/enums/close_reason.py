from enum import Enum


class CloseReason(str, Enum):
    """Raison de fermeture d'une position paper."""

    TP_HIT = "tp_hit"              # Take-profit atteint
    EXIT_MC_HIT = "exit_mc_hit"    # Market cap de sortie atteinte
    MANUAL_CLOSE = "manual_close"  # Fermeture manuelle via commande
    BOT_STOP = "bot_stop"          # Bot arrêté avec positions ouvertes
    CANCELLED = "cancelled"        # Position annulée avant exécution
