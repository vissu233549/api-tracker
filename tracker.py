"""
API Call Tracker — Tails Hermes logs and stores API call metrics in SQLite.
Tracks: agent name, model, provider, timestamp, tool calls, response chars.
"""
import re
import sqlite3
import time
import os
import json
import threading
from datetime import datetime, timedelta, timezone

KUWAIT_TZ = timezone(timedelta(hours=3))

def now_kuwait():
    return datetime.now(KUWAIT_TZ)

DB_PATH = os.path.join(os.path.dirname(__file__), "api_stats.db")
HERMES_HOME = os.path.expanduser("~/.hermes")

LOG_PATTERNS = {
    "gateway": {
        "path": "logs/gateway.log",
        "pattern": re.compile(
            r"response ready: platform=(\S+) chat=(\S+) time=([\d.]+)s api_calls=(\d+) response=(\d+) chars"
        ),
    },
    "agent_responses": {
        "path": "logs/gateway.log",
        "pattern": re.compile(
            r"inbound message: platform=(\S+) user=(\S+) chat=(\S+) msg='(.*?)'"
        ),
    },
}

# Profile directories to scan
PROFILES = [
    ("main", HERMES_HOME),
    ("hermes-bot2", os.path.join(HERMES_HOME, "profiles", "hermes-bot2")),
    ("portfolio", os.path.join(HERMES_HOME, "profiles", "portfolio")),
]

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS api_calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            date TEXT NOT NULL,
            hour INTEGER NOT NULL,
            platform TEXT,
            chat_id TEXT,
            profile TEXT DEFAULT 'main',
            model TEXT DEFAULT 'unknown',
            provider TEXT DEFAULT 'unknown',
            api_calls INTEGER DEFAULT 0,
            response_chars INTEGER DEFAULT 0,
            response_time_ms INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_date ON api_calls(date);
        CREATE INDEX IF NOT EXISTS idx_profile ON api_calls(profile);
        CREATE INDEX IF NOT EXISTS idx_timestamp ON api_calls(timestamp);
        
        CREATE TABLE IF NOT EXISTS agent_pings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            date TEXT NOT NULL,
            hour INTEGER NOT NULL,
            platform TEXT,
            agent_name TEXT DEFAULT 'unknown',
            profile TEXT DEFAULT 'main'
        );
        CREATE INDEX IF NOT EXISTS idx_agent_date ON agent_pings(date);
        
        CREATE TABLE IF NOT EXISTS daily_stats (
            date TEXT PRIMARY KEY,
            total_calls INTEGER DEFAULT 0,
            total_responses INTEGER DEFAULT 0,
            unique_profiles INTEGER DEFAULT 0
        );
        
        CREATE TABLE IF NOT EXISTS model_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            model TEXT NOT NULL,
            provider TEXT DEFAULT 'unknown',
            profile TEXT DEFAULT 'main',
            calls INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_model_date ON model_usage(date);
    """)
    conn.commit()
    conn.close()

def parse_log_line(line, profile="main"):
    """Parse a single log line and return structured data if it matches."""
    match = LOG_PATTERNS["gateway"]["pattern"].search(line)
    if match:
        platform = match.group(1)
        chat_id = match.group(2)
        resp_time = float(match.group(3))
        api_calls = int(match.group(4))
        resp_chars = int(match.group(5))
        now = now_kuwait()
        return {
            "timestamp": now.isoformat(),
            "date": now.strftime("%Y-%m-%d"),
            "hour": now.hour,
            "platform": platform,
            "chat_id": chat_id,
            "profile": profile,
            "api_calls": api_calls,
            "response_chars": resp_chars,
            "response_time_ms": int(resp_time * 1000),
        }
    
    # Check for agent/error logs with model info
    if "model=" in line and ("API call" in line or "error" in line.lower() or "failed" in line.lower()):
        model_match = re.search(r"model=(\S+)", line)
        provider_match = re.search(r"provider=(\S+)", line)
        profile_match = re.search(r"profile[=:](\S+)", line)
        if model_match:
            now = now_kuwait()
            return {
                "type": "model_hit",
                "timestamp": now.isoformat(),
                "date": now.strftime("%Y-%m-%d"),
                "hour": now.hour,
                "model": model_match.group(1),
                "provider": provider_match.group(1) if provider_match else "unknown",
                "profile": profile_match.group(1) if profile_match else profile,
            }
    
    return None

def store_api_call(data):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """INSERT INTO api_calls 
           (timestamp, date, hour, platform, chat_id, profile, api_calls, response_chars, response_time_ms)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (data["timestamp"], data["date"], data["hour"], data["platform"],
         data["chat_id"], data["profile"], data["api_calls"],
         data["response_chars"], data["response_time_ms"])
    )
    conn.commit()
    conn.close()

def store_model_hit(data):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT OR IGNORE INTO model_usage (date, model, provider, profile, calls) VALUES (?, ?, ?, ?, 1)",
        (data["date"], data["model"], data["provider"], data["profile"])
    )
    conn.commit()
    conn.close()

def store_agent_ping(platform, agent_name="default", profile="main"):
    now = now_kuwait()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT INTO agent_pings (timestamp, date, hour, platform, agent_name, profile) VALUES (?, ?, ?, ?, ?, ?)",
        (now.isoformat(), now.strftime("%Y-%m-%d"), now.hour, platform, agent_name, profile)
    )
    conn.commit()
    conn.close()

def update_daily_stats():
    today = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*), COALESCE(SUM(api_calls), 0) FROM api_calls WHERE date=?", (today,))
    resp_count, call_count = c.fetchone()
    
    c.execute("SELECT COUNT(DISTINCT profile) FROM api_calls WHERE date=?", (today,))
    unique_profiles = c.fetchone()[0]
    
    c.execute(
        "INSERT OR REPLACE INTO daily_stats (date, total_calls, total_responses, unique_profiles) VALUES (?, ?, ?, ?)",
        (today, call_count, resp_count, unique_profiles)
    )
    conn.commit()
    conn.close()

def tail_log(profile, log_dir):
    """Tail a gateway log file and parse new lines."""
    log_path = os.path.join(log_dir, "logs", "gateway.log")
    if not os.path.exists(log_path):
        log_path = os.path.join(log_dir, "gateway.log")
    if not os.path.exists(log_path):
        return
    
    try:
        with open(log_path, "r") as f:
            f.seek(0, 2)  # Go to end
            while True:
                line = f.readline()
                if line:
                    data = parse_log_line(line, profile)
                    if data:
                        if data.get("type") == "model_hit":
                            store_model_hit(data)
                        elif "api_calls" in data:
                            store_api_call(data)
                            update_daily_stats()
                else:
                    time.sleep(1)
    except Exception as e:
        print(f"Error tailing {log_path}: {e}")

def run_tailers():
    threads = []
    for profile_name, profile_dir in PROFILES:
        t = threading.Thread(target=tail_log, args=(profile_name, profile_dir), daemon=True)
        t.start()
        threads.append(t)
        print(f"Started tailer for {profile_name} ({profile_dir})")
    
    # Keep main thread alive
    while True:
        time.sleep(60)

if __name__ == "__main__":
    init_db()
    print("API Tracker initialized. Starting log tailers...")
    run_tailers()
