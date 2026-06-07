#!/bin/bash
# ============================================================
# API Call Tracker — Auto Install Script
# For: Parrot OS / Ubuntu / Debian
# ============================================================
set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}  📊 API Call Tracker — Installer${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Get script directory
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

# Step 1: Install Python dependencies
echo -e "${YELLOW}[1/4] Installing Python dependencies...${NC}"
pip3 install flask 2>/dev/null || pip install flask 2>/dev/null || {
    echo "⚠️  Flask install failed, trying with apt..."
    sudo apt-get install -y python3-flask 2>/dev/null
}
echo -e "${GREEN}  ✅ Dependencies ready${NC}"

# Step 2: Backfill existing log data
echo -e "${YELLOW}[2/4] Backfilling existing log data...${NC}"
python3 backfill.py
echo -e "${GREEN}  ✅ Historical data imported${NC}"

# Step 3: Start tracker (background)
echo -e "${YELLOW}[3/4] Starting log tracker...${NC}"
# Kill existing tracker if running
pkill -f "python3 tracker.py" 2>/dev/null || true
nohup python3 tracker.py > /dev/null 2>&1 &
TRACKER_PID=$!
echo -e "${GREEN}  ✅ Tracker running (PID: $TRACKER_PID)${NC}"

# Step 4: Start Flask dashboard (background)
echo -e "${YELLOW}[4/4] Starting dashboard...${NC}"
pkill -f "python3 app.py" 2>/dev/null || true
nohup python3 app.py > /dev/null 2>&1 &
APP_PID=$!
echo -e "${GREEN}  ✅ Dashboard running (PID: $APP_PID)${NC}"

echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}  ✅ API Call Tracker is LIVE!${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "  📊 Dashboard:  ${GREEN}http://localhost:5010${NC}"
echo -e "  📡 API:         ${GREEN}http://localhost:5010/api/stats${NC}"
echo ""
echo -e "${YELLOW}  To run on startup, add to crontab:${NC}"
echo -e "  @reboot cd $DIR && nohup python3 tracker.py > /dev/null 2>&1 &"
echo -e "  @reboot cd $DIR && nohup python3 app.py > /dev/null 2>&1 &"
echo ""
echo -e "${YELLOW}  To stop:${NC}"
echo -e "  pkill -f 'python3 tracker.py'"
echo -e "  pkill -f 'python3 app.py'"
echo ""
echo -e "  🔥 Built for Vv Vv"
