# app.py — Main Flask application for AI Patient Vision System
"""
Serves the hospital-themed dashboard on port 5173.
Provides:
  - MJPEG video stream from webcam
  - REST API for vitals, alerts, charts
  - SocketIO for real-time push updates
  - Doctor monitoring dashboard
"""

import os
import sys
import cv2
import time
import json
import threading
import logging
import random
import numpy as np
from flask import Flask, Response, render_template, jsonify, request
from flask_socketio import SocketIO
from flask_cors import CORS

from config import Config
from vision_module import PatientVisionSystem
from sleep_apnea import SleepApneaDetector
from alert_system import AlertSystem
from patient_tracker import PatientTracker, PatientProfile
from audio_monitor import AudioMonitor

# ── Logging ─────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("app")

# ── Flask app ───────────────────────────────────────────────────
app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["SECRET_KEY"] = Config.SECRET_KEY
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# ── Global modules ──────────────────────────────────────────────
vision = PatientVisionSystem()
apnea_detector = SleepApneaDetector()
alert_system = AlertSystem()
patient_profile = PatientProfile(
    name=Config.DEFAULT_PATIENT_NAME,
    room=Config.DEFAULT_PATIENT_ROOM,
)
tracker = PatientTracker(patient_profile)
audio_monitor = AudioMonitor()

# ── State ───────────────────────────────────────────────────────
monitoring_active = False
latest_data = {}
lock = threading.Lock()

# ── Patient session storage (persistent JSON) ──────────────────
SESSION_FILE = os.path.join(os.path.dirname(__file__), "patient_sessions.json")

def _load_sessions() -> list:
    """Load all saved sessions from disk."""
    if not os.path.exists(SESSION_FILE):
        return []
    try:
        with open(SESSION_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return []

def _save_sessions(sessions: list):
    """Persist sessions list to disk."""
    try:
        with open(SESSION_FILE, "w") as f:
            json.dump(sessions, f, indent=2)
    except Exception as exc:
        logger.error("Failed to save sessions: %s", exc)

def _save_current_session():
    """Snapshot the current monitoring session and append to history."""
    summary = tracker.get_doctor_summary()
    if summary.get("total_frames", 0) < 10:
        return  # skip trivially short sessions
    session = {
        "id": int(time.time() * 1000),
        "date": time.strftime("%Y-%m-%d"),
        "time_start": time.strftime("%H:%M:%S", time.localtime(tracker.start_time)),
        "time_end": time.strftime("%H:%M:%S"),
        "patient": summary.get("patient", {}),
        "duration_min": summary.get("monitoring_duration_min", 0),
        "face_detected_pct": summary.get("face_detected_pct", 0),
        "consciousness": summary.get("consciousness", {}),
        "vitals_avg": summary.get("vitals_avg", {}),
        "apnea_count": len(apnea_detector.apnea_events),
        "hypopnea_count": len(apnea_detector.hypopnea_events),
        "ahi": apnea_detector.get_ahi(),
        "severity": apnea_detector.get_severity(),
        "alerts": alert_system.get_recent_alerts(50),
        "activity": tracker.get_recent_activity(50),
    }
    sessions = _load_sessions()
    sessions.append(session)
    # Keep last 100 sessions
    if len(sessions) > 100:
        sessions = sessions[-100:]
    _save_sessions(sessions)
    logger.info("Session saved (id=%s, duration=%.1f min)", session["id"], session["duration_min"])


# ── Random patient data generator ──────────────────────────────
PATIENT_FIRST_NAMES = [
    "James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Linda",
    "William", "Barbara", "David", "Elizabeth", "Richard", "Susan", "Joseph", "Jessica",
    "Thomas", "Sarah", "Charles", "Karen", "Christopher", "Nancy", "Daniel", "Lisa",
    "Matthew", "Betty", "Anthony", "Margaret", "Mark", "Sandra", "Donald", "Ashley",
    "Steven", "Kimberly", "Paul", "Emily", "Andrew", "Donna", "Joshua", "Michelle",
    "Kenneth", "Dorothy", "Kevin", "Carol", "Brian", "Amanda", "George", "Melissa",
    "Edward", "Deborah", "Ronald", "Stephanie", "Timothy", "Rebecca", "Jason", "Sharon",
    "Jeffrey", "Laura", "Ryan", "Cynthia", "Jacob", "Kathleen", "Gary", "Amy",
    "Nicholas", "Shirley", "Eric", "Angela", "Stephen", "Helen", "Jonathan", "Anna",
    "Larry", "Brenda", "Justin", "Pamela", "Scott", "Nicole", "Brandon", "Emma",
]

PATIENT_LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas",
    "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson", "White",
    "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young",
    "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores",
    "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell",
    "Carter", "Roberts", "Gomez", "Phillips", "Evans", "Turner", "Diaz", "Parker",
]

PATIENT_CONDITIONS = [
    "Sleep Apnea",
    "Hypertension",
    "COPD",
    "Sleep Apnea, Diabetes",
    "Heart Disease",
    "Asthma",
    "Sleep Apnea, Hypertension",
    "Chronic Insomnia",
    "Post-surgery recovery",
    "None reported",
    "Obesity",
    "Sleep Apnea, COPD",
]

def _generate_random_patient():
    """Generate a random patient profile for monitoring sessions."""
    first = random.choice(PATIENT_FIRST_NAMES)
    last = random.choice(PATIENT_LAST_NAMES)
    room_num = random.randint(101, 450)
    age = random.randint(25, 85)
    condition = random.choice(PATIENT_CONDITIONS)
    
    return PatientProfile(
        name=f"{first} {last}",
        room=f"Room {room_num}",
        age=age,
        conditions=condition,
        doctor="Dr. " + random.choice(["Smith", "Johnson", "Williams", "Brown", "Davis", "Garcia"]),
        emergency_contact=f"+1-{random.randint(200,999)}-{random.randint(200,999)}-{random.randint(1000,9999)}"
    )


def fmt_dur(seconds: float) -> str:
    """Format a duration cleanly: '10s', '1m 5s', not '2404.0s'."""
    s = max(0, int(round(seconds)))
    if s < 60:
        return f"{s}s"
    return f"{s // 60}m {s % 60}s"


# ═══════════════════════════════════════════════════════════════
#  VIDEO STREAMING  (MJPEG over HTTP)
# ═══════════════════════════════════════════════════════════════

def generate_frames():
    """Yield JPEG frames annotated with detection overlays."""
    global monitoring_active, latest_data
    vision.open_camera()
    _reset_anxiety_state()
    logger.info("Video stream started for %s (%s)", patient_profile.name, patient_profile.room)

    while monitoring_active:
        frame = vision.read_frame()
        if frame is None:
            time.sleep(0.05)
            continue

        # Analyse frame
        processed, alerts, v_data = vision.analyze_frame(frame)

        # Feed chest data to apnea detector
        apnea_detector.update_chest(v_data.get("chest_y"))
        a_data = apnea_detector.analyze()

        # Feed tracker
        tracker.update(v_data, a_data)

        pname = patient_profile.name
        proom = patient_profile.room

        # Process alerts
        for a in alerts:
            if a["type"] == "UNCONSCIOUS" and v_data.get("body_position") == "LYING_DOWN":
                a = {**a, "type": "SLEEPING",
                     "message": f"{pname} ({proom}) — Patient sleeping — eyes closed (lying down)",
                     "severity": "WARNING"}
            else:
                a = {**a, "message": f"{pname} ({proom}) — {a['message']}"}
            _fire_alert(a["type"], a["message"], a["severity"])

        # Apnea-specific alerts
        if a_data["status"] == "APNEA_DETECTED":
            dur = fmt_dur(a_data["time_since_breath"])
            _fire_alert("APNEA",
                f"{pname} ({proom}) — No breathing detected for {dur}. "
                f"Patient may be experiencing sleep apnea episode.",
                "CRITICAL")

        elif a_data["status"] == "HYPOPNEA":
            dur = fmt_dur(a_data["time_since_breath"])
            _fire_alert("HYPOPNEA",
                f"{pname} ({proom}) — Low breathing — {dur} without normal breath. "
                f"Reduced airflow detected.",
                "CRITICAL")

        # Advanced vitals & anxiety/stress checks
        stress_level, sleep_disturbance = _check_vitals_alerts(v_data, a_data)

        # Compile latest_data snapshot
        with lock:
            latest_data = {
                **v_data,
                "breathing_rate": a_data["breathing_rate"],
                "spo2": a_data["spo2"],
                "apnea_status": a_data["status"],
                "apnea_count": a_data["apnea_count"],
                "hypopnea_count": a_data["hypopnea_count"],
                "ahi": a_data["ahi"],
                "severity": a_data["severity"],
                "movement": a_data["movement"],
                "time_since_breath": a_data["time_since_breath"],
                "stress_level": stress_level,
                "sleep_disturbance": sleep_disturbance,
                "patient_name": pname,
                "patient_room": proom,
                "timestamp": time.strftime("%H:%M:%S"),
            }

        # Push vitals snapshot via SocketIO (~5 fps)
        if vision.frame_count % 6 == 0:
            socketio.emit("vitals", latest_data)

        # Encode JPEG
        _, jpeg = cv2.imencode(".jpg", processed, [cv2.IMWRITE_JPEG_QUALITY, 75])
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n"
        )

    vision.release_camera()
    logger.info("Video stream stopped")


# ═══════════════════════════════════════════════════════════════
#  ROUTES — Pages
# ═══════════════════════════════════════════════════════════════

@app.route("/")
def index():
    return render_template("index.html", config=Config)


@app.route("/doctor")
def doctor_dashboard():
    return render_template("doctor.html", config=Config)


# ═══════════════════════════════════════════════════════════════
#  ROUTES — Video feed
# ═══════════════════════════════════════════════════════════════

@app.route("/video_feed")
def video_feed():
    if not monitoring_active:
        # Return a placeholder
        return Response("Monitoring not started", status=503)
    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


# ═══════════════════════════════════════════════════════════════
#  ROUTES — API
# ═══════════════════════════════════════════════════════════════

@app.route("/api/start", methods=["POST"])
def api_start():
    global monitoring_active, patient_profile, tracker
    if monitoring_active:
        return jsonify({"status": "already_running"})
    
    # Generate random patient for this session
    patient_profile = _generate_random_patient()
    tracker = PatientTracker(patient_profile)
    
    monitoring_active = True
    # Reset apnea detector so stale timestamps don't trigger false alerts
    apnea_detector.reset()
    # Start the streaming loop in a background thread
    threading.Thread(target=_run_monitor_loop, daemon=True).start()
    logger.info("Started monitoring for %s (%s)", patient_profile.name, patient_profile.room)
    return jsonify({"status": "started", "patient": patient_profile.name, "room": patient_profile.room})


@app.route("/api/stop", methods=["POST"])
def api_stop():
    global monitoring_active, latest_data
    # Save session data before stopping
    if monitoring_active:
        _save_current_session()
    monitoring_active = False

    # Full reset — return to initial state
    apnea_detector.reset()
    alert_system.clear()
    tracker.reset()
    _reset_anxiety_state()
    with lock:
        latest_data = {}
    logger.info("Monitoring stopped and fully reset")
    return jsonify({"status": "stopped"})


@app.route("/api/vitals")
def api_vitals():
    with lock:
        return jsonify(latest_data)


@app.route("/api/alerts")
def api_alerts():
    n = request.args.get("n", 20, type=int)
    return jsonify(alert_system.get_recent_alerts(n))


@app.route("/api/alert_stats")
def api_alert_stats():
    return jsonify(alert_system.get_alert_stats())


@app.route("/api/chart/<metric>")
def api_chart(metric):
    n = request.args.get("n", 100, type=int)
    data = tracker.get_chart_data(metric, n)
    return jsonify(data)


@app.route("/api/doctor/summary")
def api_doctor_summary():
    return jsonify(tracker.get_doctor_summary())


@app.route("/api/doctor/activity")
def api_doctor_activity():
    n = request.args.get("n", 30, type=int)
    return jsonify(tracker.get_recent_activity(n))


@app.route("/api/apnea/events")
def api_apnea_events():
    return jsonify(apnea_detector.get_events_summary())


@app.route("/api/apnea/waveform")
def api_apnea_waveform():
    return jsonify(apnea_detector.get_waveform(150))


@app.route("/api/apnea/spo2")
def api_apnea_spo2():
    return jsonify(apnea_detector.get_spo2_history(150))


@app.route("/api/patient", methods=["GET", "POST"])
def api_patient():
    global patient_profile, tracker
    if request.method == "POST":
        data = request.json or {}
        patient_profile.name = data.get("name", patient_profile.name)
        patient_profile.room = data.get("room", patient_profile.room)
        patient_profile.age = data.get("age", patient_profile.age)
        patient_profile.conditions = data.get("conditions", patient_profile.conditions)
        patient_profile.doctor = data.get("doctor", patient_profile.doctor)
        patient_profile.emergency_contact = data.get("emergency_contact", patient_profile.emergency_contact)
        tracker.profile = patient_profile
        return jsonify({"status": "updated"})
    from dataclasses import asdict
    return jsonify(asdict(patient_profile))


@app.route("/api/twilio/test", methods=["POST"])
def api_twilio_test():
    result = alert_system.send_test_sms()
    return jsonify(result)


@app.route("/api/twilio/status")
def api_twilio_status():
    return jsonify({
        "sms_enabled": Config.SMS_ENABLED,
        "twilio_configured": Config.validate_twilio(),
        "twilio_client_ok": alert_system._twilio_ok,
    })


@app.route("/api/status")
def api_status():
    return jsonify({
        "monitoring_active": monitoring_active,
        "camera_active": vision.camera_active,
        "total_frames": vision.frame_count,
        "uptime_sec": round(time.time() - tracker.start_time, 1),
        "sms_enabled": Config.SMS_ENABLED,
        "twilio_ok": alert_system._twilio_ok,
    })


@app.route("/api/reset", methods=["POST"])
def api_reset():
    # Save current session before resetting
    if tracker.total_frames > 10:
        _save_current_session()
    apnea_detector.reset()
    alert_system.clear()
    tracker.reset()
    return jsonify({"status": "reset"})


@app.route("/api/doctor/sessions")
def api_doctor_sessions():
    """Return all saved patient monitoring sessions."""
    sessions = _load_sessions()
    # Return newest first
    sessions.reverse()
    return jsonify(sessions)


@app.route("/api/doctor/sessions/clear", methods=["POST"])
def api_doctor_sessions_clear():
    """Clear all saved sessions."""
    _save_sessions([])
    return jsonify({"status": "cleared"})


# ═══════════════════════════════════════════════════════════════
#  Monitoring background loop (wraps generate_frames for non-stream use)
# ═══════════════════════════════════════════════════════════════

# ── Anxiety / Stress / Sleep disturbance state tracking ────────
ALERT_WARMUP_SEC = 10  # seconds to scan person before firing any alerts

_anxiety_state = {
    "rapid_breath_frames": 0,
    "position_changes": [],
    "last_body_position": None,
    "stress_level": "NORMAL",      # NORMAL, MILD, MODERATE, SEVERE
    "last_severity_alerted": "NORMAL",
    "last_spo2_alert_level": "NORMAL",
    "consecutive_low_spo2": 0,
    "consecutive_high_br": 0,
    "consecutive_low_br": 0,
    "sleep_disturbance_score": 0,
    "monitor_start_time": 0,  # set when monitoring starts
}


def _reset_anxiety_state():
    _anxiety_state.update({
        "rapid_breath_frames": 0,
        "position_changes": [],
        "last_body_position": None,
        "stress_level": "NORMAL",
        "last_severity_alerted": "NORMAL",
        "last_spo2_alert_level": "NORMAL",
        "consecutive_low_spo2": 0,
        "consecutive_high_br": 0,
        "consecutive_low_br": 0,
        "sleep_disturbance_score": 0,
        "monitor_start_time": time.time(),  # warmup timer
    })


def _fire_alert(alert_type, message, severity):
    """Convenience: trigger alert + tracker log + socketio emit.
    Suppressed during the initial warmup scan period."""
    # Suppress alerts during warmup — let the system scan the person first
    elapsed = time.time() - _anxiety_state.get("monitor_start_time", 0)
    if elapsed < ALERT_WARMUP_SEC:
        return False

    fired = alert_system.trigger_alert(
        alert_type, message, severity,
        patient=patient_profile.name,
        room=patient_profile.room,
    )
    if fired:
        tracker.log_event(alert_type, message, severity)
        socketio.emit("alert", {
            "type": alert_type,
            "message": message,
            "severity": severity,
            "time": time.strftime("%H:%M:%S"),
            "patient": patient_profile.name,
            "room": patient_profile.room,
        })
    return fired


def _check_vitals_alerts(v_data, a_data):
    """Check for SpO2, breathing rate, anxiety/stress, and sleep disturbance alerts."""
    now = time.time()
    st = _anxiety_state
    spo2 = a_data.get("spo2", 98)
    br = a_data.get("breathing_rate", 0)
    severity = a_data.get("severity", "NORMAL")
    body_pos = v_data.get("body_position", "UNKNOWN")
    consciousness = v_data.get("consciousness", "AWAKE")
    ear = v_data.get("ear", 0.3)
    head_pos = v_data.get("head_position", "NORMAL")
    pname = patient_profile.name
    proom = patient_profile.room

    # ── SpO2 Alerts ─────────────────────────────────────────────
    if spo2 < 85:
        st["consecutive_low_spo2"] += 1
        if st["consecutive_low_spo2"] >= 5 and st["last_spo2_alert_level"] != "EMERGENCY":
            _fire_alert("SPO2_EMERGENCY",
                f"{pname} ({proom}) — SpO₂ dangerously low at {spo2}%! Immediate attention needed.",
                "EMERGENCY")
            st["last_spo2_alert_level"] = "EMERGENCY"
    elif spo2 < 90:
        st["consecutive_low_spo2"] += 1
        if st["consecutive_low_spo2"] >= 10 and st["last_spo2_alert_level"] not in ("CRITICAL", "EMERGENCY"):
            _fire_alert("SPO2_CRITICAL",
                f"{pname} ({proom}) — SpO₂ critically low at {spo2}%. Patient may need oxygen support.",
                "CRITICAL")
            st["last_spo2_alert_level"] = "CRITICAL"
    elif spo2 < 94:
        st["consecutive_low_spo2"] += 1
        if st["consecutive_low_spo2"] >= 20 and st["last_spo2_alert_level"] not in ("WARNING", "CRITICAL", "EMERGENCY"):
            _fire_alert("SPO2_LOW",
                f"{pname} ({proom}) — SpO₂ dropped to {spo2}%. Monitor closely.",
                "WARNING")
            st["last_spo2_alert_level"] = "WARNING"
    else:
        if st["consecutive_low_spo2"] > 0:
            st["consecutive_low_spo2"] = 0
            st["last_spo2_alert_level"] = "NORMAL"

    # ── Breathing Rate Alerts ───────────────────────────────────
    if br > 0:  # only check when we actually have a reading
        # Abnormally high breathing (tachypnea) — sign of distress
        if br > 25:
            st["consecutive_high_br"] += 1
            if st["consecutive_high_br"] >= 15:
                _fire_alert("HIGH_BREATHING_RATE",
                    f"{pname} ({proom}) — Breathing rate elevated at {br} BPM. Possible respiratory distress.",
                    "CRITICAL")
                st["consecutive_high_br"] = 0  # reset after alert
        else:
            st["consecutive_high_br"] = max(0, st["consecutive_high_br"] - 1)

        # Abnormally low breathing (bradypnea)
        if 0 < br < 8:
            st["consecutive_low_br"] += 1
            if st["consecutive_low_br"] >= 15:
                _fire_alert("LOW_BREATHING_RATE",
                    f"{pname} ({proom}) — Breathing rate dangerously low at {br} BPM. Check patient immediately.",
                    "CRITICAL")
                st["consecutive_low_br"] = 0
        else:
            st["consecutive_low_br"] = max(0, st["consecutive_low_br"] - 1)

    # ── Sleep Apnea Severity Change ─────────────────────────────
    sev_order = {"NORMAL": 0, "MILD": 1, "MODERATE": 2, "SEVERE": 3}
    if sev_order.get(severity, 0) > sev_order.get(st["last_severity_alerted"], 0):
        if severity == "SEVERE":
            _fire_alert("APNEA_SEVERE",
                f"{pname} ({proom}) — Sleep apnea severity is SEVERE (AHI: {a_data.get('ahi', 0)}). "
                f"Patient unable to maintain normal breathing during sleep. Immediate medical attention required.",
                "EMERGENCY")
        elif severity == "MODERATE":
            _fire_alert("APNEA_MODERATE",
                f"{pname} ({proom}) — Sleep apnea severity reached MODERATE (AHI: {a_data.get('ahi', 0)}). "
                f"Patient experiencing significant breathing disruptions during sleep.",
                "CRITICAL")
        elif severity == "MILD":
            _fire_alert("APNEA_MILD",
                f"{pname} ({proom}) — Sleep apnea severity: MILD (AHI: {a_data.get('ahi', 0)}). "
                f"Minor sleep breathing irregularities detected.",
                "WARNING")
        st["last_severity_alerted"] = severity

    # ── Anxiety / Stress Detection ──────────────────────────────
    # Indicators: rapid breathing + restlessness (frequent position changes) + drowsiness pattern

    # Track position changes (restlessness)
    if body_pos != "UNKNOWN" and body_pos != st["last_body_position"]:
        if st["last_body_position"] is not None:
            st["position_changes"].append(now)
        st["last_body_position"] = body_pos
    # Keep only changes in last 2 minutes
    st["position_changes"] = [t for t in st["position_changes"] if now - t < 120]

    # Rapid breathing tracking
    if br > 22:
        st["rapid_breath_frames"] += 1
    else:
        st["rapid_breath_frames"] = max(0, st["rapid_breath_frames"] - 1)

    # Calculate stress score
    stress_score = 0
    if st["rapid_breath_frames"] > 10:
        stress_score += 2  # elevated breathing
    if len(st["position_changes"]) >= 5:
        stress_score += 2  # restlessness — many position changes
    elif len(st["position_changes"]) >= 3:
        stress_score += 1
    if consciousness == "DROWSY" and br > 20:
        stress_score += 1  # drowsy but breathing fast = possible anxiety during sleep
    if head_pos in ("HEAD_TILTED", "FACE_DOWN"):
        stress_score += 1  # uncomfortable position
    if spo2 < 95:
        stress_score += 1  # physiological stress marker

    # Determine stress level
    prev_stress = st["stress_level"]
    if stress_score >= 5:
        st["stress_level"] = "SEVERE"
    elif stress_score >= 3:
        st["stress_level"] = "MODERATE"
    elif stress_score >= 2:
        st["stress_level"] = "MILD"
    else:
        st["stress_level"] = "NORMAL"

    # Fire stress/anxiety alerts when level increases
    stress_order = {"NORMAL": 0, "MILD": 1, "MODERATE": 2, "SEVERE": 3}
    if stress_order[st["stress_level"]] > stress_order.get(prev_stress, 0):
        if st["stress_level"] == "SEVERE":
            _fire_alert("ANXIETY_SEVERE",
                f"{pname} ({proom}) — Patient showing severe signs of anxiety/stress. "
                f"Rapid breathing ({br} BPM), restlessness detected. "
                f"Position changes: {len(st['position_changes'])} in last 2 min.",
                "CRITICAL")
        elif st["stress_level"] == "MODERATE":
            _fire_alert("ANXIETY_MODERATE",
                f"{pname} ({proom}) — Moderate anxiety/stress indicators detected. "
                f"Breathing rate: {br} BPM, patient appears restless.",
                "WARNING")
        elif st["stress_level"] == "MILD":
            _fire_alert("ANXIETY_MILD",
                f"{pname} ({proom}) — Mild stress indicators: slightly elevated breathing or restlessness.",
                "WARNING")

    # ── Sleep Disturbance Detection ─────────────────────────────
    # Patient is sleeping (eyes closed + lying down) but having issues
    is_sleeping = (consciousness in ("DROWSY", "UNCONSCIOUS") or ear < 0.2) and body_pos == "LYING_DOWN"

    if is_sleeping:
        disturbance = 0
        reasons = []
        if a_data["status"] == "APNEA_DETECTED":
            disturbance += 3
            reasons.append(f"apnea (no breath for {fmt_dur(a_data['time_since_breath'])}")
        if a_data["status"] == "HYPOPNEA":
            disturbance += 2
            reasons.append("reduced breathing")
        if spo2 < 93:
            disturbance += 2
            reasons.append(f"low SpO₂ ({spo2}%)")
        if br > 0 and br < 8:
            disturbance += 2
            reasons.append(f"very low breathing rate ({br} BPM)")
        if br > 25:
            disturbance += 2
            reasons.append(f"rapid breathing ({br} BPM)")
        if len(st["position_changes"]) >= 4:
            disturbance += 1
            reasons.append("frequent movement/restlessness")
        if v_data.get("mouth_open"):
            disturbance += 1
            reasons.append("mouth breathing")

        st["sleep_disturbance_score"] = disturbance

        if disturbance >= 4 and reasons:
            _fire_alert("SLEEP_DISTURBANCE",
                f"{pname} ({proom}) — Patient sleeping but experiencing disturbance: "
                f"{', '.join(reasons)}. Unable to maintain restful sleep.",
                "CRITICAL")
        elif disturbance >= 2 and reasons:
            _fire_alert("SLEEP_ISSUE",
                f"{pname} ({proom}) — Sleep quality concern: {', '.join(reasons)}.",
                "WARNING")
    else:
        st["sleep_disturbance_score"] = max(0, st["sleep_disturbance_score"] - 1)

    return st["stress_level"], st["sleep_disturbance_score"]


def _run_monitor_loop():
    """Background thread that runs the monitoring pipeline."""
    global monitoring_active, latest_data
    # Safety reset: ensure apnea detector starts fresh for this session
    apnea_detector.reset()
    _reset_anxiety_state()
    vision.open_camera()
    logger.info("Monitor loop started for %s (%s)", patient_profile.name, patient_profile.room)

    while monitoring_active:
        frame = vision.read_frame()
        if frame is None:
            time.sleep(0.05)
            continue

        processed, alerts, v_data = vision.analyze_frame(frame)
        apnea_detector.update_chest(v_data.get("chest_y"))
        a_data = apnea_detector.analyze()
        tracker.update(v_data, a_data)

        pname = patient_profile.name
        proom = patient_profile.room

        # Alerts from vision module
        for a in alerts:
            # If patient is lying down with eyes closed → they are sleeping, not unconscious
            if a["type"] == "UNCONSCIOUS" and v_data.get("body_position") == "LYING_DOWN":
                a = {**a, "type": "SLEEPING",
                     "message": f"{pname} ({proom}) — Patient sleeping — eyes closed (lying down)",
                     "severity": "WARNING"}
            else:
                # Enrich message with patient info
                a = {**a, "message": f"{pname} ({proom}) — {a['message']}"}
            _fire_alert(a["type"], a["message"], a["severity"])

        # Apnea-specific alerts
        if a_data["status"] == "APNEA_DETECTED":
            dur = fmt_dur(a_data["time_since_breath"])
            _fire_alert("APNEA",
                f"{pname} ({proom}) — No breathing detected for {dur}. "
                f"Patient may be experiencing sleep apnea episode.",
                "CRITICAL")

        elif a_data["status"] == "HYPOPNEA":
            dur = fmt_dur(a_data["time_since_breath"])
            _fire_alert("HYPOPNEA",
                f"{pname} ({proom}) — Low breathing — {dur} without normal breath. "
                f"Reduced airflow detected.",
                "CRITICAL")

        # ── Advanced vitals & anxiety/stress checks ─────────────
        stress_level, sleep_disturbance = _check_vitals_alerts(v_data, a_data)

        # Compile latest_data snapshot
        with lock:
            latest_data = {
                **v_data,
                "breathing_rate": a_data["breathing_rate"],
                "spo2": a_data["spo2"],
                "apnea_status": a_data["status"],
                "apnea_count": a_data["apnea_count"],
                "hypopnea_count": a_data["hypopnea_count"],
                "ahi": a_data["ahi"],
                "severity": a_data["severity"],
                "movement": a_data["movement"],
                "time_since_breath": a_data["time_since_breath"],
                "stress_level": stress_level,
                "sleep_disturbance": sleep_disturbance,
                "patient_name": pname,
                "patient_room": proom,
                "timestamp": time.strftime("%H:%M:%S"),
            }

        if vision.frame_count % 6 == 0:
            socketio.emit("vitals", latest_data)

        # Encode latest frame for /video_feed
        _, jpeg = cv2.imencode(".jpg", processed, [cv2.IMWRITE_JPEG_QUALITY, 75])
        with lock:
            app.config["LATEST_FRAME"] = jpeg.tobytes()

        time.sleep(0.03)

    vision.release_camera()
    logger.info("Monitor loop stopped")


# Alternate video feed using stored latest frame
@app.route("/video_feed_poll")
def video_feed_poll():
    def gen():
        while monitoring_active:
            with lock:
                frame_bytes = app.config.get("LATEST_FRAME")
            if frame_bytes:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
                )
            time.sleep(0.033)
    return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=frame")


# ═══════════════════════════════════════════════════════════════
#  SocketIO events
# ═══════════════════════════════════════════════════════════════

@socketio.on("connect")
def on_connect():
    logger.info("Client connected")
    socketio.emit("status", {"monitoring_active": monitoring_active})


@socketio.on("start_monitoring")
def on_start():
    global monitoring_active, patient_profile, tracker
    if not monitoring_active:
        # Generate random patient for this session
        patient_profile = _generate_random_patient()
        tracker = PatientTracker(patient_profile)
        
        monitoring_active = True
        apnea_detector.reset()
        threading.Thread(target=_run_monitor_loop, daemon=True).start()
        logger.info("Started monitoring for %s (%s)", patient_profile.name, patient_profile.room)
    socketio.emit("status", {"monitoring_active": True})


@socketio.on("stop_monitoring")
def on_stop():
    global monitoring_active, latest_data
    if monitoring_active:
        _save_current_session()
    monitoring_active = False

    # Full reset — return to initial state
    apnea_detector.reset()
    alert_system.clear()
    tracker.reset()
    _reset_anxiety_state()
    with lock:
        latest_data = {}
    logger.info("Monitoring stopped and fully reset (via socket)")
    socketio.emit("status", {"monitoring_active": False})


# ═══════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║  🏥  AI Patient Vision System                               ║
║  ─────────────────────────────────────────────────────────── ║
║  Dashboard  : http://localhost:{Config.PORT}                      ║
║  Doctor View: http://localhost:{Config.PORT}/doctor                ║
║  SMS Alerts : {'ENABLED ✅' if alert_system._twilio_ok else 'DISABLED ❌ (configure .env)'}                       ║
╚══════════════════════════════════════════════════════════════╝
    """)
    socketio.run(
        app,
        host=Config.HOST,
        port=Config.PORT,
        debug=Config.DEBUG,
        allow_unsafe_werkzeug=True,
    )
