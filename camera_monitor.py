
from db import get_db_connection

def get_camera_status(coach_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT TIMESTAMPDIFF(SECOND, timestamp, NOW())
        FROM crowd_records
        WHERE coach_id = %s
        ORDER BY id DESC LIMIT 1
    """, (coach_id,))

    record = cursor.fetchone()
    cursor.close()
    conn.close()

    if not record:
        return "NOT_STARTED"

    age = record[0]

    return "ONLINE" if age is not None and 0 <= age <= 15 else "OFFLINE"