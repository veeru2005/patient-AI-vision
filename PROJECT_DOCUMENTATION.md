# 🏥 AI Patient Vision System — Complete Project Documentation

---

## 📌 Project Overview

**AI Patient Vision System** is a real-time patient monitoring application that uses **computer vision and AI** to detect sleep apnea, breathing irregularities, consciousness levels, anxiety/stress, and other vital health indicators through a webcam — without any wearable sensors. It sends **SMS alerts** to doctors/caregivers when critical events are detected.

---

## 🛠️ Technologies & Services Used

### Backend (Server-Side)

| Technology | Version | Purpose |
|------------|---------|---------|
| **Python** | 3.10+ | Core programming language |
| **Flask** | 3.0.0 | Lightweight web framework for REST API & HTML rendering |
| **Flask-SocketIO** | 5.3.6 | Real-time WebSocket communication (live vitals push) |
| **Flask-CORS** | 4.0.0 | Cross-origin resource sharing for API access |
| **Gevent** | 23.9.1 | Async server for handling concurrent WebSocket connections |
| **Gevent-WebSocket** | 0.10.1 | WebSocket transport layer |
| **Simple-WebSocket** | 1.0.0 | Fallback WebSocket implementation |
| **Python-dotenv** | 1.0.1 | Environment variable management from `.env` file |

### AI / Computer Vision

| Technology | Version | Purpose |
|------------|---------|---------|
| **OpenCV** (opencv-python-headless) | 4.9.0.80 | Camera capture, image processing, frame encoding |
| **MediaPipe** | 0.10.9 | Google's AI framework for face mesh & pose estimation |
| **NumPy** | 1.26.4 | Numerical computing for signal processing & analysis |
| **SciPy** | 1.12.0 | Scientific computing (signal processing) |
| **Pandas** | 2.2.0 | Data manipulation for vitals history/tracking |
| **Pillow** | 10.2.0 | Image processing utilities |
| **Matplotlib** | 3.8.2 | Chart/graph generation (server-side) |

### SMS Alerts

| Technology | Version | Purpose |
|------------|---------|---------|
| **Twilio** | 8.13.0 | Cloud SMS API for sending real-time alerts to doctors/caregivers |

### Frontend (Client-Side)

| Technology | Source | Purpose |
|------------|--------|---------|
| **Tailwind CSS** | CDN | Utility-first CSS framework for responsive hospital-themed UI |
| **Socket.IO Client** | CDN (4.7.4) | Real-time WebSocket communication with server |
| **Chart.js** | CDN (4.4.1) | Live breathing rate & SpO₂ trend charts |
| **Vanilla JavaScript** | Custom | Dashboard logic, vitals updates, alert toasts |

---

## 🤖 AI Models & Detection Functions

### 1. MediaPipe Face Mesh (468 Landmarks)

**Model**: `mp.solutions.face_mesh.FaceMesh`
**What it does**: Detects 468 3D facial landmarks in real-time from a single webcam frame.

| Detection Function | How It Works | Alert Triggered |
|-------------------|-------------|-----------------|
| **Eye Aspect Ratio (EAR)** | Calculates ratio from 6 eye landmarks per eye: `EAR = (|p2-p6| + |p3-p5|) / (2×|p1-p4|)`. Falls below 0.20 when eyes close. | `DROWSY` (WARNING) at EAR < 0.20 for 15+ frames; `UNCONSCIOUS` (CRITICAL) at 30+ frames |
| **Mouth Open Detection** | Measures vertical gap between upper lip (landmark #13) and lower lip (landmark #14). Gap > 0.03 = mouth open. | `MOUTH_OPEN` (INFO) — possible mouth breathing or airway issue |
| **Head Position** | Compares nose tip (landmark #1) Y-coordinate and left/right eye Y-difference for tilt detection. | `HEAD_TILTED` (WARNING) — airway obstruction risk; `FACE_DOWN` (WARNING) — suffocation risk |
| **Gaze Direction** | Tracks iris center position (landmarks #469-477) relative to eye corners to determine looking direction. | Used for consciousness assessment |
| **Consciousness Level** | Combines EAR + head position + gaze to classify: AWAKE / DROWSY / UNCONSCIOUS | Alerts at DROWSY and UNCONSCIOUS states |

### 2. MediaPipe Pose (33 Body Landmarks)

**Model**: `mp.solutions.pose.Pose`
**What it does**: Detects 33 body pose landmarks for posture and breathing analysis.

| Detection Function | How It Works | Alert Triggered |
|-------------------|-------------|-----------------|
| **Chest/Breathing Movement** | Tracks average Y-position of left shoulder (landmark #11) and right shoulder (landmark #12) over time. Periodic rise/fall = breathing. | Used to calculate breathing rate (BPM) |
| **Breathing Rate (BPM)** | Measures standard deviation of recent chest Y values. Movement > threshold = breath detected. Calculates intervals between breaths → BPM. | `HIGH_BREATHING_RATE` (CRITICAL) at >25 BPM; `LOW_BREATHING_RATE` (CRITICAL) at <8 BPM |
| **Body Position** | Compares nose, shoulder, and hip Y-coordinates. Torso length < 0.1 = lying down. | `LYING_DOWN` / `SITTING` / `STANDING` — used for sleep vs. unconscious classification |

### 3. Sleep Apnea Detection (Custom Algorithm)

**Module**: `sleep_apnea.py` — `SleepApneaDetector`

| Detection Function | How It Works | Alert Triggered |
|-------------------|-------------|-----------------|
| **Apnea Detection** | No chest movement (std dev < 0.002) for >10 seconds = apnea event | `APNEA` (CRITICAL) — no breathing detected |
| **Hypopnea Detection** | Reduced chest movement for >5 seconds = hypopnea event | `HYPOPNEA` (CRITICAL) — reduced airflow |
| **AHI Calculation** | (Total apnea + hypopnea events) / hours monitored, extrapolated | Severity classification: Normal (<5), Mild (5-14), Moderate (15-29), Severe (30+) |
| **SpO₂ Estimation** | Simulated based on breathing patterns. Drops during apnea (−0.15/frame), recovers when breathing resumes (+0.1/frame). Baseline: 98%. | `SPO2_LOW` (WARNING) at <94%; `SPO2_CRITICAL` (CRITICAL) at <90%; `SPO2_EMERGENCY` (EMERGENCY) at <85% |
| **Severity Escalation** | Tracks AHI changes and alerts when severity worsens | `APNEA_MILD` (WARNING), `APNEA_MODERATE` (CRITICAL), `APNEA_SEVERE` (EMERGENCY) |

### 4. Anxiety / Stress Detection (Custom Algorithm)

**Module**: `app.py` — `_check_vitals_alerts()`

| Detection Function | How It Works | Alert Triggered |
|-------------------|-------------|-----------------|
| **Rapid Breathing** | Tracks consecutive frames with breathing rate >22 BPM | Contributes +2 to stress score |
| **Restlessness** | Counts body position changes within a 2-minute window | +1 at 3 changes, +2 at 5+ changes |
| **Drowsy + Fast Breathing** | Drowsy consciousness + breathing >20 BPM = anxiety during sleep | +1 to stress score |
| **Uncomfortable Position** | Head tilted or face down | +1 to stress score |
| **Low SpO₂ Stress** | SpO₂ < 95% as physiological stress marker | +1 to stress score |
| **Overall Stress Level** | Score ≥2 = MILD, ≥3 = MODERATE, ≥5 = SEVERE | `ANXIETY_MILD` (WARNING), `ANXIETY_MODERATE` (WARNING), `ANXIETY_SEVERE` (CRITICAL) |

### 5. Sleep Disturbance Detection (Custom Algorithm)

| Detection Function | How It Works | Alert Triggered |
|-------------------|-------------|-----------------|
| **Sleep Quality Monitoring** | When patient is sleeping (eyes closed + lying down), checks for: apnea, low SpO₂, abnormal breathing, restlessness, mouth breathing | `SLEEP_DISTURBANCE` (CRITICAL) at score ≥4; `SLEEP_ISSUE` (WARNING) at score ≥2 |

### 6. Warmup / Baseline Scan

- **10-second warmup** period after monitoring starts
- System scans the patient and collects baseline data before firing any alerts
- Prevents false positives from initial frame noise

---

## 📱 SMS Alert System

**Service**: Twilio Cloud SMS API

### How It Works
1. Critical/Warning events trigger `alert_system.trigger_alert()`
2. For WARNING, CRITICAL, and EMERGENCY severity → SMS is sent via Twilio
3. Messages include: **Patient name, Room number, Alert type, Description, Timestamp**
4. Sent to configured caregiver and/or doctor phone numbers

### Alert Severity Levels

| Level | SMS Sent | Examples |
|-------|----------|---------|
| **INFO** | ❌ No | Mouth open, minor observations |
| **WARNING** | ✅ Yes | Drowsy, head tilted, mild anxiety, low SpO₂ (<94%) |
| **CRITICAL** | ✅ Yes | Apnea, high/low breathing, moderate anxiety, SpO₂ <90% |
| **EMERGENCY** | ✅ Yes | Severe apnea (AHI 30+), SpO₂ <85% |

### Twilio Setup Requirements
- Twilio account (free trial: $15 credits ≈ 100+ SMS)
- Account SID + Auth Token
- Twilio phone number with SMS capability
- Verified recipient numbers (required for trial accounts)

---

## 📂 Project File Structure

```
patient-ai-vision/
├── app.py                    # Main Flask server, routes, monitoring loop
├── vision_module.py          # MediaPipe face mesh + pose detection
├── sleep_apnea.py            # Apnea/hypopnea detection, SpO₂, AHI
├── alert_system.py           # Alert management + Twilio SMS
├── patient_tracker.py        # Patient vitals tracking + doctor reports
├── audio_monitor.py          # Optional audio breathing detection (PyAudio)
├── config.py                 # Central configuration from .env
├── patient_sessions.json     # Persistent session storage
├── requirements.txt          # Python dependencies
├── start.sh                  # One-click startup script
├── .env                      # Environment variables (Twilio keys, settings)
├── templates/
│   ├── index.html            # Patient monitoring dashboard
│   └── doctor.html           # Doctor review dashboard
└── static/
    ├── css/                  # Custom stylesheets
    └── js/
        └── main.js           # Frontend JavaScript logic
```

---

## 🚀 Deployment Guide

### Recommended Platform: **AWS (Amazon Web Services)**

AWS is the best fit because this app needs:
- Webcam/video processing (GPU optional but helpful)
- WebSocket support for real-time communication
- Always-on server for continuous monitoring
- Integration with Twilio for SMS

### AWS Services Needed

| AWS Service | Purpose | Estimated Cost |
|-------------|---------|----------------|
| **EC2** (Elastic Compute Cloud) | Host the Flask server. Use `t3.medium` (2 vCPU, 4GB RAM) for basic use, or `g4dn.xlarge` for GPU-accelerated vision. | ~$30-50/month (t3.medium) |
| **Elastic IP** | Static IP address for the server | Free (when attached to running instance) |
| **Security Groups** | Firewall: Open port 5173 (or 80/443) for web access | Free |
| **S3** (Optional) | Store session recordings/logs | ~$1-5/month |
| **Route 53** (Optional) | Custom domain name (e.g., `monitor.yourhospital.com`) | ~$0.50/month |
| **ACM** (Optional) | Free SSL certificate for HTTPS | Free |
| **CloudWatch** | Monitor server health, set up alerts if server goes down | Free tier available |

### Step-by-Step AWS Deployment

#### 1. Launch EC2 Instance
```bash
# Choose: Ubuntu 22.04 LTS, t3.medium (or larger)
# Storage: 30 GB SSD minimum
# Security Group: Allow inbound TCP 5173 (or 80/443)
```

#### 2. Connect & Setup Server
```bash
ssh -i your-key.pem ubuntu@your-ec2-ip

# Update system
sudo apt update && sudo apt upgrade -y

# Install Python 3.10+ and dependencies
sudo apt install -y python3 python3-pip python3-venv
sudo apt install -y libgl1-mesa-glv libglib2.0-0  # OpenCV dependencies

# Clone your project
git clone <your-repo-url> patient-ai-vision
cd patient-ai-vision

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

#### 3. Configure Environment
```bash
# Create .env file
nano .env

# Add these:
SMS_ENABLED=True
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_FROM_NUMBER=+1XXXXXXXXXX
CAREGIVER_PHONE=+1XXXXXXXXXX
DOCTOR_PHONE=+1XXXXXXXXXX
HOST=0.0.0.0
PORT=5173
DEBUG=False
```

#### 4. Run with Production Server
```bash
# Install Gunicorn (production WSGI server)
pip install gunicorn

# Run (with gevent for WebSocket support)
gunicorn -k geventwebsocket.gunicorn.workers.GeventWebSocketWorker \
  -w 1 -b 0.0.0.0:5173 app:app
```

#### 5. Run as Background Service (systemd)
```bash
sudo nano /etc/systemd/system/patient-monitor.service
```
```ini
[Unit]
Description=AI Patient Vision System
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/patient-ai-vision
Environment="PATH=/home/ubuntu/patient-ai-vision/venv/bin"
ExecStart=/home/ubuntu/patient-ai-vision/venv/bin/gunicorn \
  -k geventwebsocket.gunicorn.workers.GeventWebSocketWorker \
  -w 1 -b 0.0.0.0:5173 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl enable patient-monitor
sudo systemctl start patient-monitor
```

#### 6. Set Up HTTPS with Nginx (Optional but Recommended)
```bash
sudo apt install -y nginx certbot python3-certbot-nginx

# Configure Nginx as reverse proxy
sudo nano /etc/nginx/sites-available/patient-monitor
```
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5173;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```
```bash
sudo ln -s /etc/nginx/sites-available/patient-monitor /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl restart nginx

# Get free SSL certificate
sudo certbot --nginx -d your-domain.com
```

---

### Alternative Deployment Platforms

| Platform | Pros | Cons | Best For |
|----------|------|------|----------|
| **AWS EC2** ⭐ | Full control, GPU options, scalable, WebSocket support | Requires server management | Production hospital deployment |
| **Google Cloud (GCE)** | Good MediaPipe support (Google product), similar to AWS | Similar complexity to AWS | If already using Google Cloud |
| **Azure VM** | Good for enterprise/hospital IT, HIPAA compliance tools | More expensive | Enterprise healthcare settings |
| **DigitalOcean** | Simpler UI, cheaper ($12-24/mo), good for small scale | No GPU instances | Small clinic / demo deployment |
| **Railway / Render** | Easy one-click deploy, auto-scaling | Limited camera access, no GPU | Demo/testing only |
| **Raspberry Pi** | Ultra low cost, runs locally at bedside | Limited processing power | Single-patient bedside monitor |

---

## ⚠️ Important Notes for Deployment

### Camera Access
- **On the server**: The webcam must be connected to the server (USB camera on EC2 is not possible remotely)
- **Recommended approach**: Run the app on a **local machine** (bedside computer/Raspberry Pi) with a webcam, and use the network to access the dashboard remotely
- **IP Camera option**: Modify `vision_module.py` to accept RTSP streams from IP cameras instead of USB webcams

### HIPAA Compliance (For Real Hospital Use)
- Enable HTTPS (SSL/TLS encryption)
- Use AWS HIPAA-eligible services
- Encrypt patient session data at rest (S3 server-side encryption)
- Implement user authentication (add login system)
- Audit logging for all data access

### Performance Requirements
| Patients | Recommended Hardware |
|----------|---------------------|
| 1 patient | Raspberry Pi 4 (4GB) or any laptop |
| 1-3 patients | Desktop PC / t3.medium EC2 |
| 3-10 patients | t3.xlarge or g4dn.xlarge (GPU) |
| 10+ patients | Multi-instance with load balancer |

---

## 🔗 External Services Summary

| Service | Purpose | Cost | Required? |
|---------|---------|------|-----------|
| **Twilio** | SMS alerts to doctors/caregivers | Free trial ($15) → ~$0.0075/SMS after | Optional (but recommended) |
| **AWS EC2** | Server hosting | ~$30-50/month | For cloud deployment |
| **Let's Encrypt** | Free SSL certificates | Free | For HTTPS |
| **GitHub** | Code repository | Free | For version control |

---

## 📊 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    WEBCAM / IP CAMERA                        │
└─────────────────┬───────────────────────────────────────────┘
                  │ Video Frames (30 FPS)
                  ▼
┌─────────────────────────────────────────────────────────────┐
│              VISION MODULE (vision_module.py)                │
│  ┌──────────────────┐  ┌──────────────────────────────┐     │
│  │ MediaPipe         │  │ MediaPipe Pose               │     │
│  │ Face Mesh (468)   │  │ (33 body landmarks)          │     │
│  │ • EAR Detection   │  │ • Chest movement (breathing) │     │
│  │ • Mouth Open      │  │ • Body position              │     │
│  │ • Head Position   │  │ • Shoulder tracking           │     │
│  │ • Gaze Direction  │  │                              │     │
│  │ • Consciousness   │  │                              │     │
│  └──────────────────┘  └──────────────────────────────┘     │
└─────────────────┬───────────────────────────────────────────┘
                  │ Vision Data + Alerts
                  ▼
┌─────────────────────────────────────────────────────────────┐
│              SLEEP APNEA DETECTOR (sleep_apnea.py)          │
│  • Breathing rate calculation (BPM)                         │
│  • Apnea event detection (no breath >10s)                   │
│  • Hypopnea detection (reduced breath >5s)                  │
│  • AHI index calculation                                    │
│  • SpO₂ estimation                                          │
│  • Severity classification                                  │
└─────────────────┬───────────────────────────────────────────┘
                  │ Apnea Data
                  ▼
┌─────────────────────────────────────────────────────────────┐
│              FLASK APP SERVER (app.py)                       │
│  • Anxiety/Stress detection algorithm                       │
│  • Sleep disturbance detection                              │
│  • 10-second warmup scan period                             │
│  • Random patient name/room generation                      │
│  • REST API endpoints                                       │
│  • WebSocket real-time push (Socket.IO)                     │
│  • MJPEG video streaming                                    │
└──────┬──────────────────┬──────────────────┬────────────────┘
       │                  │                  │
       ▼                  ▼                  ▼
┌─────────────┐  ┌───────────────┐  ┌──────────────────┐
│ ALERT SYSTEM│  │ PATIENT       │  │ TWILIO SMS       │
│ alert_      │  │ TRACKER       │  │                  │
│ system.py   │  │ patient_      │  │ WARNING → SMS    │
│ • Cooldown  │  │ tracker.py    │  │ CRITICAL → SMS   │
│ • Severity  │  │ • Vitals log  │  │ EMERGENCY → SMS  │
│ • History   │  │ • Reports     │  │                  │
└─────────────┘  └───────────────┘  └──────────────────┘
       │                  │
       ▼                  ▼
┌─────────────────────────────────────────────────────────────┐
│              WEB DASHBOARDS (Browser)                        │
│  ┌─────────────────────┐  ┌──────────────────────────────┐  │
│  │ Patient Dashboard   │  │ Doctor Dashboard             │  │
│  │ (localhost:5173)     │  │ (localhost:5173/doctor)      │  │
│  │ • Live camera feed  │  │ • Session history table      │  │
│  │ • Real-time vitals  │  │ • Trending charts            │  │
│  │ • Alert toasts      │  │ • Consciousness breakdown    │  │
│  │ • Charts            │  │ • Doctor summary reports     │  │
│  └─────────────────────┘  └──────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔄 Detailed Project Workflow

### Phase 1 — Application Startup

```
User runs start.sh (or python app.py)
        │
        ▼
┌──────────────────────────────────────────────────┐
│ 1. Python virtual environment activated          │
│ 2. Dependencies installed from requirements.txt  │
│ 3. .env loaded (Twilio keys, port, settings)     │
│ 4. Flask app initialized on port 5173            │
│ 5. Socket.IO server attached (WebSocket layer)   │
│ 6. All AI modules imported:                      │
│    • VisionModule (MediaPipe Face Mesh + Pose)   │
│    • SleepApneaDetector (breathing analysis)      │
│    • AlertSystem (SMS delivery)                   │
│    • PatientTracker (vitals history)              │
│ 7. Browser opens → Patient Dashboard (index.html)│
└──────────────────────────────────────────────────┘
```

### Phase 2 — User Clicks "Start Monitoring"

```
Browser sends POST /api/start_monitoring
        │
        ▼
┌──────────────────────────────────────────────────┐
│ 1. Random patient name generated                 │
│    (e.g., "Ananya Sharma", Room 247)             │
│ 2. OpenCV opens webcam (cv2.VideoCapture(0))     │
│ 3. Monitor start time recorded (warmup clock)    │
│ 4. Background monitor loop thread starts         │
│ 5. Response sent → UI shows patient name + room  │
└──────────────────────────────────────────────────┘
```

### Phase 3 — Real-Time Video Processing Loop (Every Frame ≈ 33ms)

```
┌─── CAPTURE ───────────────────────────────────────────────┐
│ OpenCV grabs a frame from webcam (BGR, 640×480)           │
└───────────────────────────┬───────────────────────────────┘
                            ▼
┌─── AI DETECTION ──────────────────────────────────────────┐
│                                                           │
│  Frame → RGB conversion → MediaPipe processing            │
│                                                           │
│  ┌─ Face Mesh (468 landmarks) ──────────────────────┐     │
│  │ • Extract 6 points per eye → compute EAR          │     │
│  │ • EAR > 0.25 = AWAKE, < 0.20 = eyes closing      │     │
│  │ • Track consecutive closed frames → drowsy count  │     │
│  │ • Lip landmarks #13,#14 → mouth open/closed       │     │
│  │ • Nose tip #1 + eye Y-diff → head tilt angle      │     │
│  │ • Iris landmarks #469-477 → gaze direction        │     │
│  │ • Combine all → consciousness: AWAKE/DROWSY/UNCON │     │
│  └───────────────────────────────────────────────────┘     │
│                                                           │
│  ┌─ Pose Estimation (33 landmarks) ─────────────────┐     │
│  │ • Left shoulder #11 + right shoulder #12 Y-coords │     │
│  │ • Average Y → chest_movement buffer (last 90 pts) │     │
│  │ • Std deviation of buffer → breathing amplitude    │     │
│  │ • Peak detection in buffer → breathing intervals   │     │
│  │ • intervals → breathing rate BPM                   │     │
│  │ • Nose vs hips Y-distance → body position          │     │
│  │   (LYING_DOWN / SITTING / STANDING)                │     │
│  └───────────────────────────────────────────────────┘     │
│                                                           │
└───────────────────────────┬───────────────────────────────┘
                            ▼
┌─── APNEA ANALYSIS ───────────────────────────────────────┐
│ SleepApneaDetector receives chest_movement data           │
│                                                           │
│ • If std dev < 0.002 for >10 sec → APNEA EVENT           │
│ • If std dev < 0.005 for >5 sec → HYPOPNEA EVENT         │
│ • Count events / hours → AHI index                        │
│ • AHI < 5: Normal | 5-14: Mild | 15-29: Moderate | 30+: Severe│
│                                                           │
│ • SpO₂ simulation:                                        │
│   - Normal breathing → SpO₂ drifts toward 98%            │
│   - Apnea event → SpO₂ drops (−0.15/frame)               │
│   - Recovery → SpO₂ rises (+0.1/frame)                    │
└───────────────────────────┬───────────────────────────────┘
                            ▼
┌─── ALERT EVALUATION (_check_vitals_alerts) ───────────────┐
│                                                           │
│ ❶ WARMUP CHECK: if < 10 sec since start → skip all alerts│
│                                                           │
│ ❷ SpO₂ ALERTS:                                           │
│   • < 94% → WARNING (SPO2_LOW)                            │
│   • < 90% → CRITICAL (SPO2_CRITICAL)                      │
│   • < 85% → EMERGENCY (SPO2_EMERGENCY)                    │
│                                                           │
│ ❸ BREATHING RATE:                                         │
│   • > 25 BPM → CRITICAL (tachypnea)                       │
│   • < 8 BPM → CRITICAL (bradypnea)                        │
│                                                           │
│ ❹ APNEA SEVERITY ESCALATION:                              │
│   • MILD (AHI 5-14) → WARNING                             │
│   • MODERATE (AHI 15-29) → CRITICAL                       │
│   • SEVERE (AHI 30+) → EMERGENCY                          │
│                                                           │
│ ❺ ANXIETY / STRESS SCORING:                               │
│   score = 0                                               │
│   + Rapid breathing (>22 BPM for 90+ frames) → +2         │
│   + Position changes (≥3 in 2 min) → +1, (≥5) → +2       │
│   + Drowsy + fast breathing → +1                           │
│   + Head tilted / face down → +1                           │
│   + SpO₂ < 95% → +1                                       │
│   Result: ≥2 MILD, ≥3 MODERATE, ≥5 SEVERE                 │
│                                                           │
│ ❻ SLEEP DISTURBANCE:                                      │
│   (Only when patient sleeping: eyes closed + lying down)   │
│   score = 0                                               │
│   + Active apnea → +3                                      │
│   + SpO₂ < 94% → +2                                       │
│   + Breathing rate abnormal → +1                           │
│   + Restless (position changes) → +1                       │
│   + Mouth open → +1                                        │
│   Result: ≥4 CRITICAL, ≥2 WARNING                          │
│                                                           │
└───────────────────────────┬───────────────────────────────┘
                            ▼
┌─── ALERT DISPATCH ────────────────────────────────────────┐
│ For each triggered alert:                                 │
│ 1. Check cooldown (no duplicate within 60 sec)            │
│ 2. Log to alert history                                   │
│ 3. If severity ≥ WARNING → Twilio sends SMS               │
│    Message: "⚠️ Ananya Sharma (Room 247) — APNEA ..."    │
│ 4. Alert data pushed to frontend via Socket.IO            │
└───────────────────────────┬───────────────────────────────┘
                            ▼
┌─── DATA BROADCAST ────────────────────────────────────────┐
│ Socket.IO emits "vitals_update" event to all browsers:    │
│ {                                                         │
│   ear: 0.28, breathing_rate: 16, spo2: 97.5,             │
│   consciousness: "AWAKE", body_position: "LYING_DOWN",    │
│   apnea_status: "Normal", ahi: 2.3,                       │
│   stress_level: "LOW", sleep_disturbance: false,           │
│   patient_name: "Ananya Sharma", room: "Room 247",        │
│   alerts: [...], timestamp: "2026-02-22T14:30:00"          │
│ }                                                         │
└───────────────────────────┬───────────────────────────────┘
                            ▼
┌─── FRONTEND UPDATE ───────────────────────────────────────┐
│ main.js receives vitals_update:                           │
│ • Update EAR gauge + consciousness badge                  │
│ • Update breathing rate number + chart line               │
│ • Update SpO₂ number + chart line                         │
│ • Update apnea status card (Normal/Mild/Severe)           │
│ • Update stress/anxiety card + color coding               │
│ • Show alert toast notifications (top-right)              │
│ • MJPEG <img> tag auto-refreshes annotated camera feed    │
└───────────────────────────────────────────────────────────┘
```

### Phase 4 — Doctor Dashboard (Parallel)

```
Doctor opens /doctor in browser
        │
        ▼
┌──────────────────────────────────────────────────┐
│ 1. Fetches session history (GET /api/sessions)   │
│ 2. Fetches live vitals via Socket.IO             │
│ 3. Displays:                                     │
│    • Active patient sessions table               │
│    • Consciousness state breakdown (pie/bar)     │
│    • Breathing & SpO₂ trend charts               │
│    • Alert history log                           │
│    • Doctor can generate summary report          │
│ 4. Real-time: updates as new data arrives        │
└──────────────────────────────────────────────────┘
```

### Phase 5 — Monitoring Stops

```
User clicks "Stop Monitoring" (or closes browser)
        │
        ▼
┌──────────────────────────────────────────────────┐
│ 1. POST /api/stop_monitoring                     │
│ 2. Monitor loop thread terminates                │
│ 3. Camera released (cap.release())               │
│ 4. Session data saved to patient_sessions.json   │
│ 5. Anxiety state counters reset                  │
│ 6. Final session summary available on /doctor    │
└──────────────────────────────────────────────────┘
```

---

## 🧠 Why We Chose Each Technology — Justification

### Core Language: Python

| Aspect | Justification |
|--------|---------------|
| **Why Python?** | The entire AI/ML ecosystem (MediaPipe, OpenCV, NumPy, SciPy) is Python-first. No other language has comparable library support for real-time computer vision. |
| **Why not JavaScript/Node.js?** | Node lacks mature computer vision libraries. MediaPipe's full API is only available in Python and C++. Python is significantly faster for numerical computation with NumPy. |
| **Why not C++?** | While faster, C++ development is 3-5× slower. Python gives the same real-time performance for webcam processing (30 FPS) since MediaPipe internally runs C++ through Python bindings. |

### Web Framework: Flask 3.0

| Aspect | Justification |
|--------|---------------|
| **Why Flask?** | Lightweight and minimal — we only need 5-6 routes + WebSocket. Flask doesn't force patterns we don't need (like Django's ORM, admin panel, template engine). |
| **Why not Django?** | Django is overkill for this project. We don't need a database ORM, admin panel, or Django's heavy middleware stack. Our data is stored in a simple JSON file. |
| **Why not FastAPI?** | FastAPI is async-native but WebSocket support with Socket.IO is more mature in Flask-SocketIO. Flask also has simpler MJPEG streaming (generator-based `Response`). |
| **Why not Express.js (Node)?** | Our AI processing is Python-based. Using Node would require IPC (inter-process communication) between Node and Python, adding latency and complexity. Keeping everything Python avoids this overhead. |

### Real-Time Communication: Flask-SocketIO + Socket.IO

| Aspect | Justification |
|--------|---------------|
| **Why WebSockets?** | Vitals must update every ~500ms in the browser. HTTP polling would create 2× the requests, increased latency, and wasted bandwidth. WebSocket gives a persistent, bidirectional connection. |
| **Why Socket.IO (not raw WebSocket)?** | Socket.IO adds automatic reconnection, fallback to long-polling if WebSocket fails, event-based messaging (`emit("vitals_update")`), and room support. These are critical for a medical monitoring dashboard that must never silently disconnect. |
| **Why Gevent?** | Flask's default server (Werkzeug) is single-threaded and cannot handle concurrent WebSocket connections. Gevent provides cooperative concurrency (greenlets) that handles hundreds of connections on a single process, perfect for real-time streaming. |

### AI / Computer Vision: MediaPipe 0.10.9

| Aspect | Justification |
|--------|---------------|
| **Why MediaPipe?** | Google's production-grade, pre-trained models that run in real-time on CPU (no GPU required). Face Mesh gives 468 3D landmarks, Pose gives 33 body landmarks — sufficient for all our detection needs. |
| **Why not a custom ML model?** | Training a custom model requires thousands of labeled patient images, weeks of training, and GPU infrastructure. MediaPipe works out-of-the-box with >95% accuracy for facial landmarks. |
| **Why not YOLO or OpenPose?** | YOLO is for object detection (bounding boxes), not fine-grained facial landmarks. OpenPose is slower and requires GPU for real-time performance. MediaPipe runs at 30+ FPS on a Raspberry Pi. |
| **Why not Dlib?** | Dlib's face landmark model only gives 68 points (vs. MediaPipe's 468). It lacks iris tracking, 3D depth, and body pose estimation. It's also slower on modern hardware. |
| **Why Face Mesh specifically?** | 468 landmarks give us: precise eye contours (EAR calculation), mouth opening measurement, nose tip for head position, iris center for gaze — all essential for consciousness and sleep monitoring. |
| **Why Pose Estimation?** | Shoulder tracking enables non-contact breathing rate measurement. Without Pose, we'd need external sensors (chest bands, pulse oximeters) attached to the patient. |

### Image Processing: OpenCV 4.9

| Aspect | Justification |
|--------|---------------|
| **Why OpenCV?** | Industry standard for camera capture, frame manipulation, color conversion (BGR→RGB for MediaPipe), and JPEG encoding for MJPEG streaming. No viable alternative exists. |
| **Why headless version?** | `opencv-python-headless` excludes Qt/GTK GUI dependencies (saves ~200 MB). Since we display frames in the browser (not a desktop window), GUI support is unnecessary. Headless also avoids dependency conflicts on servers. |

### Numerical Computing: NumPy + SciPy

| Aspect | Justification |
|--------|---------------|
| **Why NumPy?** | Landmark coordinates from MediaPipe are processed as NumPy arrays. Distance calculations (EAR formula), standard deviations (breathing analysis), and rolling buffers all rely on NumPy's vectorized math — 100× faster than pure Python loops. |
| **Why SciPy?** | SciPy's `signal` module provides peak detection (`find_peaks`) for identifying breath cycles from chest movement data. Writing this from scratch would be error-prone and slower. |

### Data Analysis: Pandas

| Aspect | Justification |
|--------|---------------|
| **Why Pandas?** | Patient vitals history (timestamped readings) is naturally tabular. Pandas simplifies time-series operations: rolling averages, session aggregation, report generation. The `PatientTracker` module uses it for doctor summary reports. |
| **Why not just dictionaries / lists?** | For tracking hundreds of vitals readings per session with timestamp-based queries, Pandas DataFrames are dramatically more efficient and readable than manual list operations. |

### SMS Alerts: Twilio

| Aspect | Justification |
|--------|---------------|
| **Why Twilio?** | Most reliable SMS API with global reach (190+ countries). Simple Python SDK: `client.messages.create(to=..., body=...)` — 3 lines of code. Free trial includes $15 credits (~200+ SMS). |
| **Why not email alerts?** | Critical medical alerts (apnea, SpO₂ emergency) require **immediate** attention. SMS has a >95% open rate within 3 minutes. Email has ~20% open rate, often with hours of delay. |
| **Why not push notifications?** | Push notifications require a mobile app, app store listing, and push token management. SMS works on every phone instantly — no app install needed. |
| **Why not just dashboard alerts?** | Doctors and caregivers won't always be staring at the dashboard. SMS reaches them wherever they are — during rounds, at home, or on another floor. |

### Frontend CSS: Tailwind CSS (CDN)

| Aspect | Justification |
|--------|---------------|
| **Why Tailwind?** | Utility-first classes (`bg-blue-500 text-white p-4 rounded-lg`) enable building hospital-themed responsive dashboards without writing custom CSS files. Rapid development with consistent styling. |
| **Why CDN (not npm build)?** | This project has no frontend build step (no Webpack/Vite). CDN delivery means zero frontend tooling complexity — just include a `<script>` tag. Perfect for a Python-centric project. |
| **Why not Bootstrap?** | Bootstrap's pre-built components (navbar, cards) impose design patterns. Tailwind gives full control over every pixel, critical for creating information-dense medical dashboards with custom layouts. |
| **Why not plain CSS?** | Writing custom CSS for a responsive dashboard with dozens of cards, charts, and alert toasts would take 3-4× longer. Tailwind's utility classes are self-documenting and maintainable. |

### Charts: Chart.js 4.4

| Aspect | Justification |
|--------|---------------|
| **Why Chart.js?** | Lightweight (~60KB), zero dependencies, canvas-based rendering. Creates smooth real-time line charts for breathing rate and SpO₂ trends with minimal configuration. |
| **Why not D3.js?** | D3 is far more powerful but requires writing 50-100 lines for a simple line chart. Chart.js does it in 10 lines. We don't need D3's data-driven DOM manipulation. |
| **Why not Plotly?** | Plotly adds ~3MB to page load and is built for static/interactive exploration charts. Our charts update every 500ms — Chart.js's canvas rendering handles this smoothly; Plotly's SVG updates would lag. |

### Data Storage: JSON File (patient_sessions.json)

| Aspect | Justification |
|--------|---------------|
| **Why a JSON file?** | For a single-patient monitoring system, a JSON file is perfectly adequate. Zero setup, no database server to manage, human-readable, and easily portable. |
| **Why not PostgreSQL / MySQL?** | Overkill for this use case. Database servers require installation, configuration, connection management, and migrations. The data volume (~1KB per session) doesn't justify this. |
| **Why not SQLite?** | SQLite would be the next step if scaling beyond a few patients. For a hackathon/prototype, JSON avoids the ORM/schema complexity while being trivially debuggable. |
| **Upgrade path** | For production: migrate to PostgreSQL on AWS RDS. The `PatientTracker` module's API would remain identical — only the storage backend changes. |

### Server Runtime: Gevent + Gevent-WebSocket

| Aspect | Justification |
|--------|---------------|
| **Why Gevent?** | Gevent patches Python's blocking I/O to use cooperative coroutines (greenlets). This lets a single process handle: (1) video capture loop, (2) WebSocket connections to multiple browsers, (3) MJPEG streaming, and (4) Twilio API calls — all concurrently without threading bugs. |
| **Why not asyncio (native Python)?** | Flask is synchronous. Migrating to async would require rewriting the entire app for ASGI (using Quart or Starlette). Gevent provides concurrency as a drop-in monkey-patch. |
| **Why not multi-threading?** | Python's GIL limits true parallelism. Gevent's greenlets avoid GIL contention while being more memory-efficient than OS threads. For I/O-bound work (network + camera), gevent outperforms threading. |

### Environment Management: python-dotenv

| Aspect | Justification |
|--------|---------------|
| **Why .env files?** | Twilio API keys, phone numbers, and debug flags must stay out of source code. `.env` files are the industry standard for local development. The `.gitignore` excludes `.env` to prevent secret leaks. |
| **Why not OS environment variables directly?** | Setting OS env vars requires shell configuration per user/machine. `.env` files are portable — clone the repo, create `.env`, and it works. |

---

## 🔁 Complete Data Flow Summary

```
WEBCAM (30 FPS)
    │
    │ Raw BGR Frame (640×480)
    ▼
OpenCV (cv2.VideoCapture)
    │
    │ BGR → RGB conversion
    ▼
MediaPipe Face Mesh ──────────────────────────────────┐
    │                                                  │
    │ 468 facial landmarks                            │
    │ • EAR (eye aspect ratio)                         │
    │ • Mouth open/closed                              │
    │ • Head position & tilt                           │
    │ • Gaze direction                                 │
    │ • Consciousness level                            │
    │                                                  │
MediaPipe Pose ────────────────────────────────────────┤
    │                                                  │
    │ 33 body landmarks                                │
    │ • Chest Y movement → breathing buffer            │
    │ • Shoulder positions → posture                    │
    │ • Body position (lying/sitting/standing)          │
    │                                                  │
    ▼                                                  │
SleepApneaDetector ◄──────────────────────────────────┘
    │
    │ • Breathing rate (BPM)
    │ • Apnea events (no breath >10s)
    │ • Hypopnea events (reduced >5s)
    │ • AHI index & severity
    │ • SpO₂ estimation
    ▼
Flask App (_check_vitals_alerts)
    │
    │ • SpO₂ threshold checks
    │ • Breathing rate validation
    │ • Apnea severity escalation
    │ • Anxiety/stress scoring
    │ • Sleep disturbance detection
    │ • 10-sec warmup guard
    ▼
┌─────────────────────────────────────────┐
│           OUTPUTS (parallel)             │
│                                          │
│  ┌─ Socket.IO ─────────────────────┐    │
│  │ Real-time vitals → Browser      │    │
│  │ (every 500ms)                   │    │
│  └─────────────────────────────────┘    │
│                                          │
│  ┌─ MJPEG Stream ──────────────────┐    │
│  │ Annotated camera feed → <img>    │    │
│  │ (continuous)                     │    │
│  └─────────────────────────────────┘    │
│                                          │
│  ┌─ Twilio SMS ────────────────────┐    │
│  │ Alert messages → Doctor phone    │    │
│  │ (on WARNING/CRITICAL/EMERGENCY)  │    │
│  └─────────────────────────────────┘    │
│                                          │
│  ┌─ JSON File ─────────────────────┐    │
│  │ Session log → patient_sessions   │    │
│  │ (persistent storage)             │    │
│  └─────────────────────────────────┘    │
└─────────────────────────────────────────┘
```

---

## 📋 Quick Reference: What Detects What

| Health Metric | AI Model Used | Key Landmarks / Signals | Output |
|---------------|--------------|------------------------|--------|
| Eye closure (drowsiness) | MediaPipe Face Mesh | Eye contour (6 pts/eye) → EAR formula | EAR value (0.0–0.4) |
| Consciousness level | Face Mesh + Pose | EAR + head tilt + gaze + position | AWAKE / DROWSY / UNCONSCIOUS |
| Mouth breathing | Face Mesh | Upper lip #13, lower lip #14 gap | Open / Closed |
| Head position | Face Mesh | Nose tip #1, eye Y-coordinates | Normal / Tilted / Face Down |
| Breathing rate | MediaPipe Pose | Shoulder #11, #12 Y-oscillation | BPM (breaths per minute) |
| Body position | Pose | Nose + shoulders + hips Y-distance | Lying / Sitting / Standing |
| Apnea events | Pose + Custom algo | Chest still > 10 sec | Apnea detected / Normal |
| SpO₂ level | Custom simulation | Based on breathing pattern | 85%–99% |
| AHI index | Custom algo | (Apnea + Hypopnea) / hours | 0–100+ |
| Anxiety / Stress | Custom scoring | Breathing + position + SpO₂ | LOW / MILD / MODERATE / SEVERE |
| Sleep quality | Custom scoring | Apnea + SpO₂ + breathing + movement | Normal / Disturbed |

---

*Document generated: February 22, 2026*
*AI Patient Vision System v1.0*
