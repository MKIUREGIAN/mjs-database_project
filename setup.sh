#!/usr/bin/env bash
# One command from a fresh clone to results (Linux / macOS / WSL with Docker):
#     ./setup.sh            start servers, install, load data, run tests
#     ./setup.sh --run      ... and also run all experiments + rebuild the report (~10 min)
set -e
cd "$(dirname "$0")"

[ -f .env ] || { cp .env.example .env; echo "created .env from .env.example (edit the password if you like)"; }

echo "== starting two MariaDB 13.1.2 servers (main :33306, empty replay :33307)"
docker compose up -d --wait

echo "== Python environment"
python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements-dev.txt

echo "== loading the shop data (about 30 s)"
python load_data.py

echo "== tests"
python -m pytest -q

if [ "$1" = "--run" ]; then
  echo "== experiments"
  python run_all.py --machine "${MACHINE:-my-machine}"
  python make_report.py --machine "${MACHINE:-my-machine}"
fi
echo "done. Next: open examples/01-explain-basics.sql, or run: python run_all.py"
