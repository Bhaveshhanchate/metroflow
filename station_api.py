from flask import Blueprint, jsonify, request
from camera_monitor import get_camera_status
from db import format_ts, get_db_connection

station_api = Blueprint("station_api", __name__)


@station_api.route("/api/stations")
def list_stations():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT rs.station_id, s.station_name, rs.station_order, r.route_name
        FROM route_stations rs
        JOIN stations s ON rs.station_id = s.station_id
        JOIN routes r ON rs.route_id = r.route_id
        ORDER BY rs.station_order ASC
    """)
    stations = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify({"stations": stations})


@station_api.route("/api/journey")
def journey_plan():
    from_id = request.args.get("from", "S01").strip()
    to_id = request.args.get("to", "S05").strip()

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT rs.station_id, s.station_name, rs.station_order, r.route_name
        FROM route_stations rs
        JOIN stations s ON rs.station_id = s.station_id
        JOIN routes r ON rs.route_id = r.route_id
        ORDER BY rs.station_order ASC
    """)
    stations = cur.fetchall()
    cur.execute("""
        SELECT t.train_id, t.train_status, t.current_station, s.station_name, rs.station_order
        FROM trains t
        JOIN stations s ON t.current_station = s.station_id
        JOIN route_stations rs ON t.route_id = rs.route_id AND t.current_station = rs.station_id
        WHERE t.train_id = %s
    """, ("T101",))
    train = cur.fetchone()
    cur.close()
    conn.close()

    by_id = {st["station_id"]: st for st in stations}
    if from_id not in by_id or to_id not in by_id:
        return jsonify({"error": "Invalid station selection"}), 400

    start = by_id[from_id]
    end = by_id[to_id]
    stops = abs(end["station_order"] - start["station_order"])

    if start["station_order"] <= end["station_order"]:
        segment = [s for s in stations if start["station_order"] <= s["station_order"] <= end["station_order"]]
        direction = f"Towards {stations[-1]['station_name']}" if stations else ""
        platform = 1
    else:
        segment = [s for s in reversed(stations) if end["station_order"] <= s["station_order"] <= start["station_order"]]
        direction = f"Towards {stations[0]['station_name']}" if stations else ""
        platform = 2

    upcoming_eta = "Schedule active"
    if train:
        diff = start["station_order"] - train["station_order"]
        if diff == 0:
            upcoming_eta = f"At {start['station_name']} now"
        elif diff > 0 and platform == 1:
            upcoming_eta = f"Arriving in ~{diff * 3} min ({diff} stop{'s' if diff > 1 else ''} away)"
        elif diff < 0 and platform == 2:
            d = abs(diff)
            upcoming_eta = f"Arriving in ~{d * 3} min ({d} stop{'s' if d > 1 else ''} away)"
        else:
            upcoming_eta = "Next train in ~6 min"

    return jsonify({
        "from_station": start["station_name"],
        "to_station": end["station_name"],
        "route": start["route_name"],
        "stops": stops,
        "estimated_minutes": stops * 3,
        "fare_inr": 0 if stops == 0 else 10 + (stops * 5),
        "direction": direction,
        "platform": platform,
        "upcoming_eta": upcoming_eta,
        "path": [s["station_name"] for s in segment],
    })


@station_api.route("/api/train/status")
def train_status():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT t.train_id, r.route_name,
               t.route_id, t.current_station,
               s.station_name, t.train_status
        FROM trains t
        JOIN routes r ON t.route_id = r.route_id
        JOIN stations s ON t.current_station = s.station_id
        WHERE t.train_id = %s
    """, ("T101",))
    train = cur.fetchone()

    if not train:
        cur.close()
        conn.close()
        return jsonify({"error": "Train not found"}), 404

    cur.execute("""
        SELECT s.station_name
        FROM route_stations rs
        JOIN stations s ON rs.station_id = s.station_id
        WHERE rs.route_id = %s AND rs.station_order > (
            SELECT station_order FROM route_stations
            WHERE route_id = %s AND station_id = %s
        )
        ORDER BY rs.station_order LIMIT 1
    """, (train["route_id"], train["route_id"], train["current_station"]))
    next_station = cur.fetchone()

    cur.close()
    conn.close()

    return jsonify({
        "train_id": train["train_id"],
        "route": train["route_name"],
        "current_station": train["station_name"],
        "next_station": next_station["station_name"] if next_station else None,
        "status": train["train_status"],
        "simulation": True,
    })


@station_api.route("/api/train/events")
def train_events():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT e.id, e.train_id, s.station_name,
               e.event_type, e.boarded, e.alighted,
               e.timestamp
        FROM station_events e
        JOIN stations s ON e.station_id = s.station_id
        WHERE e.train_id = %s
        ORDER BY e.id DESC
        LIMIT 20
    """, ("T101",))
    events = cur.fetchall()

    cur.close()
    conn.close()

    formatted = []
    for ev in events:
        ev["timestamp"] = format_ts(ev["timestamp"])
        formatted.append(ev)

    return jsonify({
        "simulation": True,
        "events": formatted,
    })


@station_api.route("/api/alerts")
def crowd_alerts():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT * FROM alerts
        ORDER BY id DESC
        LIMIT 50
    """)
    alerts = cur.fetchall()

    cur.execute("SELECT COUNT(*) AS cnt FROM alerts WHERE status = 'ACTIVE'")
    active_count = cur.fetchone()["cnt"]

    cur.close()
    conn.close()

    formatted = []
    for alert in alerts:
        alert["occupancy"] = round(alert["occupancy"], 1)
        alert["timestamp"] = format_ts(alert["timestamp"])
        formatted.append(alert)

    return jsonify({
        "active_count": active_count,
        "alerts": formatted,
    })


@station_api.route("/api/cameras")
def camera_status_api():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM cameras ORDER BY coach_id")
    cameras = cur.fetchall()
    cur.close()
    conn.close()

    result = []
    for camera in cameras:
        camera["status"] = get_camera_status(camera["coach_id"])
        result.append(camera)

    return jsonify({"cameras": result})


@station_api.route("/api/simulation/occupancy")
def simulation_occupancy():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    try:
        cur.execute("""
            SELECT coach_id, passenger_count, capacity,
                   occupancy, crowd_status, updated_at
            FROM simulated_occupancy
            ORDER BY coach_id
        """)
        coaches = cur.fetchall()

        for coach in coaches:
            coach["updated_at"] = format_ts(coach["updated_at"])

        return jsonify({
            "simulation": True,
            "coaches": coaches
        })
    finally:
        cur.close()
        conn.close()
