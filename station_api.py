from flask import Blueprint, jsonify
import sqlite3

station_api = Blueprint("station_api", __name__)

@station_api.route("/api/train/status")
def train_status():
    with sqlite3.connect("metroflow.db", timeout=10) as conn:
        conn.row_factory = sqlite3.Row

        train = conn.execute("""
            SELECT t.train_id, r.route_name,
                   t.route_id, t.current_station,
                   s.station_name, t.train_status
            FROM trains t
            JOIN routes r ON t.route_id = r.route_id
            JOIN stations s ON t.current_station = s.station_id
            WHERE t.train_id = ?
        """, ("T101",)).fetchone()

        if not train:
            return jsonify({"error": "Train not found"}), 404

        next_station = conn.execute("""
            SELECT s.station_name
            FROM route_stations rs
            JOIN stations s ON rs.station_id = s.station_id
            WHERE rs.route_id = ? AND rs.station_order > (
                SELECT station_order FROM route_stations
                WHERE route_id = ? AND station_id = ?
            )
            ORDER BY rs.station_order LIMIT 1
        """, (train["route_id"], train["route_id"],
              train["current_station"])).fetchone()

        return jsonify({
            "train_id": train["train_id"],
            "route": train["route_name"],
            "current_station": train["station_name"],
            "next_station": next_station[0] if next_station else None,
            "status": train["train_status"],
            "simulation": True
        })

@station_api.route("/api/train/events")
def train_events():
    with sqlite3.connect("metroflow.db", timeout=10) as conn:
        conn.row_factory = sqlite3.Row

        events = conn.execute("""
            SELECT e.id, e.train_id, s.station_name,
                   e.event_type, e.boarded, e.alighted,
                   e.timestamp
            FROM station_events e
            JOIN stations s ON e.station_id = s.station_id
            WHERE e.train_id = ?
            ORDER BY e.id DESC
            LIMIT 20
        """, ("T101",)).fetchall()

        return jsonify({
            "simulation": True,
            "events": [dict(event) for event in events]
        })

@station_api.route("/api/alerts")
def crowd_alerts():
    with sqlite3.connect("metroflow.db", timeout=10) as conn:
        conn.row_factory = sqlite3.Row

        alerts = conn.execute("""
            SELECT * FROM alerts
            ORDER BY id DESC
            LIMIT 50
        """).fetchall()

        active_count = conn.execute("""
            SELECT COUNT(*) FROM alerts
            WHERE status='ACTIVE'
        """).fetchone()[0]

        return jsonify({
            "active_count": active_count,
            "alerts": [{**dict(alert), "occupancy": round(alert["occupancy"], 1)} for alert in alerts]
        })

from camera_monitor import get_camera_status

@station_api.route("/api/cameras")
def camera_status_api():
    with sqlite3.connect("metroflow.db", timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        cameras = conn.execute(
            "SELECT * FROM cameras ORDER BY coach_id"
        ).fetchall()

    result = []

    for camera in cameras:
        item = dict(camera)
        item["status"] = get_camera_status(item["coach_id"])
        result.append(item)

    return jsonify({"cameras": result})
