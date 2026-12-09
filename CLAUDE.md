# PokeTCG: working notes for Claude

The user designs Pokémon TCG Pocket decks by describing them in plain language. Claude builds the list and playtests it against the current meta. There is no UI.

## Workflow for "design/playtest a deck"
1. Fresh container? Run `scripts/setup_sim.sh` first (builds the engine into `vendor/` and our `sim/` crate, ~6 min).
2. Look up cards in `data/cards.json` (fields in README). Use card ids exactly as `SET NUMBER` with promo sets written `P-A`, `P-B`, `P-C` (the library uses `PROMO-A` etc.).
3. Deck rules: exactly 20 cards, max 2 copies of any card name, at least 1 Basic Pokémon, 1–3 Energy types.
4. Save the deck as `decks/mine/<slug>.txt`:
   ```
   Energy: Psychic
   2 Swablu B1 196
   1 Mega Altaria ex B1 102
   ...
   ```
5. Write `decks/mine/<slug>.plan.json` (see README "The bots"): summary, attackers with weights, front, setup, bench_target. It drives the pilot check, which shows whether the plain bot is kneecapping an unusual deck (the user's main worry).
6. Run `python3 scripts/playtest.py decks/mine/<slug>.txt` (plain depth-4 bots both sides, all tiers, 200 games per matchup, then the same with our plan pilot; ~20-25 min total). `--tier 1` for Tier 1 only. Report goes to `reports/`, raw per-game data to `reports/raw/`, replays to `reports/replays/`.
7. The user requires the full metrics, not only win rates. Report results by tier, best/worst matchups, and the game-plan metrics: when the main attacker comes online, energy lost, skipped attacks, dead cards, opening-hand effects, threats. Tie each suggested swap to a metric, then re-run and compare the same metrics.
8. Read 1-2 replays with `scripts/replay_summary.py` (especially from the worst matchup) to check whether losses come from the deck or from bot misplays. If the pilot check shows a significant gap, say which pilot looks right and why.
9. Pilot choices are backed by `scripts/calibrate.py` (real Limitless head-to-heads in `decks/meta/index.json`). Re-run it after engine updates or a meta refresh before trusting old conclusions.

## Sharing a deck
- `python3 scripts/deck_image.py decks/mine/<slug>.txt --title "<Name>"` renders a card-grid image (`<slug>.jpg`) like the decklist images people share, and prints the text list. Send the image to the user with SendUserFile.

## Rules from the user
- No paid services (no API key / LLM-per-move pilots). Everything runs locally.
- Goal: "weird", unusual meta-adjacent decks. Metrics must be verifiable, so changes to the deck are tuned against them.

## Caveats to tell the user
- Simulator bots are not human players. See `reports/calibration-*.json` for how closely each bot reproduces real Limitless win rates. Compare decks against each other under the same settings, rather than reading the numbers as absolute.
- "WR played vs not played" in the card table is correlation, not cause (a card played often means the game went long).
- ±7% margin at 200 games per matchup; use `-n 500+` for close calls.
- Don't use the simulator's `-s/--seed` flag: it makes every game identical.

## Refreshing data
- New set out: bump the commit pins in `scripts/build_cards.py` and `scripts/setup_sim.sh`, run both, then `python3 scripts/fetch_meta.py --set <newest set code>`.
- Meta shifts weekly: re-run `fetch_meta.py` before a playtest session if `decks/meta/index.json` "fetched" is more than about a week old.
