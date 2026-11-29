#!/usr/bin/env bash
set -euo pipefail

echo "=== The Hidden Layer — Local Setup ==="

# 1. Check FFmpeg
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "[!] ffmpeg not found on PATH."
  if [[ "$(uname -s)" == "Darwin" ]] && command -v brew >/dev/null 2>&1; then
    echo "    Installing ffmpeg via Homebrew..."
    brew install ffmpeg
  else
    echo "    Please install ffmpeg first:"
    echo "      macOS:   brew install ffmpeg"
    echo "      Ubuntu:  sudo apt-get install -y ffmpeg"
    echo "      Windows: winget install Gyan.FFmpeg"
    exit 1
  fi
fi
echo "[OK] ffmpeg: $(ffmpeg -version | head -n 1)"

# 2. Create virtual environment & install Python dependencies
if [[ ! -d ".venv" ]]; then
  echo "[*] Creating Python virtual environment (.venv)..."
  python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install --upgrade pip -q
echo "[*] Installing Python dependencies from requirements.txt..."
pip install -r requirements.txt -q

# 3. Verify Flow packs are present & up-to-date
python src/export_flow_pack.py --all-slots

echo ""
echo "=== Setup Complete! ==="
echo "Next steps:"
echo "  1. Open this folder in Antigravity Desktop (Local Mode) and see LOCAL_SETUP_AND_FLOW.md"
echo "     for the ready-to-paste Google Flow browser-subagent prompt."
echo "  2. Once your 5 Flow clips are downloaded, render the 40s Short in one command:"
echo "       source .venv/bin/activate"
echo "       python src/import_flow_clips.py --slot afternoon --source ~/Downloads --render"
