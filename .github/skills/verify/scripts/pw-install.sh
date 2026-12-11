#!/usr/bin/env bash
# One-time: install playwright-core (no browser download; we drive system Chrome) outside the repo.
TOOLS="${VERIFY_TOOLS:-/tmp/antares-verify-tools}"
[ -d "$TOOLS/node_modules/playwright-core" ] && { echo "already installed in $TOOLS"; exit 0; }
mkdir -p "$TOOLS" && cd "$TOOLS" && { [ -f package.json ] || npm init -y >/dev/null; } && npm i playwright-core
