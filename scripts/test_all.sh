#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
node --check "$ROOT/plugin/index.js"
node --test "$ROOT/tests/plugin.test.mjs"
(
  cd "$ROOT/bridge"
  python3 -m unittest discover -s tests -v
)
