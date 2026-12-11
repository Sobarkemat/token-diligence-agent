"""Minimal web UI (stdlib only): a form + the memo rendered as HTML.

Run:  python -m token_diligence.server --port 8000
Then open http://localhost:8000/ and enter a ticker or mint address.
"""

import argparse
import html as html_lib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .agent import ResolutionError, run_diligence
from .render import render_html

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Token Due-Diligence Agent</title>
<style>body{font-family:system-ui,sans-serif;max-width:820px;margin:2em auto;padding:0 1em;color:#1a1a2e}
input[type=text]{width:420px;max-width:90%;padding:8px;font-size:1em}
button{padding:8px 16px;font-size:1em;cursor:pointer}
h1{font-size:1.5em}h2{font-size:1.2em;margin-top:1.5em}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #ccc;padding:6px 8px;text-align:left;font-size:.92em}
code{background:#f2f2f2;padding:1px 4px;border-radius:3px}.err{color:#b00020}</style>
</head><body>
<h1>Token Due-Diligence Agent</h1>
<p>Solana token memo from live CoinGecko, GeckoTerminal and Solana RPC data.
Enter a mint address or a ticker (e.g. <code>BONK</code>, <code>JUP</code>).</p>
<form method="get" action="/"><input type="text" name="q" value="{q}" placeholder="BONK or mint address" autofocus>
<button type="submit">Check token</button></form>
{result}
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query).get("q", [""])[0].strip()
        result = ""
        if query:
            try:
                memo = run_diligence(query)
                result = render_html(memo).split("<body>", 1)[1].rsplit("</body>", 1)[0]
            except ResolutionError as e:
                result = f'<p class="err">Could not resolve token: {html_lib.escape(str(e))}</p>'
            except Exception as e:  # noqa: BLE001
                result = f'<p class="err">Error while checking token: {html_lib.escape(str(e))}</p>'
        page = PAGE.replace("{q}", html_lib.escape(query)).replace("{result}", result)
        data = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    parser = argparse.ArgumentParser(description="Token Due-Diligence Agent web UI")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Token Due-Diligence Agent UI at http://{args.host}:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped.")


if __name__ == "__main__":
    main()
