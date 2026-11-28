import sqlite3
import os
from datetime import datetime, date, timedelta
from typing import Optional, List, Dict


DB_PATH = os.path.join(os.path.dirname(__file__), "earphone_data.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            start_time TEXT NOT NULL,
            end_time TEXT,
            device_name TEXT DEFAULT 'Unknown Device',
            avg_volume REAL DEFAULT 0,
            peak_volume REAL DEFAULT 0,
            duration_minutes REAL DEFAULT 0
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS volume_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            volume_percent REAL NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)
    conn.commit()
    conn.close()


def start_session(device_name: str = "Unknown Device") -> int:
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.now().isoformat()
    cur.execute(
        "INSERT INTO sessions (start_time, device_name) VALUES (?, ?)",
        (now, device_name)
    )
    session_id = cur.lastrowid
    conn.commit()
    conn.close()
    return session_id


def end_session(session_id: int, avg_volume: float, peak_volume: float):
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.now().isoformat()
    cur.execute("SELECT start_time FROM sessions WHERE id=?", (session_id,))
    row = cur.fetchone()
    duration = 0.0
    if row:
        start = datetime.fromisoformat(row["start_time"])
        duration = (datetime.now() - start).total_seconds() / 60.0
    cur.execute(
        """UPDATE sessions
           SET end_time=?, avg_volume=?, peak_volume=?, duration_minutes=?
           WHERE id=?""",
        (now, avg_volume, peak_volume, duration, session_id)
    )
    conn.commit()
    conn.close()


def add_volume_event(session_id: int, volume_percent: float):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO volume_events (session_id, timestamp, volume_percent) VALUES (?, ?, ?)",
        (session_id, datetime.now().isoformat(), volume_percent)
    )
    conn.commit()
    conn.close()


def get_today_sessions() -> List[Dict]:
    conn = get_conn()
    cur = conn.cursor()
    today = date.today().isoformat()
    cur.execute(
        "SELECT * FROM sessions WHERE start_time LIKE ? ORDER BY start_time DESC",
        (f"{today}%",)
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_weekly_data() -> List[Dict]:
    conn = get_conn()
    cur = conn.cursor()
    result = []
    for i in range(6, -1, -1):
        d = (date.today() - timedelta(days=i)).isoformat()
        cur.execute(
            """SELECT COALESCE(SUM(duration_minutes),0) as total_minutes,
                      COALESCE(AVG(avg_volume),0) as avg_vol,
                      COUNT(*) as session_count
               FROM sessions WHERE start_time LIKE ? AND end_time IS NOT NULL""",
            (f"{d}%",)
        )
        row = dict(cur.fetchone())
        row["date"] = d
        row["label"] = (date.today() - timedelta(days=i)).strftime("%a")
        result.append(row)
    conn.close()
    return result


def get_all_sessions(limit: int = 100) -> List[Dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM sessions WHERE end_time IS NOT NULL ORDER BY start_time DESC LIMIT ?",
        (limit,)
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_today_total_minutes() -> float:
    sessions = get_today_sessions()
    return sum(s.get("duration_minutes", 0) or 0 for s in sessions if s.get("end_time"))


def get_today_stats() -> Dict:
    sessions = get_today_sessions()
    completed = [s for s in sessions if s.get("end_time")]
    total_min = sum(s.get("duration_minutes", 0) or 0 for s in completed)
    all_vols = [s.get("avg_volume", 0) or 0 for s in completed]
    peaks = [s.get("peak_volume", 0) or 0 for s in completed]
    return {
        "total_minutes": total_min,
        "session_count": len(sessions),
        "avg_volume": round(sum(all_vols) / len(all_vols), 1) if all_vols else 0,
        "peak_volume": max(peaks) if peaks else 0,
    }
