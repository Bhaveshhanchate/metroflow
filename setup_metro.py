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

conn = sqlite3.connect("metroflow.db", timeout=10)
conn.execute("PRAGMA foreign_keys = ON")

conn.execute("""
CREATE TABLE IF NOT EXISTS route_stations (
    route_id TEXT NOT NULL,
    station_id TEXT NOT NULL,
    station_order INTEGER NOT NULL,
    PRIMARY KEY (route_id, station_id),
    UNIQUE (route_id, station_order),
    FOREIGN KEY (route_id) REFERENCES routes(route_id),
    FOREIGN KEY (station_id) REFERENCES stations(station_id)
)
""")

conn.executemany(
    "INSERT OR IGNORE INTO stations VALUES (?, ?)",
    [
        ("S01", "Majestic"),
        ("S02", "Sir M. Visvesvaraya Station"),
        ("S03", "Vidhana Soudha"),
        ("S04", "Cubbon Park"),
        ("S05", "MG Road")
    ]
)

conn.execute(
    "INSERT OR IGNORE INTO routes VALUES (?, ?)",
    ("R01", "Purple Line")
)

conn.executemany(
    "INSERT OR IGNORE INTO route_stations VALUES (?, ?, ?)",
    [
        ("R01", "S01", 1),
        ("R01", "S02", 2),
        ("R01", "S03", 3),
        ("R01", "S04", 4),
        ("R01", "S05", 5)
    ]
)

conn.execute(
    "INSERT OR IGNORE INTO trains VALUES (?, ?, ?, ?)",
    ("T101", "R01", "S01", "IDLE")
)

conn.executemany(
    "INSERT OR IGNORE INTO coaches VALUES (?, ?, ?, ?)",
    [
        ("C1", "T101", 20, 1),
        ("C2", "T101", 20, 2),
        ("C3", "T101", 20, 3),
        ("C4", "T101", 20, 4)
    ]
)

conn.executemany(
    "INSERT OR IGNORE INTO cameras VALUES (?, ?, ?)",
    [
        ("CAM01", "C1", "IP_CAMERA"),
        ("CAM02", "C2", "WEBCAM"),
        ("CAM03", "C3", "IP_CAMERA"),
        ("CAM04", "C4", "IP_CAMERA")
    ]
)

conn.commit()
conn.close()

print("MetroFlow Station Configuration Completed Successfully")

conn = sqlite3.connect("metroflow.db", timeout=10)
conn.execute("PRAGMA foreign_keys = ON")

conn.execute("""
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coach_id TEXT NOT NULL,
    alert_type TEXT NOT NULL,
    message TEXT NOT NULL,
    occupancy REAL NOT NULL,
    status TEXT DEFAULT 'ACTIVE',
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (coach_id) REFERENCES coaches(coach_id)
)
""")

conn.commit()
conn.close()

print("MetroFlow Alerts Table Created Successfully")
