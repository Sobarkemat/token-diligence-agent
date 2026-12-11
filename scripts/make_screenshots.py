"""Generate README screenshots from REAL runs (no mock data).

- 01-cli-bonk.png: terminal capture of `python -m token_diligence BONK`
- 02-cli-usdc.png: terminal capture of the USDC run (ACTIVE authorities)
- 03-web-ui.png:  capture of the web UI result page for BONK

Run with the API key in the environment (see scripts/dev.sh):
    set -a; source ../api-key.env; set +a; python3 scripts/make_screenshots.py
"""

import os
import re
import subprocess
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "screenshots")
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANS_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def wrap_lines(text, width=96):
    lines = []
    for raw in text.splitlines():
        if len(raw) <= width:
            lines.append(raw)
        else:
            lines.extend(textwrap.wrap(raw, width, replace_whitespace=False,
                                       drop_whitespace=False, break_long_words=False,
                                       break_on_hyphens=False))
    return lines


def render_terminal(lines, path, title):
    font = ImageFont.truetype(MONO, 15)
    bold = ImageFont.truetype(MONO_BOLD, 15)
    lh = 21
    pad = 16
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    width = max(probe.textlength(l, font=font) for l in lines) + pad * 2
    width = int(min(max(width, 700), 1400))
    height = pad * 2 + 30 + lh * len(lines)
    img = Image.new("RGB", (width, height), (13, 17, 23))
    d = ImageDraw.Draw(img)
    d.text((pad, pad), title, font=bold, fill=(88, 166, 255))
    y = pad + 30
    for line in lines:
        if line.startswith("TOKEN DUE") or line.startswith("---"):
            f, color = bold, (63, 185, 80)
        elif "  !" in line or "WARNING" in line:
            f, color = font, (255, 123, 114)
        elif line.startswith(("Price:", "Market cap:", "TOP POOLS", "HOLDERS", "SECURITY", "TRUST", "FLAGS", "SOURCES", "COMPARABLES")):
            f, color = bold, (230, 237, 243)
        else:
            f, color = font, (201, 209, 217)
        d.text((pad, y), line, font=f, fill=color)
        y += lh
    img.save(path)
    print(f"wrote {path} ({width}x{height})")


def render_page(lines, path, title):
    font = ImageFont.truetype(SANS, 15)
    bold = ImageFont.truetype(SANS_BOLD, 16)
    h1 = ImageFont.truetype(SANS_BOLD, 20)
    lh = 22
    pad = 20
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    width = max(probe.textlength(l, font=font) for l in lines) + pad * 2
    width = int(min(max(width, 700), 1100))
    height = pad * 2 + 44 + lh * len(lines)
    img = Image.new("RGB", (width, height), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((pad, pad), title, font=h1, fill=(26, 26, 46))
    y = pad + 44
    for line in lines:
        if line.startswith("# "):
            d.text((pad, y), line[2:], font=bold, fill=(26, 26, 46))
        elif line.startswith("## "):
            d.text((pad, y), line[3:], font=bold, fill=(9, 105, 218))
        elif line.startswith("- "):
            d.text((pad, y), "• " + line[2:], font=font, fill=(36, 41, 47))
        else:
            d.text((pad, y), line, font=font, fill=(36, 41, 47))
        y += lh
    img.save(path)
    print(f"wrote {path} ({width}x{height})")


def cli_text(query):
    env = dict(os.environ)
    r = subprocess.run(
        [sys.executable, "-m", "token_diligence", query],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=180,
    )
    if r.returncode != 0:
        raise SystemExit(f"CLI run failed for {query}:\n{r.stderr[-2000:]}")
    return r.stdout


def html_to_lines(path):
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.lines, self.buf, self.tag, self.skip = [], "", None, False

        def handle_starttag(self, tag, attrs):
            if tag in ("style", "script"):
                self.skip = True
                return
            if tag in ("td", "th"):
                self.buf += " | "
                return
            if tag in ("h1", "h2", "p", "li", "tr"):
                self.flush()
                self.tag = tag

        def handle_endtag(self, tag):
            if tag in ("style", "script"):
                self.skip = False
                return
            if tag in ("h1", "h2", "p", "li", "tr"):
                self.flush()
                self.tag = None

        def handle_data(self, data):
            if not self.skip:
                self.buf += data

        def flush(self):
            t = re.sub(r"\s+", " ", self.buf).strip()
            if t:
                if self.tag == "h1":
                    self.lines.append("# " + t)
                elif self.tag == "h2":
                    self.lines.append("## " + t)
                elif self.tag == "li":
                    self.lines.append("- " + t)
                else:
                    self.lines.append(t)
            self.buf = ""

    p = P()
    p.feed(open(path, encoding="utf-8").read())
    p.flush()
    return p.lines


def main():
    os.makedirs(OUT, exist_ok=True)
    bonk = cli_text("BONK")
    render_terminal(
        wrap_lines(bonk), os.path.join(OUT, "01-cli-bonk.png"),
        "$ python -m token_diligence BONK",
    )
    usdc = cli_text("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v")
    render_terminal(
        wrap_lines(usdc), os.path.join(OUT, "02-cli-usdc.png"),
        "$ python -m token_diligence <USDC mint>",
    )
    web_lines = html_to_lines(os.path.join(ROOT, ".runs", "web-bonk.html"))
    render_page(
        wrap_lines("\n".join(web_lines), width=100),
        os.path.join(OUT, "03-web-ui.png"),
        "Token Due-Diligence Agent — web UI (BONK)",
    )


if __name__ == "__main__":
    main()
