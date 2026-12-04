from db import db_session


def save_crowd_data(coach_id, count, capacity, occupancy, status):
    with db_session() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO crowd_records
            (coach_id, passenger_count, capacity, occupancy, crowd_status)
            VALUES (%s, %s, %s, %s, %s)
        """, (coach_id, count, capacity, occupancy, status))
        cursor.close()
