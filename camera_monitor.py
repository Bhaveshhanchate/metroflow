from datetime import datetime, timezone
from db import get_db_connection


def get_camera_status(coach_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT timestamp FROM crowd_records
        WHERE coach_id = %s
        ORDER BY id DESC LIMIT 1
    """, (coach_id,))
    record = cursor.fetchone()
    cursor.close()
    conn.close()

    if not record:
        return "NOT_STARTED"

    try:
        ts_val = record[0]
        last_seen = ts_val if isinstance(ts_val, datetime) else datetime.fromisoformat(str(ts_val))

        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)

        age = (datetime.now(timezone.utc) - last_seen).total_seconds()
        return "ONLINE" if 0 <= age <= 15 else "OFFLINE"

    except (ValueError, TypeError):
        return "OFFLINE"
