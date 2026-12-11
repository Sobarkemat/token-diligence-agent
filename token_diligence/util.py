"""Minimal shared helpers: HTTP with retries, number formatting, base58."""

import time

import requests

USER_AGENT = "token-diligence-agent/1.0 (+https://github.com/Sobarkemat/token-diligence-agent)"

_B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def is_base58(s):
    return isinstance(s, str) and 32 <= len(s) <= 44 and all(c in _B58_ALPHABET for c in s)


def b58encode(b: bytes) -> str:
    """Encode bytes to a base58 string (for Solana pubkeys)."""
    n = int.from_bytes(b, "big")
    if n == 0:
        return _B58_ALPHABET[0]
    out = ""
    while n > 0:
        n, r = divmod(n, 58)
        out = _B58_ALPHABET[r] + out
    # Preserve leading zero bytes as '1's.
    pad = 0
    for byte in b:
        if byte == 0:
            pad += 1
        else:
            break
    return _B58_ALPHABET[0] * pad + out


def http_get(url, params=None, headers=None, timeout=25, tries=3, backoff=2.0):
    """GET with retries. Returns parsed JSON, or None on persistent failure."""
    h = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        h.update(headers)
    last_err = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=h, timeout=timeout)
            if r.status_code == 429:
                time.sleep(backoff * (i + 1))
                continue
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001 - network is best-effort
            last_err = e
            time.sleep(backoff * (i + 1))
    import sys

    print(f"[warn] GET {url} failed after {tries} tries: {last_err}", file=sys.stderr)
    return None


def fmt_usd(x, digits=2):
    if x is None:
        return "n/a"
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "n/a"
    if x == 0:
        return "$0"
    if abs(x) >= 1_000_000_000:
        return f"${x / 1e9:.2f}B"
    if abs(x) >= 1_000_000:
        return f"${x / 1e6:.2f}M"
    if abs(x) >= 1_000:
        return f"${x / 1e3:.2f}K"
    if abs(x) >= 1:
        return f"${x:,.{digits}f}"
    if abs(x) >= 0.01:
        return f"${x:.4f}"
    return f"${x:.8f}"


def fmt_num(x, digits=2):
    if x is None:
        return "n/a"
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "n/a"
    if abs(x) >= 1_000_000_000:
        return f"{x / 1e9:.2f}B"
    if abs(x) >= 1_000_000:
        return f"{x / 1e6:.2f}M"
    if abs(x) >= 1_000:
        return f"{x / 1e3:.2f}K"
    return f"{x:,.{digits}f}"


def fmt_pct(x, digits=2, signed=True):
    """Format a percentage. ``signed`` adds +/- (for changes); shares use signed=False."""
    if x is None:
        return "n/a"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "n/a"
    if signed:
        return f"{v:+.{digits}f}%"
    return f"{v:.{digits}f}%"
