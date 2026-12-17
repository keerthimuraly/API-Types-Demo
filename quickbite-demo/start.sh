#!/usr/bin/env bash
# QuickBite API demo - macOS / Linux
cd "$(dirname "$0")/backend" || exit 1
if [ ! -d .venv ]; then python3 -m venv .venv || { echo "Install Python 3.10+ first."; exit 1; }; fi
source .venv/bin/activate
python -m pip install -q --disable-pip-version-check -r requirements.txt
python main.py --open
