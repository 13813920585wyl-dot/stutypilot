#!/bin/sh
# StudyPilot: one full unattended run. No keys, no network, no cost.
# Usage: ./run.sh [--date YYYY-MM-DD] [--tasks path/to/tasks.json]
set -e
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/src"
python3 -m studypilot run "$@"
