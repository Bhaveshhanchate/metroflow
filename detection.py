from alert_manager import update_alert
import os
import cv2
from latest_frame import LatestFrame
import argparse
from config import COACHES
import time
from ultralytics import YOLO
from collections import deque
from save_data import save_crowd_data
from hybrid_detection import hybrid_count
from crowd_status import stabilize_status

model = YOLO("yolov8s.pt")
video_source = os.getenv("METROFLOW_VIDEO_SOURCE", "0")
if video_source.isdecimal():
    video_source = int(video_source)
cap = LatestFrame(video_source)

parser = argparse.ArgumentParser()
parser.add_argument("--coach", choices=COACHES.keys(), default="C1")
args = parser.parse_args()
coach_id = args.coach
capacity = COACHES[coach_id]["capacity"]
count_history = deque(maxlen=5)
stable_count = None
pending_count = None
pending_since = 0
last_saved = 0
previous_status = None

cv2.namedWindow("MetroFlow - AI Tracking", cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
cv2.resizeWindow("MetroFlow - AI Tracking", 960, 540)

fps_frames = 0
fps_start = time.perf_counter()

try:
    while True:
        frame_start = time.perf_counter()
        ret, frame = cap.read()
    
        if not ret:
            print(f"{coach_id} Camera Disconnected. Retrying...")
            cap.release()
    
            count_history.clear()
            stable_count = None
            pending_count = None
            pending_since = 0
            previous_status = None
            last_saved = 0
    
            if hasattr(model.predictor, "trackers"):
                for tracker in model.predictor.trackers:
                    tracker.reset()
    
            if cv2.waitKey(5000) & 0xFF == ord("q"):
                break
    
            cap = LatestFrame(video_source)
    
            if cap.isOpened():
                print(f"{coach_id} Camera Reconnected")
    
            continue
    
        results = model.track(
            frame,
            persist=True,
            tracker="bytetrack.yaml",
            classes=[0],
            conf=0.3,
            imgsz=960,
            verbose=False
        )
    
        boxes = results[0].boxes
        person_boxes = boxes.xyxy.cpu().numpy()
        raw_count, extra_faces = hybrid_count(frame, person_boxes)
    
        count_history.append(raw_count)
        candidate = round(sum(count_history) / len(count_history))
    
        if stable_count is None:
            stable_count = candidate
    
        if candidate == stable_count:
            pending_count = None
        elif candidate != pending_count:
            pending_count = candidate
            pending_since = time.monotonic()
        elif time.monotonic() - pending_since >= 1:
            stable_count = candidate
            pending_count = None
    
        count = stable_count
    
        occupancy = (count / capacity) * 100
    
        status = stabilize_status(occupancy, previous_status)
        previous_status = status
    
        colors = {
            "LOW": (0, 255, 0),
            "MODERATE": (0, 255, 255),
            "HIGH": (0, 165, 255),
            "CRITICAL": (0, 0, 255)
        }
    
        color = colors[status]
        if time.monotonic() - last_saved >= 5:
            save_crowd_data(coach_id, count, capacity, occupancy, status)
            update_alert(coach_id, occupancy, status)
            print(f"Data Saved: {coach_id} | {count} | {occupancy:.1f}% | {status}")
            last_saved = time.monotonic()
    
        frame = results[0].plot()
        for x, y, w, h in extra_faces:
            cv2.rectangle(frame, (x, y), (x+w, y+h), (0,255,0), 2)
    
        cv2.putText(frame, f"Passengers: {count}/{capacity}",
                    (20, 40), cv2.FONT_HERSHEY_SIMPLEX,
                    1, color, 2)
    
        cv2.putText(frame, f"Occupancy: {occupancy:.1f}%",
                    (20, 80), cv2.FONT_HERSHEY_SIMPLEX,
                    1, color, 2)
    
        cv2.putText(frame, f"Crowd Status: {status}",
                    (20, 120), cv2.FONT_HERSHEY_SIMPLEX,
                    1, color, 2)
    
        cv2.putText(frame, f"Raw Count: {raw_count}",
                    (20, 160), cv2.FONT_HERSHEY_SIMPLEX,
                    0.8, (255, 255, 255), 2)
    
        fps_frames += 1
        fps = fps_frames / max(time.perf_counter() - fps_start, 0.000001)
        cv2.putText(frame, f'Average FPS: {fps:.2f}', (20, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.imshow("MetroFlow - AI Tracking", frame)
    
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
except KeyboardInterrupt:
    print('MetroFlow AI Detection Stopped Successfully.')
finally:
    cap.release()
    cv2.destroyAllWindows()
    print('Camera Released.')


