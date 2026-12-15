#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(tools/mac/build.sh | tail -1)
echo "$out/BakTune.app"
