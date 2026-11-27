#!/bin/bash
set -euo pipefail

# cron は最小限の PATH で動くので、Docker Desktop の docker を明示する。
export PATH="/Applications/Docker.app/Contents/Resources/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"

cd "$(dirname "$0")"
mkdir -p logs

docker compose --profile job run --rm -T generator "$@" >> logs/generate.log 2>&1
