import sqlite3

def update_alert(coach_id, occupancy, crowd_status):
    with sqlite3.connect("metroflow.db", timeout=10) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")

        active = conn.execute("""
            SELECT id FROM alerts
            WHERE coach_id=? AND alert_type='OVERCROWDING'
            AND status IN ('ACTIVE', 'UNVERIFIED')
        """, (coach_id,)).fetchone()

        if crowd_status == "CRITICAL":
            message = f"Coach {coach_id} is overcrowded ({occupancy:.1f}%)"

            if not active:
                conn.execute("""
                    INSERT INTO alerts
                    (coach_id, alert_type, message, occupancy)
                    VALUES (?, ?, ?, ?)
                """, (coach_id, "OVERCROWDING", message, occupancy))

                print(f"ALERT: {message}")

            else:
                conn.execute("""
                    UPDATE alerts SET occupancy=?, message=?, status='ACTIVE'
                    WHERE id=?
                """, (occupancy, message, active[0]))

        elif active:
            conn.execute("""
                UPDATE alerts SET status='RESOLVED'
                WHERE id=?
            """, (active[0],))

            print(f"Alert resolved for {coach_id}")

def update_camera_alert(coach_id, camera_status):
    with sqlite3.connect("metroflow.db", timeout=10) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")

        active = conn.execute("""
            SELECT id FROM alerts
            WHERE coach_id=? AND alert_type='CAMERA_OFFLINE'
            AND status='ACTIVE'
        """, (coach_id,)).fetchone()

        if camera_status == "OFFLINE" and not active:
            conn.execute("""
                INSERT INTO alerts
                (coach_id, alert_type, message, occupancy)
                VALUES (?, ?, ?, ?)
            """, (
                coach_id,
                "CAMERA_OFFLINE",
                f"Coach {coach_id} camera has no recent readings",
                0
            ))

        elif camera_status == "ONLINE" and active:
            conn.execute("""
                UPDATE alerts SET status='RESOLVED'
                WHERE id=?
            """, (active[0],))

def mark_stale_alert(coach_id):
    with sqlite3.connect("metroflow.db", timeout=10) as conn:
        conn.execute("""
            UPDATE alerts
            SET status='UNVERIFIED'
            WHERE coach_id=?
            AND alert_type='OVERCROWDING'
            AND status='ACTIVE'
        """, (coach_id,))
