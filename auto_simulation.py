import time
import sqlite3
from station_simulation import arrive_train, depart_train, arrive_next_station, passenger_event

def run_simulation():
    print("MetroFlow Automatic Simulation Started")

    while True:
        with sqlite3.connect("metroflow.db") as conn:
            train = conn.execute(
                "SELECT train_status FROM trains WHERE train_id='T101'"
            ).fetchone()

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

            print(passenger_event(5, 3))

        else:
            break

    print("Simulation Stopped")

if __name__ == "__main__":
    try:
        run_simulation()
    except KeyboardInterrupt:
        print("Simulation Stopped")
