from flask_socketio import SocketIO
from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for
from functools import wraps
from werkzeug.security import check_password_hash, generate_password_hash
import csv
import io
import os
import time
from datetime import datetime, timezone
from config import COACHES
from db import initialize_simulated_coaches, db_session, ensure_database_and_tables, format_ts, get_db_connection
from guidance import recommend_coach

app = Flask(__name__)
socketio = SocketIO(app, async_mode="threading")
app.secret_key = os.environ["METROFLOW_SECRET_KEY"]
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
BOOT_ID = str(time.time_ns())
WATCH_FILES = [
    "app.py",
    os.path.join("templates", "admin.html"),
    os.path.join("templates", "login.html"),
    os.path.join("templates", "register.html"),
    os.path.join("static", "style.css"),
    os.path.join("static", "dashboard.js"),
]


try:
    ensure_database_and_tables()
    initialize_simulated_coaches()
except Exception as exc:
    print(f"[MetroFlow] MySQL init skipped/failed (check .env credentials): {exc}")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("register"))
        return view(*args, **kwargs)
    return wrapped


def build_filter_clause(coach_id):
    if coach_id and coach_id != "ALL":
        return "WHERE coach_id = %s", [coach_id]
    return "", []


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("home"))

    error = None
    registered = request.args.get("registered") == "1"

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")

        if not identifier or not password:
            error = "Please enter your username/email and password."
        else:
            conn = get_db_connection()
            cur = conn.cursor(dictionary=True)
            cur.execute(
                "SELECT * FROM users WHERE LOWER(username) = LOWER(%s) OR LOWER(email) = LOWER(%s)",
                (identifier, identifier),
            )
            user = cur.fetchone()
            cur.close()
            conn.close()

            if user and check_password_hash(user["password_hash"], password):
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                return redirect(url_for("home"))
            error = "Invalid username/email or password."

    return render_template("login.html", error=error, registered=registered)


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("home"))

    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        has_upper = any(ch.isupper() for ch in username)
        has_lower = any(ch.islower() for ch in username)
        has_digit = any(ch.isdigit() for ch in username)

        if not username or not email or not password:
            error = "All fields are required."
        elif len(username) < 5 or not (has_upper and has_lower and has_digit):
            error = "Username must be at least 5 characters and include uppercase, lowercase, and a number."
        elif "@" not in email or "." not in email:
            error = "Please enter a valid email address."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        elif password != confirm_password:
            error = "Passwords do not match."
        else:
            with db_session() as conn:
                cur = conn.cursor(dictionary=True)
                cur.execute(
                    "SELECT id FROM users WHERE LOWER(username) = LOWER(%s)",
                    (username,),
                )
                existing_user = cur.fetchone()
                if existing_user:
                    cur.close()
                    error = "This username is already taken. Please choose another."
                else:
                    cur.execute(
                        "SELECT id FROM users WHERE LOWER(email) = LOWER(%s)",
                        (email,),
                    )
                    existing_email = cur.fetchone()
                    if existing_email:
                        cur.close()
                        error = "This email is already registered."
                    else:
                        cur.execute(
                            "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                            (username, email, generate_password_hash(password)),
                        )
                        cur.close()
                        return redirect(url_for("login", registered=1))

    return render_template("register.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def home():
    return render_template("admin.html", username=session.get("username"))


@app.route("/admin")
@login_required
def admin():
    return render_template("admin.html", username=session.get("username"))


@app.route("/api/crowd")
def crowd_data():
    coach_id = request.args.get("coach_id", "ALL").strip()
    limit = request.args.get("limit", default=10, type=int)
    limit = max(1, min(limit, 500))

    where_clause, params = build_filter_clause(coach_id)

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute(
        f"""
        SELECT * FROM crowd_records
        {where_clause}
        ORDER BY id DESC LIMIT %s
        """,
        (*params, limit),
    )
    records = cur.fetchall()
    cur.close()
    conn.close()

    data = []
    for record in records:
        record["occupancy"] = round(record["occupancy"], 1)
        record["timestamp"] = format_ts(record["timestamp"])
        data.append(record)

    return jsonify(data)


DEFAULT_COACHES = ["C1", "C2", "C3", "C4"]


def compute_seat_standing(passenger_count, capacity, seats_total=None):
    if seats_total is None:
        seats_total = round(capacity * 0.6)
    seats_total = min(seats_total, capacity)
    standing_total = max(0, capacity - seats_total)
    seats_occupied = min(passenger_count, seats_total)
    seats_available = max(0, seats_total - seats_occupied)
    standing_passengers = max(0, passenger_count - seats_total)
    standing_available = max(0, standing_total - standing_passengers)
    return {
        "seats_total": seats_total,
        "seats_occupied": seats_occupied,
        "seats_available": seats_available,
        "standing_total": standing_total,
        "standing_passengers": standing_passengers,
        "standing_available": standing_available,
    }


def fetch_coaches_overview(conn):
    coaches = list(COACHES.keys())
    coaches_detail = []
    cur = conn.cursor(dictionary=True)

    for cid in coaches:
        config = COACHES[cid]

        cur.execute("""
            SELECT * FROM crowd_records
            WHERE coach_id = %s
            ORDER BY id DESC LIMIT 1
        """, (cid,))
        record = cur.fetchone()

        if record:
            item = dict(record)
            item["occupancy"] = round(item["occupancy"], 1)
            item["has_data"] = True

            try:
                ts_val = item["timestamp"]
                timestamp = ts_val if isinstance(ts_val, datetime) else datetime.fromisoformat(str(ts_val))
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)

                age = (datetime.now(timezone.utc) - timestamp).total_seconds()
                item["camera_status"] = (
                    "ONLINE" if 0 <= age <= 15 else "OFFLINE"
                )
            except (TypeError, ValueError):
                item["camera_status"] = "OFFLINE"

            item["timestamp"] = format_ts(item["timestamp"])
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
        item.update(
            compute_seat_standing(
                item["passenger_count"],
                item["capacity"],
                config.get("seats"),
            )
        )
        coaches_detail.append(item)

    cur.close()

    suggested_coach = select_suggested_coach(coaches_detail, 1)
    return coaches, coaches_detail, suggested_coach


def select_suggested_coach(coaches_detail, position=1):
    eligible_online = [
        c for c in coaches_detail
        if c["has_data"]
        and c["camera_status"] == "ONLINE"
        and c["crowd_status"] != "CRITICAL"
        and c["occupancy"] <= 90
    ]
    rec = recommend_coach(eligible_online, position)
    if rec:
        details = next(c for c in eligible_online if c["coach_id"] == rec["coach_id"])
        return {**details, **rec, "stale": False}

    return None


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

    recommended = select_suggested_coach(coaches, position)

    return jsonify({
        "passenger_position": position,
        "recommended_coach": recommended,
        "message": "Recommended coach found" if recommended
        else "No live coach available for recommendation"
    })


@app.route("/api/summary")
def crowd_summary():
    coach_id = request.args.get("coach_id", "ALL").strip()
    limit = request.args.get("limit", default=60, type=int)
    limit = max(1, min(limit, 500))

    where_clause, params = build_filter_clause(coach_id)

    conn = get_db_connection()
    coaches, coaches_detail, suggested_coach = fetch_coaches_overview(conn)

    cur = conn.cursor(dictionary=True)
    cur.execute(
        f"""
        SELECT * FROM crowd_records
        {where_clause}
        ORDER BY id DESC LIMIT %s
        """,
        (*params, limit),
    )
    recent_rows = cur.fetchall()
    cur.close()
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
    latest["timestamp"] = format_ts(latest["timestamp"])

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
    cur = conn.cursor(dictionary=True)
    cur.execute(
        f"""
        SELECT id, coach_id, passenger_count, capacity, occupancy, crowd_status, timestamp
        FROM crowd_records
        {where_clause}
        ORDER BY id DESC LIMIT %s
        """,
        (*params, limit),
    )
    rows = cur.fetchall()
    cur.close()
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
            format_ts(r["timestamp"]),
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


@socketio.on("connect")
def handle_socket_connect(auth=None):
    if "user_id" not in session:
        return False


def broadcast_live_updates():
    previous = None

    while True:
        try:
            with db_session() as conn:
                _, coaches, suggested = fetch_coaches_overview(conn)

            payload = {
                "coaches": coaches,
                "suggested_coach": suggested
            }

            if payload != previous:
                socketio.emit("crowd_update", payload)
                previous = payload

        except Exception:
            app.logger.exception("Live update failed")

        socketio.sleep(2)



@app.before_request
def protect_api_endpoints():
    if request.path.startswith("/api/"):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required"}), 401


if __name__ == "__main__":
    socketio.start_background_task(broadcast_live_updates)
    socketio.run(app, host="127.0.0.1", port=5000, debug=False, allow_unsafe_werkzeug=True)

