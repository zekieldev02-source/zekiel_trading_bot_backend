"""Transaction service — sign and submit a Solana transaction.

Signs the base64 transaction from Jupiter with the user's keypair,
then submits it to the configured Solana RPC endpoint.
"""

import base64
import logging

import httpx
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction

from app.core.config import settings

_logger = logging.getLogger(__name__)

_TIMEOUT = 15.0


class TransactionError(Exception):
    pass


async def sign_and_send(serialized_tx_b64: str, keypair: Keypair) -> str:
    """Sign and submit a base64-encoded versioned transaction.

    Args:
        serialized_tx_b64: Base64 transaction from Jupiter build_swap_tx().
        keypair: The user's Solana keypair (decrypted by KeyManagerService).

    Returns:
        Transaction signature (txid) as a base58 string.

    Raises:
        TransactionError: If signing or submission fails.
    """
    try:
        raw_bytes = base64.b64decode(serialized_tx_b64)
        tx = VersionedTransaction.from_bytes(raw_bytes)
        signed_tx = VersionedTransaction(tx.message, [keypair])
        signed_bytes = bytes(signed_tx)
        signed_b64 = base64.b64encode(signed_bytes).decode()
    except Exception as exc:
        raise TransactionError(f"Failed to sign transaction: {exc}") from exc

    return await _send_raw(signed_b64)


async def _send_raw(signed_tx_b64: str) -> str:
    """Submit a signed base64 transaction via sendTransaction JSON-RPC."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "sendTransaction",
        "params": [
            signed_tx_b64,
            {
                "encoding": "base64",
                "skipPreflight": False,
                "preflightCommitment": "confirmed",
                "maxRetries": 3,
            },
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(settings.SOLANA_RPC_URL, json=payload)
        resp.raise_for_status()
        data = resp.json()
    except httpx.RequestError as exc:
        raise TransactionError(f"RPC request failed: {exc}") from exc

    if "error" in data:
        err = data["error"]
        raise TransactionError(f"RPC error {err.get('code')}: {err.get('message')}")

    txid: str = data.get("result", "")
    if not txid:
        raise TransactionError("RPC returned empty transaction signature.")

    _logger.info("Transaction submitted: txid=%s", txid[:16])
    return txid
