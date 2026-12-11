"""Orchestration: resolve a ticker/mint, gather data, build the memo.

Every figure in the memo carries a ``source`` label and a URL. Nothing is
invented: if a source fails, the section says so.
"""

from datetime import datetime, timezone

from . import dexscreener, geckoterminal
from .coingecko import CoinGecko
from .solana_rpc import SolanaRPC
from .util import is_base58

CG_COIN_URL = "https://www.coingecko.com/en/coins/{coin_id}"
GT_TOKEN_URL = "https://www.geckoterminal.com/solana/tokens/{mint}"
GT_POOL_URL = "https://www.geckoterminal.com/solana/pools/{pool}"
SOLSCAN_URL = "https://solscan.io/token/{mint}"
DS_PAIR_URL = "https://dexscreener.com/solana/{pair}"


def _num(x):
    try:
        return float(x) if x is not None else None
    except (TypeError, ValueError):
        return None


class ResolutionError(Exception):
    pass


def resolve(query, cg):
    """Turn a ticker/name/mint into (mint, coin_id, display_name).

    Mint addresses are used as-is; tickers go through CoinGecko search and
    the mint is read back from the coin's ``platforms.solana`` field.
    """
    q = (query or "").strip()
    if not q:
        raise ResolutionError("empty query")
    if is_base58(q):
        gt, _src = _onchain_token(q, cg)
        coin_id = None
        name = None
        if gt:
            attrs = gt.get("attributes") or {}
            coin_id = attrs.get("coingecko_coin_id")
            name = attrs.get("name")
        return {"mint": q, "coin_id": coin_id, "name": name, "via": "mint address"}
    results = cg.search(q)
    if not results:
        raise ResolutionError(f"no CoinGecko coin found for '{q}'")
    qlow = q.lower()
    exact = [r for r in results if (r.get("symbol") or "").lower() == qlow]
    ranked = sorted(exact or results, key=lambda r: (r.get("market_cap_rank") or 10**9))
    pick = ranked[0]
    coin_id = pick["id"]
    coin = cg.coin(coin_id)
    mint = None
    if coin:
        mint = (coin.get("platforms") or {}).get("solana")
    if not mint:
        raise ResolutionError(
            f"'{pick.get('name')}' ({coin_id}) has no Solana contract on CoinGecko"
        )
    return {"mint": mint, "coin_id": coin_id, "name": pick.get("name"), "via": "CoinGecko search"}


def _onchain_token(mint, cg):
    """Token record, preferring the CoinGecko Onchain API, then GeckoTerminal."""
    data = cg.onchain_token(mint)
    if data:
        return data, "CoinGecko Onchain API"
    data = geckoterminal.token(mint)
    if data:
        return data, "GeckoTerminal"
    return None, None


def _onchain_pools(mint, cg):
    """Raw pool records, preferring CoinGecko Onchain API, then GeckoTerminal."""
    pools = cg.onchain_token_pools(mint)
    if pools:
        return pools, "CoinGecko Onchain API"
    pools = geckoterminal.token_pools(mint)
    if pools:
        return pools, "GeckoTerminal"
    return [], None


def _parse_pool(p):
    a = p.get("attributes") or {}
    rel = p.get("relationships") or {}
    dex = ((rel.get("dex") or {}).get("data") or {}).get("id")
    return {
        "address": a.get("address"),
        "name": a.get("name"),
        "dex": dex or "unknown",
        "reserve_usd": _num(a.get("reserve_in_usd")),
        "volume_h24": _num((a.get("volume_usd") or {}).get("h24")),
        "change_h24": _num((a.get("price_change_percentage") or {}).get("h24")),
        "price_usd": _num(a.get("base_token_price_usd")),
        "url": GT_POOL_URL.format(pool=a.get("address")),
    }


def _top_pools(mint, cg):
    pools, source = _onchain_pools(mint, cg)
    parsed = [_parse_pool(p) for p in pools]
    parsed.sort(key=lambda p: (p["reserve_usd"] or 0), reverse=True)
    if parsed:
        for p in parsed:
            p["source"] = source
        return parsed
    # Fallback: DexScreener pairs.
    out = []
    for pair in dexscreener.pairs_for_token(mint)[:5]:
        liq = (pair.get("liquidity") or {}).get("usd")
        out.append(
            {
                "address": pair.get("pairAddress"),
                "name": f"{(pair.get('baseToken') or {}).get('symbol')} / "
                f"{(pair.get('quoteToken') or {}).get('symbol')}",
                "dex": pair.get("dexId"),
                "reserve_usd": _num(liq),
                "volume_h24": _num((pair.get("volume") or {}).get("h24")),
                "change_h24": _num((pair.get("priceChange") or {}).get("h24")),
                "price_usd": _num(pair.get("priceUsd")),
                "url": pair.get("url") or DS_PAIR_URL.format(pair=pair.get("pairAddress")),
                "source": "DexScreener",
            }
        )
    return out


def _comparables(cg, coin_id, categories):
    """Up to 3 nearest-by-market-cap coins in the same category.

    /coins/markets needs the category *id* (e.g. ``solana-ecosystem``), while
    /coins/{id} returns display names — map them via /coins/categories/list.
    Broad chain "Ecosystem" categories and index categories are skipped: a
    meme coin's peers are other memes, not stablecoins that happen to share
    a chain ecosystem.
    """
    out = []
    if not categories:
        return out, None
    name_to_id = {}
    try:
        for row in cg.categories_list():
            name_to_id[row.get("name")] = row.get("category_id")
    except Exception:  # noqa: BLE001 - comparables are best-effort
        pass

    def _broad(cat):
        return cat.endswith("Ecosystem") or "Index" in cat or cat in ("Made in USA",)

    ordered = [c for c in categories if not _broad(c)] + [c for c in categories if _broad(c)]
    tried = 0
    for cat in ordered:
        if tried >= 3:
            break
        tried += 1
        cat_id = name_to_id.get(cat) or cat.lower().replace(" ", "-")
        rows = cg.markets_by_category(cat_id, per_page=50)
        if not rows:
            continue
        rows = [r for r in rows if r.get("id") != coin_id]
        if not rows:
            continue
        target = None
        for r in cg.markets_by_ids([coin_id]):
            target = r
        if target and target.get("market_cap"):
            rows.sort(key=lambda r: abs((r.get("market_cap") or 0) - target["market_cap"]))
        out = [
            {
                "name": r.get("name"),
                "symbol": (r.get("symbol") or "").upper(),
                "price_usd": _num(r.get("current_price")),
                "change_h24": _num(r.get("price_change_percentage_24h")),
                "market_cap": _num(r.get("market_cap")),
                "url": CG_COIN_URL.format(coin_id=r.get("id")),
            }
            for r in rows[:3]
        ]
        return out, cat
    return out, None


def run_diligence(query, cg=None, rpc=None, log=None):
    """Run the full pipeline. Returns the memo dict."""
    import sys

    def _log(msg):
        print(msg, file=log or sys.stderr, flush=True)

    cg = cg or CoinGecko()
    rpc = rpc or SolanaRPC()
    started = datetime.now(timezone.utc)

    _log(f"[1/6] Resolving '{query}'...")
    resolved = resolve(query, cg)
    mint = resolved["mint"]
    coin_id = resolved["coin_id"]
    _log(f"      -> {resolved['name'] or mint} (mint {mint[:8]}..., coin_id={coin_id})")

    # --- CoinGecko coin record (market data, categories) ---
    _log("[2/6] Fetching CoinGecko coin data...")
    coin = cg.coin(coin_id) if coin_id else None
    market = (coin or {}).get("market_data") or {}
    price = (market.get("current_price") or {}).get("usd")
    change_24h = market.get("price_change_percentage_24h")
    market_cap = market.get("market_cap", {}).get("usd")
    fdv = market.get("fully_diluted_valuation", {}).get("usd")
    volume_24h = market.get("total_volume", {}).get("usd")
    circulating = market.get("circulating_supply")
    total_supply_cg = market.get("total_supply")
    categories = (coin or {}).get("categories") or []

    # --- CoinGecko Onchain token + pools (GeckoTerminal as fallback) ---
    _log("[3/6] Fetching CoinGecko Onchain data + top pools...")
    gt, token_source = _onchain_token(mint, cg)
    gt_attrs = (gt or {}).get("attributes") or {}
    if price is None:
        price = _num(gt_attrs.get("price_usd"))
    if market_cap is None:
        market_cap = _num(gt_attrs.get("market_cap_usd"))
    if fdv is None:
        fdv = _num(gt_attrs.get("fdv_usd"))
    if volume_24h is None:
        volume_24h = _num((gt_attrs.get("volume_usd") or {}).get("h24"))
    if not coin_id:
        coin_id = gt_attrs.get("coingecko_coin_id")
    name = resolved["name"] or gt_attrs.get("name") or mint
    symbol = (coin or {}).get("symbol", "") or gt_attrs.get("symbol", "")
    pools = _top_pools(mint, cg)
    if change_24h is None and pools:
        change_24h = pools[0].get("change_h24")

    # --- CoinGecko token info (Analyst) + Solana RPC ---
    _log("[4/6] Fetching CoinGecko token info + Solana RPC (authorities, holders)...")
    info = cg.onchain_token_info(mint)
    info_attrs = (info or {}).get("attributes") or {}
    mint_info = rpc.get_mint_info(mint)
    supply = rpc.get_token_supply(mint)
    total_supply = None
    if supply and supply.get("ui_amount") is not None:
        total_supply = _num(supply["ui_amount"])
    elif total_supply_cg is not None:
        total_supply = _num(total_supply_cg)
    largest = rpc.get_largest_accounts(mint)
    holders = []
    holder_source = None
    if largest and total_supply:
        for row in largest[:10]:
            ui = _num(row.get("uiAmount"))
            holders.append(
                {
                    "address": row.get("address"),
                    "amount": ui,
                    "share_pct": (ui / total_supply * 100.0) if ui is not None else None,
                }
            )
        holder_source = "Solana RPC (getTokenLargestAccounts)"
    # Holder distribution from CoinGecko token info (no RPC needed).
    distribution = None
    holder_count = None
    info_holders = info_attrs.get("holders") or {}
    if info_holders:
        holder_count = _num(info_holders.get("count"))
        dist = info_holders.get("distribution_percentage") or {}
        distribution = {k: _num(v) for k, v in dist.items() if _num(v) is not None}
    top1 = holders[0]["share_pct"] if holders else None
    top5 = sum(h["share_pct"] for h in holders[:5] if h["share_pct"] is not None) if holders else None
    top10 = sum(h["share_pct"] for h in holders[:10] if h["share_pct"] is not None) if holders else None
    if top10 is None and distribution:
        top10 = distribution.get("top_10")
        holder_source = holder_source or "CoinGecko Onchain API (token info)"
    if holder_count is None and holders:
        holder_count = None  # RPC largest-accounts does not give a total count

    # Authorities: RPC mint account is authoritative; CoinGecko token info
    # ('yes'/'no') is the cross-check and the fallback when RPC fails.
    info_mint_auth = info_attrs.get("mint_authority")
    info_freeze_auth = info_attrs.get("freeze_authority")
    if mint_info is not None:
        mint_auth_active = mint_info.get("mint_authority") is not None
        freeze_auth_active = mint_info.get("freeze_authority") is not None
    else:
        mint_auth_active = True if info_mint_auth == "yes" else (False if info_mint_auth == "no" else None)
        freeze_auth_active = True if info_freeze_auth == "yes" else (False if info_freeze_auth == "no" else None)
    authority_mismatch = False
    if mint_info is not None and info_mint_auth in ("yes", "no"):
        if (info_mint_auth == "yes") != mint_auth_active or (info_freeze_auth == "yes") != freeze_auth_active:
            authority_mismatch = True

    trust = {
        "gt_score": _num(info_attrs.get("gt_score")),
        "gt_verified": info_attrs.get("gt_verified"),
        "is_honeypot": info_attrs.get("is_honeypot"),
        "developer_holding_pct": _num(info_attrs.get("developer_holding_percentage")),
        "developer_address": info_attrs.get("developer_address"),
        "holder_count": holder_count,
        "websites": info_attrs.get("websites") or [],
        "twitter": info_attrs.get("twitter_handle"),
        "discord": info_attrs.get("discord_url"),
        "description": (info_attrs.get("description") or "")[:280],
    }

    # --- Comparables ---
    _log("[5/6] Fetching comparables from CoinGecko...")
    comparables, comp_category = ([], None)
    if coin_id:
        comparables, comp_category = _comparables(cg, coin_id, categories)
    _log("[6/6] Building memo...")

    # --- Risk flags (computed from the fetched data only) ---
    flags = []
    if mint_auth_active is True:
        who = ""
        if mint_info and mint_info.get("mint_authority"):
            who = f" ({mint_info['mint_authority'][:8]}...)"
        elif info_mint_auth == "yes":
            who = " (per CoinGecko token info)"
        flags.append(f"Mint authority is ACTIVE{who} — new tokens can still be minted.")
    elif mint_auth_active is False:
        flags.append("Mint authority revoked — supply cannot be inflated.")
    else:
        flags.append("Mint authority NOT VERIFIED — Solana RPC and CoinGecko info both unavailable.")
    if freeze_auth_active is True:
        who = ""
        if mint_info and mint_info.get("freeze_authority"):
            who = f" ({mint_info['freeze_authority'][:8]}...)"
        elif info_freeze_auth == "yes":
            who = " (per CoinGecko token info)"
        flags.append(f"Freeze authority is ACTIVE{who} — holders' tokens can be frozen.")
    elif freeze_auth_active is False:
        flags.append("Freeze authority revoked.")
    if authority_mismatch:
        flags.append("Authority mismatch: Solana RPC and CoinGecko disagree on mint/freeze authority — verify manually.")
    if trust["is_honeypot"] == "yes":
        flags.append("Honeypot flag raised by CoinGecko (is_honeypot=yes).")
    dev_hold = trust["developer_holding_pct"]
    if dev_hold is not None and dev_hold > 5:
        flags.append(f"Developer still holds {dev_hold:.1f}% of supply.")
    if trust["gt_score"] is not None and trust["gt_score"] < 40:
        flags.append(f"Low GeckoTerminal trust score ({trust['gt_score']:.0f}/100).")
    if top1 is not None and top1 > 20:
        flags.append(f"Top holder owns {top1:.1f}% of supply — concentrated.")
    if top10 is not None and top10 > 50:
        flags.append(f"Top 10 holders own {top10:.1f}% of supply — very concentrated.")
    total_liq = sum(p["reserve_usd"] for p in pools if p["reserve_usd"]) if pools else 0
    if pools and total_liq < 100_000:
        flags.append(f"Thin liquidity across top pools ({total_liq:,.0f} USD) — high slippage risk.")
    if not pools:
        flags.append("No trading pools found — token may be untradeable.")
    if price is None:
        flags.append("No live price found from any source.")

    memo = {
        "query": query,
        "name": name,
        "symbol": (symbol or "").upper(),
        "mint": mint,
        "coin_id": coin_id,
        "resolved_via": resolved["via"],
        "generated_at_utc": started.strftime("%Y-%m-%d %H:%M UTC"),
        "links": {
            "coingecko": CG_COIN_URL.format(coin_id=coin_id) if coin_id else None,
            "geckoterminal": GT_TOKEN_URL.format(mint=mint),
            "solscan": SOLSCAN_URL.format(mint=mint),
        },
        "price": {
            "usd": _num(price),
            "change_24h_pct": _num(change_24h),
            "source": "CoinGecko"
            if (coin and price is not None and market.get("current_price"))
            else (token_source or "unavailable"),
            "source_url": CG_COIN_URL.format(coin_id=coin_id) if coin_id else GT_TOKEN_URL.format(mint=mint),
        },
        "market": {
            "market_cap_usd": _num(market_cap),
            "fdv_usd": _num(fdv),
            "volume_24h_usd": _num(volume_24h),
            "circulating_supply": _num(circulating),
            "total_supply": _num(total_supply),
            "source": "CoinGecko" if coin else "GeckoTerminal",
        },
        "pools": pools,
        "holders": {
            "top1_pct": top1,
            "top5_pct": top5,
            "top10_pct": top10,
            "top_holders": holders,
            "distribution": distribution,
            "holder_count": holder_count,
            "source": holder_source or "unavailable",
            "available": bool(holders) or bool(distribution),
        },
        "security": {
            "mint_authority": (mint_info or {}).get("mint_authority"),
            "freeze_authority": (mint_info or {}).get("freeze_authority"),
            "mint_authority_active": mint_auth_active,
            "freeze_authority_active": freeze_auth_active,
            "verified_onchain": mint_info is not None,
            "info_mint_authority": info_mint_auth,
            "info_freeze_authority": info_freeze_auth,
            "authority_mismatch": authority_mismatch,
            "source": "Solana RPC (getAccountInfo, SPL Mint layout)"
            + ("; cross-checked with CoinGecko Onchain API (token info)" if info else ""),
            "source_url": SOLSCAN_URL.format(mint=mint),
        },
        "trust": trust,
        "comparables": {
            "category": comp_category,
            "coins": comparables,
            "source": "CoinGecko",
        },
        "flags": flags,
        "sources": [
            "CoinGecko API — coin market data, categories, comparables",
            "CoinGecko Onchain API — token price, FDV, top pools, token info (authorities, holder distribution, trust score)",
            "Solana JSON-RPC — mint/freeze authority, supply, largest holders",
            "GeckoTerminal API — fallback for onchain token/pool data",
            "DexScreener API — pool fallback when no CoinGecko onchain pools exist",
        ],
    }
    return memo
