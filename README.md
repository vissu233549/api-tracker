# API Call Tracker 📊

Track every API call from Hermes agents in real-time. Tails gateway logs, stores in SQLite, and shows a beautiful analytics dashboard.

## What it tracks

- **Every API call** from ALL Hermes profiles (main, bots, etc.)
- **Per-agent breakdown** — which profile made how many calls
- **Hourly / daily / weekly** charts
- **Model usage** — which models are being used
- **Live updates** — new data appears within seconds

## How it works

```
Hermes Gateway Logs → Log Tailer → SQLite DB → Flask Dashboard
     (real-time)       (tracker.py)   (api_stats.db)   (app.py)
```

## Installation

### Prerequisites
- Python 3.8+
- Flask (`pip install flask`)
- Hermes Agent running on the same machine

### Quick Install
```bash
# Clone the repo
git clone https://github.com/vissu233549/api-tracker.git
cd api-tracker

# Run the install script
chmod +x install.sh
./install.sh
```

### Manual Install
```bash
# Install dependencies
pip install flask

# Backfill existing log data
python3 backfill.py

# Start the log tailer (background)
python3 tracker.py &

# Start the Flask dashboard
python3 app.py &
```

### Setting up Cloudflare Tunnel (for web access)
```bash
# 1. Create a DNS CNAME record in Cloudflare:
#    Name: your-subdomain → Content: <tunnel-uuid>.cfargotunnel.com (Proxied: ✅)

# 2. Add ingress to cloudflared config (/etc/cloudflared/config.yml):
#    - hostname: your-subdomain.yourdomain.com
#      service: http://localhost:5010

# 3. Restart cloudflared:
#    sudo systemctl restart cloudflared
```

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `/` | Dashboard UI |
| `/api/stats` | JSON stats (all periods) |
| `/api/stats?period=today` | Today only |
| `/api/stats?period=week` | Last 7 days |
| `/api/stats?period=month` | Last 30 days |

## Project Structure

```
api-tracker/
├── tracker.py        # Background log tailer
├── app.py            # Flask dashboard
├── backfill.py       # Historical data import
├── install.sh        # One-command setup script
├── templates/
│   └── index.html    # Chart.js dashboard UI
├── api_stats.db      # SQLite database (auto-created)
└── .gitignore
```

## For Hermes Agent Setup

When setting up on a new machine, the Hermes Agent should:

1. Run `install.sh` to install dependencies and start services
2. The tracker automatically finds gateway logs in `~/.hermes/logs/` and `~/.hermes/profiles/*/logs/`
3. Dashboard runs on port `5010`
4. To expose via tunnel, add cloudflared ingress rule pointing to `localhost:5010`

## Data Privacy

All data stays local on your machine. The SQLite database contains only API call counts and timestamps — no message content, no API keys, no personal data.

---

Built for Vv Vv 💪🔥
