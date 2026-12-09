# PokeTCG

Deckbuilding tools for **Pokémon TCG Pocket**. The intended workflow: describe a deck in plain language to Claude, have it build the 20-card list from `data/cards.json`, then playtest it in simulation against the current meta decks, tier by tier.

| Folder | What it is |
|---|---|
| `data/` | Every card in the game (see below) |
| `decks/meta/` | Current tournament meta: one sample list per archetype, with tier, share and win rate |
| `decks/mine/` | Decks we design |
| `scripts/` | Build the card library, fetch the meta, set up the simulator |

## Card library

`data/` holds every card in the game, up to the current expansion **Dual Fusion (C1)**, released 2026-10-29.

| File | Contents |
|---|---|
| `data/cards.json` | 4,577 cards with stats, attacks, abilities and trainer text |
| `data/sets.json` | 27 sets with series, release date, booster packs and card count |
| `data/rarities.json` | Rarity codes (C, U, R, RR, AR, SR, …) with labels and trade costs |
| `data/sources.json` | The source commits this build came from |

The card numbers include secret rares and alternate arts. For example, Dual Fusion has 217 cards in total, but its printed list shows 131.

### Card shape

```jsonc
{
  "id": "C1-056", "set": "C1", "number": 56,
  "name": "Mega Mewtwo X ex",
  "names": { "en": "…", "fr": "…", "ja": "…" },   // 9 languages
  "category": "pokemon",                          // or "trainer"
  "rarity": "RR", "rarityLabel": "Double Rare",
  "packs": ["Dual Fusion Mega Mewtwo X"],
  "image": "cPK_10_022330_00_MEGAMEWTWOXex_RR.webp",
  // Pokémon only:
  "type": "psychic", "stage": "Basic", "hp": 180,
  "isEx": true, "isMega": true, "evolvesFrom": null,
  "weakness": "darkness", "retreatCost": 2,
  "ability": null,                                 // or { "title", "effect" }
  "attacks": [{ "name": "Dual Impact", "cost": ["psychic","psychic","colorless"],
                "damage": 100, "effect": "If a Stadium is in play, …" }]
  // Trainers only: "trainerType" (supporter | item | tool | stadium | fossil), "effect"
}
```

`damage` is the base number only. For attacks such as "50+" or "30×", the `effect` text says how the damage changes.

### Updating when a new set comes out

```bash
python3 scripts/build_cards.py
```

The script downloads two community datasets at pinned commits and merges them by set and number. It stops with an error if any card is missing from either source or the names differ. To pick up a new set, change the two commit pins at the top of the script to the newest commits, then run it again.

- [flibustier/pokemon-tcg-pocket-database](https://github.com/flibustier/pokemon-tcg-pocket-database) (MIT): sets, packs, rarities, image names, translations. Card images: see that repo's [releases](https://github.com/flibustier/pokemon-tcg-pocket-database/releases).
- [bcollazo/deckgym-core](https://github.com/bcollazo/deckgym-core) (AGPL-3.0): attack, ability and trainer effect text.

Pokémon and all card names and text are © Nintendo / Creatures / GAME FREAK / The Pokémon Company. This is a fan project.

## Meta decks

```bash
python3 scripts/fetch_meta.py            # current format (through C1)
```

This downloads the archetype table from [Limitless](https://play.limitlesstcg.com/decks?game=POCKET) for the current format. For each archetype with at least 1% meta share, it saves the top-placing decklist to `decks/meta/<slug>.txt`. Each deck's rank, tier, meta share, win rate, source links and real head-to-head results against the other archetypes go into `decks/meta/index.json`. Each decklist is checked against the archetype name before it's saved.

Tiers mean how often you will meet the deck: **Tier 1** has 5% meta share or more, **Tier 2** has 2–5%, and **Tier 3** has 1–2%. The win rate is listed next to the tier, so a popular deck with a weak win rate is easy to spot.

## Playtesting (simulator)

Games are played by [deckgym-core](https://github.com/bcollazo/deckgym-core), a Rust Pokémon TCG Pocket engine, driven by our own crate in `sim/` (`pocketlab`). The crate adds a **plan-guided bot** and a **gameplay metrics collector**.

```bash
scripts/setup_sim.sh                                     # one time per fresh checkout: engine + sim/ (needs Rust)
python3 scripts/playtest.py decks/mine/my-deck.txt       # vs every meta deck, 200 games each, plus pilot check
python3 scripts/playtest.py decks/mine/my-deck.txt --tier 1 -n 400
python3 scripts/playtest.py --analyze reports/raw/<run>.json   # re-render a saved run
python3 scripts/calibrate.py --bot base --decks tier1 -n 100 --depth 4   # check a pilot against real Limitless results
python3 scripts/replay_summary.py reports/replays/<run>/<opponent>/<game>.json   # readable turn-by-turn game log
```

### The bots

deckgym's search bot looks a few moves ahead, but only within its own turn. It picks the sequence that scores best under a hand-written position score (points, HP × energy, whether the Active can attack, and so on).

**Default pilot: the plain bot at depth 4, for both sides.** `scripts/calibrate.py` plays meta decks against each other and compares the results with real Limitless head-to-head results. On Tier 1 pairs (100 games each), the plain bot matched reality best, and deeper search helped:

| Pilot | Correlation with real matchups | Avg error (pts) | Picks the real favorite |
|---|---|---|---|
| plain, depth 2 | 0.61 | 10.2 | 79% |
| plain, depth 3 | 0.71 | 7.4 | 86% |
| **plain, depth 4** | **0.78** | **6.7** | **82%** |
| plan bots on both sides, depth 3 | 0.55 | 10.3 | 71% |

Sampling noise alone (100 simulated games, 50–470 real games per pair) gives an average error of roughly 5 points, so depth 4 is close to the floor.

**Plan pilot, for the pilot check.** A deck's plan, `<deck>.plan.json` next to the deck, adds bonuses to the position score:

```json
{
 "summary": "Sleep-lock with Darkrai/Espeon while Mega Altaria ex builds on the bench...",
 "attackers": [{"name": "Mega Altaria ex", "weight": 1.0}, {"name": "Espeon", "weight": 0.5}],
 "front": ["Igglybuff", "Espeon", "Darkrai"],
 "setup": ["Darkrai", "Swablu", "Eevee"],
 "bench_target": 3
}
```

- `attackers`: where energy and evolutions go. Pre-evolutions count as part of the line, so energy on a Swablu counts toward Mega Altaria ex.
- `front`: Pokémon that should hold the Active spot while an attacker builds on the bench.
- `setup`: Pokémon the deck wants on the board early.
- `bench_target`: how many benched Pokémon the deck wants.
- `scale`: how strongly the bot follows the plan (0 = plain bot).
- `protect_ex` (default `true`): penalizes ending the turn with a Pokémon ex the opponent can knock out next turn. That's full weight if it's Active and their Active can do it, half if only their Bench can, and 35% for a damaged ex on our Bench (Cyrus/snipe risk). The cost is the ex's prize points × 6,000 (a point is 10,000 in the bot's score). It's what makes the bot retreat an ex, or bounce Mew ex with Budding Expeditioner. The threat estimate only counts attacks at most one energy short, at base damage +20 for weakness. It ignores damage-boosting text, abilities (Darkrai ex's Nightmare Aura) and end-of-turn tools (Deceptive Needle).

A bad plan makes play worse: with every meta deck on its plan, calibration dropped. So plans are not the default pilot. Instead, every playtest runs a **pilot check**: our deck is played a second time with its plan against the same plain-bot field. If the plan pilot wins clearly more (beyond noise), the plain bot is underrating the deck, which is the "weird deck gets kneecapped" case. Then read the replays to decide which pilot plays it like a person would.

### The report

Each run writes `reports/<deck>-<time>.md`, the raw per-game data in `reports/raw/` (re-analyze it any time), and 2 full replays per matchup in `reports/replays/`. The report covers:

- **Summary:** win rate by tier and weighted by meta share; going first vs second; how games are won; game length.
- **Matchups:** win rate ±95%, win rate going first/second, turn of the first KO for each side, damage ratio.
- **Game plan execution:** win rate by the turn the main attacker first attacks (including "never"). For every Pokémon: how often it reaches play and on which turn, attacks, damage, KOs, times knocked out, energy lost.
- **Tempo and resources**, for us vs opponents: first attack and first KO turn, share of turns spent attacking / skipping an available attack / unable to attack, energy attached and lost to KOs, hand size, Supporters, retreats.
- **Card performance:** for every card, how often it's drawn and on which turn, how often it's used once drawn, how often it's stuck in hand at the end, win rate when played vs not, and win rate when it's in the opening hand.
- **Biggest threats:** the opponent Pokémon that knock out ours most.
- **Pilot check:** per matchup, plain pilot vs plan pilot win rate and how often the main attacker never attacked, with a significance verdict.

Turn numbers are the player's own turns (1 = their first turn, 0 = opening hand). The bots are still not strong human players: compare decks under the same settings, and check `reports/calibration-*.json` for how closely the bot reproduces real tournament win rates.

The deck files use the format `N Card Name SET NUMBER`, with an `Energy: Type` line at the top.
