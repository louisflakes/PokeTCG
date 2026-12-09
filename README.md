# PokeTCG

Deckbuilding tools for **Pokémon TCG Pocket**.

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
