"""CoinGecko public API client (api.coingecko.com).

Works without a key on the free public endpoints used here. If
COINGECKO_API_KEY is set in the environment it is sent as
``x-cg-demo-api-key`` for higher rate limits (the free Analyst key from the
hackathon works the same way). A Pro key (starting with ``CG-``) switches
to the Pro base URL automatically.
"""

import os
import time

from .util import http_get

DEFAULT_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"


class CoinGecko:
    def __init__(self, api_key=None, base=None):
        self.api_key = api_key if api_key is not None else os.environ.get("COINGECKO_API_KEY", "")
        self.api_key = (self.api_key or "").strip()
        if base:
            self.base = base
        elif self.api_key.startswith("CG-"):
            self.base = PRO_BASE
        else:
            self.base = DEFAULT_BASE
        self._last_call = 0.0

    def _headers(self):
        if not self.api_key:
            return {}
        if self.api_key.startswith("CG-"):
            return {"x-cg-pro-api-key": self.api_key}
        return {"x-cg-demo-api-key": self.api_key}

    def _get(self, path, params=None):
        # Be polite to the free tier: at most ~1 request per second.
        wait = 1.0 - (time.time() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.time()
        return http_get(self.base + path, params=params, headers=self._headers())

    def search(self, query):
        """Search coins by name/ticker. Returns list of coin dicts."""
        data = self._get("/search", params={"query": query})
        return (data or {}).get("coins", [])

    def coin(self, coin_id):
        """Full coin record incl. market data, platforms and categories."""
        return self._get(
            f"/coins/{coin_id}",
            params={
                "localization": "false",
                "tickers": "false",
                "market_data": "true",
                "community_data": "false",
                "developer_data": "false",
                "sparkline": "false",
            },
        )

    def markets_by_category(self, category, per_page=15):
        """Top coins in a category by market cap (for comparables)."""
        return self._get(
            "/coins/markets",
            params={
                "vs_currency": "usd",
                "category": category,
                "order": "market_cap_desc",
                "per_page": per_page,
                "page": 1,
                "sparkline": "false",
                "price_change_percentage": "24h",
            },
        ) or []

    def markets_by_ids(self, ids):
        return self._get(
            "/coins/markets",
            params={
                "vs_currency": "usd",
                "ids": ",".join(ids),
                "order": "market_cap_desc",
                "per_page": len(ids),
                "page": 1,
                "sparkline": "false",
                "price_change_percentage": "24h",
            },
        ) or []

    def categories_list(self):
        """All categories as [{category_id, name}]. Used to map display names to ids."""
        return self._get("/coins/categories/list") or []

    # --- Onchain endpoints (CoinGecko Onchain API; need an API key) ---
    def onchain_token(self, mint):
        """Onchain token record for a Solana mint (price, FDV, volume, top pools)."""
        data = self._get(f"/onchain/networks/solana/tokens/{mint}")
        if not data or "data" not in data:
            return None
        return data["data"]

    def onchain_token_pools(self, mint, page=1):
        data = self._get(f"/onchain/networks/solana/tokens/{mint}/pools", params={"page": page})
        if not data or "data" not in data:
            return []
        return data["data"]

    def onchain_pool(self, pool_address):
        data = self._get(f"/onchain/networks/solana/pools/{pool_address}")
        if not data or "data" not in data:
            return None
        return data["data"]

    def onchain_token_info(self, mint):
        """Token info: authorities, holder distribution, honeypot flag, GT score,
        developer holding, websites/socials. Analyst-plan endpoint."""
        data = self._get(f"/onchain/networks/solana/tokens/{mint}/info")
        if not data or "data" not in data:
            return None
        return data["data"]
