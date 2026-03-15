"""Client pour récupérer les données de marché depuis DexScreener (API publique, sans clé).

Endpoint : GET /latest/dex/tokens/{addr1,addr2,...}  (max 30 adresses/appel)
Prix : priceNative de la paire la plus liquide.
Market cap : marketCap (circulating) si disponible, sinon fdv.
"""

import logging
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import httpx

logger = logging.getLogger(__name__)

_BASE_URL = "https://api.dexscreener.com"
_TIMEOUT = 5.0
_MAX_TOKENS_PER_BATCH = 30  # Limite DexScreener par requête


@dataclass(frozen=True)
class TokenMarketData:
    price: Decimal
    market_cap: Decimal | None


async def get_multiple_tokens_market_data(
    token_addresses: list[str],
) -> dict[str, TokenMarketData]:
    """Récupère les données de marché pour plusieurs tokens en un minimum d'appels.

    Les tokens non trouvés ou en erreur sont absents du dict retourné.
    """
    result: dict[str, TokenMarketData] = {}

    unique_addresses = list(dict.fromkeys(token_addresses))
    batches = [
        unique_addresses[i : i + _MAX_TOKENS_PER_BATCH]
        for i in range(0, len(unique_addresses), _MAX_TOKENS_PER_BATCH)
    ]

    async with httpx.AsyncClient(
        base_url=_BASE_URL,
        timeout=_TIMEOUT,
        headers={"User-Agent": "ZekielTradingBot/1.0"},
    ) as client:
        for batch in batches:
            batch_result = await _fetch_batch(client, batch)
            result.update(batch_result)

    return result


async def get_token_market_data(token_address: str) -> TokenMarketData | None:
    result = await get_multiple_tokens_market_data([token_address])
    return result.get(token_address)


async def _fetch_batch(
    client: httpx.AsyncClient,
    token_addresses: list[str],
) -> dict[str, TokenMarketData]:
    result: dict[str, TokenMarketData] = {}
    addresses_param = ",".join(token_addresses)

    try:
        resp = await client.get(f"/latest/dex/tokens/{addresses_param}")
        resp.raise_for_status()
        pairs: list[dict] = resp.json().get("pairs") or []
    except httpx.RequestError as exc:
        logger.warning("DexScreener: erreur réseau — %s", exc)
        return result
    except httpx.HTTPStatusError as exc:
        logger.warning("DexScreener: HTTP %s — %s", exc.response.status_code, exc)
        return result
    except (ValueError, KeyError) as exc:
        logger.warning("DexScreener: réponse invalide — %s", exc)
        return result

    pairs_by_token: dict[str, list[dict]] = {}
    for pair in pairs:
        if pair.get("chainId") != "solana":
            continue
        addr: str = (pair.get("baseToken") or {}).get("address", "")
        if addr:
            pairs_by_token.setdefault(addr, []).append(pair)

    for token_address, token_pairs in pairs_by_token.items():
        market_data = _best_pair_to_market_data(token_pairs)
        if market_data is not None:
            result[token_address] = market_data

    return result


def _best_pair_to_market_data(pairs: list[dict]) -> TokenMarketData | None:
    """Sélectionne la paire la plus liquide et en extrait price + market_cap."""
    sorted_pairs = sorted(
        pairs,
        key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0),
        reverse=True,
    )

    for pair in sorted_pairs:
        price_str = pair.get("priceNative")
        if not price_str:
            continue
        try:
            price = Decimal(str(price_str))
        except InvalidOperation:
            continue

        # Préférer marketCap (circulating) sur fdv (fully diluted)
        mc_raw = pair.get("marketCap") or pair.get("fdv")
        market_cap: Decimal | None = None
        if mc_raw is not None:
            try:
                market_cap = Decimal(str(mc_raw))
            except InvalidOperation:
                pass

        return TokenMarketData(price=price, market_cap=market_cap)

    return None
