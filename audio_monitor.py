# audio_monitor.py — Breathing sound analysis (optional module)
"""
Placeholder audio monitor that can analyse microphone input for
breathing sounds.  Requires PyAudio which may not be available on
all systems, so the module degrades gracefully.
"""

import time
import logging
import numpy as np
from collections import deque

logger = logging.getLogger(__name__)

PYAUDIO_AVAILABLE = False
try:
    import pyaudio
    PYAUDIO_AVAILABLE = True
except ImportError:
    logger.info("PyAudio not installed — audio monitoring disabled")


class AudioMonitor:
    """Captures mic audio and analyses for breathing patterns."""

    def __init__(self, rate: int = 16000, chunk: int = 1024):
        self.rate = rate
        self.chunk = chunk
        self.available = PYAUDIO_AVAILABLE
        self._stream = None
        self._pa = None
        self.amplitude_history = deque(maxlen=300)
        self.breathing_detected = False
        self.snoring_detected = False

    def start(self) -> bool:
        if not self.available:
            logger.warning("Audio monitor unavailable — PyAudio not installed")
            return False
        try:
            self._pa = pyaudio.PyAudio()
            self._stream = self._pa.open(
                format=pyaudio.paFloat32,
                channels=1,
                rate=self.rate,
                input=True,
                frames_per_buffer=self.chunk,
            )
            logger.info("Audio monitor started (rate=%d)", self.rate)
            return True
        except Exception as exc:
            logger.error("Failed to start audio: %s", exc)
            self.available = False
            return False

    def read_amplitude(self) -> float:
        """Read one chunk from mic and return RMS amplitude."""
        if not self._stream:
            return 0.0
        try:
            data = np.frombuffer(
                self._stream.read(self.chunk, exception_on_overflow=False),
                dtype=np.float32,
            )
            rms = float(np.sqrt(np.mean(data ** 2)))
            self.amplitude_history.append({"t": time.time(), "v": rms})
            self.breathing_detected = rms > 0.01
            self.snoring_detected = rms > 0.05
            return rms
        except Exception:
            return 0.0

    def get_status(self) -> dict:
        return {
            "available": self.available,
            "breathing_detected": self.breathing_detected,
            "snoring_detected": self.snoring_detected,
            "amplitude_history": list(self.amplitude_history)[-50:],
        }

    def stop(self):
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
        if self._pa:
            self._pa.terminate()
        logger.info("Audio monitor stopped")
