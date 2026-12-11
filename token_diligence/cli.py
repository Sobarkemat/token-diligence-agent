"""CLI: python -m token_diligence <ticker-or-mint> [--format text|md|json|html] [--out FILE]"""

import argparse
import sys

from .agent import ResolutionError, run_diligence
from .render import render


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Token Due-Diligence Agent — Solana token memo from CoinGecko + Solana RPC."
    )
    parser.add_argument("query", help="Solana token mint address or ticker (e.g. BONK, JUP)")
    parser.add_argument("--format", default="text", choices=["text", "md", "json", "html"],
                        help="output format (default: text)")
    parser.add_argument("--out", help="write output to FILE instead of stdout")
    args = parser.parse_args(argv)

    try:
        memo = run_diligence(args.query)
    except ResolutionError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    text = render(memo, args.format)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
