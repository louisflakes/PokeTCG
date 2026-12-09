#!/usr/bin/env python3
"""Build the Pokémon TCG Pocket card library in data/.

Downloads two community datasets at pinned commits and merges them card by card:

  * flibustier/pokemon-tcg-pocket-database (MIT): sets, packs, rarity codes,
    image file names, names in 9 languages.
  * bcollazo/deckgym-core (AGPL-3.0): attack, ability and trainer text.

Both sources key cards by set code + collector number; the build fails if any
card is missing from either side or the names disagree.

Usage:  python3 scripts/build_cards.py
To update, change the commit pins below to newer commits and run again.
"""
import json
import sys
import urllib.request
from pathlib import Path

FLIBUSTIER_COMMIT = "bd3ee91d204daf94b490b6fb182b2d19ad298fce"
DECKGYM_COMMIT = "8dc60b00468552c246d3a0cc64c34cc81e94875a"

FLIB = f"https://raw.githubusercontent.com/flibustier/pokemon-tcg-pocket-database/{FLIBUSTIER_COMMIT}/dist"
DECKGYM = f"https://raw.githubusercontent.com/bcollazo/deckgym-core/{DECKGYM_COMMIT}/database.json"
LANGS = ["fr", "de", "es", "it", "pt", "ja", "ko", "zh"]

# deckgym uses short promo codes
PROMO = {"PROMO-A": "P-A", "PROMO-B": "P-B", "PROMO-C": "P-C"}
STAGE = {"basic": "Basic", 1: "Stage 1", 2: "Stage 2"}

OUT = Path(__file__).resolve().parent.parent / "data"


def get(url):
    print(f"  fetching {url}", file=sys.stderr)
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r)


def norm(name):
    return name.replace("’", "'")


def main():
    sets_raw = get(f"{FLIB}/sets.json")
    rarities = get(f"{FLIB}/rarities.json")
    extra = get(f"{FLIB}/cards.extra.json")
    localized = {lang: get(f"{FLIB}/cards.{lang}.min.json") for lang in LANGS}
    deckgym = get(DECKGYM)

    # deckgym: {"Pokemon": {...}} or {"Trainer": {...}} keyed by "SET NNN"
    dg = {}
    for entry in deckgym:
        (kind, card), = entry.items()
        set_code, num = card["id"].split(" ")
        dg[(set_code, int(num))] = (kind, card)

    names = {}
    for lang, cards in localized.items():
        for c in cards:
            # min files use short keys; fall back to long ones
            s, n, nm = c.get("set", c.get("s")), c.get("number", c.get("n")), c.get("name", c.get("na"))
            names.setdefault((s, n), {})[lang] = nm

    out_cards, problems = [], []
    for c in extra:
        key = (c["set"], c["number"])
        dg_key = (PROMO.get(c["set"], c["set"]), c["number"])
        if dg_key not in dg:
            problems.append(f"missing in deckgym: {key} {c['name']}")
            continue
        kind, d = dg[dg_key]
        if norm(d["name"]) != norm(c["name"]):
            problems.append(f"name mismatch {key}: {c['name']!r} vs {d['name']!r}")

        card = {
            "id": f"{c['set']}-{c['number']:03d}",
            "set": c["set"],
            "number": c["number"],
            "name": c["name"],
            "names": {"en": c["name"], **names.get(key, {})},
            "category": "pokemon" if kind == "Pokemon" else "trainer",
            "rarity": c["rarity"],
            "rarityLabel": rarities.get(c["rarity"], {}).get("label"),
            "packs": c.get("packs", []),
            "image": c["image"],
        }
        if kind == "Pokemon":
            card.update({
                "type": c.get("element"),
                "stage": STAGE.get(c.get("stage"), c.get("stage")),
                "hp": c.get("health"),
                "isEx": c["name"].endswith(" ex"),
                "isMega": c["name"].startswith("Mega "),
                "evolvesFrom": c.get("evolvesFrom"),
                "weakness": c.get("weakness"),
                "retreatCost": c.get("retreatCost"),
                "ability": d["ability"],
                "attacks": [
                    {
                        "name": a["title"],
                        "cost": [e.lower() for e in a["energy_required"]],
                        "damage": a["fixed_damage"],
                        "effect": a["effect"],
                    }
                    for a in d["attacks"]
                ],
            })
        else:
            card.update({
                "trainerType": d["trainer_card_type"].lower(),
                "effect": d["effect"],
            })
        out_cards.append(card)

    if len(out_cards) != len(deckgym):
        problems.append(f"count differs: {len(out_cards)} merged vs {len(deckgym)} in deckgym")
    if problems:
        print("\n".join(problems), file=sys.stderr)
        sys.exit(1)

    counts = {}
    for card in out_cards:
        counts[card["set"]] = counts.get(card["set"], 0) + 1
    sets = []
    for series, lst in sets_raw.items():
        for s in lst:
            sets.append({
                "code": s["code"],
                "series": series,
                "name": s["name"]["en"],
                "names": s["name"],
                "releaseDate": s["releaseDate"],
                "packs": s.get("packs", []),
                "cardCount": counts.get(s["code"], 0),
            })
    sets.sort(key=lambda s: (s["releaseDate"], s["code"]))

    OUT.mkdir(exist_ok=True)
    (OUT / "cards.json").write_text(json.dumps(out_cards, ensure_ascii=False, indent=1) + "\n")
    (OUT / "sets.json").write_text(json.dumps(sets, ensure_ascii=False, indent=1) + "\n")
    (OUT / "rarities.json").write_text(json.dumps(rarities, ensure_ascii=False, indent=1) + "\n")
    (OUT / "sources.json").write_text(json.dumps({
        "flibustier/pokemon-tcg-pocket-database": {"commit": FLIBUSTIER_COMMIT, "license": "MIT"},
        "bcollazo/deckgym-core": {"commit": DECKGYM_COMMIT, "license": "AGPL-3.0"},
    }, indent=1) + "\n")
    print(f"wrote {len(out_cards)} cards in {len(sets)} sets to {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
