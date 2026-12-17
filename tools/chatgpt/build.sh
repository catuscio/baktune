#!/bin/bash
# Produce a local prototype. Never upload or register a plugin in this script.
set -euo pipefail
cd "$(dirname "$0")/../.."
test "$(uname -m)" = arm64
export PATH="$HOME/.cargo/bin:$PATH"
export RUSTFLAGS="${RUSTFLAGS:-} --remap-path-prefix=$HOME=/build"
cargo build --manifest-path desktop/src-tauri/Cargo.toml --release --locked --example baktune-demo
binary="${CARGO_TARGET_DIR:-desktop/src-tauri/target}/release/examples/baktune-demo"
lipo "$binary" -verify_arch arm64
out="$(mktemp -d "$PWD/../BakTune-plugin.XXXXXXXX")"
dir="$out/baktune-demo"
mkdir -p "$dir/bin" "$dir/skills/baktune-demo"
cp tools/chatgpt/{plugin,mcp}.json "$dir/"
cp scripts/paper_v1.json "$dir/bin/"
cp tools/chatgpt/skills/baktune-demo/SKILL.md "$dir/skills/baktune-demo/"
cp "$binary" "$dir/bin/BakTuneDemo"
codesign --force --sign - "$dir/bin/BakTuneDemo"
codesign --verify --strict "$dir/bin/BakTuneDemo"
cd "$dir"
zip -q -X "$out/baktune-demo.zip" plugin.json mcp.json skills/baktune-demo/SKILL.md bin/{BakTuneDemo,paper_v1.json}
cd "$out"
shasum -a 256 baktune-demo.zip > SHA256SUMS
echo "$out"
