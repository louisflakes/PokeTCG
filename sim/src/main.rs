//! pocketlab: playtest a deck against opponents with plan-guided bots and record gameplay metrics.

mod metrics;
mod plan;

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::AtomicUsize;
use std::sync::Arc;

use clap::{Parser, ValueEnum};
use deckgym::players::{baseline_value_function, ExpectiMiniMaxPlayer, Player};
use deckgym::replay::ReplayRecorder;
use deckgym::{Deck, Simulation};
use serde::Serialize;

use metrics::{GameRecord, MetricsCollector};
use plan::{load_plan, CompiledPlan, Plan};

#[derive(Debug, Clone, Copy, ValueEnum, Serialize)]
enum Bot {
    /// Search bot guided by the deck's game plan.
    Plan,
    /// deckgym's plain search bot (no plan).
    Base,
}

#[derive(Parser)]
#[command(about = "Playtest a deck against opponents and record gameplay metrics")]
struct Args {
    /// Deck file to test (player 0).
    #[arg(long)]
    deck: PathBuf,
    /// Opponent deck file, or a folder of them.
    #[arg(long)]
    opponents: PathBuf,
    /// Games per matchup.
    #[arg(short = 'n', long, default_value_t = 200)]
    games: u32,
    /// Bot for the tested deck.
    #[arg(long, value_enum, default_value_t = Bot::Plan)]
    bot: Bot,
    /// Bot for the opponents.
    #[arg(long, value_enum, default_value_t = Bot::Plan)]
    opp_bot: Bot,
    /// Search depth (moves looked ahead within a turn).
    #[arg(long, default_value_t = 3)]
    depth: usize,
    /// Multiply every plan's bonus strength (for tuning; 1 = as written).
    #[arg(long, default_value_t = 1.0)]
    plan_scale: f64,
    /// Write JSON results here.
    #[arg(long)]
    out: PathBuf,
    /// Save full replays of a few games per matchup here.
    #[arg(long)]
    replay_dir: Option<PathBuf>,
    #[arg(long, default_value_t = 2)]
    replay_sample: usize,
}

#[derive(Serialize)]
struct Side {
    file: String,
    bot: Bot,
    plan: Plan,
}

#[derive(Serialize)]
struct Matchup {
    opponent: Side,
    games: Vec<GameRecord>,
}

#[derive(Serialize)]
struct Output {
    deck: Side,
    depth: usize,
    games_per_matchup: u32,
    matchups: Vec<Matchup>,
}

fn load(path: &Path, plan_scale: f64) -> (Deck, Plan) {
    let deck = Deck::from_file(path.to_str().unwrap())
        .unwrap_or_else(|e| panic!("Cannot read deck {}: {e}", path.display()));
    let mut plan = load_plan(path, &deck);
    plan.scale *= plan_scale;
    (deck, plan)
}

fn make_player(deck: Deck, plan: Arc<CompiledPlan>, bot: Bot, depth: usize) -> Box<dyn Player> {
    let value_function: Box<dyn Fn(&deckgym::State, usize) -> f64> = match bot {
        Bot::Plan => Box::new(move |s, me| baseline_value_function(s, me) + plan.bonus(s, me)),
        Bot::Base => Box::new(baseline_value_function),
    };
    Box::new(ExpectiMiniMaxPlayer {
        deck,
        max_depth: depth,
        write_debug_trees: false,
        value_function,
    })
}

fn deck_files(path: &Path) -> Vec<PathBuf> {
    if path.is_dir() {
        let mut v: Vec<PathBuf> = fs::read_dir(path)
            .unwrap()
            .filter_map(|e| e.ok().map(|e| e.path()))
            .filter(|p| p.extension().is_some_and(|x| x == "txt"))
            .collect();
        v.sort();
        v
    } else {
        vec![path.to_path_buf()]
    }
}

fn main() {
    let args = Args::parse();
    let (deck_a, plan_a) = load(&args.deck, args.plan_scale);
    let compiled_a = Arc::new(CompiledPlan::new(plan_a.clone(), &deck_a));

    let mut matchups = vec![];
    for opp_path in deck_files(&args.opponents) {
        let (deck_b, plan_b) = load(&opp_path, args.plan_scale);
        let compiled_b = Arc::new(CompiledPlan::new(plan_b.clone(), &deck_b));
        let (pa, pb, bot_a, bot_b, depth) =
            (compiled_a.clone(), compiled_b.clone(), args.bot, args.opp_bot, args.depth);
        let mut sim = Simulation::new_with_player_factory(
            deck_a.clone(),
            deck_b,
            move |da, db| {
                vec![
                    make_player(da, pa.clone(), bot_a, depth),
                    make_player(db, pb.clone(), bot_b, depth),
                ]
            },
            args.games,
            None,
            true,
            None,
        )
        .expect("simulation setup")
        .register::<MetricsCollector>();
        if let Some(dir) = &args.replay_dir {
            let stem = opp_path.file_stem().unwrap().to_string_lossy().to_string();
            let dir = dir.join(stem);
            fs::create_dir_all(&dir).unwrap();
            let counter = Arc::new(AtomicUsize::new(0));
            let sample = args.replay_sample;
            sim = sim.register_with_closure(move || {
                Box::new(ReplayRecorder::new(dir.clone(), counter.clone(), Some(sample)))
            });
        }
        sim.run();
        let games = sim
            .get_event_handler::<MetricsCollector>()
            .map(|m| m.games.clone())
            .unwrap_or_default();
        let wins = games.iter().filter(|g| g.winner == Some(0)).count();
        eprintln!(
            "{:<45} {:>5.1}%  ({} games)",
            opp_path.file_stem().unwrap().to_string_lossy(),
            100.0 * wins as f64 / games.len().max(1) as f64,
            games.len()
        );
        matchups.push(Matchup {
            opponent: Side {
                file: opp_path.display().to_string(),
                bot: args.opp_bot,
                plan: plan_b,
            },
            games,
        });
    }

    let out = Output {
        deck: Side {
            file: args.deck.display().to_string(),
            bot: args.bot,
            plan: plan_a,
        },
        depth: args.depth,
        games_per_matchup: args.games,
        matchups,
    };
    if let Some(parent) = args.out.parent() {
        fs::create_dir_all(parent).unwrap();
    }
    fs::write(&args.out, serde_json::to_string(&out).unwrap()).unwrap();
}
