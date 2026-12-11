#!/bin/bash
# Dev runner: loads COINGECKO_API_KEY from ../api-key.env (never prints it),
# then runs the CLI. Usage: ./scripts/dev.sh BONK --format md
set -e
cd "$(dirname "$0")/.."
if [ -f ../api-key.env ]; then
  set -a
  # shellcheck disable=SC1091
  source ../api-key.env
  set +a
fi
exec python3 -m token_diligence "$@"
