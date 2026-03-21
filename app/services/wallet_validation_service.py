"""Solana wallet address validation service.

Two-step validation pipeline:
    1. Syntax       : length 32–44 + valid base58 characters (local, no network)
    2. Transactions : getSignaturesForAddress — does the wallet have any activity?

Why not getAccountInfo:
    getAccountInfo returns null for accounts with no lamports (0 SOL balance),
    even when the wallet has a transaction history. This is common for trading wallets
    that have reallocated everything into tokens. For copy trading, the relevant signal
    is transaction activity, not current balance.

Always returns (is_valid, error, warning):
    (True,  None,    None)      → wallet valid and active
    (True,  None,    "message") → wallet valid, no activity detected (warning)
    (False, "message", None)    → invalid wallet with a clear reason
"""

import logging
import re

from app.clients.solana_rpc_client import SolanaRpcError, has_transactions

_logger = logging.getLogger(__name__)

_BASE58_CHARS = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_SOLANA_RE = re.compile(rf"^[{re.escape(_BASE58_CHARS)}]{{32,44}}$")


async def validate_wallet(wallet_address: str) -> tuple[bool, str | None, str | None]:
    """Validates a Solana wallet in two successive steps.

    Returns:
        (True,  None,  None)     if the wallet is valid and active.
        (True,  None,  warning)  if valid but no activity detected.
        (False, error, None)     if invalid, with a clear user-facing message.
    """
    if not _SOLANA_RE.match(wallet_address):
        return False, (
            "Invalid Solana address. "
            "An address must be between 32 and 44 base58 characters "
            "(no 0, O, I, or l)."
        ), None

    try:
        active = await has_transactions(wallet_address)
    except SolanaRpcError:
        _logger.warning(
            "Solana RPC unavailable while validating wallet %s.",
            wallet_address[:8],
        )
        return False, (
            "Unable to verify this wallet on the blockchain "
            "(RPC service temporarily unavailable). "
            "Try again in a moment."
        ), None

    if active is False:
        return False, (
            "This wallet has no transactions on the Solana blockchain. "
            "It cannot be tracked for copy trading."
        ), None

    return True, None, None
