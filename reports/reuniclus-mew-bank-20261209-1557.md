# Playtest: reuniclus-mew-bank

- Deck: `decks/mine/reuniclus-mew-bank.txt`
- Plan: Mew ex leads and uses Secret Guidance to spread Psychic energy on the bench, then Budding Expeditioner returns it to hand before it is knocked out. Reuniclus (+30 HP per Psychic energy, 1 point when knocked out) walls the Active spot. Mega Diancie ex waits on the bench with Eviolite until Brilliant Storm (40 + 20 per Psychic energy in play) can knock out the opponent's attacker; Lyra or Peculiar Plaza + X Speed switch it in without losing energy.
- Attackers: Reuniclus (1.0), Mega Diancie ex (0.9), Mew ex (0.3) · Front: Mew ex, Reuniclus · Setup: Solosis, Mew ex
- Bots: `Base` (us) vs `Base` (meta), depth 4, 200 games per matchup, 800 games total
- Meta: Standard, through C1, fetched 2026-12-09

## Summary

| Field | Win rate | Matchups |
|---|---|---|
| Tier 1 | 27% | 4 |
| **All (weighted by meta share)** | **27%** | 4 |

- Going first: 25% (403 games) · going second: 31% (397 games)
- Wins by points: 100%, by opponent running out of Pokémon: 0% · ties: 0%
- Average game length: 5.0 of our turns (wins 5.6, losses 4.8)

## Matchups

| Tier | Opponent | Share | Win rate | ±95% | WR 1st | WR 2nd | Our 1st KO (turn) | Their 1st KO | Damage ratio |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Mega Charizard Y ex Entei ex | 12.8% | **25%** | ±6% | 20% | 30% | 4.2 | 3.5 | 0.67 |
| 1 | Hoopa ex Mega Absol ex | 7.5% | **21%** | ±6% | 15% | 26% | 4.2 | 3.2 | 0.57 |
| 1 | Suicune ex Baxcalibur | 7.4% | **31%** | ±6% | 25% | 36% | 4.6 | 3.9 | 0.70 |
| 1 | Mega Altaria ex Espeon | 5.7% | **36%** | ±7% | 39% | 33% | 3.5 | 3.7 | 0.67 |

**Best:** Mega Altaria ex Espeon (36%), Suicune ex Baxcalibur (31%), Mega Charizard Y ex Entei ex (25%)

**Worst:** Hoopa ex Mega Absol ex (21%), Mega Charizard Y ex Entei ex (25%), Suicune ex Baxcalibur (31%)

## Game plan execution

Win rate by the turn **Reuniclus** first attacks:

| First attack | Games | Share of games | Win rate |
|---|---|---|---|
| ≤3 | 64 | 8% | 35% |
| 4 | 70 | 9% | 20% |
| 5 | 43 | 5% | 26% |
| 6+ | 28 | 4% | 43% |
| never | 595 | 74% | 28% |

- In losses, Reuniclus never attacked in 75% of games.

Per Pokémon, averaged over all games (plan attackers in bold):

| Pokémon | In play | Turn in play | Attacked | First attack turn | Attacks/game | Damage/game | KOs/game | Knocked out/game | Energy lost/game |
|---|---|---|---|---|---|---|---|---|---|
| Solosis | 98% | 0.9 | 9% | 2.0 | 0.12 | 2 | 0.01 | 0.25 | 0.05 |
| **Reuniclus** | 62% | 3.2 | 26% | 4.2 | 0.57 | 48 | 0.18 | 0.29 | 0.79 |
| **Mew ex** | 96% | 0.6 | 93% | 2.0 | 2.20 | 58 | 0.21 | 0.81 | 0.91 |
| **Mega Diancie ex** | 88% | 1.4 | 44% | 4.2 | 0.81 | 94 | 0.52 | 0.25 | 0.62 |

## Tempo and resources

| Side | First attack (turn) | First KO (turn) | Turns attacking | Turns attack skipped | Turns no attack possible | Damage/game | Energy attached/game | Energy lost to KOs/game | Hand size before draw | Supporters/game | Retreats/game |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Us | 1.9 | 4.1 | 74% | 2% | 22% | 203 | 6.2 | 2.36 | 2.9 | 2.2 | 1.25 |
| Opponents | 2.2 | 3.6 | 72% | 2% | 26% | 310 | 5.1 | 1.10 | 3.2 | 3.2 | 1.07 |

- *Turns attack skipped*: a damaging attack was available but we didn't attack (sometimes correct, often a misplay).
- *Turns no attack possible*: no attack was possible at any point that turn (includes the first player's turn 1).
- Energy still on board at the end of losses: 1.3 per game.

## Card performance

Drawn = seen in hand at some point. Used = played when drawn. Stuck = still in hand at game end. WR played / not played compares games where the card was played vs not (correlation, not cause).

| Card | Drawn | Turn drawn | Used | Turn used | Stuck in hand | WR played | WR not played | Δ pts | In opening hand | WR with it in opener | WR without |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Solosis | 99% | 0.5 | 100% | 0.9 | 5% | 29% | 8% | +20 (n<20) | 65% | 27% | 32% |
| Reuniclus | 88% | 1.3 | 71% | 3.2 | 38% | 33% | 20% | +13 | 38% | 25% | 31% |
| Mew ex | 96% | 0.6 | 100% | 0.6 | 6% | 29% | 0% | +29 | 60% | 33% | 21% |
| Mega Diancie ex | 89% | 1.3 | 99% | 1.4 | 1% | 32% | 3% | +28 | 36% | 37% | 23% |
| Rare Candy | 90% | 1.2 | 69% | 3.2 | 40% | 33% | 20% | +13 | 41% | 26% | 30% |
| Poké Ball | 89% | 1.3 | 96% | 1.8 | 10% | 30% | 21% | +9 | 38% | 29% | 28% |
| Eviolite | 68% | 2.0 | 96% | 2.4 | 0% | 32% | 21% | +11 | 21% | 31% | 28% |
| X Speed | 71% | 2.0 | 46% | 3.0 | 29% | 34% | 26% | +8 | 20% | 21% | 30% |
| Peculiar Plaza | 71% | 2.1 | 52% | 3.0 | 26% | 41% | 21% | +21 | 20% | 28% | 29% |
| Budding Expeditioner | 92% | 1.3 | 21% | 3.6 | 65% | 30% | 28% | +2 | 38% | 27% | 29% |
| Professor's Research | 81% | 1.3 | 95% | 2.1 | 5% | 31% | 21% | +10 | 41% | 27% | 29% |
| Copycat | 66% | 1.9 | 88% | 2.6 | 6% | 29% | 27% | +2 | 22% | 27% | 29% |
| Lyra | 70% | 1.9 | 32% | 3.9 | 33% | 46% | 23% | +23 | 22% | 24% | 29% |

## Biggest threats

Opponent Pokémon and effects that knocked out our Pokémon most (all games):

| Opponent deck | Source | KOs on us | Damage to us |
|---|---|---|---|
| Hoopa ex Mega Absol ex | Hoopa ex | 183 | 31540 |
| Mega Charizard Y ex Entei ex | Entei ex | 166 | 31160 |
| Suicune ex Baxcalibur | Suicune ex | 157 | 41050 |
| Mega Altaria ex Espeon | Mega Altaria ex | 144 | 26260 |
| Suicune ex Baxcalibur | Baxcalibur | 102 | 21420 |
| Mega Charizard Y ex Entei ex | Charizard | 82 | 10310 |
| Mega Altaria ex Espeon | between turns (status, Bad Dreams-type effects) | 77 | 14060 |
| Hoopa ex Mega Absol ex | Mega Absol ex | 69 | 13410 |
| Mega Charizard Y ex Entei ex | Mega Charizard Y ex | 61 | 8300 |
| Hoopa ex Mega Absol ex | between turns (status, Bad Dreams-type effects) | 60 | 6590 |


## Pilot check

The same deck, piloted by the plain bot (as in the rest of this report) and by its game plan (`reuniclus-mew-bank.plan.json`). Opponents use the plain bot in both runs. A large gap means the plain bot misplays this deck; read replays to check which pilot plays it the way a person would.

| Tier | Opponent | Plain pilot | Plan pilot | Δ pts | Reuniclus never attacked (plain) | (plan) |
|---|---|---|---|---|---|---|
| 1 | Hoopa ex Mega Absol ex | 21% | 24% | +4 | 81% | 74% |
| 1 | Mega Altaria ex Espeon | 36% | 38% | +1 | 71% | 72% |
| 1 | Mega Charizard Y ex Entei ex | 25% | 30% | +5 | 78% | 74% |
| 1 | Suicune ex Baxcalibur | 31% | 42% | +12 | 67% | 74% |
|  | **All (weighted)** | **27%** | **33%** | **+5** |  |  |

**Verdict:** gap +5.4 pts (±4.7 at 95%): the plan pilot does better beyond noise: the plain bot is likely underrating this deck.

