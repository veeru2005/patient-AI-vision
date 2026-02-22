# patient_tracker.py — Patient activity & vitals tracking module
"""
Maintains a running record of patient state over time, including:
  - Consciousness timeline
  - Body position history
  - Vital sign trends (EAR, breathing rate, SpO2)
  - Activity log for doctor review
"""

import time
import logging
from collections import deque
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)


@dataclass
class PatientProfile:
    name: str = "Patient 001"
    room: str = "Room 101"
    age: int = 0
    conditions: str = ""
    doctor: str = ""
    emergency_contact: str = ""


class PatientTracker:
    """Tracks patient vitals, activity, and generates reports."""

    def __init__(self, profile=None):
        self.profile = profile or PatientProfile()
        self.start_time = time.time()

        # Time-series buffers
        self.ear_history = deque(maxlen=1800)          # ~1 min @ 30 fps
        self.breathing_rate_history = deque(maxlen=600)
        self.spo2_history = deque(maxlen=600)
        self.consciousness_history = deque(maxlen=600)
        self.body_position_history = deque(maxlen=600)
        self.head_position_history = deque(maxlen=600)

        # Activity log (doctor‐friendly events)
        self.activity_log: list[dict] = []

        # Aggregates
        self.total_frames = 0
        self.face_detected_frames = 0
        self.awake_frames = 0
        self.drowsy_frames = 0
        self.unconscious_frames = 0

        logger.info("PatientTracker initialised for %s", self.profile.name)

    # ── Feed data ───────────────────────────────────────────────

    def update(self, vision_data: dict, apnea_data: dict):
        """Called once per frame with outputs from vision + apnea modules."""
        ts = time.time()
        self.total_frames += 1

        # Vision metrics
        if vision_data.get("face_detected"):
            self.face_detected_frames += 1
            self.ear_history.append({"t": ts, "v": vision_data.get("ear", 0)})
            self.head_position_history.append({"t": ts, "v": vision_data.get("head_position", "UNKNOWN")})

            cs = vision_data.get("consciousness", "AWAKE")
            self.consciousness_history.append({"t": ts, "v": cs})
            if cs == "AWAKE":
                self.awake_frames += 1
            elif cs == "DROWSY":
                self.drowsy_frames += 1
            elif cs == "UNCONSCIOUS":
                self.unconscious_frames += 1

        self.body_position_history.append({"t": ts, "v": vision_data.get("body_position", "UNKNOWN")})

        # Apnea metrics
        self.breathing_rate_history.append({"t": ts, "v": apnea_data.get("breathing_rate", 0)})
        self.spo2_history.append({"t": ts, "v": apnea_data.get("spo2", 98)})

    # ── Activity log ────────────────────────────────────────────

    def log_event(self, event_type: str, message: str, severity: str = "INFO"):
        self.activity_log.append({
            "time": time.strftime("%H:%M:%S"),
            "timestamp": time.time(),
            "type": event_type,
            "message": message,
            "severity": severity,
        })
        if len(self.activity_log) > 500:
            self.activity_log = self.activity_log[-250:]

    # ── Doctor report ───────────────────────────────────────────

    def get_doctor_summary(self) -> dict:
        """Generate a summary suitable for doctor review."""
        elapsed = time.time() - self.start_time
        mins = elapsed / 60.0

        avg_ear = 0
        if self.ear_history:
            avg_ear = round(sum(e["v"] for e in self.ear_history) / len(self.ear_history), 3)

        avg_br = 0
        if self.breathing_rate_history:
            vals = [e["v"] for e in self.breathing_rate_history if e["v"] > 0]
            avg_br = round(sum(vals) / len(vals), 1) if vals else 0

        avg_spo2 = 98.0
        if self.spo2_history:
            avg_spo2 = round(sum(e["v"] for e in self.spo2_history) / len(self.spo2_history), 1)

        min_spo2 = min((e["v"] for e in self.spo2_history), default=98.0)

        return {
            "patient": asdict(self.profile),
            "monitoring_duration_min": round(mins, 1),
            "total_frames": self.total_frames,
            "face_detected_pct": round(self.face_detected_frames / max(self.total_frames, 1) * 100, 1),
            "consciousness": {
                "awake_pct": round(self.awake_frames / max(self.total_frames, 1) * 100, 1),
                "drowsy_pct": round(self.drowsy_frames / max(self.total_frames, 1) * 100, 1),
                "unconscious_pct": round(self.unconscious_frames / max(self.total_frames, 1) * 100, 1),
            },
            "vitals_avg": {
                "ear": avg_ear,
                "breathing_rate_bpm": avg_br,
                "spo2": avg_spo2,
                "spo2_min": round(min_spo2, 1),
            },
        }

    # ── Chart data ──────────────────────────────────────────────

    def get_chart_data(self, metric: str, n: int = 100) -> list[dict]:
        store_map = {
            "ear": self.ear_history,
            "breathing_rate": self.breathing_rate_history,
            "spo2": self.spo2_history,
        }
        store = store_map.get(metric, [])
        return list(store)[-n:]

    def get_recent_activity(self, n: int = 30) -> list[dict]:
        return list(reversed(self.activity_log[-n:]))

    # ── Reset ───────────────────────────────────────────────────

    def reset(self):
        self.__init__(self.profile)
        logger.info("PatientTracker reset")
