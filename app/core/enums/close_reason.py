from enum import Enum


class CloseReason(str, Enum):
    """Reason for closing a paper position."""

    TP_HIT = "tp_hit"              # Take-profit reached
    STOP_LOSS_HIT = "stop_loss_hit"  # Stop-loss reached
    EXIT_MC_HIT = "exit_mc_hit"    # Exit market cap reached
    MANUAL_CLOSE = "manual_close"  # Manually closed via command
    BOT_STOP = "bot_stop"          # Bot stopped with open positions
    CANCELLED = "cancelled"        # Position cancelled before execution
    WALLET_SOLD = "wallet_sold"    # Tracked wallet sold — auto-follow exit
