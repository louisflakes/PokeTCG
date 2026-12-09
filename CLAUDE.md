# PokeTCG: working notes for Claude

The user designs Pokémon TCG Pocket decks by describing them in plain language. Claude builds the list and playtests it against the current meta. There is no UI.

## Workflow for "design/playtest a deck"
1. Fresh container? Run `scripts/setup_sim.sh` first (builds the simulator into `vendor/`, ~3 min).
2. Look up cards in `data/cards.json` (fields in README). Use card ids exactly as `SET NUMBER` with promo sets written `P-A`, `P-B`, `P-C` (the library uses `PROMO-A` etc.).
3. Deck rules: exactly 20 cards, max 2 copies of any card name, at least 1 Basic Pokémon, 1–3 Energy types.
4. Save the deck as `decks/mine/<slug>.txt`:
   ```
   Energy: Psychic
   2 Swablu B1 196
   1 Mega Altaria ex B1 102
   ...
   ```
5. Run `python3 scripts/playtest.py decks/mine/<slug>.txt` (all tiers, 200 games per matchup, e3 bots, ~2-3 min). `--tier 1` for just Tier 1. Report saved to `reports/`.
6. Report results by tier, best/worst matchups, and suggest swaps; iterate by editing the deck and re-running.

## Caveats to tell the user
- Simulator bots are not human players. Real-world meta decks score lower in simulation than on Limitless (e.g. Mega Altaria ex/Espeon: 54% real, ~47% simulated). Compare decks against each other under the same settings, rather than reading the numbers as absolute.
- ±7% margin at 200 games per matchup; use `-n 500+` for close calls.
- Don't use the simulator's `-s/--seed` flag: it makes every game identical.

## Refreshing data
- New set out: bump the commit pins in `scripts/build_cards.py` and `scripts/setup_sim.sh`, run both, then `python3 scripts/fetch_meta.py --set <newest set code>`.
- Meta shifts weekly: re-run `fetch_meta.py` before a playtest session if `decks/meta/index.json` "fetched" is more than about a week old.
