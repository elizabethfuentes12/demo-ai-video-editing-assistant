#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || { uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt; }
.venv/bin/python qa_simple.py
