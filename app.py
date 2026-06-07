"""API Call Analytics Dashboard — count.vissu.online"""
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), "api_stats.db")
KUWAIT_TZ = timezone(timedelta(hours=3))

def now_kuwait():
    return datetime.now(KUWAIT_TZ)

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_totals(period="all"):
    conn = get_db()
    c = conn.cursor()
    
    if period == "today":
        date_filter = now_kuwait().strftime("%Y-%m-%d")
        c.execute("SELECT COALESCE(SUM(api_calls),0) as calls, COALESCE(SUM(response_chars),0) as chars, "
                  "COUNT(*) as responses FROM api_calls WHERE date=?", (date_filter,))
    elif period == "week":
        week_ago = (now_kuwait() - timedelta(days=7)).strftime("%Y-%m-%d")
        c.execute("SELECT COALESCE(SUM(api_calls),0) as calls, COALESCE(SUM(response_chars),0) as chars, "
                  "COUNT(*) as responses FROM api_calls WHERE date>=?", (week_ago,))
    elif period == "month":
        month_ago = (now_kuwait() - timedelta(days=30)).strftime("%Y-%m-%d")
        c.execute("SELECT COALESCE(SUM(api_calls),0) as calls, COALESCE(SUM(response_chars),0) as chars, "
                  "COUNT(*) as responses FROM api_calls WHERE date>=?", (month_ago,))
    else:
        c.execute("SELECT COALESCE(SUM(api_calls),0) as calls, COALESCE(SUM(response_chars),0) as chars, "
                  "COUNT(*) as responses FROM api_calls")
    
    row = c.fetchone()
    conn.close()
    return dict(row)

def get_hourly_today():
    conn = get_db()
    c = conn.cursor()
    today = now_kuwait().strftime("%Y-%m-%d")
    c.execute("""SELECT hour, COALESCE(SUM(api_calls),0) as calls, COUNT(*) as responses
                 FROM api_calls WHERE date=? GROUP BY hour ORDER BY hour""", (today,))
    rows = c.fetchall()
    conn.close()
    hours = [{"hour": r["hour"], "calls": r["calls"], "responses": r["responses"]} for r in rows]
    # Fill in missing hours
    filled = []
    for h in range(24):
        found = [x for x in hours if x["hour"] == h]
        filled.append(found[0] if found else {"hour": h, "calls": 0, "responses": 0})
    return filled

def get_daily(limit=30):
    conn = get_db()
    c = conn.cursor()
    c.execute("""SELECT date, COALESCE(SUM(api_calls),0) as calls, COUNT(*) as responses
                 FROM api_calls GROUP BY date ORDER BY date DESC LIMIT ?""", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows][::-1]

def get_by_profile():
    conn = get_db()
    c = conn.cursor()
    c.execute("""SELECT profile, COALESCE(SUM(api_calls),0) as calls, COUNT(*) as responses
                 FROM api_calls GROUP BY profile ORDER BY calls DESC""")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_by_model(limit=20):
    conn = get_db()
    c = conn.cursor()
    c.execute("""SELECT model, provider, profile, COALESCE(SUM(calls),0) as calls
                 FROM model_usage GROUP BY model ORDER BY calls DESC LIMIT ?""", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_weekly():
    conn = get_db()
    c = conn.cursor()
    c.execute("""SELECT strftime('%Y-%W', date) as week, COALESCE(SUM(api_calls),0) as calls, COUNT(*) as responses
                 FROM api_calls GROUP BY week ORDER BY week DESC LIMIT 12""")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows][::-1]

def get_latest_calls(limit=50):
    conn = get_db()
    c = conn.cursor()
    c.execute("""SELECT timestamp, platform, profile, api_calls, response_chars, response_time_ms
                 FROM api_calls ORDER BY id DESC LIMIT ?""", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/stats")
def api_stats():
    period = request.args.get("period", "all")
    return jsonify({
        "totals": get_totals(period),
        "totals_today": get_totals("today"),
        "totals_week": get_totals("week"),
        "totals_month": get_totals("month"),
        "hourly": get_hourly_today(),
        "daily": get_daily(30),
        "by_profile": get_by_profile(),
        "by_model": get_by_model(),
        "weekly": get_weekly(),
        "latest": get_latest_calls(20),
    })

@app.route("/api/refresh")
def refresh():
    """Force re-read log data"""
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5010, debug=True)
