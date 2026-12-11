"""Token Due-Diligence Agent — CoinGecko API x Superteam Solana Hackathon (AI Agents track).

CLI-first agent: give it a Solana token mint address or a ticker and it
produces a short due-diligence memo with every figure linked to its source.

Data sources (all free, no key required for the default path):
  * CoinGecko public API (api.coingecko.com) — coin identity, market data,
    categories, comparables. Optional COINGECKO_API_KEY raises rate limits.
  * GeckoTerminal public API (api.geckoterminal.com, a CoinGecko API) —
    onchain token data and top pools for Solana (network id: solana).
  * Solana JSON-RPC (api.mainnet-beta.solana.com) — mint/freeze authority,
    token supply and largest holders, read directly from the chain.
  * DexScreener public API — fallback for pool/liquidity data.
"""
