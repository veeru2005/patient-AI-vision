# sleep_apnea.py — Sleep apnea & breathing analysis module
"""
Detects apnea and hypopnea events by tracking chest/shoulder
movement via pose estimation.  Calculates breathing rate (BPM),
AHI severity, and SpO2 estimation.
"""

import time
import numpy as np
import logging
from collections import deque
from config import Config

logger = logging.getLogger(__name__)


class SleepApneaDetector:
    """Analyses breathing patterns to detect apnea/hypopnea events."""

    def __init__(self):
        # Thresholds
        self.APNEA_THRESHOLD = Config.APNEA_THRESHOLD_SEC
        self.HYPOPNEA_THRESHOLD = Config.HYPOPNEA_THRESHOLD_SEC
        self.MOVEMENT_THRESHOLD = 0.002              # std‐dev below = no movement

        # Breathing tracking
        self.chest_history = deque(maxlen=300)       # ~10 s @ 30 fps
        self.breath_intervals = deque(maxlen=100)
        self.last_breath_time = time.time()
        self.breathing_rate = 0.0                    # breaths per minute

        # Warmup: suppress apnea alerts until enough data is collected
        self._start_time = time.time()
        self._warmup_sec = max(self.APNEA_THRESHOLD + 5, 15)  # wait before flagging apnea

        # Apnea events
        self.apnea_events = []
        self.hypopnea_events = []
        self.current_event_start = None
        self.in_apnea = False
        self._no_pose_frames = 0

        # SpO2 simulation
        self.spo2 = 98.0
        self.spo2_history = deque(maxlen=600)

        # Breathing waveform (for live chart)
        self.waveform = deque(maxlen=300)

        logger.info("SleepApneaDetector initialized (apnea=%ds, hypopnea=%ds)",
                     self.APNEA_THRESHOLD, self.HYPOPNEA_THRESHOLD)

    # ── Chest movement ──────────────────────────────────────────

    def update_chest(self, chest_y):  # float | None
        """Feed a new chest‐Y value from pose estimation."""
        ts = time.time()
        if chest_y is not None:
            self.chest_history.append((ts, chest_y))
            self.waveform.append(chest_y)
            self._no_pose_frames = 0
        else:
            # Pose not visible — reset timer so we don’t count out-of-frame as apnea
            self._no_pose_frames = getattr(self, '_no_pose_frames', 0) + 1
            if self._no_pose_frames > 5:   # ~5 frames grace period
                self.last_breath_time = ts
                self.in_apnea = False
                self.current_event_start = None

    def _recent_movement(self, window: int = 15) -> float:
        """Standard deviation of recent chest Y values."""
        if len(self.chest_history) < window:
            return 0.0
        recent = [v for _, v in list(self.chest_history)[-window:]]
        return float(np.std(recent))

    # ── Breathing analysis ──────────────────────────────────────

    def analyze(self) -> dict:
        """
        Call once per frame after update_chest().
        Returns dict with status, breathing_rate, spo2, events, severity.
        """
        now = time.time()
        movement = self._recent_movement()
        status = "NORMAL"
        event = None

        # If pose is not being detected, return safe defaults
        if getattr(self, '_no_pose_frames', 0) > 5:
            return {
                "status": "NO_DATA",
                "breathing_rate": self.breathing_rate,
                "movement": 0.0,
                "spo2": round(self.spo2, 1),
                "event": None,
                "apnea_count": len(self.apnea_events),
                "hypopnea_count": len(self.hypopnea_events),
                "ahi": self.get_ahi(),
                "severity": self.get_severity(),
                "time_since_breath": 0.0,
            }

        # Suppress apnea detection during warmup period
        in_warmup = (now - self._start_time) < self._warmup_sec

        if movement > self.MOVEMENT_THRESHOLD:
            # Breathing detected
            interval = now - self.last_breath_time
            if interval > 0.3:                       # debounce fast fluctuations
                self.breath_intervals.append(interval)
                self.last_breath_time = now

            # End any ongoing apnea event
            if self.in_apnea and self.current_event_start:
                dur = now - self.current_event_start
                evt = {
                    "type": "APNEA" if dur >= self.APNEA_THRESHOLD else "HYPOPNEA",
                    "duration": round(dur, 1),
                    "start": self.current_event_start,
                    "end": now,
                    "timestamp_str": time.strftime("%H:%M:%S", time.localtime(self.current_event_start)),
                }
                if dur >= self.APNEA_THRESHOLD:
                    self.apnea_events.append(evt)
                else:
                    self.hypopnea_events.append(evt)
                self.in_apnea = False
                self.current_event_start = None
                event = evt

            # SpO2 recovery
            if self.spo2 < 98:
                self.spo2 = min(99.0, self.spo2 + 0.1)

        else:
            # No significant movement
            time_since = now - self.last_breath_time

            if in_warmup:
                # During warmup, keep resetting the timer so we don't
                # accumulate stale "no-breath" time before real data exists
                self.last_breath_time = now
            elif time_since >= self.APNEA_THRESHOLD:
                status = "APNEA_DETECTED"
                if not self.in_apnea:
                    self.in_apnea = True
                    self.current_event_start = now - time_since
                # SpO2 drops during apnea
                self.spo2 = max(85.0, self.spo2 - 0.15)

            elif time_since >= self.HYPOPNEA_THRESHOLD:
                status = "HYPOPNEA"
                if not self.in_apnea:
                    self.in_apnea = True
                    self.current_event_start = now - time_since
                self.spo2 = max(90.0, self.spo2 - 0.05)

        self.spo2_history.append(round(self.spo2, 1))
        self.breathing_rate = self._calc_bpm()

        return {
            "status": status,
            "breathing_rate": self.breathing_rate,
            "movement": round(movement, 5),
            "spo2": round(self.spo2, 1),
            "event": event,
            "apnea_count": len(self.apnea_events),
            "hypopnea_count": len(self.hypopnea_events),
            "ahi": self.get_ahi(),
            "severity": self.get_severity(),
            "time_since_breath": round(now - self.last_breath_time, 1),
        }

    # ── Breathing rate ──────────────────────────────────────────

    def _calc_bpm(self) -> float:
        if len(self.breath_intervals) < 2:
            return 0.0
        recent = list(self.breath_intervals)[-10:]
        avg = np.mean(recent)
        if avg <= 0:
            return 0.0
        bpm = 60.0 / avg
        return round(min(bpm, 60.0), 1)             # cap at 60 BPM

    # ── AHI & severity ─────────────────────────────────────────

    def get_ahi(self) -> float:
        """Apnea‐Hypopnea Index (events per hour, extrapolated)."""
        total = len(self.apnea_events) + len(self.hypopnea_events)
        if not self.chest_history:
            return 0.0
        elapsed_h = (time.time() - self.chest_history[0][0]) / 3600.0
        if elapsed_h < 0.001:
            return 0.0
        return round(total / elapsed_h, 1)

    def get_severity(self) -> str:
        ahi = self.get_ahi()
        if ahi < 5:
            return "NORMAL"
        elif ahi < 15:
            return "MILD"
        elif ahi < 30:
            return "MODERATE"
        return "SEVERE"

    # ── History for charts ──────────────────────────────────────

    def get_waveform(self, n: int = 100) -> list:
        return list(self.waveform)[-n:]

    def get_spo2_history(self, n: int = 100) -> list:
        return list(self.spo2_history)[-n:]

    def get_events_summary(self) -> list:
        combined = sorted(
            self.apnea_events + self.hypopnea_events,
            key=lambda e: e["start"], reverse=True,
        )
        return combined[:50]

    # ── Reset ───────────────────────────────────────────────────

    def reset(self):
        self.__init__()
        logger.info("SleepApneaDetector reset")
