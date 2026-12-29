#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p .testforge
if [ -x .venv/bin/python ]; then
  export TF_PYTHON="${TF_PYTHON:-$PWD/.venv/bin/python}"
fi
if [ -x .testforge/k6 ]; then
  export TF_K6="${TF_K6:-$PWD/.testforge/k6}"
fi
if [ ! -f dashboard/web/dist/index.html ] || [ "${TF_BUILD:-}" = 1 ]; then
  (cd dashboard/web && npm ci && npm run build)
fi
if [ ! -x .testforge/server ] || [ "${TF_BUILD:-}" = 1 ]; then
  (cd dashboard && go build -o ../.testforge/server .)
fi
exec .testforge/server -demo "$@"
