# vision_module.py — Core camera + face/body detection module
"""
Uses MediaPipe FaceMesh and Pose for real-time detection of:
  - Eye Aspect Ratio (EAR) for consciousness/drowsiness
  - Mouth open state (possible apnea / mouth breathing)
  - Head position and tilt
  - Body pose and chest movement estimation
"""

import cv2
import time
import numpy as np
import mediapipe as mp
import logging
from config import Config

logger = logging.getLogger(__name__)

mp_face_mesh = mp.solutions.face_mesh
mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

# MediaPipe landmark indices
LEFT_EYE_IDX = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_IDX = [33, 160, 158, 133, 153, 144]
LIPS_UPPER = 13
LIPS_LOWER = 14
NOSE_TIP = 1
LEFT_EYE_INNER = 33
RIGHT_EYE_INNER = 263
LEFT_IRIS = [474, 475, 476, 477]
RIGHT_IRIS = [469, 470, 471, 472]


class PatientVisionSystem:
    """Real-time patient monitoring via webcam using MediaPipe."""

    def __init__(self):
        self.face_mesh = mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.pose = mp_pose.Pose(
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.blink_counter = 0
        self.consciousness_status = "AWAKE"
        self.frame_count = 0
        self._camera = None
        self._camera_opened = False
        logger.info("PatientVisionSystem initialized")

    # ── Camera helpers ──────────────────────────────────────────

    def open_camera(self, index=None):  # type: ignore[override]
        idx = index if index is not None else Config.CAMERA_INDEX
        self._camera = cv2.VideoCapture(idx)
        if self._camera.isOpened():
            self._camera.set(cv2.CAP_PROP_FRAME_WIDTH, Config.FRAME_WIDTH)
            self._camera.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.FRAME_HEIGHT)
            self._camera_opened = True
            logger.info("Camera %d opened successfully", idx)
        else:
            self._camera_opened = False
            logger.error("Failed to open camera %d", idx)

    def release_camera(self):
        if self._camera and self._camera.isOpened():
            self._camera.release()
            self._camera_opened = False
            logger.info("Camera released")

    def read_frame(self):
        if self._camera and self._camera.isOpened():
            ret, frame = self._camera.read()
            if ret:
                return frame
        return None

    @property
    def camera_active(self):
        return self._camera_opened and self._camera is not None and self._camera.isOpened()

    # ── EAR Calculation ─────────────────────────────────────────

    @staticmethod
    def calculate_ear(landmarks, eye_indices):
        """
        Eye Aspect Ratio (EAR).
        EAR = (|p2-p6| + |p3-p5|) / (2 * |p1-p4|)
        Drops below ~0.2 when the eye is closed.
        """
        pts = np.array([(landmarks[i].x, landmarks[i].y) for i in eye_indices])
        A = np.linalg.norm(pts[1] - pts[5])
        B = np.linalg.norm(pts[2] - pts[4])
        C = np.linalg.norm(pts[0] - pts[3])
        if C == 0:
            return 0.0
        return (A + B) / (2.0 * C)

    # ── Mouth Detection ─────────────────────────────────────────

    @staticmethod
    def detect_mouth_open(landmarks):
        upper = landmarks[LIPS_UPPER].y
        lower = landmarks[LIPS_LOWER].y
        gap = abs(upper - lower)
        return gap > Config.MOUTH_OPEN_THRESHOLD, round(gap, 4)

    # ── Head Position ───────────────────────────────────────────

    @staticmethod
    def detect_head_position(landmarks):
        nose = landmarks[NOSE_TIP]
        left_eye = landmarks[LEFT_EYE_INNER]
        right_eye = landmarks[RIGHT_EYE_INNER]
        tilt = abs(left_eye.y - right_eye.y)
        if tilt > Config.HEAD_TILT_THRESHOLD:
            return "HEAD_TILTED", round(tilt, 4)
        if nose.y > 0.75:
            return "FACE_DOWN", round(nose.y, 4)
        if nose.y < 0.25:
            return "FACE_UP", round(nose.y, 4)
        return "NORMAL", round(tilt, 4)

    # ── Gaze Detection ──────────────────────────────────────────

    @staticmethod
    def detect_gaze_direction(landmarks, frame_w):
        """Approximate gaze using iris centre vs eye corners."""
        try:
            l_iris_x = np.mean([landmarks[i].x for i in LEFT_IRIS])
            r_iris_x = np.mean([landmarks[i].x for i in RIGHT_IRIS])
            l_inner = landmarks[362].x
            l_outer = landmarks[263].x
            ratio = (l_iris_x - l_outer) / (l_inner - l_outer + 1e-6)
            if ratio < 0.35:
                return "LOOKING_RIGHT"
            elif ratio > 0.65:
                return "LOOKING_LEFT"
            return "LOOKING_CENTER"
        except Exception:
            return "UNKNOWN"

    # ── Pose / Chest movement ───────────────────────────────────

    def get_chest_movement(self, pose_landmarks):
        """Return average shoulder Y for breathing estimation."""
        if pose_landmarks is None:
            return None
        try:
            ls = pose_landmarks.landmark[11]
            rs = pose_landmarks.landmark[12]
            return (ls.y + rs.y) / 2.0
        except Exception:
            return None

    def get_body_position(self, pose_landmarks):
        """Estimate if patient is lying down, sitting, or standing."""
        if pose_landmarks is None:
            return "UNKNOWN"
        try:
            nose_y = pose_landmarks.landmark[0].y
            hip_y = (pose_landmarks.landmark[23].y + pose_landmarks.landmark[24].y) / 2
            shoulder_y = (pose_landmarks.landmark[11].y + pose_landmarks.landmark[12].y) / 2
            torso_len = abs(hip_y - shoulder_y)
            if torso_len < 0.1:
                return "LYING_DOWN"
            elif nose_y < 0.3:
                return "STANDING"
            else:
                return "SITTING"
        except Exception:
            return "UNKNOWN"

    # ── Main frame analysis ─────────────────────────────────────

    def analyze_frame(self, frame):
        """
        Process a single BGR frame.
        Returns (annotated_frame, alerts_list, data_dict).
        """
        self.frame_count += 1
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face_results = self.face_mesh.process(rgb)
        pose_results = self.pose.process(rgb)

        alerts = []
        data = {
            "frame": self.frame_count,
            "face_detected": False,
            "pose_detected": False,
            "ear": 0.0,
            "mouth_open": False,
            "mouth_gap": 0.0,
            "head_position": "UNKNOWN",
            "head_tilt_value": 0.0,
            "gaze": "UNKNOWN",
            "consciousness": self.consciousness_status,
            "body_position": "UNKNOWN",
            "chest_y": None,
            "blink_counter": self.blink_counter,
        }

        # ── Face analysis ───────────────────────────────────────
        if face_results.multi_face_landmarks:
            face_lm = face_results.multi_face_landmarks[0]
            lms = face_lm.landmark
            data["face_detected"] = True

            # EAR
            left_ear = self.calculate_ear(lms, LEFT_EYE_IDX)
            right_ear = self.calculate_ear(lms, RIGHT_EYE_IDX)
            avg_ear = round((left_ear + right_ear) / 2.0, 3)
            data["ear"] = avg_ear

            # Consciousness / drowsiness
            if avg_ear < Config.EAR_THRESHOLD:
                self.blink_counter += 1
                if self.blink_counter > Config.EAR_CONSEC_FRAMES:
                    self.consciousness_status = "UNCONSCIOUS"
                    alerts.append({
                        "type": "UNCONSCIOUS",
                        "message": "Patient may be unconscious — eyes closed prolonged",
                        "severity": "CRITICAL",
                    })
                elif self.blink_counter > Config.EAR_CONSEC_FRAMES // 2:
                    self.consciousness_status = "DROWSY"
                    alerts.append({
                        "type": "DROWSY",
                        "message": "Patient appears drowsy",
                        "severity": "WARNING",
                    })
            else:
                self.blink_counter = 0
                self.consciousness_status = "AWAKE"
            data["consciousness"] = self.consciousness_status
            data["blink_counter"] = self.blink_counter

            # Mouth
            mouth_open, mouth_gap = self.detect_mouth_open(lms)
            data["mouth_open"] = mouth_open
            data["mouth_gap"] = mouth_gap
            if mouth_open:
                alerts.append({
                    "type": "MOUTH_OPEN",
                    "message": "Mouth open — check breathing pattern",
                    "severity": "INFO",
                })

            # Head position
            head_pos, tilt_val = self.detect_head_position(lms)
            data["head_position"] = head_pos
            data["head_tilt_value"] = tilt_val
            if head_pos == "HEAD_TILTED":
                alerts.append({
                    "type": "HEAD_TILTED",
                    "message": "Head tilted — potential airway obstruction risk",
                    "severity": "WARNING",
                })
            elif head_pos == "FACE_DOWN":
                alerts.append({
                    "type": "FACE_DOWN",
                    "message": "Patient face down — possible suffocation risk",
                    "severity": "WARNING",
                })

            # Gaze
            data["gaze"] = self.detect_gaze_direction(lms, frame.shape[1])

            # ── Face Mesh Dot Overlay ──────────────────────────────
            h, w = frame.shape[:2]
            lm_px = [(int(l.x * w), int(l.y * h)) for l in lms]

            # Maroon / dark reddish dot color (BGR)
            dot_color = (50, 20, 180)    # Maroon

            # Draw dots on ALL 468 face landmarks
            for pt in lm_px[:468]:
                cv2.circle(frame, pt, 1, dot_color, -1, cv2.LINE_AA)

        else:
            # No face detected — clean warning strip
            h, w = frame.shape[:2]
            strip_overlay = frame.copy()
            cv2.rectangle(strip_overlay, (0, h - 36), (w, h), (10, 10, 10), -1)
            cv2.addWeighted(strip_overlay, 0.62, frame, 0.38, 0, frame)
            cv2.line(frame, (0, h - 36), (w, h - 36), (0, 80, 200), 1, cv2.LINE_AA)
            cv2.putText(frame, "NO FACE DETECTED", (8, h - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 100, 220), 1, cv2.LINE_AA)

        # ── Pose analysis ───────────────────────────────────────
        if pose_results.pose_landmarks:
            data["pose_detected"] = True
            chest_y = self.get_chest_movement(pose_results.pose_landmarks)
            data["chest_y"] = chest_y
            data["body_position"] = self.get_body_position(pose_results.pose_landmarks)



        return frame, alerts, data

    # ── Cleanup ─────────────────────────────────────────────────

    def cleanup(self):
        self.release_camera()
        self.face_mesh.close()
        self.pose.close()
        logger.info("PatientVisionSystem resources released")
