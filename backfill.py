#!/usr/bin/env python3
"""Backfill existing gateway logs into the SQLite DB."""
import os
import re
import sqlite3
from datetime import datetime

DB_PATH = "/home/ubuntu/api-tracker/api_stats.db"
HERMES_HOME = os.path.expanduser("~/.hermes")

LOG_PATTERN = re.compile(
    r"response ready: platform=(\S+) chat=(\S+) time=([\d.]+)s api_calls=(\d+) response=(\d+) chars"
)
INBOUND_PATTERN = re.compile(
    r"inbound message: platform=(\S+) user=(\S+) chat=(\S+) msg='(.*?)'"
)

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

def extract_date_from_log(line):
    """Extract date from log line like '2026-06-07 11:08:06,545'"""
    m = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", line)
    if m:
        return m.group(1)
    return None

def parse_and_store(profile, log_path):
    count = 0
    if not os.path.exists(log_path):
        print(f"  No log at {log_path}")
        return count
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    with open(log_path, "r") as f:
        for line in f:
            line = line.strip()
            ts = extract_date_from_log(line)
            if not ts:
                continue
            
            match = LOG_PATTERN.search(line)
            if match:
                try:
                    dt = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
                    platform = match.group(1)
                    chat_id = match.group(2)
                    resp_time = float(match.group(3))
                    api_calls = int(match.group(4))
                    resp_chars = int(match.group(5))
                    
                    c.execute(
                        """INSERT INTO api_calls 
                           (timestamp, date, hour, platform, chat_id, profile, api_calls, response_chars, response_time_ms)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (ts, dt.strftime("%Y-%m-%d"), dt.hour, platform, chat_id, profile, api_calls, resp_chars, int(resp_time * 1000))
                    )
                    count += 1
                    
                    if count % 1000 == 0:
                        print(f"    {count} rows...")
                except Exception as e:
                    pass
    
    conn.commit()
    conn.close()
    return count

# Scan all profiles
profiles = [
    ("main", os.path.join(HERMES_HOME, "logs")),
    ("hermes-bot2", os.path.join(HERMES_HOME, "profiles", "hermes-bot2", "logs")),
    ("portfolio", os.path.join(HERMES_HOME, "profiles", "portfolio", "logs")),
]

init_db()
total = 0

for profile, log_dir in profiles:
    log_path = os.path.join(log_dir, "gateway.log")
    print(f"Scanning {profile}: {log_path}")
    n = parse_and_store(profile, log_path)
    total += n
    print(f"  → {n} API call records stored")

# Also scan rotated logs
print("\nScanning rotated logs...")
for profile, log_dir in profiles:
    if os.path.exists(log_dir):
        for f in sorted(os.listdir(log_dir)):
            if f.startswith("gateway.log.") and not f.endswith(".gz"):
                log_path = os.path.join(log_dir, f)
                print(f"  {profile}/{f}")
                n = parse_and_store(profile, log_path)
                total += n
                print(f"    → {n} records")

print(f"\n✅ Total: {total} API call records stored in DB")
