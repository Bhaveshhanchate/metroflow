import sqlite3


def save_crowd_data(coach_id, count, capacity, occupancy, status):
    conn = sqlite3.connect("metroflow.db", timeout=10)
    cursor = conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")

    cursor.execute("""
        INSERT INTO crowd_records
        (coach_id, passenger_count, capacity, occupancy, crowd_status)
        VALUES (?, ?, ?, ?, ?)
    """, (coach_id, count, capacity, occupancy, status))

    conn.commit()
    conn.close()
