

# import argparse
# import csv
# import os
# import time
# from datetime import datetime
# from io import BytesIO

# from flask import Flask, Response, jsonify, render_template, request
# import cv2

# # Import your existing modules (make sure these files exist in same folder)
# from detector import TrafficDetector
# from telemetry_simulator import TelemetrySimulator

# # Constants
# VIOLATIONS_CSV = "violations.csv"

# # Ensure CSV exists with header
# if not os.path.exists(VIOLATIONS_CSV):
#     with open(VIOLATIONS_CSV, "w", newline="") as f:
#         writer = csv.writer(f)
#         writer.writerow(["event_id", "time", "type", "track_id", "speed", "confidence", "message"])


# app = Flask(__name__, template_folder="templates")
# detector = None
# telemetry_sim = TelemetrySimulator()
# VIOLATIONS = []  # in-memory list of violation dicts


# def append_violation_to_csv(evt):
#     try:
#         with open(VIOLATIONS_CSV, "a", newline="") as f:
#             writer = csv.writer(f)
#             writer.writerow([
#                 evt.get("event_id"),
#                 evt.get("time"),
#                 evt.get("type"),
#                 evt.get("track_id"),
#                 evt.get("speed"),
#                 evt.get("confidence"),
#                 evt.get("message")
#             ])
#     except Exception as e:
#         print("Failed to write violation to CSV:", e)


# def log_violation(evt):
#     # assign event id and timestamp if missing
#     if "event_id" not in evt:
#         evt["event_id"] = f"evt_{int(time.time()*1000)}"
#     if "time" not in evt:
#         evt["time"] = time.time()
#     VIOLATIONS.append(evt)
#     append_violation_to_csv(evt)
#     # Optionally: emit webhook/email here
#     print(f"[ALERT] {datetime.fromtimestamp(evt['time']).isoformat()} | {evt['type']} | {evt.get('message')}")


# def generate_frame(video_source):
#     """
#     Generator function for MJPEG streaming.
#     Each frame: run detector.detect_objects -> detect_violations -> generate telemetry -> annotate frame -> yield bytes.
#     """
#     global detector, telemetry_sim

#     cap = cv2.VideoCapture(video_source)
#     if not cap.isOpened():
#         print(f"ERROR: Cannot open video source: {video_source}")
#         return

#     while True:
#         ret, frame = cap.read()
#         if not ret or frame is None:
#             # end of file or camera error
#             break

#         try:
#             detections, annotated = detector.detect_objects(frame)
#         except Exception as e:
#             # fallback: if detection fails, show original frame and continue
#             print("Detector error:", e)
#             annotated = frame
#             detections = []

#         # Check violations from detector heuristics
#         try:
#             violations = detector.detect_violations(detections)
#         except Exception as e:
#             print("Violation detection error:", e)
#             violations = []

#         # For each detection, generate telemetry and update behavior score
#         telemetry_batch = []
#         for d in detections:
#             tid = d["track_id"]
#             tele = telemetry_sim.generate_vehicle_telemetry(tid, detections)
#             telemetry_batch.append(tele)
#         # update behavior scores after we compute violations
#         for d in detections:
#             tid = d["track_id"]
#             score = telemetry_sim.update_behavior_score(tid, violations)
#             # attach score to telemetry record if exists
#             for t in telemetry_batch:
#                 if t["vehicle_id"] == tid:
#                     t["behavior_score"] = score

#         # Log any new violations (avoid duplicate logging: use event_id uniqueness)
#         for v in violations:
#             # enrich violation with speed / confidence if not present
#             if "speed" not in v:
#                 v["speed"] = v.get("speed", None)
#             if "confidence" not in v:
#                 v["confidence"] = v.get("confidence", 1.0)
#             # create unique key: time + type + track_id
#             key = (v.get("type"), v.get("track_id"), int(time.time()))
#             # we will log immediately; for small project duplicates unlikely
#             evt = {
#                 "type": v.get("type"),
#                 "track_id": v.get("track_id"),
#                 "speed": v.get("speed"),
#                 "confidence": v.get("confidence"),
#                 "message": v.get("message"),
#                 "time": time.time()
#             }
#             log_violation(evt)

#         # Annotated frame -> JPEG bytes
#         try:
#             ret2, buf = cv2.imencode(".jpg", annotated)
#             if not ret2:
#                 continue
#             frame_bytes = buf.tobytes()
#             # Yield multipart frame
#             yield (b'--frame\r\n'
#                    b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
#         except Exception as e:
#             print("Frame encoding error:", e)
#             continue

#     cap.release()


# @app.route("/")
# def index():
#     return render_template("index.html")


# @app.route("/video")
# def video_feed():
#     # `video_source` can be passed as query param ?src=0 or ?src=path
#     src = request.args.get("src", default=r"C:\Users\admin\Desktop\traffic-mvp\test1.mp4")
#     if src is None:
#         src = app.config.get("VIDEO_SOURCE", 0)
#     # convert numeric strings to int
#     if isinstance(src, str) and src.isdigit():
#         src = int(src)
#     return Response(generate_frame(src),
#                     mimetype="multipart/x-mixed-replace; boundary=frame")


# @app.route("/telemetry")
# def get_telemetry():
#     # return all vehicles data from telemetry simulator
#     data = telemetry_sim.get_all_vehicles()
#     return jsonify(data)


# @app.route("/violations")
# def get_violations():
#     # return last N violations (or all)
#     n = int(request.args.get("n", 100))
#     return jsonify(VIOLATIONS[-n:])


# def parse_args():
#     p = argparse.ArgumentParser()
#     p.add_argument("--video", type=str, default="0", help="Video source (0 for webcam or path to file)")
#     p.add_argument("--host", type=str, default="127.0.0.1")
#     p.add_argument("--port", type=int, default=5000)
#     return p.parse_args()


# if __name__ == "__main__":
#     args = parse_args()
#     # configure global video source for default /video endpoint
#     vs = args.video
#     if isinstance(vs, str) and vs.isdigit():
#         vs = int(vs)
#     app.config["VIDEO_SOURCE"] = vs

#     # init detector with default model path (detector.py already contains default)
#     detector = TrafficDetector()

#     print("Starting Flask server for Traffic Monitoring")
#     print("Open http://{}:{}/ in a browser".format(args.host, args.port))
#     # Note: use threaded=True so generator can run
#     app.run(host=args.host, port=args.port, debug=False, threaded=True)

import argparse
import csv
import os
import time
from datetime import datetime
from io import BytesIO

from flask import Flask, Response, jsonify, render_template, request
import cv2

# Import detector and telemetry
from detector import TrafficDetector
from telemetry_simulator import TelemetrySimulator

# Constants
VIOLATIONS_CSV = "violations.csv"

# Ensure CSV exists with header
if not os.path.exists(VIOLATIONS_CSV):
    with open(VIOLATIONS_CSV, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "event_id", "time", "type", "track_id",
            "speed", "confidence", "message"
        ])

app = Flask(__name__, template_folder="templates")
detector = None
telemetry_sim = TelemetrySimulator()
VIOLATIONS = []  # in-memory list of violation dicts


def append_violation_to_csv(evt):
    try:
        with open(VIOLATIONS_CSV, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                evt.get("event_id"),
                evt.get("time"),
                evt.get("type"),
                evt.get("track_id"),
                evt.get("speed"),
                evt.get("confidence"),
                evt.get("message")
            ])
    except Exception as e:
        print("Failed to write violation to CSV:", e)


def log_violation(evt):
    # assign event id and timestamp if missing
    if "event_id" not in evt:
        evt["event_id"] = f"evt_{int(time.time()*1000)}"
    if "time" not in evt:
        evt["time"] = time.time()
    VIOLATIONS.append(evt)
    append_violation_to_csv(evt)
    print(f"[ALERT] {datetime.fromtimestamp(evt['time']).isoformat()} | "
          f"{evt['type']} | {evt.get('message')}")


def generate_frame(video_source):
    """MJPEG streaming: run detection + violations + telemetry"""
    global detector, telemetry_sim

    cap = cv2.VideoCapture(video_source)
    if not cap.isOpened():
        print(f"ERROR: Cannot open video source: {video_source}")
        return

    while True:
        ret, frame = cap.read()
        if not ret or frame is None:
            break

        try:
            detections, annotated = detector.detect_objects(frame)
        except Exception as e:
            print("Detector error:", e)
            annotated = frame
            detections = []

        # ✅ Check violations with frame for OCR & aggressive driving
        try:
            violations = detector.detect_violations(detections, frame)
        except Exception as e:
            print("Violation detection error:", e)
            violations = []

        # Generate telemetry & update behavior
        telemetry_batch = []
        for d in detections:
            tid = d["track_id"]
            tele = telemetry_sim.generate_vehicle_telemetry(tid, detections)
            telemetry_batch.append(tele)

        for d in detections:
            tid = d["track_id"]
            score = telemetry_sim.update_behavior_score(tid, violations)
            for t in telemetry_batch:
                if t["vehicle_id"] == tid:
                    t["behavior_score"] = score

        # Log new violations
        for v in violations:
            evt = {
                "type": v.get("type"),
                "track_id": v.get("track_id"),
                "speed": v.get("speed"),
                "confidence": v.get("confidence", 1.0),
                "message": v.get("message"),
                "time": time.time()
            }
            log_violation(evt)

        # Encode frame for MJPEG
        try:
            ret2, buf = cv2.imencode(".jpg", annotated)
            if not ret2:
                continue
            frame_bytes = buf.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        except Exception as e:
            print("Frame encoding error:", e)
            continue

    cap.release()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/video")
def video_feed():
    src = request.args.get("src", default=r"F:\New folder\traffic-mvp\test1.mp4")
    if isinstance(src, str) and src.isdigit():
        src = int(src)
    return Response(generate_frame(src),
                    mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/telemetry")
def get_telemetry():
    return jsonify(telemetry_sim.get_all_vehicles())


@app.route("/violations")
def get_violations():
    n = int(request.args.get("n", 100))
    return jsonify(VIOLATIONS[-n:])


@app.route("/api/system_stats")
def get_system_stats():
    """Return counters for each violation type"""
    counts = {
        "speeding": 0,
        "sudden_braking": 0,
        "lane_crossing": 0,
        "aggressive_driving": 0,
        "license_plate": 0
    }
    for v in VIOLATIONS:
        vtype = v.get("type")
        if vtype in counts:
            counts[vtype] += 1

    return jsonify({
        "uptime": time.time() - app.start_time,
        "frames_processed": detector.frame_count,
        "total_violations": len(VIOLATIONS),
        "by_type": counts,
        "memory_usage": "stable"
    })
import matplotlib
matplotlib.use('Agg')     # Required for non-GUI backend
import matplotlib.pyplot as plt
from flask import send_file

@app.route("/graph/violations")
def generate_violation_graph():
    if not VIOLATIONS:
        return "No violations yet"

    # extract x (time) and y (count by time)
    times = list(range(len(VIOLATIONS)))
    counts = [i+1 for i in range(len(VIOLATIONS))]

    plt.figure(figsize=(10, 4))
    plt.plot(times, counts)
    plt.xlabel("Event No.")
    plt.ylabel("Total Violations")
    plt.title("Traffic Violations Over Time")
    plt.tight_layout()

    img_stream = BytesIO()
    plt.savefig(img_stream, format="png")
    img_stream.seek(0)
    plt.close()

    return send_file(img_stream, mimetype="image/png")


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--video", type=str, default="0",
                   help="Video source (0 for webcam or path to file)")
    p.add_argument("--host", type=str, default="127.0.0.1")
    p.add_argument("--port", type=int, default=5000)
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    vs = args.video
    if isinstance(vs, str) and vs.isdigit():
        vs = int(vs)
    app.config["VIDEO_SOURCE"] = vs

    detector = TrafficDetector()

    app.start_time = time.time()
    print("🚦 Starting AI Traffic Monitoring System")
    print(f"🌐 Open http://{args.host}:{args.port}/ in browser")
    app.run(host=args.host, port=args.port, debug=False, threaded=True)
