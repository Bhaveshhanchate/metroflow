import time
from config import COACHES
from camera_monitor import get_camera_status
from alert_manager import update_camera_alert, mark_stale_alert

def monitor_cameras():
    print("MetroFlow Camera Monitoring Started")

    previous = {}

    while True:
        for coach_id in COACHES:
            status = get_camera_status(coach_id)
            update_camera_alert(coach_id, status)
            if status == "OFFLINE":
                mark_stale_alert(coach_id)

            if previous.get(coach_id) != status:
                print(f"{coach_id} | {status}")
                previous[coach_id] = status

        time.sleep(5)

if __name__ == "__main__":
    try:
        monitor_cameras()
    except KeyboardInterrupt:
        print("Camera Monitoring Stopped")
