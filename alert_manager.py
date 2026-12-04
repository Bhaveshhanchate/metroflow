from db import db_session


def update_alert(coach_id, occupancy, crowd_status):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id FROM alerts
            WHERE coach_id = %s AND alert_type = 'OVERCROWDING'
            AND status IN ('ACTIVE', 'UNVERIFIED')
        """, (coach_id,))
        active = cur.fetchone()

        if crowd_status == "CRITICAL":
            message = f"Coach {coach_id} is overcrowded ({occupancy:.1f}%)"

            if not active:
                cur.execute("""
                    INSERT INTO alerts
                    (coach_id, alert_type, message, occupancy)
                    VALUES (%s, %s, %s, %s)
                """, (coach_id, "OVERCROWDING", message, occupancy))
                print(f"ALERT: {message}")
            else:
                cur.execute("""
                    UPDATE alerts SET occupancy = %s, message = %s, status = 'ACTIVE'
                    WHERE id = %s
                """, (occupancy, message, active[0]))

        elif active:
            cur.execute(
                "UPDATE alerts SET status = 'RESOLVED' WHERE id = %s",
                (active[0],),
            )
            print(f"Alert resolved for {coach_id}")

        cur.close()


def update_camera_alert(coach_id, camera_status):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id FROM alerts
            WHERE coach_id = %s AND alert_type = 'CAMERA_OFFLINE'
            AND status = 'ACTIVE'
        """, (coach_id,))
        active = cur.fetchone()

        if camera_status == "OFFLINE" and not active:
            cur.execute("""
                INSERT INTO alerts
                (coach_id, alert_type, message, occupancy)
                VALUES (%s, %s, %s, %s)
            """, (
                coach_id,
                "CAMERA_OFFLINE",
                f"Coach {coach_id} camera has no recent readings",
                0,
            ))

        elif camera_status == "ONLINE" and active:
            cur.execute(
                "UPDATE alerts SET status = 'RESOLVED' WHERE id = %s",
                (active[0],),
            )

        cur.close()


def mark_stale_alert(coach_id):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("""
            UPDATE alerts
            SET status = 'UNVERIFIED'
            WHERE coach_id = %s
            AND alert_type = 'OVERCROWDING'
            AND status = 'ACTIVE'
        """, (coach_id,))
        cur.close()
