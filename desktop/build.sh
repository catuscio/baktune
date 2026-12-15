#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.cargo/bin:$PATH"
npm run build
uv run --project .. --locked --extra mcp python prepare.py
cd src-tauri
cargo build --release --locked "$@"
