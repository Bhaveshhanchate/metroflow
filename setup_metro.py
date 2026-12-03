import sqlite3

conn = sqlite3.connect("metroflow.db")
conn.execute("PRAGMA foreign_keys = ON")

conn.executescript("""
CREATE TABLE IF NOT EXISTS stations (
    station_id TEXT PRIMARY KEY,
    station_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS routes (
    route_id TEXT PRIMARY KEY,
    route_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trains (
    train_id TEXT PRIMARY KEY,
    route_id TEXT NOT NULL,
    current_station TEXT,
    train_status TEXT DEFAULT 'IDLE',
    FOREIGN KEY (route_id) REFERENCES routes(route_id),
    FOREIGN KEY (current_station) REFERENCES stations(station_id)
);

CREATE TABLE IF NOT EXISTS coaches (
    coach_id TEXT PRIMARY KEY,
    train_id TEXT NOT NULL,
    capacity INTEGER NOT NULL,
    position INTEGER NOT NULL,
    FOREIGN KEY (train_id) REFERENCES trains(train_id)
);

CREATE TABLE IF NOT EXISTS cameras (
    camera_id TEXT PRIMARY KEY,
    coach_id TEXT NOT NULL,
    camera_type TEXT,
    FOREIGN KEY (coach_id) REFERENCES coaches(coach_id)
);

CREATE TABLE IF NOT EXISTS station_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    train_id TEXT NOT NULL,
    station_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    boarded INTEGER DEFAULT 0,
    alighted INTEGER DEFAULT 0,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (train_id) REFERENCES trains(train_id),
    FOREIGN KEY (station_id) REFERENCES stations(station_id)
);
""")

conn.commit()
conn.close()

print("MetroFlow Database Upgraded Successfully")
