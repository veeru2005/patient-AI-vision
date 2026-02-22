# config.py — Central configuration for AI Patient Vision System
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    # ── Flask Settings ──────────────────────────────────────────
    SECRET_KEY = os.getenv("SECRET_KEY", "patient-ai-vision-secret-key-2024")
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", 5173))
    DEBUG = os.getenv("DEBUG", "True").lower() == "true"

    # ── Twilio SMS Settings ─────────────────────────────────────
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER", "")  # e.g. +1234567890
    CAREGIVER_PHONE = os.getenv("CAREGIVER_PHONE", "")        # e.g. +1234567890
    DOCTOR_PHONE = os.getenv("DOCTOR_PHONE", "")              # e.g. +1234567890

    # ── Detection Thresholds ────────────────────────────────────
    EAR_THRESHOLD = float(os.getenv("EAR_THRESHOLD", 0.2))
    EAR_CONSEC_FRAMES = int(os.getenv("EAR_CONSEC_FRAMES", 30))
    APNEA_THRESHOLD_SEC = int(os.getenv("APNEA_THRESHOLD_SEC", 10))
    HYPOPNEA_THRESHOLD_SEC = int(os.getenv("HYPOPNEA_THRESHOLD_SEC", 5))
    MOUTH_OPEN_THRESHOLD = float(os.getenv("MOUTH_OPEN_THRESHOLD", 0.03))
    HEAD_TILT_THRESHOLD = float(os.getenv("HEAD_TILT_THRESHOLD", 0.05))

    # ── Alert Settings ──────────────────────────────────────────
    ALERT_COOLDOWN_SEC = int(os.getenv("ALERT_COOLDOWN_SEC", 30))
    SMS_ENABLED = os.getenv("SMS_ENABLED", "False").lower() == "true"
    DAILY_SMS_LIMIT = int(os.getenv("DAILY_SMS_LIMIT", 40))  # Twilio trial = 50/day, reserve 10

    # ── Camera Settings ─────────────────────────────────────────
    CAMERA_INDEX = int(os.getenv("CAMERA_INDEX", 0))
    FRAME_WIDTH = int(os.getenv("FRAME_WIDTH", 640))
    FRAME_HEIGHT = int(os.getenv("FRAME_HEIGHT", 480))

    # ── Patient Defaults ────────────────────────────────────────
    DEFAULT_PATIENT_NAME = os.getenv("DEFAULT_PATIENT_NAME", "Patient 001")
    DEFAULT_PATIENT_ROOM = os.getenv("DEFAULT_PATIENT_ROOM", "Room 101")

    @classmethod
    def validate_twilio(cls) -> bool:
        """Check if Twilio credentials are fully configured (not placeholders)."""
        placeholders = {"your_account_sid_here", "your_auth_token_here", "", "None"}
        return all([
            cls.TWILIO_ACCOUNT_SID not in placeholders,
            cls.TWILIO_AUTH_TOKEN not in placeholders,
            cls.TWILIO_FROM_NUMBER not in placeholders,
            bool(cls.CAREGIVER_PHONE or cls.DOCTOR_PHONE),
        ])
