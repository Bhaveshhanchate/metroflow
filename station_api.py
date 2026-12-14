from flask import Blueprint, jsonify, request
import random
from alert_manager import update_alert
from camera_monitor import get_camera_status
from crowd_status import stabilize_status
from db import db_session, format_ts, get_db_connection
from metro_network import (
    ALL_STATIONS,
    METRO_LINES,
    STATION_LINES,
    estimate_fare_inr,
    find_shortest_path,
    resolve_station_name,
)
from save_data import save_crowd_data
from station_simulation import (
    arrive_next_station,
    arrive_train,
    depart_train,
    passenger_event,
    reset_train,
)

station_api = Blueprint("station_api", __name__)


@station_api.route("/api/stations")
def list_stations():
    stations = [
        {
            "station_id": name,
            "station_name": f"{name} ({'/'.join(l.replace(' Line', '') for l in STATION_LINES[name])})",
            "lines": STATION_LINES[name],
        }
        for name in ALL_STATIONS
    ]
    return jsonify({"stations": stations})


@station_api.route("/api/journey")
def journey_plan():
    from_val = resolve_station_name(request.args.get("from", "Kempegowda Stn., Majestic").strip())
    to_val = resolve_station_name(request.args.get("to", "Whitefield (Kadugodi)").strip())

    path, lines_used = find_shortest_path(from_val, to_val)
    if path is None:
        return jsonify({"error": "Invalid station selection"}), 400

    stops = len(path) - 1
    fare_inr = estimate_fare_inr(stops)
    route_label = " -> ".join(lines_used) if lines_used else "Metro Network"
    direction = f"Towards {path[-1]}" if stops > 0 else "At Station"

    platform = 1
    if stops > 0 and lines_used:
        first_line = METRO_LINES.get(lines_used[0], [])
        if from_val in first_line and path[1] in first_line:
            platform = 1 if first_line.index(path[1]) > first_line.index(from_val) else 2

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT t.train_id, t.train_status, s.station_name
        FROM trains t
        JOIN stations s ON t.current_station = s.station_id
        WHERE t.train_id = %s
    """, ("T101",))
    train = cur.fetchone()
    cur.close()
    conn.close()

    upcoming_eta = "Next train in ~3 min"
    if train:
        curr_name = resolve_station_name(train["station_name"])
        if curr_name == "Majestic":
            curr_name = "Kempegowda Stn., Majestic"
        if curr_name == from_val:
            upcoming_eta = f"At {from_val} now"
        else:
            t_path, _ = find_shortest_path(curr_name, from_val)
            if t_path and len(t_path) > 1:
                t_stops = len(t_path) - 1
                if t_stops <= 6:
                    upcoming_eta = f"Arriving in ~{t_stops * 2} min ({t_stops} stop{'s' if t_stops > 1 else ''} away)"

    return jsonify({
        "from_station": from_val,
        "to_station": to_val,
        "route": route_label,
        "stops": stops,
        "estimated_minutes": stops * 2 if stops > 0 else 0,
        "fare_inr": fare_inr,
        "direction": direction,
        "platform": platform,
        "upcoming_eta": upcoming_eta,
        "path": path,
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


@station_api.route("/api/demo/step", methods=["POST"])
def demo_step():
    payload = request.get_json(silent=True) or {}
    mode = (payload.get("mode") or "normal").strip().lower()
    capacity = 20

    if mode == "reset":
        train_msg = reset_train()
        with db_session() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE alerts SET status = 'RESOLVED' WHERE status IN ('ACTIVE', 'UNVERIFIED')")
            cur.close()
        counts = {"C1": 4, "C2": 6, "C3": 5, "C4": 3}
        for cid, cnt in counts.items():
            occ = (cnt / capacity) * 100
            st = stabilize_status(occ)
            save_crowd_data(cid, cnt, capacity, occ, st)
            update_alert(cid, occ, st)
        return jsonify({"ok": True, "mode": mode, "train_event": train_msg})

    if mode == "rush_hour":
        counts = {"C1": 15, "C2": 19, "C3": 16, "C4": 5}
        for cid, cnt in counts.items():
            occ = (cnt / capacity) * 100
            st = stabilize_status(occ)
            save_crowd_data(cid, cnt, capacity, occ, st)
            update_alert(cid, occ, st)
        return jsonify({
            "ok": True,
            "mode": mode,
            "train_event": "Rush hour surge simulated: Coach C2 CRITICAL (95%), Coach C4 recommended",
        })

    # Normal live simulation step: update 4 coaches + advance train along route
    counts = {
        "C1": random.randint(4, 14),
        "C2": random.randint(6, 17),
        "C3": random.randint(5, 15),
        "C4": random.randint(2, 10),
    }
    for cid, cnt in counts.items():
        occ = (cnt / capacity) * 100
        st = stabilize_status(occ)
        save_crowd_data(cid, cnt, capacity, occ, st)
        update_alert(cid, occ, st)

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT train_status FROM trains WHERE train_id = %s", ("T101",))
    row = cur.fetchone()
    cur.close()
    conn.close()

    status = row[0] if row else "IDLE"
    if status == "IDLE":
        train_msg = arrive_train()
        passenger_event(random.randint(4, 12), random.randint(1, 5))
    elif status == "ARRIVED":
        train_msg = depart_train()
        if train_msg == "Final station reached":
            reset_train()
            train_msg = arrive_train()
            passenger_event(random.randint(4, 10), random.randint(1, 4))
    elif status == "IN_TRANSIT":
        train_msg = arrive_next_station()
        passenger_event(random.randint(3, 11), random.randint(2, 7))
    else:
        train_msg = reset_train()

    return jsonify({"ok": True, "mode": "normal", "train_event": train_msg})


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
