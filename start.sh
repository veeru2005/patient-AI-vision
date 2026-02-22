#!/bin/bash
# ─────────────────────────────────────────────
#  start.sh — Start AI Patient Vision System
# ─────────────────────────────────────────────

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "═══════════════════════════════════════════"
echo "  🏥  AI Patient Vision System"
echo "═══════════════════════════════════════════"

# Check venv
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate
source venv/bin/activate

# Install / update dependencies
echo "Checking dependencies..."
pip install -q -r requirements.txt

echo ""
echo "  Dashboard  : http://localhost:5173"
echo "  Doctor View: http://localhost:5173/doctor"
echo ""
echo "  Press Ctrl+C to stop"
echo "═══════════════════════════════════════════"
echo ""

# Open browser (macOS)
sleep 2 && open "http://localhost:5173" 2>/dev/null &

python app.py
