"""Jupiter v6 API client — quote and swap transaction builder.

Two-step flow:
  1. get_quote()          → best route + expected output amount
  2. build_swap_tx()      → serialized transaction (base64) ready to sign

Docs: https://station.jup.ag/docs/apis/swap-api
"""

import logging
from decimal import Decimal

import httpx

_logger = logging.getLogger(__name__)

_QUOTE_URL = "https://lite-api.jup.ag/swap/v1/quote"
_SWAP_URL = "https://lite-api.jup.ag/swap/v1/swap"
_TIMEOUT = 10.0

SOL_MINT = "So11111111111111111111111111111111111111112"
_LAMPORTS_PER_SOL = 1_000_000_000
_DEFAULT_SLIPPAGE_BPS = 300

# Persistent client — avoids TCP/TLS handshake on every request (~50-100ms saved per call)
_client = httpx.AsyncClient(
    timeout=_TIMEOUT,
    limits=httpx.Limits(max_keepalive_connections=5, max_connections=10),
)


class JupiterError(Exception):
    pass


async def get_quote(
    output_mint: str,
    amount_sol: Decimal,
    slippage_bps: int = _DEFAULT_SLIPPAGE_BPS,
) -> dict:
    """Get the best swap route from SOL to output_mint.

    Args:
        output_mint: Token address to buy.
        amount_sol: Amount of SOL to spend.
        slippage_bps: Slippage tolerance in basis points (300 = 3%).

    Returns:
        Raw Jupiter quote response dict.

    Raises:
        JupiterError: If the API call fails or returns no route.
    """
    amount_lamports = int(amount_sol * _LAMPORTS_PER_SOL)

    params = {
        "inputMint": SOL_MINT,
        "outputMint": output_mint,
        "amount": amount_lamports,
        "slippageBps": slippage_bps,
    }

    try:
        resp = await _client.get(_QUOTE_URL, params=params)

        if resp.status_code != 200:
            raise JupiterError(
                f"Jupiter quote API returned {resp.status_code}: {resp.text[:200]}"
            )

        data = resp.json()
        if not data.get("outAmount"):
            raise JupiterError(f"Jupiter returned no route for {output_mint[:8]}")

        _logger.info(
            "Jupiter quote: %s SOL → %s (out=%s, slippage=%dbps)",
            amount_sol, output_mint[:8], data.get("outAmount"), slippage_bps,
        )
        return data

    except httpx.RequestError as exc:
        raise JupiterError(f"Jupiter quote request failed: {exc}") from exc


async def get_quote_sell(
    input_mint: str,
    raw_amount: int,
    slippage_bps: int = _DEFAULT_SLIPPAGE_BPS,
) -> dict:
    """Get the best swap route from input_mint (token) to SOL.

    Args:
        input_mint: Token address to sell.
        raw_amount: Amount in token base units (quantity × 10^decimals).
        slippage_bps: Slippage tolerance in basis points.

    Returns:
        Raw Jupiter quote response dict.

    Raises:
        JupiterError: If the API call fails or returns no route.
    """
    params = {
        "inputMint": input_mint,
        "outputMint": SOL_MINT,
        "amount": raw_amount,
        "slippageBps": slippage_bps,
    }

    try:
        resp = await _client.get(_QUOTE_URL, params=params)

        if resp.status_code != 200:
            raise JupiterError(
                f"Jupiter sell quote API returned {resp.status_code}: {resp.text[:200]}"
            )

        data = resp.json()
        if not data.get("outAmount"):
            raise JupiterError(f"Jupiter returned no sell route for {input_mint[:8]}")

        _logger.info(
            "Jupiter sell quote: %s (raw=%d) → SOL (out=%s, slippage=%dbps)",
            input_mint[:8], raw_amount, data.get("outAmount"), slippage_bps,
        )
        return data

    except httpx.RequestError as exc:
        raise JupiterError(f"Jupiter sell quote request failed: {exc}") from exc


async def build_swap_tx(
    quote_response: dict,
    user_public_key: str,
) -> str:
    """Build a serialized swap transaction from a Jupiter quote.

    Args:
        quote_response: The dict returned by get_quote().
        user_public_key: The trader's wallet public key (base58).

    Returns:
        Base64-encoded serialized transaction, ready to sign and send.

    Raises:
        JupiterError: If the API call fails.
    """
    payload = {
        "quoteResponse": quote_response,
        "userPublicKey": user_public_key,
        "wrapAndUnwrapSol": True,
        "dynamicComputeUnitLimit": True,
        "prioritizationFeeLamports": "auto",
    }

    try:
        resp = await _client.post(_SWAP_URL, json=payload)

        if resp.status_code != 200:
            raise JupiterError(
                f"Jupiter swap API returned {resp.status_code}: {resp.text[:200]}"
            )

        data = resp.json()
        tx_b64 = data.get("swapTransaction")
        if not tx_b64:
            raise JupiterError("Jupiter swap response missing swapTransaction field.")

        _logger.info(
            "Jupiter swap tx built for wallet=%s token=%s",
            user_public_key[:8], quote_response.get("outputMint", "")[:8],
        )
        return tx_b64

    except httpx.RequestError as exc:
        raise JupiterError(f"Jupiter swap request failed: {exc}") from exc
