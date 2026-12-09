#!/usr/bin/env python3
"""Render a decklist as a shareable card-grid image (title banner, 5 x 4 grid of card art,
energy badge) plus a copy-paste text list.

Usage:  python3 scripts/deck_image.py decks/mine/reuniclus-diancie-bank.txt --title "Reuniclus Bank"
Writes <deck>.jpg next to the deck file.

Card art comes from Limitless's public card image CDN and is cached in .cache/card_images/.
"""
import argparse
import base64
import json
import subprocess
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache/card_images"
CDN = "https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/pocket/{s}/{s}_{n:03d}_EN_SM.webp"

TYPE_COLORS = {
    "grass": "#5fae4a", "fire": "#e8612c", "water": "#3b8fd9", "lightning": "#f2c12e",
    "psychic": "#9b5cc6", "fighting": "#c0612f", "darkness": "#3d4a5c", "metal": "#8f9aa6",
    "dragon": "#b8962e", "colorless": "#b9b4a6",
}
# Trainer order after the Pokémon, the usual order in shared decklists.
TRAINER_ORDER = {"item": 0, "tool": 1, "stadium": 2, "supporter": 3, "fossil": 0}


def image(set_code, number):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{set_code}_{number:03d}.webp"
    if not path.exists():
        req = urllib.request.Request(CDN.format(s=set_code, n=number), headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            path.write_bytes(r.read())
    return "data:image/webp;base64," + base64.b64encode(path.read_bytes()).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("--title", help="deck name (default: from file name)")
    args = ap.parse_args()
    deck = Path(args.deck)
    title = args.title or deck.stem.replace("-", " ").title()

    cards = {(c["set"].replace("PROMO-", "P-"), c["number"]): c
             for c in json.loads((ROOT / "data/cards.json").read_text())}
    energy, entries = [], []
    for i, line in enumerate(deck.read_text().splitlines()):
        line = line.strip()
        if not line:
            continue
        if line.startswith("Energy:"):
            energy = [e.strip().lower() for e in line[7:].split(",") if e.strip()]
            continue
        count, rest = line.split(" ", 1)
        name, s, n = rest.rsplit(" ", 2)
        c = cards[(s, int(n))]
        order = (0, i) if c["category"] == "pokemon" else (1, TRAINER_ORDER.get(c.get("trainerType"), 4), i)
        entries.append((order, int(count), name, s, int(n), c))
    entries.sort(key=lambda e: e[0])

    tiles = []
    for _, count, name, s, n, c in entries:
        src = image(s, n)
        tiles += [f'<img src="{src}" alt="{name}">'] * count
    main_type = energy[0] if energy else "colorless"
    color = TYPE_COLORS.get(main_type, "#888")
    badges = "".join(f'<span class="dot" style="background:{TYPE_COLORS.get(e, "#888")}"></span>' for e in energy)
    text_list = "\n".join(f"{count} {name} {s} {n}" for _, count, name, s, n, _ in entries)

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{title}</title>
<style>
  body {{ margin:0; background:#14121c; font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; }}
  .sheet {{ width: 1000px; padding: 28px 30px 26px; box-sizing: border-box;
           background: radial-gradient(circle at 20% 0%, {color}55, transparent 55%),
                       linear-gradient(180deg, #221d33, #14121c); }}
  .banner {{ display:flex; align-items:center; gap:16px; margin-bottom:22px; }}
  .banner h1 {{ margin:0; flex:1; color:#fff; font-size:44px; font-weight:800; letter-spacing:.5px;
               padding:10px 26px; border-radius:16px;
               background: linear-gradient(90deg, {color}, {color}99 70%, transparent); }}
  .grid {{ display:grid; grid-template-columns: repeat(5, 1fr); gap:12px; }}
  .grid img {{ width:100%; border-radius:10px; box-shadow: 0 4px 12px #0008; display:block; }}
  .footer {{ display:flex; align-items:center; justify-content:space-between; margin-top:20px; color:#ddd; }}
  .energy {{ display:flex; align-items:center; gap:10px; font-size:24px; font-weight:700;
            background:#ffffff14; padding:8px 18px; border-radius:30px; }}
  .dot {{ width:30px; height:30px; border-radius:50%; display:inline-block; border:3px solid #fff; }}
  .meta {{ font-size:15px; opacity:.7; }}
</style></head>
<body><div class="sheet">
  <div class="banner"><h1>{title}</h1></div>
  <div class="grid">{''.join(tiles)}</div>
  <div class="footer">
    <div class="energy">Energy {badges}</div>
    <div class="meta">Pokémon TCG Pocket · {sum(e[1] for e in entries)} cards</div>
  </div>
</div></body></html>"""
    html_path = Path(tempfile.mkdtemp()) / "deck.html"
    html_path.write_text(html)

    # Screenshot with the preinstalled Node Playwright.
    js = """
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1000, height: 800 }, deviceScaleFactor: 2 });
  await page.goto(process.argv[1]);
  await page.waitForLoadState('networkidle');
  await page.locator('.sheet').screenshot({ path: process.argv[2], type: 'jpeg', quality: 90 });
  await browser.close();
})();
"""
    subprocess.run(["node", "-e", js, html_path.resolve().as_uri(), str(deck.with_suffix(".jpg").resolve())], check=True)
    print(text_list)
    print(f"\nSaved {deck.with_suffix('.jpg')}")


if __name__ == "__main__":
    main()
