#!/usr/bin/env bash
# Download and build the deckgym-core battle simulator (AGPL-3.0) into vendor/.
# It is kept out of git; run this once per fresh checkout.
set -euo pipefail
COMMIT=8dc60b00468552c246d3a0cc64c34cc81e94875a   # same pin as scripts/build_cards.py
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$ROOT/vendor/deckgym-core"

if [ ! -d "$DIR/.git" ]; then
  git clone --filter=blob:none https://github.com/bcollazo/deckgym-core "$DIR"
fi
git -C "$DIR" fetch --depth 1 origin "$COMMIT"
git -C "$DIR" checkout -q "$COMMIT"
cargo build --release --manifest-path "$DIR/Cargo.toml"
echo "Engine built: $DIR/target/release/deckgym"
cargo build --release --manifest-path "$ROOT/sim/Cargo.toml"
echo "Playtester built: $ROOT/sim/target/release/pocketlab"
