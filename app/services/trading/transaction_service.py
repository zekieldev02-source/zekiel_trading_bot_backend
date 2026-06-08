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

_client = httpx.AsyncClient(
    timeout=_TIMEOUT,
    limits=httpx.Limits(max_keepalive_connections=5, max_connections=10),
)


_LAMPORTS_PER_SOL = 1_000_000_000


class TransactionError(Exception):
    pass


async def get_sol_balance(public_key: str) -> float:
    """Returns the SOL balance of a wallet (0.0 if account doesn't exist).

    Raises:
        TransactionError: If the RPC call fails.
    """
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getBalance",
        "params": [public_key, {"commitment": "confirmed"}],
    }
    try:
        resp = await _client.post(settings.SOLANA_RPC_URL, json=payload)
        resp.raise_for_status()
        data = resp.json()
    except httpx.RequestError as exc:
        raise TransactionError(f"RPC request failed: {exc}") from exc

    if "error" in data:
        err = data["error"]
        raise TransactionError(f"RPC getBalance error: {err.get('message')}")

    lamports = data.get("result", {}).get("value", 0)
    return lamports / _LAMPORTS_PER_SOL


async def get_token_balance(wallet_pubkey: str, token_mint: str) -> int:
    """Returns the raw token balance (base units) held by wallet_pubkey for token_mint.

    Returns 0 if the wallet has no token account for this mint.
    Raises TransactionError on RPC failure.
    """
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTokenAccountsByOwner",
        "params": [
            wallet_pubkey,
            {"mint": token_mint},
            {"encoding": "jsonParsed"},
        ],
    }
    try:
        resp = await _client.post(settings.SOLANA_RPC_URL, json=payload)
        resp.raise_for_status()
        data = resp.json()
    except httpx.RequestError as exc:
        raise TransactionError(f"RPC getTokenAccountsByOwner failed: {exc}") from exc

    if "error" in data:
        raise TransactionError(f"RPC error: {data['error']}")

    accounts = data.get("result", {}).get("value", [])
    if not accounts:
        return 0

    raw_amount = (
        accounts[0]
        .get("account", {})
        .get("data", {})
        .get("parsed", {})
        .get("info", {})
        .get("tokenAmount", {})
        .get("amount", "0")
    )
    return int(raw_amount)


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
                "skipPreflight": True,  # Jupiter validates — skip saves ~50-100ms
                "maxRetries": 3,
            },
        ],
    }

    try:
        resp = await _client.post(settings.SOLANA_RPC_URL, json=payload)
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
