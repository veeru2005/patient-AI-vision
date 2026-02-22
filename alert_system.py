# alert_system.py — Caregiver & doctor alert system with Twilio SMS
"""
Handles alert lifecycle:
  - Trigger alerts with severity levels and cooldown de-duplication
  - Log all events with timestamps
  - Send SMS notifications via Twilio
  - Provide alert history for the dashboard
"""

import time
import logging
from config import Config

logger = logging.getLogger(__name__)


class AlertSystem:
    """Manages alerts, logs, and Twilio SMS notifications."""

    SEVERITY_ORDER = {"INFO": 0, "WARNING": 1, "CRITICAL": 2, "EMERGENCY": 3}

    def __init__(self):
        self.alert_log = []  # list[dict]
        self.last_alert_time = {}  # dict[str, float]
        self.cooldown = Config.ALERT_COOLDOWN_SEC
        self.sms_enabled = Config.SMS_ENABLED
        self._twilio_client = None
        self._twilio_ok = False

        # Daily SMS tracking to stay within Twilio trial limits
        self._daily_sms_count = 0
        self._daily_sms_date = time.strftime("%Y-%m-%d")
        self._daily_sms_limit = int(getattr(Config, 'DAILY_SMS_LIMIT', 40))  # reserve 10 for headroom

        # Initialise Twilio lazily
        if self.sms_enabled and Config.validate_twilio():
            try:
                from twilio.rest import Client
                self._twilio_client = Client(
                    Config.TWILIO_ACCOUNT_SID,
                    Config.TWILIO_AUTH_TOKEN,
                )
                self._twilio_ok = True
                print(f"\n✅ Twilio SMS enabled — sending to {Config.CAREGIVER_PHONE or Config.DOCTOR_PHONE}")
                print(f"   Daily SMS limit: {self._daily_sms_limit} (Twilio trial = 50/day)")
                logger.info("Twilio client initialised — SMS enabled")
            except Exception as exc:
                print(f"\n❌ Twilio init FAILED: {exc}")
                print("   SMS alerts will NOT be sent. Check your .env Twilio credentials.")
                logger.warning("Twilio init failed: %s — SMS disabled", exc)
        else:
            if self.sms_enabled:
                print("\n⚠️  SMS_ENABLED=True but Twilio credentials are missing/invalid in .env")
            else:
                print("\nℹ️  SMS disabled (set SMS_ENABLED=True in .env to enable)")
            logger.info("SMS disabled (SMS_ENABLED=%s, twilio_valid=%s)",
                        self.sms_enabled, Config.validate_twilio())

    # ── Trigger alert ───────────────────────────────────────────

    def trigger_alert(self, alert_type: str, message: str,
                      severity: str = "WARNING", patient: str = "",
                      room: str = "") -> bool:
        """
        Fire an alert.  Returns True if the alert was logged (not on cooldown).
        Sends SMS for CRITICAL / EMERGENCY if Twilio is configured.
        """
        now = time.time()

        # Cooldown check
        if alert_type in self.last_alert_time:
            if now - self.last_alert_time[alert_type] < self.cooldown:
                return False

        alert = {
            "id": len(self.alert_log) + 1,
            "type": alert_type,
            "message": message,
            "severity": severity,
            "patient": patient,
            "room": room,
            "timestamp": now,
            "time_str": time.strftime("%Y-%m-%d %H:%M:%S"),
            "sms_sent": False,
        }

        self.alert_log.append(alert)
        self.last_alert_time[alert_type] = now
        logger.info("ALERT [%s] %s: %s", severity, alert_type, message)

        # SMS only for CRITICAL and EMERGENCY to conserve daily Twilio quota
        if severity in ("CRITICAL", "EMERGENCY"):
            room_line = f"\nRoom: {room}" if room else ""
            sms_ok = self._send_sms(
                f"[{severity}] {alert_type}\n{message}\nPatient: {patient}{room_line}\nTime: {alert['time_str']}"
            )
            alert["sms_sent"] = sms_ok
            if not sms_ok and self._twilio_ok:
                print(f"\n⚠️  SMS FAILED for {severity} alert: {alert_type} — check Twilio quota/credentials")

        return True

    # ── Twilio SMS ──────────────────────────────────────────────

    def _send_sms(self, body: str) -> bool:
        """Send SMS to caregiver and/or doctor phone numbers."""
        if not self._twilio_ok:
            logger.debug("SMS skipped — Twilio not configured")
            return False

        # ── Daily limit tracking ───────────────────────────────
        today = time.strftime("%Y-%m-%d")
        if today != self._daily_sms_date:
            self._daily_sms_date = today
            self._daily_sms_count = 0

        if self._daily_sms_count >= self._daily_sms_limit:
            print(f"\n🚫 Daily SMS limit reached ({self._daily_sms_limit}/{self._daily_sms_limit}). "
                  f"Skipping SMS to save Twilio quota. Alert still logged.")
            logger.warning("Daily SMS limit reached (%d). Skipping.", self._daily_sms_limit)
            return False

        recipients = []
        if Config.CAREGIVER_PHONE:
            recipients.append(Config.CAREGIVER_PHONE)
        if Config.DOCTOR_PHONE and Config.DOCTOR_PHONE != Config.CAREGIVER_PHONE:
            recipients.append(Config.DOCTOR_PHONE)

        sent_any = False
        for phone in recipients:
            try:
                msg = self._twilio_client.messages.create(
                    body=f"🏥 AI Patient Monitor\n{body}",
                    from_=Config.TWILIO_FROM_NUMBER,
                    to=phone,
                )
                self._daily_sms_count += 1
                remaining = self._daily_sms_limit - self._daily_sms_count
                print(f"\n📱 SMS sent to {phone} — SID: {msg.sid}  ({remaining} SMS remaining today)")
                logger.info("SMS sent to %s — SID %s (%d remaining)", phone, msg.sid, remaining)
                sent_any = True
            except Exception as exc:
                err_str = str(exc)
                print(f"\n❌ SMS to {phone} FAILED: {err_str}")
                if "exceeded" in err_str.lower() or "limit" in err_str.lower():
                    print("   → Twilio daily limit (50 messages) exceeded. Upgrade your Twilio plan or wait until tomorrow.")
                    self._daily_sms_count = self._daily_sms_limit  # prevent further attempts today
                elif "authenticate" in err_str.lower() or "credentials" in err_str.lower():
                    print("   → Check TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN in .env")
                elif "unverified" in err_str.lower():
                    print(f"   → Phone {phone} must be verified in Twilio console (trial account restriction)")
                logger.error("SMS to %s failed: %s", phone, exc)

        return sent_any

    def send_test_sms(self) -> dict:
        """Send a test SMS to verify Twilio credentials."""
        if not self._twilio_ok:
            return {"success": False, "error": "Twilio not configured. Set SMS_ENABLED=True and fill in .env credentials."}
        ok = self._send_sms("Test alert — Twilio integration verified ✅")
        return {"success": ok, "error": None if ok else "Failed to send SMS"}

    # ── Query helpers ───────────────────────────────────────────

    def get_recent_alerts(self, n: int = 20) -> list[dict]:
        return list(reversed(self.alert_log[-n:]))

    def get_alerts_by_severity(self, severity: str) -> list[dict]:
        return [a for a in self.alert_log if a["severity"] == severity]

    def get_alert_stats(self) -> dict:
        total = len(self.alert_log)
        by_sev = {}
        for sev in self.SEVERITY_ORDER:
            by_sev[sev] = sum(1 for a in self.alert_log if a["severity"] == sev)
        sms_sent = sum(1 for a in self.alert_log if a.get("sms_sent"))
        return {
            "total": total,
            "by_severity": by_sev,
            "sms_sent": sms_sent,
            "sms_enabled": self.sms_enabled,
            "twilio_configured": self._twilio_ok,
        }

    def clear(self):
        self.alert_log.clear()
        self.last_alert_time.clear()
        logger.info("Alert log cleared")
