import sqlite3

conn = sqlite3.connect("metroflow.db", timeout=10)
cursor = conn.cursor()
cursor.execute("PRAGMA journal_mode=WAL;")

cursor.execute("""
CREATE TABLE IF NOT EXISTS crowd_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coach_id TEXT NOT NULL,
    passenger_count INTEGER NOT NULL,
    capacity INTEGER NOT NULL,
    occupancy REAL NOT NULL,
    crowd_status TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_crowd_coach_id
ON crowd_records (coach_id, id DESC)
""")

conn.commit()
conn.close()

print("MetroFlow Database Created Successfully")
