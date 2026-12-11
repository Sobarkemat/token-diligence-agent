"""GeckoTerminal public API client (api.geckoterminal.com).

GeckoTerminal is CoinGecko's onchain API. These endpoints are free and need
no key. Network id for Solana is ``solana``.
"""

from .util import http_get

BASE = "https://api.geckoterminal.com/api/v2"


def token(mint):
    """Onchain token record: price, fdv, market cap, volume, top pools."""
    data = http_get(f"{BASE}/networks/solana/tokens/{mint}")
    if not data or "data" not in data:
        return None
    return data["data"]


def token_pools(mint, page=1):
    """Top pools for a token, sorted by reserve. Returns list of pools."""
    data = http_get(f"{BASE}/networks/solana/tokens/{mint}/pools", params={"page": page})
    if not data or "data" not in data:
        return []
    return data["data"]


def pool(pool_address):
    data = http_get(f"{BASE}/networks/solana/pools/{pool_address}")
    if not data or "data" not in data:
        return None
    return data["data"]
