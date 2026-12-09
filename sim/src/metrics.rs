//! Per-game gameplay metrics, collected by watching every action the engine applies.
//!
//! Effects of an action are measured by comparing the state before it with the state before the
//! next action (or the final state): damage, Knock Outs, energy lost, points. Damage is credited
//! to the attacking Pokémon when the action is an attack, otherwise to the effect that caused it.

use std::any::Any;
use std::collections::BTreeMap;

use deckgym::actions::{Action, SimpleAction};
use deckgym::models::{Card, PlayedCard, TrainerType};
use deckgym::simulation_event_handler::SimulationEventHandler;
use deckgym::state::GameOutcome;
use deckgym::State;
use serde::Serialize;
use uuid::Uuid;

#[derive(Debug, Clone, Default, Serialize)]
pub struct CardStat {
    /// Global turn the card was first in hand (0 = opening hand).
    pub seen_turn: Option<u8>,
    /// Global turn the card was first played (placed, evolved onto, or used).
    pub played_turn: Option<u8>,
    pub times_played: u32,
    /// Copies still in hand when the game ended.
    pub in_hand_at_end: u32,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct PokemonStat {
    pub in_play_turn: Option<u8>,
    pub first_attack_turn: Option<u8>,
    pub attacks: u32,
    pub damage_dealt: u32,
    pub kos: u32,
    pub knocked_out: u32,
    pub energy_lost_on_ko: u32,
    /// Times it was Active at the start of its owner's turn.
    pub active_turns: u32,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct PlayerStats {
    pub cards: BTreeMap<String, CardStat>,
    pub pokemon: BTreeMap<String, PokemonStat>,
    /// "Pokémon / Attack" -> uses.
    pub attacks_used: BTreeMap<String, u32>,
    pub abilities_used: BTreeMap<String, u32>,
    /// Opponent's sources of damage to this player: Pokémon name, "status", or an effect.
    pub damage_taken_from: BTreeMap<String, u32>,
    pub kos_taken_from: BTreeMap<String, u32>,
    pub damage_dealt: u32,
    pub damage_taken: u32,
    pub self_damage: u32,
    pub energy_attached: u32,
    pub energy_lost_on_ko: u32,
    pub energy_on_board_end: u32,
    pub own_turns: u32,
    pub attack_turns: u32,
    /// Turns where a damaging attack was available but the player didn't attack.
    pub missed_attack_turns: u32,
    /// Turns where no attack was possible at any point.
    pub no_attack_turns: u32,
    pub supporters_played: u32,
    pub items_played: u32,
    pub tools_played: u32,
    pub stadiums_played: u32,
    pub retreats: u32,
    pub hand_size_sum: u32,
    pub max_bench: u8,
    pub first_attack_turn: Option<u8>,
    pub first_damage_turn: Option<u8>,
    pub first_ko_turn: Option<u8>,
    pub points_by_turn: Vec<(u8, u8)>,
}

#[derive(Debug, Clone, Serialize)]
pub struct GameRecord {
    /// 0 or 1; None for a tie.
    pub winner: Option<usize>,
    pub turns: u8,
    pub first_player: usize,
    pub points: [u8; 2],
    /// "points", "no_pokemon" (loser had no Pokémon left), "tie" or "other".
    pub end: String,
    pub players: [PlayerStats; 2],
}

#[derive(Default)]
struct TurnFlags {
    turn: u8,
    player: usize,
    attacked: bool,
    damaging_attack_available: bool,
    any_attack_available: bool,
}

#[derive(Default)]
struct Tracker {
    prev: Option<(State, Action)>,
    first_player: Option<usize>,
    players: [PlayerStats; 2],
    turn: Option<TurnFlags>,
}

#[derive(Default)]
pub struct MetricsCollector {
    pub games: Vec<GameRecord>,
    current: Option<Tracker>,
}

fn in_play(state: &State, p: usize) -> Vec<&PlayedCard> {
    state.in_play_pokemon[p].iter().flatten().collect()
}

fn is_evolution_of(after: &PlayedCard, before: &PlayedCard) -> bool {
    after
        .cards_behind
        .iter()
        .any(|c| c.get_id() == before.card.get_id())
}

fn trainer_type(card: &Card) -> Option<TrainerType> {
    match card {
        Card::Trainer(t) => Some(t.trainer_card_type.clone()),
        Card::Pokemon(_) => None,
    }
}

impl Tracker {
    fn close_turn(&mut self) {
        let Some(t) = self.turn.take() else { return };
        if t.turn == 0 {
            return;
        }
        let s = &mut self.players[t.player];
        s.own_turns += 1;
        if t.attacked {
            s.attack_turns += 1;
        } else if t.damaging_attack_available {
            s.missed_attack_turns += 1;
        } else if !t.any_attack_available {
            s.no_attack_turns += 1;
        }
    }

    fn start_turn(&mut self, state: &State) {
        let p = state.current_player;
        self.turn = Some(TurnFlags {
            turn: state.turn_count,
            player: p,
            ..Default::default()
        });
        if state.turn_count == 0 {
            return;
        }
        if self.first_player.is_none() {
            self.first_player = Some(p);
        }
        let s = &mut self.players[p];
        s.hand_size_sum += state.hands[p].len() as u32;
        if let Some(active) = &state.in_play_pokemon[p][0] {
            s.pokemon.entry(active.get_name()).or_default().active_turns += 1;
        }
    }

    fn observe(&mut self, state: &State) {
        let turn = state.turn_count;
        for p in 0..2 {
            let s = &mut self.players[p];
            for c in &state.hands[p] {
                s.cards.entry(c.get_name()).or_default().seen_turn.get_or_insert(turn);
            }
            let board = in_play(state, p);
            s.max_bench = s.max_bench.max(board.len().saturating_sub(1) as u8);
            for pc in board {
                s.pokemon.entry(pc.get_name()).or_default().in_play_turn.get_or_insert(turn);
            }
        }
    }

    /// Credit the effects of `action` (taken in `before`) by comparing with `after`.
    fn credit(&mut self, before: &State, action: &Action, after: &State) {
        let turn = before.turn_count;
        for q in 0..2 {
            let owner = 1 - q;
            let b = in_play(before, q);
            let a = in_play(after, q);
            let mut used = vec![false; a.len()];
            let mut damage = 0u32;
            let mut kos: Vec<&PlayedCard> = vec![];
            for bp in &b {
                let same = (0..a.len()).find(|&i| !used[i] && a[i].card.get_id() == bp.card.get_id());
                let evolved = || (0..a.len()).find(|&i| !used[i] && is_evolution_of(a[i], bp));
                if let Some(i) = same {
                    used[i] = true;
                    damage += bp.get_remaining_hp().saturating_sub(a[i].get_remaining_hp());
                } else if let Some(i) = evolved() {
                    used[i] = true;
                } else {
                    // Left play: a Knock Out if the opponent scored on this action.
                    if after.points[owner] > before.points[owner] || after.winner.is_some() {
                        damage += bp.get_remaining_hp();
                        kos.push(bp);
                    }
                }
            }
            if damage == 0 && kos.is_empty() {
                continue;
            }
            // Who caused it?
            let source = match &action.action {
                SimpleAction::Attack(_) if action.actor == owner => before.in_play_pokemon[owner][0]
                    .as_ref()
                    .map(|p| p.get_name()),
                SimpleAction::ApplyDamage { attacking_ref, .. } if attacking_ref.0 == owner => before
                    .in_play_pokemon[owner][attacking_ref.1]
                    .as_ref()
                    .map(|p| p.get_name()),
                SimpleAction::UseAbility { in_play_idx } if action.actor == owner => before
                    .in_play_pokemon[owner][*in_play_idx]
                    .as_ref()
                    .map(|p| format!("{} (ability)", p.get_name())),
                SimpleAction::EndTurn => Some("between turns (status, Bad Dreams-type effects)".to_string()),
                _ if action.actor == q => None, // self-inflicted (recoil, own effects)
                other => Some(format!("effect: {}", action_kind(other))),
            };
            match source {
                None => self.players[q].self_damage += damage,
                Some(src) => {
                    let os = &mut self.players[owner];
                    os.damage_dealt += damage;
                    os.first_damage_turn.get_or_insert(turn);
                    if let Some(ps) = os.pokemon.get_mut(&src) {
                        ps.damage_dealt += damage;
                        ps.kos += kos.len() as u32;
                    }
                    if !kos.is_empty() {
                        os.first_ko_turn.get_or_insert(turn);
                    }
                    let qs = &mut self.players[q];
                    qs.damage_taken += damage;
                    *qs.damage_taken_from.entry(src.clone()).or_default() += damage;
                    if !kos.is_empty() {
                        *qs.kos_taken_from.entry(src).or_default() += kos.len() as u32;
                    }
                }
            }
            let qs = &mut self.players[q];
            for v in kos {
                let lost = v.attached_energy.len() as u32;
                qs.energy_lost_on_ko += lost;
                let vs = qs.pokemon.entry(v.get_name()).or_default();
                vs.knocked_out += 1;
                vs.energy_lost_on_ko += lost;
            }
        }
        for p in 0..2 {
            if after.points[p] != before.points[p] {
                self.players[p].points_by_turn.push((turn, after.points[p]));
            }
        }
    }

    fn record_action(&mut self, state: &State, actor: usize, playable: &[Action], action: &Action) {
        let turn = state.turn_count;
        if actor == state.current_player {
            if let Some(t) = self.turn.as_mut() {
                for a in playable {
                    if let SimpleAction::Attack(atk) = &a.action {
                        t.any_attack_available = true;
                        if atk.fixed_damage > 0 {
                            t.damaging_attack_available = true;
                        }
                    }
                }
            }
        }
        let s = &mut self.players[actor];
        let played = |s: &mut PlayerStats, card: &Card| {
            let cs = s.cards.entry(card.get_name()).or_default();
            cs.times_played += 1;
            cs.played_turn.get_or_insert(turn);
        };
        match &action.action {
            SimpleAction::Play { trainer_card } => {
                let card = Card::Trainer(trainer_card.clone());
                played(s, &card);
                match trainer_card.trainer_card_type {
                    TrainerType::Supporter => s.supporters_played += 1,
                    TrainerType::Item | TrainerType::Fossil => s.items_played += 1,
                    TrainerType::Tool => s.tools_played += 1,
                    TrainerType::Stadium => s.stadiums_played += 1,
                }
            }
            SimpleAction::Place(card, _) => {
                if trainer_type(card).is_none() {
                    played(s, card);
                }
            }
            SimpleAction::Evolve { evolution, .. } => played(s, evolution),
            SimpleAction::Attack(atk) => {
                if let Some(active) = &state.in_play_pokemon[actor][0] {
                    let name = active.get_name();
                    let ps = s.pokemon.entry(name.clone()).or_default();
                    ps.attacks += 1;
                    ps.first_attack_turn.get_or_insert(turn);
                    *s.attacks_used.entry(format!("{name} / {}", atk.title)).or_default() += 1;
                }
                s.first_attack_turn.get_or_insert(turn);
                if let Some(t) = self.turn.as_mut() {
                    t.attacked = true;
                }
            }
            SimpleAction::Attach { attachments, .. } => {
                s.energy_attached += attachments.iter().map(|(n, _, _)| *n).sum::<u32>();
            }
            SimpleAction::Retreat(_) => s.retreats += 1,
            SimpleAction::UseAbility { in_play_idx } => {
                if let Some(pc) = &state.in_play_pokemon[actor][*in_play_idx] {
                    *s.abilities_used.entry(pc.get_name()).or_default() += 1;
                }
            }
            _ => {}
        }
    }

    fn finish(mut self, state: &State, outcome: Option<GameOutcome>) -> GameRecord {
        if let Some((before, action)) = self.prev.take() {
            self.credit(&before, &action, state);
        }
        self.close_turn();
        for p in 0..2 {
            let s = &mut self.players[p];
            for c in &state.hands[p] {
                s.cards.entry(c.get_name()).or_default().in_hand_at_end += 1;
            }
            s.energy_on_board_end = in_play(state, p)
                .iter()
                .map(|pc| pc.attached_energy.len() as u32)
                .sum();
        }
        let winner = match outcome {
            Some(GameOutcome::Win(w)) => Some(w),
            _ => None,
        };
        let end = match winner {
            None => "tie".to_string(),
            Some(w) if state.points[w] >= 3 => "points".to_string(),
            Some(w) if in_play(state, 1 - w).is_empty() => "no_pokemon".to_string(),
            Some(_) => "other".to_string(),
        };
        GameRecord {
            winner,
            turns: state.turn_count,
            first_player: self.first_player.unwrap_or(0),
            points: state.points,
            end,
            players: self.players,
        }
    }
}

fn action_kind(a: &SimpleAction) -> String {
    let dbg = format!("{a:?}");
    dbg.split(|c: char| !c.is_alphanumeric()).next().unwrap_or("?").to_string()
}

impl SimulationEventHandler for MetricsCollector {
    fn merge(&mut self, other: &dyn SimulationEventHandler) {
        let other: &dyn Any = other;
        if let Some(o) = other.downcast_ref::<MetricsCollector>() {
            self.games.extend(o.games.iter().cloned());
        }
    }

    fn on_game_start(&mut self, _game_id: Uuid) {
        self.current = Some(Tracker::default());
    }

    fn on_action(
        &mut self,
        _game_id: Uuid,
        state: &State,
        actor: usize,
        playable: &[Action],
        action: &Action,
    ) {
        let Some(t) = self.current.as_mut() else { return };
        if let Some((before, prev_action)) = t.prev.take() {
            t.credit(&before, &prev_action, state);
        }
        let new_turn = match &t.turn {
            None => true,
            Some(f) => f.turn != state.turn_count,
        };
        if new_turn {
            t.close_turn();
            t.start_turn(state);
        }
        t.observe(state);
        t.record_action(state, actor, playable, action);
        t.prev = Some((state.clone(), action.clone()));
    }

    fn on_game_end(&mut self, _game_id: Uuid, state: State, outcome: Option<GameOutcome>) {
        if let Some(t) = self.current.take() {
            self.games.push(t.finish(&state, outcome));
        }
    }
}
