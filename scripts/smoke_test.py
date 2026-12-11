"""Smoke test: run the agent on two real Solana tokens and assert the memo
has live data. The API key is read from the environment (see scripts/dev.sh).

Run:  ./scripts/dev.sh --smoke   (or: python3 scripts/smoke_test.py)
"""

import sys

sys.path.insert(0, __file__.rsplit("/", 2)[0])

from token_diligence.agent import run_diligence


def check(query, expect_mint):
    print(f"--- {query} ---")
    memo = run_diligence(query)
    problems = []
    if memo["mint"] != expect_mint:
        problems.append(f"mint mismatch: {memo['mint']}")
    if memo["price"]["usd"] is None:
        problems.append("no price")
    if not memo["pools"]:
        problems.append("no pools")
    if memo["security"]["mint_authority_active"] is None:
        problems.append("mint authority not verified (RPC + CoinGecko info both failed)")
    if not memo["holders"]["available"]:
        problems.append("no holder data (RPC + CoinGecko info both failed)")
    if not memo["flags"]:
        problems.append("no flags computed")
    print(f"  price: {memo['price']['usd']}  24h: {memo['price']['change_24h_pct']}%")
    print(f"  mcap: {memo['market']['market_cap_usd']}  pools: {len(memo['pools'])}")
    print(f"  mint_auth_active: {memo['security']['mint_authority_active']}  "
          f"freeze_auth_active: {memo['security']['freeze_authority_active']}  "
          f"verified_onchain: {memo['security']['verified_onchain']}")
    print(f"  holders: {memo['holders']['holder_count']}  top10: {memo['holders']['top10_pct']}%  "
          f"comparables: {len(memo['comparables']['coins'])}  "
          f"gt_score: {(memo['trust'] or {}).get('gt_score')}")
    if problems:
        print("  FAIL:", "; ".join(problems))
        return False
    print("  PASS")
    return True


if __name__ == "__main__":
    ok = True
    ok &= check("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK, by mint
                "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")
    ok &= check("JUP", "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN")  # Jupiter, by ticker
    print("SMOKE TEST:", "PASS" if ok else "FAIL")
    raise SystemExit(0 if ok else 1)
