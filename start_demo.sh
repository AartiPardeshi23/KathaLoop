#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  exec python3 run.py --open "$@"
elif command -v python >/dev/null 2>&1; then
  exec python run.py --open "$@"
else
  printf '%s\n' 'Python 3.10+ is required. Install it, then run this script again.' >&2
  exit 1
fi
