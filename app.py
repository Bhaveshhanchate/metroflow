from flask import Flask, Response, jsonify, render_template, request
import csv
import io
import os
import sqlite3
import time
from datetime import datetime, timezone
from config import COACHES
from guidance import recommend_coach

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
DB_PATH = "metroflow.db"
BOOT_ID = str(time.time_ns())
WATCH_FILES = [
    "app.py",
    os.path.join("templates", "admin.html"),
    os.path.join("static", "style.css"),
    os.path.join("static", "dashboard.js"),
]


def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def build_filter_clause(coach_id):
    if coach_id and coach_id != "ALL":
        return "WHERE coach_id = ?", [coach_id]
    return "", []


@app.route("/")
def home():
    return render_template("admin.html")


@app.route("/admin")
def admin():
    return render_template("admin.html")


@app.route("/api/crowd")
def crowd_data():
    coach_id = request.args.get("coach_id", "ALL").strip()
    limit = request.args.get("limit", default=10, type=int)
    limit = max(1, min(limit, 500))

    where_clause, params = build_filter_clause(coach_id)

    conn = get_db_connection()
    records = conn.execute(
        f"""
        SELECT * FROM crowd_records
        {where_clause}
        ORDER BY id DESC LIMIT ?
        """,
        (*params, limit),
    ).fetchall()
    conn.close()

    data = []
    for record in records:
        item = dict(record)
        item["occupancy"] = round(item["occupancy"], 1)
        data.append(item)

    return jsonify(data)


DEFAULT_COACHES = ["C1", "C2", "C3", "C4"]


def fetch_coaches_overview(conn):
    coaches = list(COACHES.keys())
    coaches_detail = []

    for cid in coaches:
        config = COACHES[cid]

        record = conn.execute("""
            SELECT * FROM crowd_records
            WHERE coach_id = ?
            ORDER BY id DESC LIMIT 1
        """, (cid,)).fetchone()

        if record:
            item = dict(record)
            item["occupancy"] = round(item["occupancy"], 1)
            item["has_data"] = True

            try:
                timestamp = datetime.fromisoformat(item["timestamp"])
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)

                age = (datetime.now(timezone.utc) - timestamp).total_seconds()
                item["camera_status"] = (
                    "ONLINE" if 0 <= age <= 15 else "OFFLINE"
                )
            except (TypeError, ValueError):
                item["camera_status"] = "OFFLINE"
        else:
            item = {
                "coach_id": cid,
                "passenger_count": 0,
                "capacity": config["capacity"],
                "occupancy": 0.0,
                "crowd_status": "NO DATA",
                "timestamp": None,
                "has_data": False,
                "camera_status": "OFFLINE"
            }

        item["position"] = config["position"]
        coaches_detail.append(item)

    eligible = [
        c for c in coaches_detail
        if c["has_data"]
        and c["camera_status"] == "ONLINE"
        and c["crowd_status"] != "CRITICAL"
        and c["occupancy"] <= 90
    ]

    suggested_coach = recommend_coach(eligible, 1)

    if suggested_coach:
        details = next(
            c for c in eligible
            if c["coach_id"] == suggested_coach["coach_id"]
        )
        suggested_coach = {**details, **suggested_coach}

    return coaches, coaches_detail, suggested_coach


@app.route("/api/guidance")
def passenger_guidance():
    try:
        position = int(request.args.get("position", "1"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid platform position"}), 400

    if position not in [1, 2, 3, 4]:
        return jsonify({"error": "Invalid platform position"}), 400

    conn = get_db_connection()
    _, coaches, _ = fetch_coaches_overview(conn)
    conn.close()

    eligible = [
        c for c in coaches
        if c["has_data"]
        and c["camera_status"] == "ONLINE"
        and c["crowd_status"] != "CRITICAL"
        and c["occupancy"] <= 90
    ]

    recommended = recommend_coach(eligible, position)

    return jsonify({
        "passenger_position": position,
        "recommended_coach": recommended,
        "message": "Recommended coach found" if recommended
        else "No reliable coach recommendation available"
    })


@app.route("/api/summary")
def crowd_summary():
    coach_id = request.args.get("coach_id", "ALL").strip()
    limit = request.args.get("limit", default=60, type=int)
    limit = max(1, min(limit, 500))

    where_clause, params = build_filter_clause(coach_id)

    conn = get_db_connection()
    coaches, coaches_detail, suggested_coach = fetch_coaches_overview(conn)

    recent_rows = conn.execute(
        f"""
        SELECT * FROM crowd_records
        {where_clause}
        ORDER BY id DESC LIMIT ?
        """,
        (*params, limit),
    ).fetchall()

    conn.close()

    if not recent_rows:
        return jsonify({
            "coaches": coaches,
            "coaches_detail": coaches_detail,
            "suggested_coach": suggested_coach,
            "total_readings": 0,
            "latest": None,
            "avg_passengers": 0,
            "peak_passengers": 0,
            "avg_occupancy": 0.0,
            "peak_occupancy": 0.0,
            "status_counts": {"LOW": 0, "MODERATE": 0, "HIGH": 0, "CRITICAL": 0},
        })

    latest = dict(recent_rows[0])
    latest["occupancy"] = round(latest["occupancy"], 1)

    total = len(recent_rows)
    passenger_counts = [r["passenger_count"] for r in recent_rows]
    occupancies = [r["occupancy"] for r in recent_rows]

    status_counts = {"LOW": 0, "MODERATE": 0, "HIGH": 0, "CRITICAL": 0}
    for r in recent_rows:
        st = (r["crowd_status"] or "").upper()
        if st in status_counts:
            status_counts[st] += 1

    return jsonify({
        "coaches": coaches,
        "coaches_detail": coaches_detail,
        "suggested_coach": suggested_coach,
        "total_readings": total,
        "latest": latest,
        "avg_passengers": round(sum(passenger_counts) / total, 1),
        "peak_passengers": max(passenger_counts),
        "avg_occupancy": round(sum(occupancies) / total, 1),
        "peak_occupancy": round(max(occupancies), 1),
        "status_counts": status_counts,
    })


@app.route("/api/export")
def export_csv():
    coach_id = request.args.get("coach_id", "ALL").strip()
    limit = request.args.get("limit", default=200, type=int)
    limit = max(1, min(limit, 2000))

    where_clause, params = build_filter_clause(coach_id)

    conn = get_db_connection()
    rows = conn.execute(
        f"""
        SELECT id, coach_id, passenger_count, capacity, occupancy, crowd_status, timestamp
        FROM crowd_records
        {where_clause}
        ORDER BY id DESC LIMIT ?
        """,
        (*params, limit),
    ).fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Coach ID", "Passengers", "Capacity", "Occupancy (%)", "Status", "Timestamp (UTC)"])
    for r in rows:
        writer.writerow([
            r["id"],
            r["coach_id"],
            r["passenger_count"],
            r["capacity"],
            round(r["occupancy"], 1),
            r["crowd_status"],
            r["timestamp"],
        ])

    filename = f"metroflow_{coach_id.lower()}_records.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.route("/api/coaches")
def coaches_overview():
    conn = get_db_connection()
    _, coaches_detail, suggested_coach = fetch_coaches_overview(conn)
    conn.close()

    return jsonify({
        "coaches": coaches_detail,
        "suggested_coach": suggested_coach,
    })


@app.route("/api/dev/version")
def dev_version():
    mtimes = []
    for path in WATCH_FILES:
        try:
            mtimes.append(str(os.stat(path).st_mtime_ns))
        except OSError:
            mtimes.append("0")
    return jsonify({"version": f"{BOOT_ID}:{'-'.join(mtimes)}"})


from station_api import station_api
app.register_blueprint(station_api)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

