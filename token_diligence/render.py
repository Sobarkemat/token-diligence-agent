"""Render a memo dict as console text, Markdown, HTML or JSON."""

import html as html_lib
import json
import re

from .util import fmt_num, fmt_pct, fmt_usd

LINE = "-" * 64


def _short(addr, n=6):
    if not addr:
        return "n/a"
    return f"{addr[:n]}...{addr[-4:]}"


def render_text(m):
    L = []
    L.append(LINE)
    L.append(f"TOKEN DUE DILIGENCE — {m['name']} ({m['symbol']})")
    L.append(f"Mint: {m['mint']}")
    L.append(f"Generated: {m['generated_at_utc']}  |  Resolved via: {m['resolved_via']}")
    L.append(LINE)
    p = m["price"]
    L.append(f"Price: {fmt_usd(p['usd'], 6) if p['usd'] and p['usd'] < 0.01 else fmt_usd(p['usd'])}"
             f"  (24h {fmt_pct(p['change_24h_pct'])})  [source: {p['source']}]")
    mk = m["market"]
    L.append(f"Market cap: {fmt_usd(mk['market_cap_usd'])}  |  FDV: {fmt_usd(mk['fdv_usd'])}"
             f"  |  24h volume: {fmt_usd(mk['volume_24h_usd'])}")
    L.append(f"Circulating: {fmt_num(mk['circulating_supply'])}  |  Total supply: {fmt_num(mk['total_supply'])}")
    L.append("")
    L.append("TOP POOLS (by reserve):")
    if m["pools"]:
        for pool in m["pools"][:5]:
            L.append(f"  - {pool['name']} [{pool['dex']}]  liq {fmt_usd(pool['reserve_usd'])}"
                     f"  vol24h {fmt_usd(pool['volume_h24'])}  chg24h {fmt_pct(pool['change_h24'])}")
    else:
        L.append("  No pools found.")
    L.append("")
    h = m["holders"]
    L.append(f"HOLDERS [{h['source']}]:")
    if h["holder_count"]:
        L.append(f"  Holders: {fmt_num(h['holder_count'], 0)}")
    if h["available"]:
        if h["top_holders"]:
            L.append(f"  Top 1: {fmt_pct(h['top1_pct'], 1, signed=False)}  |  Top 5: {fmt_pct(h['top5_pct'], 1, signed=False)}"
                     f"  |  Top 10: {fmt_pct(h['top10_pct'], 1, signed=False)}")
            for row in h["top_holders"][:5]:
                L.append(f"    {_short(row['address'])}  {fmt_num(row['amount'])}  ({fmt_pct(row['share_pct'], 2, signed=False)})")
        elif h["distribution"]:
            d = h["distribution"]
            L.append(f"  Top 10: {fmt_pct(d.get('top_10'), 1, signed=False)}  |  11-20: {fmt_pct(d.get('11_20'), 1, signed=False)}"
                     f"  |  21-40: {fmt_pct(d.get('21_40'), 1, signed=False)}  |  Rest: {fmt_pct(d.get('rest'), 1, signed=False)}")
    else:
        L.append("  Holder data unavailable (RPC unreachable, no CoinGecko info).")
    L.append("")
    L.append("SECURITY (on-chain mint account):")
    s = m["security"]
    if s["mint_authority_active"] is True:
        addr = f" {_short(s['mint_authority'])}" if s["mint_authority"] else " (per CoinGecko info)"
        L.append(f"  Mint authority:   ACTIVE{addr}")
    elif s["mint_authority_active"] is False:
        L.append("  Mint authority:   revoked")
    else:
        L.append("  Mint authority:   NOT VERIFIED")
    if s["freeze_authority_active"] is True:
        addr = f" {_short(s['freeze_authority'])}" if s["freeze_authority"] else " (per CoinGecko info)"
        L.append(f"  Freeze authority: ACTIVE{addr}")
    elif s["freeze_authority_active"] is False:
        L.append("  Freeze authority: revoked")
    else:
        L.append("  Freeze authority: NOT VERIFIED")
    if s["verified_onchain"]:
        L.append("  (verified by direct Solana RPC read; cross-checked with CoinGecko info)")
    elif s["info_mint_authority"]:
        L.append("  (from CoinGecko token info — Solana RPC was unreachable)")
    if s.get("authority_mismatch"):
        L.append("  ! WARNING: RPC and CoinGecko disagree on authorities.")
    t = m.get("trust") or {}
    L.append("")
    L.append("TRUST (CoinGecko token info):")
    score = f"{t['gt_score']:.1f}/100" if t.get("gt_score") is not None else "n/a"
    L.append(f"  GT score: {score}"
             f"  |  GT verified: {t.get('gt_verified')}  |  Honeypot: {t.get('is_honeypot')}")
    if t.get("developer_holding_pct") is not None:
        L.append(f"  Developer holding: {fmt_pct(t['developer_holding_pct'], 1, signed=False)}")
    if t.get("websites"):
        L.append(f"  Website: {', '.join(t['websites'])}")
    if t.get("twitter"):
        L.append(f"  X: @{t['twitter']}")
    if t.get("description"):
        L.append(f"  About: {t['description'][:200]}")
    L.append("")
    if m["comparables"]["coins"]:
        L.append(f"COMPARABLES (category: {m['comparables']['category']}):")
        for c in m["comparables"]["coins"]:
            L.append(f"  - {c['name']} ({c['symbol']}): {fmt_usd(c['price_usd'], 4)}"
                     f"  24h {fmt_pct(c['change_h24'])}  mcap {fmt_usd(c['market_cap'])}")
        L.append("")
    L.append("FLAGS:")
    for flag in m["flags"]:
        L.append(f"  ! {flag}")
    L.append("")
    L.append("SOURCES:")
    for src in m["sources"]:
        L.append(f"  - {src}")
    L.append(f"  - Coin page: {m['links']['coingecko'] or 'n/a'}")
    L.append(f"  - Token page: {m['links']['geckoterminal']}")
    L.append(f"  - Solscan: {m['links']['solscan']}")
    L.append(LINE)
    return "\n".join(L)


def render_markdown(m):
    L = []
    L.append(f"# Due-Diligence Memo — {m['name']} ({m['symbol']})")
    L.append("")
    L.append(f"**Mint:** `{m['mint']}`  |  **Generated:** {m['generated_at_utc']}  |  "
             f"**Resolved via:** {m['resolved_via']}")
    L.append("")
    p = m["price"]
    price_str = fmt_usd(p["usd"], 6) if p["usd"] and p["usd"] < 0.01 else fmt_usd(p["usd"])
    L.append(f"## Price — [source: {p['source']}]({p['source_url']})")
    L.append("")
    L.append(f"- **Price:** {price_str} (24h {fmt_pct(p['change_24h_pct'])})")
    mk = m["market"]
    L.append(f"- **Market cap:** {fmt_usd(mk['market_cap_usd'])}")
    L.append(f"- **FDV:** {fmt_usd(mk['fdv_usd'])}")
    L.append(f"- **24h volume:** {fmt_usd(mk['volume_24h_usd'])}")
    L.append(f"- **Circulating supply:** {fmt_num(mk['circulating_supply'])}")
    L.append(f"- **Total supply:** {fmt_num(mk['total_supply'])}")
    L.append("")
    L.append("## Top pools")
    L.append("")
    if m["pools"]:
        L.append("| Pool | DEX | Liquidity | 24h volume | 24h change | Source |")
        L.append("|---|---|---|---|---|---|")
        for pool in m["pools"][:5]:
            L.append(f"| [{pool['name']}]({pool['url']}) | {pool['dex']} | "
                     f"{fmt_usd(pool['reserve_usd'])} | {fmt_usd(pool['volume_h24'])} | "
                     f"{fmt_pct(pool['change_h24'])} | {pool['source']} |")
    else:
        L.append("No pools found.")
    L.append("")
    L.append("## Holder concentration")
    L.append("")
    h = m["holders"]
    if h["holder_count"]:
        L.append(f"- **Holders:** {fmt_num(h['holder_count'], 0)}")
    if h["available"]:
        if h["top_holders"]:
            L.append(f"- **Top 1:** {fmt_pct(h['top1_pct'], 1, signed=False)}  |  **Top 5:** {fmt_pct(h['top5_pct'], 1, signed=False)}"
                     f"  |  **Top 10:** {fmt_pct(h['top10_pct'], 1, signed=False)}")
            L.append("")
            for row in h["top_holders"][:5]:
                L.append(f"- `{row['address']}` — {fmt_num(row['amount'])} ({fmt_pct(row['share_pct'], 2, signed=False)})")
        elif h["distribution"]:
            d = h["distribution"]
            L.append(f"- **Top 10:** {fmt_pct(d.get('top_10'), 1, signed=False)}  |  **11–20:** {fmt_pct(d.get('11_20'), 1, signed=False)}"
                     f"  |  **21–40:** {fmt_pct(d.get('21_40'), 1, signed=False)}  |  **Rest:** {fmt_pct(d.get('rest'), 1, signed=False)}")
            L.append(f"- *Source: {h['source']}*")
    else:
        L.append("Holder data unavailable (Solana RPC unreachable, no CoinGecko info).")
    L.append("")
    L.append("## Security — on-chain mint account")
    L.append("")
    s = m["security"]
    if s["mint_authority_active"] is True:
        addr = f"`{s['mint_authority']}`" if s["mint_authority"] else "active (per CoinGecko info)"
        L.append(f"- **Mint authority:** ACTIVE — {addr}")
    elif s["mint_authority_active"] is False:
        L.append("- **Mint authority:** revoked")
    else:
        L.append("- **Mint authority:** NOT VERIFIED")
    if s["freeze_authority_active"] is True:
        addr = f"`{s['freeze_authority']}`" if s["freeze_authority"] else "active (per CoinGecko info)"
        L.append(f"- **Freeze authority:** ACTIVE — {addr}")
    elif s["freeze_authority_active"] is False:
        L.append("- **Freeze authority:** revoked")
    else:
        L.append("- **Freeze authority:** NOT VERIFIED")
    if s["verified_onchain"]:
        L.append("- *Verified by direct Solana RPC read; cross-checked with CoinGecko token info.*")
    elif s["info_mint_authority"]:
        L.append("- *From CoinGecko token info — Solana RPC was unreachable at run time.*")
    if s.get("authority_mismatch"):
        L.append("- ⚠️ **WARNING: Solana RPC and CoinGecko disagree on authorities — verify manually.**")
    t = m.get("trust") or {}
    L.append("")
    L.append("## Trust — CoinGecko token info")
    L.append("")
    score = f"{t.get('gt_score'):.1f}/100" if t.get("gt_score") is not None else "n/a"
    L.append(f"- **GeckoTerminal score:** {score}  |  **GT verified:** {t.get('gt_verified')}  |  "
             f"**Honeypot:** {t.get('is_honeypot')}")
    if t.get("developer_holding_pct") is not None:
        L.append(f"- **Developer holding:** {fmt_pct(t['developer_holding_pct'], 1, signed=False)}")
    if t.get("websites"):
        L.append(f"- **Website:** {', '.join(t['websites'])}")
    if t.get("twitter"):
        L.append(f"- **X:** [@{t['twitter']}]"
                 f"(https://x.com/{t['twitter']})")
    if t.get("description"):
        L.append(f"- **About:** {t['description']}")
    L.append("")
    if m["comparables"]["coins"]:
        L.append(f"## Comparables (CoinGecko category: `{m['comparables']['category']}`)")
        L.append("")
        for c in m["comparables"]["coins"]:
            L.append(f"- [{c['name']} ({c['symbol']})]({c['url']}): "
                     f"{fmt_usd(c['price_usd'], 4)}, 24h {fmt_pct(c['change_h24'])}, "
                     f"mcap {fmt_usd(c['market_cap'])}")
        L.append("")
    L.append("## Flags")
    L.append("")
    for flag in m["flags"]:
        L.append(f"- {flag}")
    L.append("")
    L.append("## Sources")
    L.append("")
    for src in m["sources"]:
        L.append(f"- {src}")
    if m["links"]["coingecko"]:
        L.append(f"- [CoinGecko coin page]({m['links']['coingecko']})")
    L.append(f"- [GeckoTerminal token page]({m['links']['geckoterminal']})")
    L.append(f"- [Solscan token page]({m['links']['solscan']})")
    L.append("")
    L.append("_Every figure above comes from a live API/RPC call made during this run. "
             "No prices or holder figures are fabricated._")
    return "\n".join(L)


def _inline_md(text):
    """Escape HTML, then convert inline Markdown: [text](url), **bold**, `code`, *italic*."""
    esc = html_lib.escape(text)
    esc = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', esc)
    esc = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", esc)
    esc = re.sub(r"`([^`]+)`", r"<code>\1</code>", esc)
    esc = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", esc)
    return esc


def render_html(m, title="Token Due-Diligence Agent"):
    md = render_markdown(m)
    # Minimal Markdown -> HTML for the memo body (headers, lists, tables).
    body_lines = []
    in_table = False
    for line in md.split("\n"):
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if set(cells) <= {"", "-", "---"} or all(set(c) <= {"-", " "} for c in cells):
                continue
            tag = "th" if line.startswith("| Pool") else "td"
            if not in_table:
                body_lines.append("<table>")
                in_table = True
            body_lines.append("<tr>" + "".join(f"<{tag}>{_inline_md(c)}</{tag}>" for c in cells) + "</tr>")
            continue
        if in_table:
            body_lines.append("</table>")
            in_table = False
        if line.startswith("# "):
            body_lines.append(f"<h1>{_inline_md(line[2:])}</h1>")
        elif line.startswith("## "):
            body_lines.append(f"<h2>{_inline_md(line[3:])}</h2>")
        elif line.startswith("- "):
            body_lines.append(f"<li>{_inline_md(line[2:])}</li>")
        elif line.strip() == "":
            body_lines.append("")
        else:
            body_lines.append(f"<p>{_inline_md(line)}</p>")
    if in_table:
        body_lines.append("</table>")
    body = "\n".join(body_lines)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{html_lib.escape(title)} — {html_lib.escape(m['name'])}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:820px;margin:2em auto;padding:0 1em;color:#1a1a2e}}
h1{{font-size:1.5em}}h2{{font-size:1.2em;margin-top:1.5em}}table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ccc;padding:6px 8px;text-align:left;font-size:.92em}}
code{{background:#f2f2f2;padding:1px 4px;border-radius:3px}}li{{margin:.2em 0}}</style>
</head><body>{body}</body></html>"""


def render_json(m):
    return json.dumps(m, indent=2, ensure_ascii=False)


def render(m, fmt):
    fmt = (fmt or "text").lower()
    if fmt in ("md", "markdown"):
        return render_markdown(m)
    if fmt == "html":
        return render_html(m)
    if fmt == "json":
        return render_json(m)
    return render_text(m)
