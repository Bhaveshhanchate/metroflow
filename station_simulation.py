import sqlite3

DB_PATH = "metroflow.db"

def arrive_train(train_id="T101"):
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")

        train = conn.execute(
            "SELECT current_station, train_status FROM trains WHERE train_id=?",
            (train_id,)
        ).fetchone()

        if not train:
            return "Train not found"

        station_id, status = train

        if status == "ARRIVED":
            return "Train already arrived"

        if status != "IDLE":
            return "Invalid train status for initial arrival"

        conn.execute(
            "UPDATE trains SET train_status=? WHERE train_id=?",
            ("ARRIVED", train_id)
        )

        conn.execute(
            "INSERT INTO station_events (train_id, station_id, event_type) VALUES (?, ?, ?)",
            (train_id, station_id, "ARRIVAL")
        )

        station = conn.execute(
            "SELECT station_name FROM stations WHERE station_id=?",
            (station_id,)
        ).fetchone()

        return f"Train {train_id} arrived at {station[0]}"

if __name__ == "__main__":
    print(arrive_train())

def depart_train(train_id="T101"):
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")

        train = conn.execute(
            "SELECT current_station, train_status, route_id FROM trains WHERE train_id=?",
            (train_id,)
        ).fetchone()

        if not train:
            return "Train not found"

        station_id, status, route_id = train

        if status != "ARRIVED":
            return "Train must arrive before departure"

        next_station = conn.execute("""
            SELECT station_id FROM route_stations
            WHERE route_id=? AND station_order > (
                SELECT station_order FROM route_stations
                WHERE route_id=? AND station_id=?
            )
            ORDER BY station_order LIMIT 1
        """, (route_id, route_id, station_id)).fetchone()

        if not next_station:
            return "Final station reached"

        conn.execute(
            "UPDATE trains SET train_status=? WHERE train_id=?",
            ("IN_TRANSIT", train_id)
        )

        conn.execute(
            "INSERT INTO station_events (train_id, station_id, event_type) VALUES (?, ?, ?)",
            (train_id, station_id, "DEPARTURE")
        )

        station = conn.execute(
            "SELECT station_name FROM stations WHERE station_id=?",
            (station_id,)
        ).fetchone()

        return f"Train {train_id} departed from {station[0]}"

def arrive_next_station(train_id="T101"):
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")

        train = conn.execute(
            "SELECT current_station, train_status, route_id FROM trains WHERE train_id=?",
            (train_id,)
        ).fetchone()

        if not train:
            return "Train not found"

        station_id, status, route_id = train

        if status != "IN_TRANSIT":
            return "Train is not in transit"

        next_station = conn.execute("""
            SELECT rs.station_id, s.station_name
            FROM route_stations rs
            JOIN stations s ON rs.station_id = s.station_id
            WHERE rs.route_id=? AND rs.station_order > (
                SELECT station_order FROM route_stations
                WHERE route_id=? AND station_id=?
            )
            ORDER BY rs.station_order LIMIT 1
        """, (route_id, route_id, station_id)).fetchone()

        if not next_station:
            return "Final station reached"

        next_id, next_name = next_station

        conn.execute(
            "UPDATE trains SET current_station=?, train_status=? WHERE train_id=?",
            (next_id, "ARRIVED", train_id)
        )

        conn.execute(
            "INSERT INTO station_events (train_id, station_id, event_type) VALUES (?, ?, ?)",
            (train_id, next_id, "ARRIVAL")
        )

        return f"Train {train_id} arrived at {next_name}"

def passenger_event(boarded, alighted, train_id="T101"):
    if type(boarded) is not int or type(alighted) is not int:
        return "Invalid passenger count"

    if boarded < 0 or alighted < 0:
        return "Passenger count cannot be negative"

    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")

        train = conn.execute(
            "SELECT current_station, train_status FROM trains WHERE train_id=?",
            (train_id,)
        ).fetchone()

        if not train:
            return "Train not found"

        station_id, status = train

        if status != "ARRIVED":
            return "Train must be at a station"

        conn.execute("""
            INSERT INTO station_events
            (train_id, station_id, event_type, boarded, alighted)
            VALUES (?, ?, ?, ?, ?)
        """, (train_id, station_id, "PASSENGER_MOVEMENT", boarded, alighted))

        return f"Boarded: {boarded} | Alighted: {alighted} | Net Change: {boarded - alighted}"


def reset_train(train_id="T101"):
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")

        train = conn.execute(
            "SELECT route_id FROM trains WHERE train_id=?",
            (train_id,)
        ).fetchone()

        if not train:
            return "Train not found"

        first_station = conn.execute(
            "SELECT station_id FROM route_stations WHERE route_id=? ORDER BY station_order LIMIT 1",
            (train[0],)
        ).fetchone()

        if not first_station:
            return "Route not found"

        conn.execute(
            "UPDATE trains SET current_station=?, train_status=? WHERE train_id=?",
            (first_station[0], "IDLE", train_id)
        )

        return f"Train {train_id} reset successfully"
