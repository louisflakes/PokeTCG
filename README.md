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

This downloads the archetype table from [Limitless](https://play.limitlesstcg.com/decks?game=POCKET) for the current format. For each archetype with at least 1% meta share, it saves the top-placing decklist to `decks/meta/<slug>.txt`. Each deck's rank, tier, meta share, win rate and source links go into `decks/meta/index.json`.

Tiers mean how often you will meet the deck: **Tier 1** has 5% meta share or more, **Tier 2** has 2–5%, and **Tier 3** has 1–2%. The win rate is listed next to the tier, so a popular deck with a weak win rate is easy to spot.

## Playtesting (simulator)

Games are simulated with [deckgym-core](https://github.com/bcollazo/deckgym-core), a Rust Pokémon TCG Pocket engine. Its AI players are bots, so treat the win rates as a guide, not real ladder results.

```bash
scripts/setup_sim.sh                                    # one time: clone + build into vendor/ (needs Rust)
python3 scripts/playtest.py decks/mine/my-deck.txt      # vs every meta deck, report by tier
python3 scripts/playtest.py decks/mine/my-deck.txt --tier 1 -n 500
```

`playtest.py` plays your deck against each meta deck. Both sides use the same bot, by default `e3` (it looks three moves ahead). A coin flip decides who goes first. The report gives each matchup's win rate with a ±95% margin, each tier's win rate weighted by meta share, and the best and worst matchups. It is saved to `reports/`.

The bots are weaker than strong human players, so compare decks under the same settings rather than reading the numbers as absolute. For example, Mega Altaria ex/Espeon wins 54% on Limitless but about 47% in simulation.

The deck files use the format `N Card Name SET NUMBER`, with an `Energy: Type` line at the top.
