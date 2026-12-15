#!/bin/bash
# Produce a local prototype. Never upload or register a plugin in this script.
set -euo pipefail
cd "$(dirname "$0")/../.."
test "$(uname -m)" = arm64
out="$(mktemp -d "$PWD/../BakTune-plugin.XXXXXXXX")"
dir="$out/baktune-demo"
mkdir -p "$dir/bin"
cp tools/chatgpt/{plugin,mcp}.json "$dir/"
cp scripts/paper_v1.json "$dir/bin/"
ditto tools/chatgpt/skills "$dir/skills"
xcrun swiftc -Osize -target arm64-apple-macos13 tools/chatgpt/Server.swift -o "$dir/bin/BakTuneDemo"
codesign --force --sign - "$dir/bin/BakTuneDemo"
codesign --verify --strict "$dir/bin/BakTuneDemo"
cd "$dir"
zip -q -X "$out/baktune-demo.zip" plugin.json mcp.json skills/baktune-demo/SKILL.md bin/{BakTuneDemo,paper_v1.json}
cd "$out"
shasum -a 256 baktune-demo.zip > SHA256SUMS
echo "$out"
