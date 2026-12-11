"""DexScreener public API — fallback for pool/liquidity data (no key)."""

from .util import http_get

BASE = "https://api.dexscreener.com/latest/dex"


def pairs_for_token(mint):
    data = http_get(f"{BASE}/tokens/{mint}")
    if not data:
        return []
    return data.get("pairs") or []
