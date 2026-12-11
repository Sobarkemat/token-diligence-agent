# Token Due-Diligence Agent

**CoinGecko API x Superteam Solana Hackathon — AI Agents track**

Give it a Solana token — a mint address or a ticker — and it produces a
short due-diligence memo: live price, market data, top pools, holder
concentration, mint/freeze authority, trust signals, and same-category
comparables. **Every figure links to its data source. Nothing is
fabricated**: if a source is unreachable, the memo says so instead of
inventing a number.

```bash
$ python -m token_diligence BONK
$ python -m token_diligence JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN
$ python -m token_diligence USDC --format md --out memo.md
```

![CLI run on BONK](screenshots/01-cli-bonk.png)

![CLI run on USDC — active mint/freeze authority](screenshots/02-cli-usdc.png)

![Web UI result for BONK](screenshots/03-web-ui.png)

## What the memo contains

- **Price & market** — live USD price, 24h change, market cap, FDV, 24h
  volume, circulating / total supply.
- **Top pools** — the five largest pools by reserve (DEX, liquidity, 24h
  volume, 24h change), each linked to its GeckoTerminal page.
- **Holder concentration** — holder count and top-10 / 11–20 / 21–40 /
  rest distribution; when the Solana RPC allows it, the actual top
  holders by address.
- **Security** — mint authority and freeze authority, read from the
  on-chain SPL Mint account and cross-checked against CoinGecko token
  info. USDC, for example, correctly shows both authorities ACTIVE.
- **Trust** — GeckoTerminal score, verified flag, honeypot flag,
  developer holding, official website and X handle, short description.
- **Comparables** — the three nearest-by-market-cap coins in the most
  specific CoinGecko category (a meme coin is compared to other memes,
  not to stablecoins that share a chain ecosystem).
- **Flags** — plain-language risk notes computed from the fetched data
  only (active mint/freeze authority, concentrated holders, thin
  liquidity, low trust score, developer holding, …).

## Setup

Requires Python 3.10+ and `requests` only.

```bash
git clone <this repo>
cd token-diligence-agent
pip install -r requirements.txt
```

### API key (optional but recommended)

The CoinGecko **Onchain API** endpoints (token, pools, token info) need an
API key — the free public API without a key returns 401 for them. With the
hackathon's complimentary Analyst key the agent uses the Pro base URL
automatically:

```bash
export COINGECKO_API_KEY="CG-..."        # demo/Analyst key, or Pro key
# or: cp .env.example .env  and fill it in (never commit a real key)
```

Without a key the agent still works using the free public CoinGecko
endpoints plus GeckoTerminal/DexScreener fallbacks, but onchain token
data and holder distribution will be missing.

The key is read from the environment only. It is never printed, logged,
or written to any file by this project.

## How to run

```bash
# CLI — text memo to stdout
python -m token_diligence BONK
python -m token_diligence JUP

# Other formats
python -m token_diligence BONK --format md --out examples/bonk-memo.md
python -m token_diligence BONK --format json
python -m token_diligence BONK --format html --out memo.html

# Minimal web UI (stdlib only, no extra dependencies)
python -m token_diligence.server --port 8000
# then open http://127.0.0.1:8000/ and enter a ticker or mint address

# Smoke test — runs the agent on BONK (by mint) and JUP (by ticker)
# and asserts live price, pools, authorities and holder data are present
python3 scripts/smoke_test.py

# Regenerate the README screenshots from live runs
python3 scripts/make_screenshots.py
```

A run takes ~25–30 seconds (mostly polite pacing for the free-tier rate
limits and Solana RPC retries).

## How CoinGecko API is used

CoinGecko data is the core of the product — every market figure comes
from a CoinGecko API. Base URL is `https://api.coingecko.com/api/v3`
without a key, or `https://pro-api.coingecko.com/api/v3` with a
`CG-` key (`x-cg-demo-api-key` / `x-cg-pro-api-key` header).

| Endpoint | Used for |
|---|---|
| `GET /search?query=` | Resolve a ticker/name to a CoinGecko coin id |
| `GET /coins/{id}` | Market data (price, 24h change, market cap, FDV, volume, supplies), `platforms.solana` mint address, categories |
| `GET /coins/markets?category=` | Same-category comparables, nearest by market cap |
| `GET /coins/categories/list` | Map category display names to category ids |
| `GET /onchain/networks/solana/tokens/{mint}` | Onchain price, FDV, market cap, 24h volume, total supply, top pools |
| `GET /onchain/networks/solana/tokens/{mint}/pools` | Top pools with reserves, volume, price change, DEX |
| `GET /onchain/networks/solana/tokens/{mint}/info` | Authorities, holder count + distribution, honeypot flag, GT score, developer holding, websites/socials |

Fallbacks (only when a CoinGecko call fails): GeckoTerminal public API
for onchain token/pool data, DexScreener public API for pools.

## How Solana is used

- **Network id `solana`** is used for every CoinGecko Onchain call, and
  pool/token links point at Solana pages (GeckoTerminal, Solscan).
- **Direct Solana JSON-RPC reads** (`https://api.mainnet-beta.solana.com`,
  fallback `https://solana.publicnode.com`, override with
  `SOLANA_RPC_URLS`) verify what the APIs claim:
  - `getAccountInfo` on the mint, parsed as the 82-byte SPL Token Mint
    layout (mint authority, supply, decimals, freeze authority) — the
    agent decodes the base64 account data itself, no Solana SDK needed.
  - `getTokenSupply` for total supply.
  - `getTokenLargestAccounts` for the actual top holders by address.
- Every pool address, mint address and holder address in the memo links
  to its Solscan / GeckoTerminal page.

## Known limitations (verified, not guessed)

- The public `api.mainnet-beta.solana.com` endpoint rate-limits
  `getTokenLargestAccounts` for this method ("Too many requests for a
  specific RPC call"), so the top-holders-by-address list is often
  unavailable from a shared IP. Holder concentration still works via the
  CoinGecko token-info distribution (top-10 / 11–20 / 21–40 / rest).
  Point `SOLANA_RPC_URLS` at a private endpoint (e.g. a free Helius or
  Alchemy key) to enable the address-level list.
- The `/onchain/.../holders` endpoint returns 404 on the Analyst plan,
  and the onchain `megafilter` endpoint is not available on it either —
  neither is used.
- The free public CoinGecko API without a key returns 401 for all
  onchain endpoints; the Analyst key is what unlocks them.
- Example memos in `examples/` were generated from live runs on
  11 Dec 2026 (BONK, JUP, USDC). Prices move; re-run for current data.

## Project layout

```text
token_diligence/
  agent.py          orchestration: resolve -> gather -> memo
  coingecko.py      CoinGecko + Onchain API client (key from env)
  geckoterminal.py  GeckoTerminal fallback (no key)
  dexscreener.py    DexScreener pool fallback (no key)
  solana_rpc.py     Solana JSON-RPC + SPL Mint parser
  render.py         text / Markdown / HTML / JSON rendering
  cli.py            `python -m token_diligence`
  server.py         minimal web UI (stdlib http.server)
examples/           real memos: bonk-memo.md, jup-memo.md, usdc-memo.md
screenshots/        captures of real runs (see scripts/make_screenshots.py)
scripts/            smoke_test.py, make_screenshots.py, dev.sh
```
