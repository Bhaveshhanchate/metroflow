import os
import cv2
import time
from ultralytics import YOLO
from collections import deque
from save_data import save_crowd_data

model = YOLO("yolov8n.pt")
video_source = os.getenv("METROFLOW_VIDEO_SOURCE", "0")
if video_source.isdecimal():
    video_source = int(video_source)
cap = cv2.VideoCapture(video_source)

capacity = int(os.getenv("METROFLOW_CAPACITY", "20"))
coach_id = os.getenv("METROFLOW_COACH_ID", "C1").strip().upper()
count_history = deque(maxlen=5)
last_saved = 0

while cap.isOpened():
    ret, frame = cap.read()

    if not ret:
        break

    results = model.track(
        frame,
        persist=True,
        tracker="bytetrack.yaml",
        classes=[0],
        conf=0.5,
        verbose=False
    )

    boxes = results[0].boxes
    raw_count = len(boxes) if boxes.id is not None else 0

    count_history.append(raw_count)
    count = round(sum(count_history) / len(count_history))

    occupancy = (count / capacity) * 100

    if occupancy <= 40:
        status = "LOW"
        color = (0, 255, 0)
    elif occupancy <= 70:
        status = "MODERATE"
        color = (0, 255, 255)
    elif occupancy <= 90:
        status = "HIGH"
        color = (0, 165, 255)
    else:
        status = "CRITICAL"
        color = (0, 0, 255)

    if time.monotonic() - last_saved >= 5:
        save_crowd_data(coach_id, count, capacity, occupancy, status)
        print(f"Data Saved: {coach_id} | {count} | {occupancy:.1f}% | {status}")
        last_saved = time.monotonic()

    frame = results[0].plot()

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

    cv2.imshow("MetroFlow - AI Tracking", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
