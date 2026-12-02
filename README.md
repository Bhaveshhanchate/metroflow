# MetroFlow

MetroFlow estimates the number of people visible in a metro coach and displays occupancy in a local dashboard. It uses YOLOv8 and ByteTrack to track people, SQLite to store readings, and Flask and Chart.js to display them.

## Quick start

Use Python 3.13. From the project directory, run these commands in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe database.py
.\.venv\Scripts\python.exe app.py
```

Open [the local dashboard](http://127.0.0.1:5000/). It shows **No Data** until the detector saves its first reading. The chart requires browser access to the Chart.js CDN.

## Start detection

Run this in a second terminal from the same directory. The detector uses webcam index `0` by default. Ultralytics downloads the YOLOv8n weights on the first run if they are missing.

```powershell
.\.venv\Scripts\python.exe detection.py
```

Set `METROFLOW_VIDEO_SOURCE` to use a different webcam index, a video file, or a camera stream. For a local video, run:

```powershell
$env:METROFLOW_VIDEO_SOURCE = "C:\Videos\coach-demo.mp4"
.\.venv\Scripts\python.exe detection.py
```

Press **Q** in the preview window to stop. The default coach is `C1` with a capacity of 20 people. Edit `coach_id` and `capacity` in `detection.py` to match your setup.

## How the readings work

The detector averages counts over the five most recent frames and writes an aggregate reading about every five seconds. Camera angle and obstructed views can affect the estimate. Occupancy is the smoothed count divided by coach capacity, expressed as a percentage.

| Occupancy | Crowd status |
| --- | --- |
| Up to 40% | Low |
| Above 40% through 70% | Moderate |
| Above 70% through 90% | High |
| Above 90% | Critical |

The dashboard refreshes every five seconds and uses the age of the latest reading to estimate camera status. `GET /api/crowd` returns up to ten readings as JSON, newest first.

## Project layout

| Path | Purpose |
| --- | --- |
| `detection.py` | Reads video, tracks people, and calculates occupancy |
| `database.py` | Initializes the SQLite database |
| `save_data.py` | Saves aggregate crowd readings |
| `app.py` | Serves the dashboard and JSON API |
| `templates/` and `static/` | Dashboard markup, styles, and JavaScript |
