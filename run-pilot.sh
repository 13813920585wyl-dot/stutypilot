#!/bin/sh
# Pilot v2: one study request, end-to-end. Offline by default ($0);
# set PILOT_LLM_API_KEY (Gemini) to run live. See .env.example.
set -e
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/src"
python3 -m pilot "$@"
