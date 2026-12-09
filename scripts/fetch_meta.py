#!/usr/bin/env python3
"""Download the current competitive meta from Limitless (play.limitlesstcg.com).

For every deck archetype with at least MIN_SHARE of tournament play in the
current format, this saves one sample decklist: the first one Limitless lists
for that archetype, which is a top finish. It writes:

  decks/meta/<slug>.txt   decklist in simulator format (Energy: line + "N Name SET NUM")
  decks/meta/index.json   rank, tier, meta share, win rate, record, source links, and real
                          head-to-head results vs the other kept archetypes ("matchups")

Tiers are based on how often you will face the deck (meta share):
  Tier 1: >= 5%    Tier 2: 2-5%    Tier 3: 1-2%

Usage:  python3 scripts/fetch_meta.py [--set C1] [--min-share 1.0]
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

BASE = "https://play.limitlesstcg.com"
ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (deck research script)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def tier_for(share):
    return 1 if share >= 5 else 2 if share >= 2 else 3


def energy_for(deck_lines, cards_by_key):
    """Energy Zone types = the non-Colorless energies the deck's attacks cost."""
    types, fallback = set(), set()
    for _, s, n in deck_lines:
        card = cards_by_key.get((s, n))
        if not card or card["category"] != "pokemon":
            continue
        for attack in card["attacks"]:
            types.update(e for e in attack["cost"] if e not in ("colorless", "dragon"))
        if card["type"] not in ("colorless", "dragon"):
            fallback.add(card["type"])
    return sorted(types or fallback)


def parse_decklist(page):
    m = re.search(r"const decklist = `(.*?)`", page, re.S)
    lines, energy = [], None
    if not m:
        return lines, energy
    for line in html.unescape(m.group(1)).strip().splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("Energy:"):
            energy = [e.strip().lower() for e in line[7:].split(",") if e.strip()]
            continue
        count, rest = line.split(" ", 1)
        name, s, n = rest.rsplit(" ", 2)
        lines.append((int(count), name, s, int(n)))
    return lines, energy


def matches_archetype(archetype, lines):
    """True if the archetype name is made up entirely of card names in the list."""
    rest = archetype
    for name in sorted({name for _, name, _, _ in lines}, key=len, reverse=True):
        rest = rest.replace(name, " ")
    return not rest.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="C1", help="newest set code of the format")
    ap.add_argument("--min-share", type=float, default=1.0, help="minimum meta share in %%")
    args = ap.parse_args()

    cards = json.loads((ROOT / "data/cards.json").read_text())
    promo = {"PROMO-A": "P-A", "PROMO-B": "P-B", "PROMO-C": "P-C"}
    cards_by_key = {(promo.get(c["set"], c["set"]), c["number"]): c for c in cards}

    page = get(f"{BASE}/decks?game=POCKET&format=standard&set={args.set}")
    archetypes = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        cells = [text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        link = re.search(r'href="(/decks/[^"]+)"', row)
        if len(cells) < 7 or not link:
            continue
        share = float(cells[4].rstrip("%"))
        if share < args.min_share:
            continue
        w, l, t = (int(x) for x in cells[5].split(" - "))
        archetypes.append({
            "rank": int(cells[0]),
            "name": cells[2],
            "count": int(cells[3]),
            "share": share,
            "record": {"wins": w, "losses": l, "ties": t},
            "winRate": float(cells[6].rstrip("%")),
            "archetypeUrl": BASE + html.unescape(link.group(1)),
        })

    out_dir = ROOT / "decks/meta"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.txt"):
        old.unlink()

    for a in archetypes:
        time.sleep(1)  # be polite to Limitless
        arch_page = get(a["archetypeUrl"])
        links = list(dict.fromkeys(re.findall(r'href="(/tournament/[^"]+/decklist)"', arch_page)))
        found = None
        for link in links[:10]:  # first list whose Pokémon match the archetype name
            time.sleep(1)
            lines, energy = parse_decklist(get(BASE + link))
            if lines and matches_archetype(a["name"], lines):
                found = (link, lines, energy)
                break
        if not found:
            print(f"no matching decklist found for {a['name']}", file=sys.stderr)
            continue
        link, lines, energy = found
        a["decklistUrl"] = BASE + link
        energy = energy or energy_for([(c, s, n) for c, _, s, n in lines], cards_by_key)
        slug = re.sub(r"[^a-z0-9]+", "-", a["name"].lower()).strip("-")
        a.update({"slug": slug, "tier": tier_for(a["share"]), "energy": energy,
                  "file": f"decks/meta/{slug}.txt", "cardCount": sum(c for c, *_ in lines)})
        body = [f"Energy: {', '.join(e.capitalize() for e in energy)}"]
        body += [f"{c} {name} {s} {n}" for c, name, s, n in lines]
        (out_dir / f"{slug}.txt").write_text("\n".join(body) + "\n")
        print(f"T{a['tier']} #{a['rank']:>2} {a['name']:<40} {a['share']:>5.2f}%  WR {a['winRate']:.2f}%",
              file=sys.stderr)

    # Real head-to-head results between the archetypes we keep.
    by_name = {a["name"]: a for a in archetypes if "slug" in a}
    for a in by_name.values():
        time.sleep(1)
        url = a["archetypeUrl"].replace("?", "/matchups?", 1)
        page = get(url)
        a["matchups"] = {}
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
            cells = [text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            if len(cells) < 5 or cells[1] not in by_name:
                continue
            w, l, t = (int(x) for x in cells[3].split(" - "))
            a["matchups"][by_name[cells[1]]["slug"]] = {
                "games": int(cells[2]), "wins": w, "losses": l, "ties": t,
                "winRate": float(cells[4].rstrip("%"))}

    (out_dir / "index.json").write_text(json.dumps({
        "source": f"{BASE}/decks?game=POCKET&format=standard&set={args.set}",
        "format": f"Standard, through {args.set}",
        "fetched": date.today().isoformat(),
        "tiers": {"1": "meta share >= 5%", "2": "2-5%", "3": "1-2%"},
        "decks": [a for a in archetypes if "slug" in a],
    }, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
