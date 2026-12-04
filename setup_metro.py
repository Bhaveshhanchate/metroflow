from db import db_session, ensure_database_and_tables

ensure_database_and_tables()
print("MetroFlow Database Upgraded Successfully")

with db_session() as conn:
    cur = conn.cursor()

    cur.executemany(
        "INSERT IGNORE INTO stations (station_id, station_name) VALUES (%s, %s)",
        [
            ("S01", "Majestic"),
            ("S02", "Sir M. Visvesvaraya Station"),
            ("S03", "Vidhana Soudha"),
            ("S04", "Cubbon Park"),
            ("S05", "MG Road"),
        ],
    )

    cur.execute(
        "INSERT IGNORE INTO routes (route_id, route_name) VALUES (%s, %s)",
        ("R01", "Purple Line"),
    )

    cur.executemany(
        "INSERT IGNORE INTO route_stations (route_id, station_id, station_order) VALUES (%s, %s, %s)",
        [
            ("R01", "S01", 1),
            ("R01", "S02", 2),
            ("R01", "S03", 3),
            ("R01", "S04", 4),
            ("R01", "S05", 5),
        ],
    )

    cur.execute(
        "INSERT IGNORE INTO trains (train_id, route_id, current_station, train_status) VALUES (%s, %s, %s, %s)",
        ("T101", "R01", "S01", "IDLE"),
    )

    cur.executemany(
        "INSERT IGNORE INTO coaches (coach_id, train_id, capacity, position) VALUES (%s, %s, %s, %s)",
        [
            ("C1", "T101", 20, 1),
            ("C2", "T101", 20, 2),
            ("C3", "T101", 20, 3),
            ("C4", "T101", 20, 4),
        ],
    )

    cur.executemany(
        "INSERT IGNORE INTO cameras (camera_id, coach_id, camera_type) VALUES (%s, %s, %s)",
        [
            ("CAM01", "C1", "IP_CAMERA"),
            ("CAM02", "C2", "WEBCAM"),
            ("CAM03", "C3", "IP_CAMERA"),
            ("CAM04", "C4", "IP_CAMERA"),
        ],
    )
    cur.close()

print("MetroFlow Station Configuration Completed Successfully")
print("MetroFlow Alerts Table Created Successfully")
