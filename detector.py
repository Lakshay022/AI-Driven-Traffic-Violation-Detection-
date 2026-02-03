

# import cv2
# import torch
# from ultralytics import YOLO
# from ultralytics.nn.tasks import DetectionModel
# import torch.nn as nn
# import easyocr

# # Add safe globals for PyTorch 2.6+
# torch.serialization.add_safe_globals([DetectionModel, nn.Sequential])

# # EasyOCR reader for license plates
# reader = easyocr.Reader(['en'], gpu=False)

# class TrafficDetector:
#     def __init__(self, model_path="yolov8n.pt", conf_threshold=0.5):
#         self.model = YOLO(model_path)
#         self.conf_threshold = conf_threshold
#         self.class_names = self.model.names
#         self.track_history = {}
#         self.frame_count = 0  # keep track of frame index

#     def detect_objects(self, frame):
#         """Detect vehicles and track them"""
#         results = self.model.track(frame, conf=self.conf_threshold, persist=True, verbose=False)

#         detections = []
#         annotated_frame = frame.copy()

#         if results[0].boxes is not None and results[0].boxes.id is not None:
#             boxes = results[0].boxes.xyxy.cpu().numpy()
#             track_ids = results[0].boxes.id.cpu().numpy().astype(int)
#             confidences = results[0].boxes.conf.cpu().numpy()
#             class_ids = results[0].boxes.cls.cpu().numpy().astype(int)

#             for box, track_id, conf, cls_id in zip(boxes, track_ids, confidences, class_ids):
#                 x1, y1, x2, y2 = map(int, box)
#                 class_name = self.class_names[cls_id]

#                 detections.append({
#                     'bbox': [x1, y1, x2, y2],
#                     'confidence': float(conf),
#                     'class_name': class_name,
#                     'class_id': int(cls_id),
#                     'track_id': int(track_id)
#                 })

#                 # Update track history
#                 center = ((x1 + x2) // 2, (y1 + y2) // 2)
#                 if track_id not in self.track_history:
#                     self.track_history[track_id] = []
#                 self.track_history[track_id].append(center)

#                 if len(self.track_history[track_id]) > 30:
#                     self.track_history[track_id] = self.track_history[track_id][-30:]

#                 # Draw bounding box
#                 cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
#                 cv2.putText(
#                     annotated_frame,
#                     f'{class_name} {track_id}',
#                     (x1, y1 - 10),
#                     cv2.FONT_HERSHEY_SIMPLEX,
#                     0.6,
#                     (0, 255, 0),
#                     2
#                 )

#         self.frame_count += 1
#         return detections, annotated_frame

#     def detect_violations(self, detections, frame=None):
#         """Detect traffic violations"""
#         violations = []
#         frame_height, frame_width = frame.shape[:2] if frame is not None else (0, 0)
#         lane_line_x = frame_width // 2 if frame_width > 0 else None

#         for detection in detections:
#             track_id = detection['track_id']
#             x1, y1, x2, y2 = detection['bbox']
#             center = ((x1 + x2) // 2, (y1 + y2) // 2)

#             # === Speeding detection ===
#             if len(self.track_history.get(track_id, [])) > 5:
#                 points = self.track_history[track_id]
#                 if len(points) >= 2:
#                     dx = points[-1][0] - points[0][0]
#                     dy = points[-1][1] - points[0][1]
#                     distance = (dx**2 + dy**2)**0.5
#                     speed = distance / len(points) * 10

#                     if speed > 15:
#                         violations.append({
#                             'type': 'speeding',
#                             'track_id': track_id,
#                             'speed': speed,
#                             'confidence': min(1.0, speed / 30),
#                             'message': f'Vehicle {track_id} speeding: {speed:.1f} units/frame'
#                         })

#             # === Lane crossing detection ===
#             if lane_line_x is not None:
#                 if (center[0] < lane_line_x - 50) or (center[0] > lane_line_x + 50):
#                     violations.append({
#                         'type': 'lane_crossing',
#                         'track_id': track_id,
#                         'confidence': 0.9,
#                         'message': f'Vehicle {track_id} crossed lane'
#                     })

#             # === License Plate OCR (every 30 frames) ===
#             if frame is not None and self.frame_count % 30 == 0:
#                 vehicle_crop = frame[y1:y2, x1:x2]
#                 if vehicle_crop.size > 0:
#                     ocr_results = reader.readtext(vehicle_crop)
#                     if ocr_results:
#                         plate_text = ocr_results[0][-2]
#                         violations.append({
#                             'type': 'license_plate',
#                             'track_id': track_id,
#                             'plate': plate_text,
#                             'confidence': float(ocr_results[0][-1]),
#                             'message': f'Vehicle {track_id} license plate: {plate_text}'
#                         })

#         return violations

import cv2
import torch
from ultralytics import YOLO
from ultralytics.nn.tasks import DetectionModel
import torch.nn as nn
import easyocr

# Add safe globals for PyTorch 2.6+
torch.serialization.add_safe_globals([DetectionModel, nn.Sequential])

# EasyOCR reader for license plates
reader = easyocr.Reader(['en'], gpu=False)

class TrafficDetector:
    def __init__(self, model_path="yolov8n.pt", conf_threshold=0.5):
        self.model = YOLO(model_path)
        self.conf_threshold = conf_threshold
        self.class_names = self.model.names
        self.track_history = {}
        self.speed_history = {}   # track_id -> list of recent speeds
        self.frame_count = 0

    def detect_objects(self, frame):
        """Detect vehicles and track them"""
        results = self.model.track(frame, conf=self.conf_threshold, persist=True, verbose=False)

        detections = []
        annotated_frame = frame.copy()

        if results[0].boxes is not None and results[0].boxes.id is not None:
            boxes = results[0].boxes.xyxy.cpu().numpy()
            track_ids = results[0].boxes.id.cpu().numpy().astype(int)
            confidences = results[0].boxes.conf.cpu().numpy()
            class_ids = results[0].boxes.cls.cpu().numpy().astype(int)

            for box, track_id, conf, cls_id in zip(boxes, track_ids, confidences, class_ids):
                x1, y1, x2, y2 = map(int, box)
                class_name = self.class_names[cls_id]

                detections.append({
                    'bbox': [x1, y1, x2, y2],
                    'confidence': float(conf),
                    'class_name': class_name,
                    'class_id': int(cls_id),
                    'track_id': int(track_id)
                })

                # Update track history
                center = ((x1 + x2) // 2, (y1 + y2) // 2)
                if track_id not in self.track_history:
                    self.track_history[track_id] = []
                self.track_history[track_id].append(center)

                if len(self.track_history[track_id]) > 30:
                    self.track_history[track_id] = self.track_history[track_id][-30:]

                # Draw bounding box
                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(
                    annotated_frame,
                    f'{class_name} {track_id}',
                    (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

        self.frame_count += 1
        return detections, annotated_frame

    def detect_violations(self, detections, frame=None):
        """Detect traffic violations"""
        violations = []
        frame_height, frame_width = frame.shape[:2] if frame is not None else (0, 0)
        lane_line_x = frame_width // 2 if frame_width > 0 else None

        for detection in detections:
            track_id = detection['track_id']
            x1, y1, x2, y2 = detection['bbox']
            center = ((x1 + x2) // 2, (y1 + y2) // 2)

            # === Speeding detection ===
            speed = None
            if len(self.track_history.get(track_id, [])) > 5:
                points = self.track_history[track_id]
                if len(points) >= 2:
                    dx = points[-1][0] - points[0][0]
                    dy = points[-1][1] - points[0][1]
                    distance = (dx**2 + dy**2)**0.5
                    speed = distance / len(points) * 10

                    # Save speed history
                    if track_id not in self.speed_history:
                        self.speed_history[track_id] = []
                    self.speed_history[track_id].append(speed)
                    if len(self.speed_history[track_id]) > 15:
                        self.speed_history[track_id] = self.speed_history[track_id][-15:]

                    if speed > 15:
                        violations.append({
                            'type': 'speeding',
                            'track_id': track_id,
                            'speed': speed,
                            'confidence': min(1.0, speed / 30),
                            'message': f'Vehicle {track_id} speeding: {speed:.1f} units/frame'
                        })

            # === Sudden Braking ===
            if track_id in self.speed_history and len(self.speed_history[track_id]) > 5:
                recent = self.speed_history[track_id][-1]
                prev = self.speed_history[track_id][-5]
                if prev - recent > 10:  # sudden drop threshold
                    violations.append({
                        'type': 'sudden_braking',
                        'track_id': track_id,
                        'confidence': 0.9,
                        'message': f'Vehicle {track_id} sudden braking detected (drop {prev-recent:.1f})'
                    })

            # === Lane crossing detection ===
            if lane_line_x is not None:
                if (center[0] < lane_line_x - 50) or (center[0] > lane_line_x + 50):
                    violations.append({
                        'type': 'lane_crossing',
                        'track_id': track_id,
                        'confidence': 0.9,
                        'message': f'Vehicle {track_id} crossed lane'
                    })

            # === Aggressive Driving ===
            if track_id in self.speed_history and len(self.speed_history[track_id]) >= 5:
                spd = self.speed_history[track_id][-1]
                if spd > 15 and any(v['type'] in ['lane_crossing', 'sudden_braking'] for v in violations):
                    violations.append({
                        'type': 'aggressive_driving',
                        'track_id': track_id,
                        'confidence': 0.95,
                        'message': f'Vehicle {track_id} aggressive driving behavior'
                    })

            # === License Plate OCR (every 30 frames) ===
            if frame is not None and self.frame_count % 30 == 0:
                vehicle_crop = frame[y1:y2, x1:x2]
                if vehicle_crop.size > 0:
                    ocr_results = reader.readtext(vehicle_crop)
                    if ocr_results:
                        plate_text = ocr_results[0][-2]
                        violations.append({
                            'type': 'license_plate',
                            'track_id': track_id,
                            'plate': plate_text,
                            'confidence': float(ocr_results[0][-1]),
                            'message': f'Vehicle {track_id} license plate: {plate_text}'
                        })

        return violations
