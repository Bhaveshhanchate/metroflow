import sqlite3

conn = sqlite3.connect("metroflow.db")
cursor = conn.cursor()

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

conn.commit()
conn.close()

print("MetroFlow Database Created Successfully")
