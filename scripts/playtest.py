#!/usr/bin/env python3
"""Playtest a deck against the meta decks in decks/meta/ and report win rates by tier.

Usage:
  python3 scripts/playtest.py decks/mine/my-deck.txt                 # all tiers
  python3 scripts/playtest.py decks/mine/my-deck.txt --tier 1 -n 400
  python3 scripts/playtest.py decks/mine/my-deck.txt --bot e2        # faster, weaker bots

Both sides are played by the same simulator bot. The default e3 (ExpectiMiniMax,
depth 3) is the strongest practical option. A coin flip decides who goes first.
Draws count as half a win. A markdown report is written to reports/.
"""
import argparse
import json
import math
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIM = ROOT / "vendor/deckgym-core/target/release/deckgym"


def run(deck, opp, games, bot):
    out = subprocess.run(
        [str(SIM), "simulate", str(deck), str(opp), "--num", str(games),
         "--players", f"{bot},{bot}", "--parallel"],
        capture_output=True, text=True, check=True)
    out = out.stdout + out.stderr
    grab = lambda label: int(re.search(rf"{label}: (\d+)", out).group(1))
    return grab("Player 0 won"), grab("Player 1 won"), grab("Draws")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("--tier", type=int, choices=[1, 2, 3], help="only this tier")
    ap.add_argument("-n", "--games", type=int, default=200, help="games per matchup")
    ap.add_argument("--bot", default="e3", help="simulator player code (e2, e3, v, m, ...)")
    args = ap.parse_args()

    if not SIM.exists():
        sys.exit("Simulator not built: run scripts/setup_sim.sh")
    deck = Path(args.deck).resolve()
    index = json.loads((ROOT / "decks/meta/index.json").read_text())
    opponents = [d for d in index["decks"] if args.tier in (None, d["tier"])]

    rows = []
    for d in opponents:
        w, l, t = run(deck, ROOT / d["file"], args.games, args.bot)
        n = w + l + t
        wr = (w + t / 2) / n
        err = 1.96 * math.sqrt(wr * (1 - wr) / n)  # 95% margin
        rows.append({**d, "w": w, "l": l, "t": t, "wr": wr, "err": err})
        print(f"T{d['tier']} {d['name']:<40} {wr:6.1%} ±{err:4.1%}  ({w}-{l}-{t})", file=sys.stderr)

    def weighted(rs):
        total = sum(r["share"] for r in rs)
        return sum(r["wr"] * r["share"] for r in rs) / total if total else float("nan")

    lines = [f"# Playtest: {deck.stem}", "",
             f"- Deck: `{deck.relative_to(ROOT) if deck.is_relative_to(ROOT) else deck}`",
             f"- Meta: {index['format']}, fetched {index['fetched']} from Limitless",
             f"- Bots: `{args.bot}` vs `{args.bot}`, {args.games} games per matchup, run {datetime.now():%Y-%m-%d %H:%M}",
             "", "## Summary", "", "| Tier | Win rate (weighted by meta share) | Matchups |", "|---|---|---|"]
    for tier in (1, 2, 3):
        rs = [r for r in rows if r["tier"] == tier]
        if rs:
            lines.append(f"| {tier} | {weighted(rs):.1%} | {len(rs)} |")
    lines.append(f"| **All** | **{weighted(rows):.1%}** | {len(rows)} |")
    lines += ["", "## Matchups", "",
              "| Tier | Opponent | Meta share | Win rate | ±95% | W-L-D |", "|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r["tier"], -r["share"])):
        lines.append(f"| {r['tier']} | {r['name']} | {r['share']:.1f}% | {r['wr']:.1%} | {r['err']:.1%} | {r['w']}-{r['l']}-{r['t']} |")
    best = sorted(rows, key=lambda r: -r["wr"])
    if len(best) >= 3:
        lines += ["", "**Best matchups:** " + ", ".join(f"{r['name']} ({r['wr']:.0%})" for r in best[:3]),
                  "", "**Worst matchups:** " + ", ".join(f"{r['name']} ({r['wr']:.0%})" for r in best[-3:][::-1])]

    report = "\n".join(lines) + "\n"
    out = ROOT / "reports" / f"{deck.stem}-{datetime.now():%Y%m%d-%H%M}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report)
    print(report)
    print(f"Saved {out.relative_to(ROOT)}", file=sys.stderr)


if __name__ == "__main__":
    main()
