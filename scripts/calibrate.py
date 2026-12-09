#!/usr/bin/env python3
"""Check how well a simulator bot reproduces real tournament results.

Each chosen meta deck plays each chosen meta deck. Two comparisons with Limitless data:

1. Head-to-head: simulated win rate of every pair vs the real head-to-head win rate
   (pairs with at least --min-real real games; mirrors excluded).
2. Overall: each deck's simulated win rate vs the field (weighted by meta share) vs its real
   overall win rate (only meaningful when all decks are included).

Usage:
  python3 scripts/calibrate.py --bot plan --decks tier1 -n 100     # quick (~5-10 min)
  python3 scripts/calibrate.py --bot plan -n 60                    # full meta (~1.5 h)
  python3 scripts/calibrate.py --bot plan --plan-scale 2 --tag s2  # tuning
Runs are cached per deck in reports/.calibration/<tag>/ so an interrupted run resumes.
Results: reports/calibration-<tag>.json and a summary on stdout.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIM = ROOT / "sim/target/release/pocketlab"


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return cov / (sx * sy) if sx and sy else float("nan")


def wr(games):
    return 100 * (sum(g["winner"] == 0 for g in games) + 0.5 * sum(g["winner"] is None for g in games)) / len(games)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", choices=["plan", "base"], default="plan")
    ap.add_argument("--decks", choices=["all", "tier1", "tier12"], default="all")
    ap.add_argument("-n", "--games", type=int, default=60)
    ap.add_argument("--plan-scale", type=float, default=1.0)
    ap.add_argument("--depth", type=int, default=3)
    ap.add_argument("--min-real", type=int, default=50, help="minimum real games for a head-to-head pair")
    ap.add_argument("--tag", help="name for this configuration (default: bot-decks)")
    args = ap.parse_args()
    tag = args.tag or f"{args.bot}-{args.decks}" + (f"-s{args.plan_scale:g}" if args.plan_scale != 1 else "") + (f"-d{args.depth}" if args.depth != 3 else "")

    index = json.loads((ROOT / "decks/meta/index.json").read_text())
    max_tier = {"all": 3, "tier1": 1, "tier12": 2}[args.decks]
    decks = [d for d in index["decks"] if d["tier"] <= max_tier]
    by_slug = {d["slug"]: d for d in decks}

    # Opponent folder with just the chosen decks (and their plans).
    opp_dir = ROOT / "reports/.calibration" / tag / "opponents"
    shutil.rmtree(opp_dir, ignore_errors=True)
    opp_dir.mkdir(parents=True)
    for d in decks:
        src = ROOT / d["file"]
        shutil.copy(src, opp_dir / src.name)
        if src.with_suffix(".plan.json").exists():
            shutil.copy(src.with_suffix(".plan.json"), opp_dir / src.with_suffix(".plan.json").name)

    pairs, overall = [], []
    for d in decks:
        out = ROOT / "reports/.calibration" / tag / f"{d['slug']}.json"
        if not out.exists():
            subprocess.run([str(SIM), "--deck", str(opp_dir / Path(d["file"]).name), "--opponents", str(opp_dir),
                            "-n", str(args.games), "--bot", args.bot, "--opp-bot", args.bot,
                            "--plan-scale", str(args.plan_scale), "--depth", str(args.depth), "--out", str(out)],
                           check=True, stderr=subprocess.DEVNULL)
        res = json.loads(out.read_text())
        num = den = 0.0
        for m in res["matchups"]:
            o = Path(m["opponent"]["file"]).stem
            sim = wr(m["games"])
            num += sim * by_slug[o]["share"]
            den += by_slug[o]["share"]
            real = d.get("matchups", {}).get(o)
            if o != d["slug"] and real and real["games"] >= args.min_real:
                pairs.append({"deck": d["name"], "opponent": by_slug[o]["name"], "sim": round(sim, 1),
                              "real": real["winRate"], "real_games": real["games"]})
        overall.append({"deck": d["name"], "tier": d["tier"], "real": d["winRate"], "sim": round(num / den, 2)})
        print(f"T{d['tier']} {d['name']:<40} real {d['winRate']:5.1f}%  sim {num / den:5.1f}%", file=sys.stderr, flush=True)

    ps = [p["sim"] for p in pairs]
    pr = [p["real"] for p in pairs]
    weights = [p["real_games"] for p in pairs]
    decisive = [p for p in pairs if abs(p["real"] - 50) >= 5]
    summary = {
        "tag": tag, "bot": args.bot, "depth": args.depth, "decks": args.decks, "plan_scale": args.plan_scale,
        "games_per_matchup": args.games,
        "head_to_head": {
            "pairs": len(pairs),
            "pearson_r": round(pearson(pr, ps), 3),
            "mean_abs_error": round(sum(abs(a - b) * w for a, b, w in zip(pr, ps, weights)) / max(1, sum(weights)), 2),
            "favored_side_agreement": round(sum((p["sim"] - 50) * (p["real"] - 50) > 0 for p in decisive)
                                            / max(1, len(decisive)), 3),
            "decisive_pairs": len(decisive),
        },
        "overall": {
            "pearson_r": round(pearson([o["real"] for o in overall], [o["sim"] for o in overall]), 3),
            "mean_abs_error": round(sum(abs(o["real"] - o["sim"]) for o in overall) / len(overall), 2),
        },
        "decks_overall": overall,
        "pairs_detail": pairs,
    }
    (ROOT / f"reports/calibration-{tag}.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps({k: summary[k] for k in ("tag", "head_to_head", "overall")}))


if __name__ == "__main__":
    main()
