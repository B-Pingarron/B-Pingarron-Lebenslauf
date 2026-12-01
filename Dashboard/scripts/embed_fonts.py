#!/usr/bin/env python3
"""
Downloads the three typefaces once and writes src/fonts.css with them inlined as base64.

Why: the dashboard shipped with a single external <link> to fonts.googleapis.com. Any PDF
exported without network (or with a slow network) silently fell back to system fonts and lost
the entire typographic design, and two exports could differ. Inlining makes the artifact
self-contained and the PDF reproducible.

Only the `latin` subset is kept: it covers U+0000-00FF, which includes ä ö ü ß.

Run:  python scripts/embed_fonts.py
"""

from __future__ import annotations

import base64
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "src" / "fonts.css"

CSS_URL = (
    "https://fonts.googleapis.com/css2?"
    "family=Playfair+Display:ital,wght@0,700;0,900;1,700"
    "&family=DM+Sans:opsz,wght@9..40,300;9..40,400;9..40,500"
    "&family=DM+Mono:wght@400;500"
    "&display=swap"
)
# A Chrome 49 UA gets woff2 but has no variable-font support, so the API serves one STATIC
# file per weight. A modern UA returns a single variable file per subset, and headless
# Chromium silently ignored it — dropping the whole family to Arial in the exported PDF.
UA = (
    "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/49.0.2623.112 Safari/537.36"
)

FACE_RE = re.compile(r"@font-face\s*\{(.*?)\}", re.S)
URL_RE = re.compile(r"url\((https://[^)]+\.woff2)\)")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main() -> None:
    css = fetch(CSS_URL).decode("utf-8")
    blocks = FACE_RE.findall(css)

    kept: list[str] = []
    total = 0
    cache: dict[str, str] = {}          # url -> base64, downloaded once
    groups: dict[tuple[str, str, str], list[int]] = {}   # (family, style, url) -> weights
    templates: dict[tuple[str, str, str], str] = {}

    for block in blocks:
        unicode_range = re.search(r"unicode-range:\s*([^;]+);", block)
        # keep the latin subset only; blocks without a range are kept whole
        if unicode_range and "U+0000-00FF" not in unicode_range.group(1):
            continue
        m = URL_RE.search(block)
        if not m:
            continue
        url = m.group(1)

        family = re.search(r"font-family:\s*'([^']+)'", block)
        weight = re.search(r"font-weight:\s*([^;]+);", block)
        style = re.search(r"font-style:\s*([^;]+);", block)
        fam = family.group(1) if family else "?"
        sty = style.group(1).strip() if style else "normal"
        w = int(weight.group(1).strip()) if weight else 400

        key = (fam, sty, url)
        groups.setdefault(key, []).append(w)
        templates.setdefault(key, block)

    for (fam, sty, url), weights in groups.items():
        if url not in cache:
            data = fetch(url)
            total += len(data)
            cache[url] = base64.b64encode(data).decode("ascii")
        b64 = cache[url]

        block = templates[(fam, sty, url)]
        body = re.sub(r"src:\s*url\([^)]+\)", f'src: url(data:font/woff2;base64,{b64})', block)
        body = re.sub(r"\s*unicode-range:[^;]+", "", body)
        # one face per exact weight: a weight RANGE over a data: URI was silently dropped
        # by headless Chromium, which fell back to Arial for the whole family
        for w in sorted(set(weights)):
            one = re.sub(r"font-weight:\s*[^;]+;", f"font-weight: {w};", body)
            kept.append("@font-face {" + one.rstrip() + "}")
        print(f"  embedded {fam} {sorted(set(weights))} {sty:7s} {len(cache[url])*3/4/1024:6.1f} KB")

    OUT.write_text("\n".join(kept) + "\n", encoding="utf-8")
    print(f"\n{len(kept)} faces · {total/1024:.0f} KB of font data · {OUT.stat().st_size/1024:.0f} KB css")


if __name__ == "__main__":
    main()
