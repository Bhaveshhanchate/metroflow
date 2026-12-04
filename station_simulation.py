from db import db_session


def arrive_train(train_id="T101"):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT current_station, train_status FROM trains WHERE train_id = %s FOR UPDATE",
            (train_id,),
        )
        train = cur.fetchone()

        if not train:
            cur.close()
            return "Train not found"

        station_id, status = train

        if status == "ARRIVED":
            cur.close()
            return "Train already arrived"

        if status != "IDLE":
            cur.close()
            return "Invalid train status for initial arrival"

        cur.execute(
            "UPDATE trains SET train_status = %s WHERE train_id = %s",
            ("ARRIVED", train_id),
        )
        cur.execute(
            "INSERT INTO station_events (train_id, station_id, event_type) VALUES (%s, %s, %s)",
            (train_id, station_id, "ARRIVAL"),
        )
        cur.execute(
            "SELECT station_name FROM stations WHERE station_id = %s",
            (station_id,),
        )
        station = cur.fetchone()
        cur.close()
        return f"Train {train_id} arrived at {station[0]}"


def depart_train(train_id="T101"):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT current_station, train_status, route_id FROM trains WHERE train_id = %s FOR UPDATE",
            (train_id,),
        )
        train = cur.fetchone()

        if not train:
            cur.close()
            return "Train not found"

        station_id, status, route_id = train

        if status != "ARRIVED":
            cur.close()
            return "Train must arrive before departure"

        cur.execute("""
            SELECT station_id FROM route_stations
            WHERE route_id = %s AND station_order > (
                SELECT station_order FROM route_stations
                WHERE route_id = %s AND station_id = %s
            )
            ORDER BY station_order LIMIT 1
        """, (route_id, route_id, station_id))
        next_station = cur.fetchone()

        if not next_station:
            cur.close()
            return "Final station reached"

        cur.execute(
            "UPDATE trains SET train_status = %s WHERE train_id = %s",
            ("IN_TRANSIT", train_id),
        )
        cur.execute(
            "INSERT INTO station_events (train_id, station_id, event_type) VALUES (%s, %s, %s)",
            (train_id, station_id, "DEPARTURE"),
        )
        cur.execute(
            "SELECT station_name FROM stations WHERE station_id = %s",
            (station_id,),
        )
        station = cur.fetchone()
        cur.close()
        return f"Train {train_id} departed from {station[0]}"


def arrive_next_station(train_id="T101"):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT current_station, train_status, route_id FROM trains WHERE train_id = %s FOR UPDATE",
            (train_id,),
        )
        train = cur.fetchone()

        if not train:
            cur.close()
            return "Train not found"

        station_id, status, route_id = train

        if status != "IN_TRANSIT":
            cur.close()
            return "Train is not in transit"

        cur.execute("""
            SELECT rs.station_id, s.station_name
            FROM route_stations rs
            JOIN stations s ON rs.station_id = s.station_id
            WHERE rs.route_id = %s AND rs.station_order > (
                SELECT station_order FROM route_stations
                WHERE route_id = %s AND station_id = %s
            )
            ORDER BY rs.station_order LIMIT 1
        """, (route_id, route_id, station_id))
        next_station = cur.fetchone()

        if not next_station:
            cur.close()
            return "Final station reached"

        next_id, next_name = next_station

        cur.execute(
            "UPDATE trains SET current_station = %s, train_status = %s WHERE train_id = %s",
            (next_id, "ARRIVED", train_id),
        )
        cur.execute(
            "INSERT INTO station_events (train_id, station_id, event_type) VALUES (%s, %s, %s)",
            (train_id, next_id, "ARRIVAL"),
        )
        cur.close()
        return f"Train {train_id} arrived at {next_name}"


def passenger_event(boarded, alighted, train_id="T101"):
    if type(boarded) is not int or type(alighted) is not int:
        return "Invalid passenger count"

    if boarded < 0 or alighted < 0:
        return "Passenger count cannot be negative"

    with db_session() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT current_station, train_status FROM trains WHERE train_id = %s FOR UPDATE",
            (train_id,),
        )
        train = cur.fetchone()

        if not train:
            cur.close()
            return "Train not found"

        station_id, status = train

        if status != "ARRIVED":
            cur.close()
            return "Train must be at a station"

        cur.execute("""
            INSERT INTO station_events
            (train_id, station_id, event_type, boarded, alighted)
            VALUES (%s, %s, %s, %s, %s)
        """, (train_id, station_id, "PASSENGER_MOVEMENT", boarded, alighted))
        cur.close()
        return f"Boarded: {boarded} | Alighted: {alighted} | Net Change: {boarded - alighted}"


def reset_train(train_id="T101"):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT route_id FROM trains WHERE train_id = %s FOR UPDATE",
            (train_id,),
        )
        train = cur.fetchone()

        if not train:
            cur.close()
            return "Train not found"

        cur.execute(
            "SELECT station_id FROM route_stations WHERE route_id = %s ORDER BY station_order LIMIT 1",
            (train[0],),
        )
        first_station = cur.fetchone()

        if not first_station:
            cur.close()
            return "Route not found"

        cur.execute(
            "UPDATE trains SET current_station = %s, train_status = %s WHERE train_id = %s",
            (first_station[0], "IDLE", train_id),
        )
        cur.close()
        return f"Train {train_id} reset successfully"


if __name__ == "__main__":
    print(arrive_train())
