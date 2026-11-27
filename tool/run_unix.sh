#!/usr/bin/env sh
# COMTool macOS / Linux 从源码运行脚本
set -e
cd "$(dirname "$0")/.."

python3 -m venv .venv 2>/dev/null || true
# shellcheck disable=SC1091
. .venv/bin/activate
pip install -r requirements.txt
python COMTool/Main.py
