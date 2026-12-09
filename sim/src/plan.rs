//! Deck game plans: what a deck is trying to do, in a form the bot's evaluation can use.
//!
//! A plan lives next to its deck file (`foo.txt` -> `foo.plan.json`). A deck without one gets an
//! automatic plan: its hardest-hitting fully evolved Pokémon become the attackers.

use std::cmp::Reverse;
use std::collections::HashMap;
use std::fs;
use std::path::Path;

use deckgym::models::{Card, EnergyType, PlayedCard};
use deckgym::{Deck, State};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Weighted {
    pub name: String,
    #[serde(default = "one")]
    pub weight: f64,
}

fn one() -> f64 {
    1.0
}
fn default_bench() -> usize {
    3
}

/// The plan as written in a `.plan.json` file.
#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct Plan {
    /// One or two sentences: how the deck wins. Shown in reports.
    #[serde(default)]
    pub summary: String,
    /// Pokémon worth investing energy and evolutions in, by importance. Pre-evolutions of an
    /// attacker are part of its line automatically.
    #[serde(default)]
    pub attackers: Vec<Weighted>,
    /// Pokémon that should hold the Active spot while attackers are still building.
    #[serde(default)]
    pub front: Vec<String>,
    /// Pokémon the deck wants on the board early (support, ability users, bench count).
    #[serde(default)]
    pub setup: Vec<String>,
    /// How many benched Pokémon the deck wants.
    #[serde(default = "default_bench")]
    pub bench_target: usize,
    /// Multiplier on every plan bonus. 0 turns the plan off (plain e3 bot).
    #[serde(default = "one")]
    pub scale: f64,
    /// Penalize ending the turn with a Pokémon ex Active that the opponent can knock out next
    /// turn, so the bot retreats it or bounces it (e.g. Budding Expeditioner on Mew ex).
    #[serde(default = "yes")]
    pub protect_ex: bool,
    /// Set by the loader: true when generated automatically.
    #[serde(default)]
    pub auto: bool,
}

fn yes() -> bool {
    true
}

/// Bonus weights, in the units of deckgym's baseline value function (1 prize point = 10,000;
/// an active Pokémon able to use its best attack = 500).
const ENERGY_W: f64 = 1500.0; // full energy for the main attack on an attacker line
const EVOLVED_W: f64 = 350.0; // attacker in its final form
const PRESENCE_W: f64 = 150.0; // attacker line on the board
const SETUP_W: f64 = 120.0; // each setup Pokémon on the board
const FRONT_W: f64 = 300.0; // a front Pokémon is Active while an attacker builds on the bench
const BENCH_W: f64 = 60.0; // per benched Pokémon, up to bench_target
const RISK_W: f64 = 6000.0; // per prize point of an ex left Active that can be knocked out next turn

/// Prize points the opponent gets for knocking out this Pokémon.
pub fn ko_points(pc: &PlayedCard) -> u8 {
    let name = pc.get_name();
    if name.starts_with("Mega ") {
        3
    } else if name.ends_with(" ex") {
        2
    } else {
        1
    }
}

/// Highest damage the opponent's Active, and separately their Bench, could deal to `target`
/// next turn: attacks at most one energy short (one attach per turn), base damage plus +20 for
/// weakness. Damage modifiers in attack text and tools like Eviolite are ignored.
pub fn threat_damage(state: &State, me: usize, target: &PlayedCard) -> (u32, u32) {
    let weakness = match &target.card {
        Card::Pokemon(p) => p.weakness,
        Card::Trainer(_) => None,
    };
    let (mut active, mut bench) = (0, 0);
    for (pos, slot) in state.in_play_pokemon[1 - me].iter().enumerate() {
        let Some(pc) = slot else { continue };
        let Card::Pokemon(p) = &pc.card else { continue };
        for atk in &p.attacks {
            if atk.fixed_damage == 0 || missing_energy(&pc.attached_energy, &atk.energy_required) > 1 {
                continue;
            }
            let dmg = atk.fixed_damage + if weakness == Some(p.energy_type) { 20 } else { 0 };
            if pos == 0 {
                active = active.max(dmg);
            } else {
                bench = bench.max(dmg);
            }
        }
    }
    (active, bench)
}

#[derive(Debug, Clone)]
struct Line {
    weight: f64,
    final_name: String,
    /// Energy cost of the final form's main (highest damage) attack.
    cost: Vec<EnergyType>,
}

/// A plan resolved against a deck, ready for fast evaluation.
#[derive(Debug, Clone)]
pub struct CompiledPlan {
    pub plan: Plan,
    lines: HashMap<String, Line>,
    front: Vec<String>,
    setup: Vec<String>,
}

/// Energy still missing for `cost`, given what is attached (same rule as the engine:
/// typed energy first, then Colorless from what is left).
pub fn missing_energy(attached: &[EnergyType], cost: &[EnergyType]) -> usize {
    let mut pool: Vec<EnergyType> = attached.to_vec();
    let mut missing = 0;
    for e in cost.iter().filter(|e| **e != EnergyType::Colorless) {
        if let Some(i) = pool.iter().position(|x| x == e) {
            pool.remove(i);
        } else {
            missing += 1;
        }
    }
    let colorless = cost.iter().filter(|e| **e == EnergyType::Colorless).count();
    missing + colorless.saturating_sub(pool.len())
}

fn main_attack_cost(card: &Card) -> Vec<EnergyType> {
    match card {
        Card::Pokemon(p) => p
            .attacks
            .iter()
            .max_by_key(|a| (a.fixed_damage, a.energy_required.len()))
            .map(|a| a.energy_required.clone())
            .unwrap_or_default(),
        Card::Trainer(_) => vec![],
    }
}

fn main_attack_damage(card: &Card) -> u32 {
    match card {
        Card::Pokemon(p) => p.attacks.iter().map(|a| a.fixed_damage).max().unwrap_or(0),
        Card::Trainer(_) => 0,
    }
}

fn evolves_from(card: &Card) -> Option<String> {
    match card {
        Card::Pokemon(p) => p.evolves_from.clone(),
        Card::Trainer(_) => None,
    }
}

fn unique_pokemon(deck: &Deck) -> Vec<Card> {
    let mut seen = Vec::<String>::new();
    let mut out = vec![];
    for c in &deck.cards {
        if matches!(c, Card::Pokemon(_)) && !seen.contains(&c.get_name()) {
            seen.push(c.get_name());
            out.push(c.clone());
        }
    }
    out
}

/// Automatic plan: up to two hardest-hitting Pokémon that nothing in the deck evolves into.
pub fn auto_plan(deck: &Deck) -> Plan {
    let pokemon = unique_pokemon(deck);
    let evolved_from: Vec<String> = pokemon.iter().filter_map(evolves_from).collect();
    let mut finals: Vec<&Card> = pokemon
        .iter()
        .filter(|c| !evolved_from.contains(&c.get_name()))
        .collect();
    finals.sort_by_key(|c| Reverse(main_attack_damage(c)));
    let attackers = finals
        .iter()
        .take(2)
        .enumerate()
        .map(|(i, c)| Weighted {
            name: c.get_name(),
            weight: if i == 0 { 1.0 } else { 0.5 },
        })
        .collect();
    Plan {
        summary: "Automatic plan: power up the hardest-hitting fully evolved Pokémon.".into(),
        attackers,
        front: vec![],
        setup: vec![],
        bench_target: 3,
        scale: 1.0,
        protect_ex: true,
        auto: true,
    }
}

/// Load `<deck>.plan.json` if it exists, else build the automatic plan.
pub fn load_plan(deck_path: &Path, deck: &Deck) -> Plan {
    let plan_path = deck_path.with_extension("plan.json");
    match fs::read_to_string(&plan_path) {
        Ok(text) => serde_json::from_str(&text)
            .unwrap_or_else(|e| panic!("Invalid plan {}: {e}", plan_path.display())),
        Err(_) => auto_plan(deck),
    }
}

impl CompiledPlan {
    pub fn new(plan: Plan, deck: &Deck) -> Self {
        let pokemon = unique_pokemon(deck);
        let by_name: HashMap<String, Card> =
            pokemon.iter().map(|c| (c.get_name(), c.clone())).collect();
        let mut lines = HashMap::new();
        for a in &plan.attackers {
            let Some(final_card) = by_name.get(&a.name) else {
                eprintln!("warning: plan attacker '{}' is not in the deck", a.name);
                continue;
            };
            let line = Line {
                weight: a.weight,
                final_name: a.name.clone(),
                cost: main_attack_cost(final_card),
            };
            // Walk down the evolution chain: every pre-evolution belongs to this line.
            let mut name = Some(a.name.clone());
            while let Some(n) = name {
                let entry = lines.entry(n.clone()).or_insert_with(|| line.clone());
                if entry.weight < line.weight {
                    *entry = line.clone();
                }
                name = by_name.get(&n).and_then(evolves_from);
            }
        }
        CompiledPlan {
            front: plan.front.clone(),
            setup: plan.setup.clone(),
            lines,
            plan,
        }
    }

    fn line_online(&self, pc: &PlayedCard) -> bool {
        let name = pc.get_name();
        match self.lines.get(&name) {
            Some(l) => name == l.final_name && missing_energy(&pc.attached_energy, &l.cost) == 0,
            None => false,
        }
    }

    /// Plan bonus for `me` in `state`, added to deckgym's baseline evaluation.
    pub fn bonus(&self, state: &State, me: usize) -> f64 {
        if self.plan.scale == 0.0 {
            return 0.0;
        }
        let mut b = 0.0;
        let mut setup_seen: Vec<&str> = vec![];
        let mut bench = 0usize;
        let mut attacker_building_on_bench = false;
        for (pos, slot) in state.in_play_pokemon[me].iter().enumerate() {
            let Some(pc) = slot else { continue };
            let name = pc.get_name();
            if pos > 0 {
                bench += 1;
            }
            if let Some(line) = self.lines.get(&name) {
                let total = line.cost.len().max(1) as f64;
                let have = total - missing_energy(&pc.attached_energy, &line.cost) as f64;
                b += line.weight * (ENERGY_W * have / total + PRESENCE_W);
                if name == line.final_name {
                    b += line.weight * EVOLVED_W;
                }
                if pos > 0 && !self.line_online(pc) {
                    attacker_building_on_bench = true;
                }
            }
            if let Some(s) = self.setup.iter().find(|s| **s == name) {
                if !setup_seen.contains(&s.as_str()) {
                    setup_seen.push(s);
                    b += SETUP_W;
                }
            }
        }
        b += BENCH_W * bench.min(self.plan.bench_target) as f64;
        if attacker_building_on_bench {
            if let Some(active) = &state.in_play_pokemon[me][0] {
                if self.front.contains(&active.get_name()) {
                    b += FRONT_W;
                }
            }
        }
        b * self.plan.scale - self.risk_penalty(state, me)
    }

    /// Expected prize points lost to Pokémon ex the opponent can knock out next turn, in
    /// value-function units. Our Active counts fully if their Active can do it, half if only their
    /// Bench can. A damaged ex on our Bench counts 35%, since it can be pulled up (Cyrus) or sniped.
    pub fn risk_penalty(&self, state: &State, me: usize) -> f64 {
        if !self.plan.protect_ex || state.winner.is_some() {
            return 0.0;
        }
        let mut lost = 0.0;
        for (pos, slot) in state.in_play_pokemon[me].iter().enumerate() {
            let Some(pc) = slot else { continue };
            let points = ko_points(pc);
            if points < 2 {
                continue;
            }
            let hp = pc.get_remaining_hp();
            let (from_active, from_bench) = threat_damage(state, me, pc);
            let p = if pos == 0 {
                if from_active >= hp {
                    1.0
                } else if from_bench >= hp {
                    0.5
                } else {
                    0.0
                }
            } else if pc.public_details().damage > 0 && from_active.max(from_bench) >= hp {
                0.35
            } else {
                0.0
            };
            lost += points as f64 * p;
        }
        RISK_W * lost
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use deckgym::players::baseline_value_function;

    fn card(line: &str) -> Card {
        Deck::from_string(line).unwrap().cards[0].clone()
    }

    /// Prints how the bot scores putting the turn's energy on the Active Darkrai vs on the
    /// benched Swablu (Mega Altaria ex line). Run: cargo test --release explain -- --nocapture
    #[test]
    fn explain_energy_choice() {
        let deck_text = std::fs::read_to_string("../decks/meta/mega-altaria-ex-espeon.txt").unwrap();
        let deck = Deck::from_string(&deck_text).unwrap();
        let plan: Plan = serde_json::from_str(
            &std::fs::read_to_string("../decks/meta/mega-altaria-ex-espeon.plan.json").unwrap(),
        )
        .unwrap();
        let cp = CompiledPlan::new(plan, &deck);
        let (darkrai, swablu) = (card("1 Darkrai B2b 40"), card("1 Swablu B1 196"));
        let (entei, charmander) = (card("1 Entei ex A4a 10"), card("1 Charmander B2b 7"));
        for (label, d_e, s_e) in [
            ("energy on Darkrai", vec![EnergyType::Psychic], vec![EnergyType::Psychic]),
            ("energy on Swablu", vec![], vec![EnergyType::Psychic, EnergyType::Psychic]),
        ] {
            let mut state = State::new(&deck, &deck);
            let mut d = PlayedCard::from_card(&darkrai);
            d.attached_energy = d_e;
            let mut s = PlayedCard::from_card(&swablu);
            s.attached_energy = s_e;
            let mut e = PlayedCard::from_card(&entei);
            e.attached_energy = vec![EnergyType::Fire, EnergyType::Fire];
            state.set_board(vec![d, s], vec![e, PlayedCard::from_card(&charmander)]);
            let base = baseline_value_function(&state, 0);
            let bonus = cp.bonus(&state, 0);
            println!("{label:<20} baseline {base:>10.1}  plan bonus {bonus:>7.1}  total {:>10.1}", base + bonus);
        }
    }
}
