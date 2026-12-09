#!/usr/bin/env python3
"""Playtest a deck against the meta and write a full performance report.

Usage:
  python3 scripts/playtest.py decks/mine/my-deck.txt                  # all tiers, 200 games each
  python3 scripts/playtest.py decks/mine/my-deck.txt --tier 1 -n 400
  python3 scripts/playtest.py decks/mine/my-deck.txt --vs hoopa-ex-mega-absol-ex suicune-ex-baxcalibur
  python3 scripts/playtest.py decks/mine/my-deck.txt --bot base       # plain deckgym bot
  python3 scripts/playtest.py --analyze reports/raw/<file>.json       # re-render a saved run

Both sides use deckgym's plain search bot at depth 4 by default: it matches real Limitless
head-to-head results best (see scripts/calibrate.py). A second "pilot check" run plays our deck
with its game plan (<deck>.plan.json, automatic if missing) against the same plain-bot field,
to show whether the plain bot is underrating the deck. The report goes to reports/,
the raw per-game data to reports/raw/, and a few full replays per matchup to reports/replays/.

Turn numbers in the report are the player's own turns (1 = their first turn, 0 = opening hand).
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIM = ROOT / "sim/target/release/pocketlab"
ME, OPP = 0, 1


# ---------- helpers ----------

def own_turn(global_turn, player, first_player):
    """Global turn -> that player's own turn number (0 = before their first turn)."""
    if global_turn is None:
        return None
    if global_turn == 0:
        return 0
    return (global_turn + 1) // 2 if player == first_player else global_turn // 2


def pct(x):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.0f}%"


def num(x, d=1):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def wr(games):
    if not games:
        return None
    return (sum(g["winner"] == ME for g in games) + 0.5 * sum(g["winner"] is None for g in games)) / len(games)


def margin(p, n):
    return 1.96 * math.sqrt(p * (1 - p) / n) if n else None


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def deck_card_names(deck_file):
    names = []
    for line in Path(deck_file).read_text().splitlines():
        if line.startswith("Energy:") or not line.strip():
            continue
        _, rest = line.split(" ", 1)
        name = rest.rsplit(" ", 2)[0]
        if name not in names:
            names.append(name)
    return names


# ---------- analysis ----------

def analyze(res, index):
    meta = {Path(d["file"]).stem: d for d in index["decks"]}
    plan = res["deck"]["plan"]
    attackers = [a["name"] for a in plan["attackers"]]
    main_attacker = attackers[0] if attackers else None
    deck_names = deck_card_names(ROOT / res["deck"]["file"]) if (ROOT / res["deck"]["file"]).exists() \
        else deck_card_names(res["deck"]["file"])

    all_games, rows = [], []
    for m in res["matchups"]:
        stem = Path(m["opponent"]["file"]).stem
        info = meta.get(stem, {"name": stem, "tier": None, "share": 0.0, "winRate": None})
        games = m["games"]
        for g in games:
            g["_opp"] = info["name"]
        all_games += games
        rows.append((info, games))

    def weighted(rs):
        tot = sum(i["share"] for i, _ in rs)
        return sum(wr(g) * i["share"] for i, g in rs) / tot if tot else wr([x for _, g in rs for x in g])

    L = []
    L.append(f"# Playtest: {Path(res['deck']['file']).stem}")
    L.append("")
    L.append(f"- Deck: `{res['deck']['file']}`")
    L.append(f"- Plan{' (automatic)' if plan.get('auto') else ''}: {plan.get('summary', '')}")
    L.append(f"- Attackers: {', '.join(f'{a['name']} ({a['weight']})' for a in plan['attackers'])}"
             + (f" · Front: {', '.join(plan['front'])}" if plan.get("front") else "")
             + (f" · Setup: {', '.join(plan['setup'])}" if plan.get("setup") else ""))
    L.append(f"- Bots: `{res['deck']['bot']}` (us) vs `{res['matchups'][0]['opponent']['bot']}` (meta), depth {res['depth']}, "
             f"{res['games_per_matchup']} games per matchup, {len(all_games)} games total")
    L.append(f"- Meta: {index['format']}, fetched {index['fetched']}")
    L.append("")

    # --- summary ---
    first = [g for g in all_games if g["first_player"] == ME]
    second = [g for g in all_games if g["first_player"] == OPP]
    ends = Counter((g["end"], g["winner"] == ME) for g in all_games)
    L += ["## Summary", ""]
    tier_rows = []
    for t in (1, 2, 3):
        rs = [(i, g) for i, g in rows if i["tier"] == t]
        if rs:
            tier_rows.append([f"Tier {t}", pct(weighted(rs)), len(rs)])
    tier_rows.append(["**All (weighted by meta share)**", f"**{pct(weighted(rows))}**", len(rows)])
    L += table(["Field", "Win rate", "Matchups"], tier_rows)
    L.append("")
    L.append(f"- Going first: {pct(wr(first))} ({len(first)} games) · going second: {pct(wr(second))} ({len(second)} games)")
    wins = [g for g in all_games if g["winner"] == ME]
    losses = [g for g in all_games if g["winner"] == OPP]
    L.append(f"- Wins by points: {pct(ends[('points', True)] / max(1, len(wins)))}, by opponent running out of Pokémon: "
             f"{pct(ends[('no_pokemon', True)] / max(1, len(wins)))} · ties: {pct(sum(g['winner'] is None for g in all_games) / len(all_games))}")
    L.append(f"- Average game length: {num(mean(own_turn(g['turns'], ME, g['first_player']) for g in all_games))} of our turns "
             f"(wins {num(mean(own_turn(g['turns'], ME, g['first_player']) for g in wins))}, "
             f"losses {num(mean(own_turn(g['turns'], ME, g['first_player']) for g in losses))})")
    L.append("")

    # --- matchups ---
    L += ["## Matchups", ""]
    mrows = []
    for info, games in sorted(rows, key=lambda r: (r[0]["tier"] or 9, -r[0]["share"])):
        p = wr(games)
        me_ko = mean(own_turn(g["players"][ME]["first_ko_turn"], ME, g["first_player"]) for g in games)
        op_ko = mean(own_turn(g["players"][OPP]["first_ko_turn"], OPP, g["first_player"]) for g in games)
        dd = sum(g["players"][ME]["damage_dealt"] for g in games)
        dt = sum(g["players"][ME]["damage_taken"] for g in games)
        mrows.append([info["tier"] or "–", info["name"], f"{info['share']:.1f}%", f"**{pct(p)}**", f"±{pct(margin(p, len(games)))}",
                      pct(wr([g for g in games if g["first_player"] == ME])), pct(wr([g for g in games if g["first_player"] == OPP])),
                      num(me_ko), num(op_ko), num(dd / max(1, dt), 2)])
    L += table(["Tier", "Opponent", "Share", "Win rate", "±95%", "WR 1st", "WR 2nd",
                "Our 1st KO (turn)", "Their 1st KO", "Damage ratio"], mrows)
    best = sorted(rows, key=lambda r: -wr(r[1]))
    L += ["", "**Best:** " + ", ".join(f"{i['name']} ({pct(wr(g))})" for i, g in best[:3]),
          "", "**Worst:** " + ", ".join(f"{i['name']} ({pct(wr(g))})" for i, g in best[-3:][::-1]), ""]

    # --- game plan execution ---
    L += ["## Game plan execution", ""]
    if main_attacker:
        def att_turn(g):
            return own_turn(g["players"][ME]["pokemon"].get(main_attacker, {}).get("first_attack_turn"), ME, g["first_player"])
        buckets = defaultdict(list)
        for g in all_games:
            t = att_turn(g)
            key = "never" if t is None else ("≤3" if t <= 3 else str(t) if t <= 5 else "6+")
            buckets[key].append(g)
        L.append(f"Win rate by the turn **{main_attacker}** first attacks:")
        L.append("")
        order = ["≤3", "4", "5", "6+", "never"]
        L += table(["First attack", "Games", "Share of games", "Win rate"],
                   [[k, len(buckets[k]), pct(len(buckets[k]) / len(all_games)), pct(wr(buckets[k]))] for k in order if buckets[k]])
        never_losses = sum(1 for g in losses if att_turn(g) is None)
        L += ["", f"- In losses, {main_attacker} never attacked in {pct(never_losses / max(1, len(losses)))} of games.", ""]

    prow = []
    pokemon_names = [n for n in deck_names if any(n in g["players"][ME]["pokemon"] for g in all_games)]
    for name in pokemon_names:
        st = [g["players"][ME]["pokemon"].get(name) for g in all_games]
        ft = [own_turn(s["in_play_turn"], ME, g["first_player"]) if s and s["in_play_turn"] is not None else None
              for s, g in zip(st, all_games)]
        fa = [own_turn(s["first_attack_turn"], ME, g["first_player"]) if s and s["first_attack_turn"] is not None else None
              for s, g in zip(st, all_games)]
        n = len(all_games)
        prow.append([("**" + name + "**") if name in attackers else name,
                     pct(sum(x is not None for x in ft) / n), num(mean(ft)),
                     pct(sum(x is not None for x in fa) / n), num(mean(fa)),
                     num(sum(s["attacks"] for s in st if s) / n, 2),
                     num(sum(s["damage_dealt"] for s in st if s) / n, 0),
                     num(sum(s["kos"] for s in st if s) / n, 2),
                     num(sum(s["knocked_out"] for s in st if s) / n, 2),
                     num(sum(s["energy_lost_on_ko"] for s in st if s) / n, 2)])
    L.append("Per Pokémon, averaged over all games (plan attackers in bold):")
    L.append("")
    L += table(["Pokémon", "In play", "Turn in play", "Attacked", "First attack turn", "Attacks/game",
                "Damage/game", "KOs/game", "Knocked out/game", "Energy lost/game"], prow)
    L.append("")

    # --- tempo & resources ---
    def ps(key, side=ME, gs=all_games):
        return [g["players"][side][key] for g in gs]

    def rate(key, side=ME):
        turns = sum(ps("own_turns", side))
        return sum(ps(key, side)) / max(1, turns)

    L += ["## Tempo and resources", ""]
    trows = []
    for label, side in (("Us", ME), ("Opponents", OPP)):
        trows.append([label,
                      num(mean(own_turn(g["players"][side]["first_attack_turn"], side, g["first_player"]) for g in all_games)),
                      num(mean(own_turn(g["players"][side]["first_ko_turn"], side, g["first_player"]) for g in all_games)),
                      pct(rate("attack_turns", side)), pct(rate("missed_attack_turns", side)), pct(rate("no_attack_turns", side)),
                      num(mean(ps("damage_dealt", side)), 0),
                      num(mean(ps("energy_attached", side))), num(mean(ps("energy_lost_on_ko", side)), 2),
                      num(sum(ps("hand_size_sum", side)) / max(1, sum(ps("own_turns", side)))),
                      num(mean(ps("supporters_played", side))), num(mean(ps("retreats", side)), 2)])
    L += table(["Side", "First attack (turn)", "First KO (turn)", "Turns attacking", "Turns attack skipped",
                "Turns no attack possible", "Damage/game", "Energy attached/game", "Energy lost to KOs/game",
                "Hand size before draw", "Supporters/game", "Retreats/game"], trows)
    L += ["",
          "- *Turns attack skipped*: a damaging attack was available but we didn't attack (sometimes correct, often a misplay).",
          "- *Turns no attack possible*: no attack was possible at any point that turn (includes the first player's turn 1).",
          f"- Energy still on board at the end of losses: {num(mean(ps('energy_on_board_end', ME, losses)))} per game.",
          ""]

    # --- cards ---
    L += ["## Card performance", "",
          "Drawn = seen in hand at some point. Used = played when drawn. Stuck = still in hand at game end. "
          "WR played / not played compares games where the card was played vs not (correlation, not cause).", ""]
    crow = []
    for name in deck_names:
        cs = [(g, g["players"][ME]["cards"].get(name)) for g in all_games]
        seen = [(g, c) for g, c in cs if c and c["seen_turn"] is not None]
        played = [g for g, c in cs if c and c["times_played"] > 0]
        not_played = [g for g, c in cs if not (c and c["times_played"] > 0)]
        stuck = sum(1 for g, c in cs if c and c["in_hand_at_end"] > 0)
        n = len(all_games)
        w_p, w_np = wr(played), wr(not_played)
        delta = (w_p - w_np) if w_p is not None and w_np is not None else None
        small = min(len(played), len(not_played)) < 20
        opener = [g for g, c in cs if c and c["seen_turn"] == 0]
        no_opener = [g for g, c in cs if not (c and c["seen_turn"] == 0)]
        crow.append([name, pct(len(seen) / n),
                     num(mean(own_turn(c["seen_turn"], ME, g["first_player"]) for g, c in seen)),
                     pct(len(played) / max(1, len(seen))),
                     num(mean(own_turn(c["played_turn"], ME, g["first_player"]) for g, c in cs if c and c["played_turn"] is not None)),
                     pct(stuck / n), pct(w_p), pct(w_np),
                     ("–" if delta is None else (("+" if delta > 0 else "") + f"{100 * delta:.0f}")) + (" (n<20)" if small else ""),
                     pct(len(opener) / n), pct(wr(opener)), pct(wr(no_opener))])
    L += table(["Card", "Drawn", "Turn drawn", "Used", "Turn used", "Stuck in hand", "WR played", "WR not played", "Δ pts",
                "In opening hand", "WR with it in opener", "WR without"], crow)
    L.append("")

    # --- threats ---
    dmg, kos = Counter(), Counter()
    for g in all_games:
        for src, v in g["players"][ME]["damage_taken_from"].items():
            dmg[(g["_opp"], src)] += v
        for src, v in g["players"][ME]["kos_taken_from"].items():
            kos[(g["_opp"], src)] += v
    L += ["## Biggest threats", "", "Opponent Pokémon and effects that knocked out our Pokémon most (all games):", ""]
    L += table(["Opponent deck", "Source", "KOs on us", "Damage to us"],
               [[o, s, v, dmg[(o, s)]] for (o, s), v in kos.most_common(10)])
    L.append("")
    return "\n".join(L) + "\n"


def run_sim(args, deck, out_raw, replay_dir, bot, opp_bot):
    opponents = ROOT / "decks/meta"
    index = json.loads((ROOT / "decks/meta/index.json").read_text())
    chosen = [d for d in index["decks"] if args.tier in (None, d["tier"])
              and (not args.vs or d["slug"] in args.vs)]
    if args.vs and len(chosen) != len(args.vs):
        sys.exit(f"unknown --vs deck(s): {sorted(set(args.vs) - {d['slug'] for d in chosen})}")
    tmp = ROOT / "reports/.opponents"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for d in chosen:
        src = ROOT / d["file"]
        (tmp / src.name).symlink_to(src)
        plan = src.with_suffix(".plan.json")
        if plan.exists():
            (tmp / plan.name).symlink_to(plan)
    cmd = [str(SIM), "--deck", str(deck), "--opponents", str(tmp), "-n", str(args.games),
           "--bot", bot, "--opp-bot", opp_bot, "--depth", str(args.depth), "--out", str(out_raw)]
    if replay_dir:
        cmd += ["--replay-dir", str(replay_dir), "--replay-sample", "2"]
    subprocess.run(cmd, check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    res = json.loads(out_raw.read_text())
    for m in res["matchups"]:  # point opponent files back at decks/meta
        m["opponent"]["file"] = str((opponents / Path(m["opponent"]["file"]).name).relative_to(ROOT))
    res["deck"]["file"] = str(Path(res["deck"]["file"]).resolve().relative_to(ROOT)) \
        if Path(res["deck"]["file"]).resolve().is_relative_to(ROOT) else res["deck"]["file"]
    out_raw.write_text(json.dumps(res))
    return res


def pilot_check(base, plan, index):
    """Compare our deck piloted by the plain bot vs by its plan (opponents plain in both)."""
    meta = {Path(d["file"]).stem: d for d in index["decks"]}
    pl = plan["deck"]["plan"]
    main_att = pl["attackers"][0]["name"] if pl["attackers"] else None
    L = ["## Pilot check", "",
         "The same deck, piloted by the plain bot (as in the rest of this report) and by its game plan "
         f"(`{'automatic plan' if pl.get('auto') else Path(plan['deck']['file']).with_suffix('.plan.json').name}`). "
         "Opponents use the plain bot in both runs. A large gap means the plain bot misplays this deck; "
         "read replays to check which pilot plays it the way a person would.", ""]
    rows, tot_b, tot_p, den, var = [], 0.0, 0.0, 0.0, 0.0
    pm = {Path(m["opponent"]["file"]).stem: m["games"] for m in plan["matchups"]}
    for m in base["matchups"]:
        stem = Path(m["opponent"]["file"]).stem
        info = meta.get(stem, {"name": stem, "tier": None, "share": 1.0})
        gb, gp = m["games"], pm.get(stem, [])
        if not gp:
            continue
        wb, wp = wr(gb), wr(gp)
        tot_b += wb * info["share"]
        tot_p += wp * info["share"]
        den += info["share"]
        var += info["share"] ** 2 * (wb * (1 - wb) / len(gb) + wp * (1 - wp) / len(gp))

        def never(gs):
            if not main_att:
                return None
            return sum(1 for g in gs if g["players"][ME]["pokemon"].get(main_att, {}).get("first_attack_turn") is None) / len(gs)
        rows.append([info["tier"] or "–", info["name"], pct(wb), pct(wp), f"{100 * (wp - wb):+.0f}", pct(never(gb)), pct(never(gp))])
    rows.sort(key=lambda r: (r[0], r[1]))
    rows.append(["", "**All (weighted)**", f"**{pct(tot_b / den)}**", f"**{pct(tot_p / den)}**",
                 f"**{100 * (tot_p - tot_b) / den:+.0f}**", "", ""])
    L += table(["Tier", "Opponent", "Plain pilot", "Plan pilot", "Δ pts", f"{main_att} never attacked (plain)",
                "(plan)"], rows)
    gap = 100 * (tot_p - tot_b) / den
    se = 100 * math.sqrt(var) / den
    if gap > 2 * se:
        verdict = "the plan pilot does better beyond noise: the plain bot is likely underrating this deck."
    elif gap < -2 * se:
        verdict = "the plan pilot does worse beyond noise: the plan needs work, or the plain bot already plays it well."
    else:
        verdict = "the two pilots agree within noise: the result does not depend much on the pilot."
    L += ["", f"**Verdict:** gap {gap:+.1f} pts (±{2 * se:.1f} at 95%): {verdict}", ""]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck", nargs="?")
    ap.add_argument("--tier", type=int, choices=[1, 2, 3])
    ap.add_argument("--vs", nargs="+", metavar="SLUG", help="only these meta decks (file names in decks/meta without .txt)")
    ap.add_argument("-n", "--games", type=int, default=200)
    ap.add_argument("--bot", choices=["plan", "base"], default="base")
    ap.add_argument("--opp-bot", choices=["plan", "base"], default="base")
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--no-pilot-check", action="store_true", help="skip the second run with the deck's plan")
    ap.add_argument("--analyze", help="re-render a saved raw results file")
    args = ap.parse_args()
    index = json.loads((ROOT / "decks/meta/index.json").read_text())

    plan_res = None
    if args.analyze:
        res = json.loads(Path(args.analyze).read_text())
        stamp = Path(args.analyze).stem
        plan_raw = Path(args.analyze).with_name(stamp + ".pilot.json")
        if plan_raw.exists():
            plan_res = json.loads(plan_raw.read_text())
    else:
        if not args.deck:
            ap.error("deck is required")
        if not SIM.exists():
            sys.exit("Simulator not built: run scripts/setup_sim.sh")
        deck = Path(args.deck).resolve()
        stamp = f"{deck.stem}-{datetime.now():%Y%m%d-%H%M}"
        raw = ROOT / "reports/raw" / f"{stamp}.json"
        raw.parent.mkdir(parents=True, exist_ok=True)
        res = run_sim(args, deck, raw, ROOT / "reports/replays" / stamp, args.bot, args.opp_bot)
        if not args.no_pilot_check and args.bot == "base":
            plan_res = run_sim(args, deck, raw.with_name(stamp + ".pilot.json"), None, "plan", args.opp_bot)

    report = analyze(res, index)
    if plan_res:
        report += "\n" + pilot_check(res, plan_res, index)
    out = ROOT / "reports" / f"{stamp}.md"
    out.write_text(report)
    print(report)
    print(f"Saved {out.relative_to(ROOT)}", file=sys.stderr)


if __name__ == "__main__":
    main()
