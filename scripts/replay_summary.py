#!/usr/bin/env python3
"""Turn a simulator replay into a short turn-by-turn log for reviewing the bot's decisions.

Usage:  python3 scripts/replay_summary.py reports/replays/<run>/<opponent>/<game>.json [--options]

For each turn it shows the acting player's board (HP, energy, tools) and hand at the start of
the turn, then each decision. Decisions with more than one option are marked with the number of
alternatives; --options lists the alternatives too.
"""
import argparse
import json
from pathlib import Path


def name_of(card_id, cards):
    c = cards.get(card_id, {})
    inner = c.get("Pokemon") or c.get("Trainer") or {}
    return inner.get("name", card_id)


def board(player, cards):
    out = []
    for i, slot in enumerate(player["in_play"]):
        if not slot:
            continue
        energy = "".join(e[0] for e in slot["energy"]) or "-"
        tools = f" +{','.join(name_of(t, cards) for t in slot['tools'])}" if slot["tools"] else ""
        status = f" [{','.join(slot['status'])}]" if slot["status"] else ""
        pos = "A" if i == 0 else f"B{i}"
        out.append(f"{pos}:{name_of(slot['card'], cards)} {slot['hp']}/{slot['max_hp']} E:{energy}{tools}{status}")
    return " | ".join(out) or "(empty)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("replay")
    ap.add_argument("--options", action="store_true", help="list the alternatives at each decision")
    args = ap.parse_args()
    r = json.loads(Path(args.replay).read_text())
    cards = r["cards"]
    print(f"P0: {r['players'][0]['name']}  vs  P1: {r['players'][1]['name']}  ->  outcome {r['outcome']}")
    last_turn = None
    for step in r["steps"]:
        st = step["state"]
        if st["turn"] != last_turn:
            last_turn = st["turn"]
            p = st["current_player"]
            me, opp = st["players"][p], st["players"][1 - p]
            print(f"\n=== Turn {st['turn']} · P{p} to act · points {st['points']}")
            print(f"  P{p} board: {board(me, cards)}")
            print(f"  P{p} hand : {', '.join(name_of(c, cards) for c in me['hand'])}")
            print(f"  P{1 - p} board: {board(opp, cards)}")
        opts = step["options"]
        chosen = opts[step["chosen"]]["text"]
        alt = f"  ({len(opts) - 1} alternatives)" if len(opts) > 1 else ""
        print(f"  P{step['actor']}> {chosen}{alt}")
        if args.options and len(opts) > 1:
            for i, o in enumerate(opts):
                if i != step["chosen"]:
                    print(f"        - {o['text']}")
    fs = r["final_state"]
    print(f"\n=== End · points {fs['points']}")
    for p in (0, 1):
        print(f"  P{p} board: {board(fs['players'][p], cards)}")


if __name__ == "__main__":
    main()
