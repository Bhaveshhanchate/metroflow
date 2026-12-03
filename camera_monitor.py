import sqlite3
from datetime import datetime, timezone

def get_camera_status(coach_id):
    with sqlite3.connect("metroflow.db", timeout=10) as conn:
        record = conn.execute("""
            SELECT timestamp FROM crowd_records
            WHERE coach_id=?
            ORDER BY id DESC LIMIT 1
        """, (coach_id,)).fetchone()

    if not record:
        return "NOT_STARTED"

    try:
        last_seen = datetime.fromisoformat(record[0])

        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)

        age = (datetime.now(timezone.utc) - last_seen).total_seconds()

        return "ONLINE" if 0 <= age <= 15 else "OFFLINE"

    except (ValueError, TypeError):
        return "OFFLINE"
