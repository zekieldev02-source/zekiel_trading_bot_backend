"""JSON-RPC client for the Solana mainnet API.

Public endpoint: https://api.mainnet-beta.solana.com
Configurable via SOLANA_RPC_URL in .env (Helius, QuickNode, etc.).

Exposed functions:
    get_account_info(wallet)  → bool        : does the account exist on-chain?
    has_transactions(wallet)  → bool | None : does the wallet have any transactions?
                                              None if the RPC is unavailable.

All network, timeout, HTTP, and JSON-RPC errors raise SolanaRpcError.
"""

import logging

import httpx

from app.core.config import settings

_logger = logging.getLogger(__name__)


class SolanaRpcError(Exception):
    """Raised when the Solana RPC is unavailable or returns an error."""


async def get_account_info(wallet_address: str) -> bool:
    """Returns True if the account exists on-chain (value != null), False otherwise.

    Uses the `getAccountInfo` JSON-RPC method.
    Raises SolanaRpcError if the RPC is unavailable or returns an error.
    """
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getAccountInfo",
        "params": [wallet_address, {"encoding": "base58", "commitment": "confirmed"}],
    }
    data = await _call_rpc(payload)
    result = data.get("result")
    if result is None:
        return False
    return result.get("value") is not None


async def has_transactions(wallet_address: str) -> bool | None:
    """Returns True if the wallet has at least one confirmed transaction, False if none.

    Returns None if the RPC is unavailable (result unknown).
    Uses `getSignaturesForAddress` with limit=1.
    """
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getSignaturesForAddress",
        "params": [wallet_address, {"limit": 1, "commitment": "confirmed"}],
    }
    try:
        data = await _call_rpc(payload)
        result = data.get("result")
        return isinstance(result, list) and len(result) > 0
    except SolanaRpcError:
        _logger.warning(
            "has_transactions: RPC unavailable for %s, result unknown.",
            wallet_address[:8],
        )
        return None


async def _call_rpc(payload: dict) -> dict:
    """Makes a Solana JSON-RPC call and returns the parsed body.

    Raises SolanaRpcError on timeout, network error, HTTP error, or JSON-RPC error.
    """
    try:
        async with httpx.AsyncClient(timeout=settings.SOLANA_RPC_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                settings.SOLANA_RPC_URL,
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            resp.raise_for_status()
            data = resp.json()

            if "error" in data:
                rpc_error = data["error"]
                _logger.warning("Solana RPC error: %s", rpc_error)
                raise SolanaRpcError(f"RPC error: {rpc_error.get('message', rpc_error)}")

            return data

    except httpx.TimeoutException as exc:
        _logger.warning("Solana RPC timeout: %s", exc)
        raise SolanaRpcError("Solana RPC timeout.") from exc
    except httpx.HTTPStatusError as exc:
        _logger.warning("Solana RPC HTTP %s: %s", exc.response.status_code, exc)
        raise SolanaRpcError(f"HTTP {exc.response.status_code}") from exc
    except httpx.RequestError as exc:
        _logger.warning("Solana RPC request error: %s", exc)
        raise SolanaRpcError("Solana RPC network error.") from exc
