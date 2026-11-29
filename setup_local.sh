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

# 2. Find Python 3.11+ (macOS default /usr/bin/python3 is often 3.9, which is too old for google-genai>=3)
pick_python() {
  for cand in \
    python3.13 \
    python3.12 \
    python3.11 \
    /opt/homebrew/bin/python3.13 \
    /opt/homebrew/bin/python3.12 \
    /opt/homebrew/bin/python3.11 \
    /opt/homebrew/bin/python3 \
    /usr/local/bin/python3.12 \
    /usr/local/bin/python3.11 \
    /usr/local/bin/python3 \
    python3; do
    if command -v "$cand" >/dev/null 2>&1; then
      if "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
        command -v "$cand"
        return 0
      fi
    fi
  done
  return 1
}

PYTHON_BIN="$(pick_python || true)"
if [[ -z "$PYTHON_BIN" ]]; then
  echo "[!] Python 3.11+ is required (your default python3 is $(python3 --version 2>/dev/null || echo 'missing'))."
  if [[ "$(uname -s)" == "Darwin" ]] && command -v brew >/dev/null 2>&1; then
    echo "    Installing python@3.12 via Homebrew..."
    brew install python@3.12
    PYTHON_BIN="$(pick_python || true)"
  fi
fi

if [[ -z "$PYTHON_BIN" ]]; then
  echo "[ERROR] Could not find Python 3.11+. Install Python 3.12 and re-run ./setup_local.sh:"
  echo "  macOS:   brew install python@3.12"
  echo "  Ubuntu:  sudo apt-get install -y python3.12 python3.12-venv"
  echo "  Windows: winget install Python.Python.3.12"
  exit 1
fi
echo "[OK] Python: $("$PYTHON_BIN" --version) ($PYTHON_BIN)"

# 3. Create (or recreate if built with Python < 3.11) virtual environment
if [[ -d ".venv" ]]; then
  if ! .venv/bin/python -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    echo "[*] Existing .venv uses Python < 3.11; rebuilding with $PYTHON_BIN..."
    rm -rf .venv
  fi
fi

if [[ ! -d ".venv" ]]; then
  echo "[*] Creating Python virtual environment (.venv)..."
  "$PYTHON_BIN" -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip -q
echo "[*] Installing Python dependencies from requirements.txt..."
pip install -r requirements.txt -q

# 4. Verify Flow packs are present & up-to-date
python src/export_flow_pack.py --all-slots

echo ""
echo "=== Setup Complete! ==="
echo "Next steps:"
echo "  1. Open this folder in Antigravity Desktop (Local Mode) and see LOCAL_SETUP_AND_FLOW.md"
echo "     for the ready-to-paste Google Flow browser-subagent prompt."
echo "  2. Once your 5 Flow clips are downloaded, render the 40s Short in one command:"
echo "       source .venv/bin/activate"
echo "       python src/import_flow_clips.py --slot afternoon --source ~/Downloads --render"
