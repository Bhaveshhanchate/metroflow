import time
from db import get_db_connection
from station_simulation import arrive_train, depart_train, arrive_next_station, passenger_event


def run_simulation():
    print("MetroFlow Automatic Simulation Started")

    while True:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT train_status FROM trains WHERE train_id = %s", ("T101",))
        train = cursor.fetchone()
        cursor.close()
        conn.close()

        if not train:
            break

        if train[0] == "IDLE":
            result = arrive_train()
            print(result)
            if "arrived at" not in result:
                break

        elif train[0] == "ARRIVED":
            time.sleep(15)
            result = depart_train()
            print(result)

            if result == "Final station reached":
                break

            if "departed from" not in result:
                break

        elif train[0] == "IN_TRANSIT":
            time.sleep(20)
            result = arrive_next_station()
            print(result)

            if "arrived at" not in result:
                break

            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT coach_id, passenger_count FROM simulated_occupancy ORDER BY coach_id")
            coaches = cursor.fetchall()
            cursor.close()
            conn.close()

            for coach_id, count in coaches:
                print(passenger_event(5, min(3, count), coach_id=coach_id))

        else:
            break

    print("Simulation Stopped")


if __name__ == "__main__":
    try:
        run_simulation()
    except KeyboardInterrupt:
        print("Simulation Stopped")
