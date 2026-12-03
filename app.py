from flask import Flask, Response, jsonify, render_template, request
import csv
import io
import os
import sqlite3
import time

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
    """Return all coach IDs, per-coach latest status, and the least-crowded suggested coach."""
    db_coaches = [
        row["coach_id"]
        for row in conn.execute(
            "SELECT DISTINCT coach_id FROM crowd_records ORDER BY coach_id ASC"
        ).fetchall()
    ]
    coaches = list(DEFAULT_COACHES)
    for c in db_coaches:
        if c not in coaches:
            coaches.append(c)

    latest_per_coach_rows = conn.execute("""
        SELECT * FROM crowd_records
        WHERE id IN (
            SELECT MAX(id) FROM crowd_records GROUP BY coach_id
        )
    """).fetchall()
    latest_by_coach = {row["coach_id"]: dict(row) for row in latest_per_coach_rows}

    coaches_detail = []
    for cid in coaches:
        rec = latest_by_coach.get(cid)
        if rec:
            coaches_detail.append({
                "coach_id": cid,
                "passenger_count": rec["passenger_count"],
                "capacity": rec["capacity"],
                "occupancy": round(rec["occupancy"], 1),
                "crowd_status": rec["crowd_status"],
                "timestamp": rec["timestamp"],
                "has_data": True,
            })
        else:
            coaches_detail.append({
                "coach_id": cid,
                "passenger_count": 0,
                "capacity": 20,
                "occupancy": 0.0,
                "crowd_status": "NO DATA",
                "timestamp": None,
                "has_data": False,
            })

    active_coaches = [c for c in coaches_detail if c["has_data"]]
    suggested_coach = (
        min(active_coaches, key=lambda c: (c["occupancy"], c["passenger_count"], c["coach_id"]))
        if active_coaches
        else None
    )
    return coaches, coaches_detail, suggested_coach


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


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
