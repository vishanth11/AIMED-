#!/usr/bin/env bash
# Linux/macOS wrapper; on Windows run: python run_all.py
set -euo pipefail
cd "$(dirname "$0")"
python run_all.py "$@"
