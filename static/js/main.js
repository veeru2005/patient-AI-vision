// static/js/main.js — Frontend logic for AI Patient Vision Dashboard
// ═══════════════════════════════════════════════════════════════

const socket = io();
let isMonitoring = false;

// ── Chart instances ─────────────────────────────────────────
let breathingChart, spo2Chart;
const brData  = { labels: [], data: [] };
const spData  = { labels: [], data: [] };

function initCharts() {
    const common = {
        responsive: true,
        animation: { duration: 0 },
        scales: {
            x: { display: false },
            y: { beginAtZero: false }
        },
        plugins: { legend: { display: false } }
    };

    breathingChart = new Chart(document.getElementById('breathingChart'), {
        type: 'line',
        data: {
            labels: brData.labels,
            datasets: [{
                data: brData.data,
                borderColor: '#3AAFA9',
                backgroundColor: 'rgba(58,175,169,0.1)',
                fill: true, tension: 0.4, pointRadius: 0, borderWidth: 2,
            }]
        },
        options: { ...common, scales: { ...common.scales, y: { min: 0, max: 30, title: { display: true, text: 'BPM' } } } }
    });

    spo2Chart = new Chart(document.getElementById('spo2Chart'), {
        type: 'line',
        data: {
            labels: spData.labels,
            datasets: [{
                data: spData.data,
                borderColor: '#457B9D',
                backgroundColor: 'rgba(69,123,157,0.1)',
                fill: true, tension: 0.4, pointRadius: 0, borderWidth: 2,
            }]
        },
        options: { ...common, scales: { ...common.scales, y: { min: 85, max: 100, title: { display: true, text: '%' } } } }
    });
}

// ── Socket events ───────────────────────────────────────────
socket.on('connect', () => {
    document.getElementById('connectionStatus').innerHTML =
        '<span class="w-2 h-2 rounded-full bg-hospital-green pulse-dot"></span> Connected';
    document.getElementById('connectionStatus').className =
        'flex items-center gap-2 px-3 py-1.5 rounded-full bg-hospital-green-light text-hospital-green text-sm font-medium';
});

socket.on('disconnect', () => {
    document.getElementById('connectionStatus').innerHTML =
        '<span class="w-2 h-2 rounded-full bg-hospital-red"></span> Disconnected';
    document.getElementById('connectionStatus').className =
        'flex items-center gap-2 px-3 py-1.5 rounded-full bg-hospital-red-light text-hospital-red text-sm font-medium';
});

socket.on('status', (data) => {
    isMonitoring = data.monitoring_active;
    updateButtons();
    if (isMonitoring) {
        // Reload patient info to show the new random patient
        loadPatientInfo();
        startVideoFeed();
    }
});

socket.on('vitals', (data) => {
    updateVitals(data);
});

socket.on('alert', (data) => {
    showToast(data);
    loadAlerts();
});

// ── Update UI ───────────────────────────────────────────────
function updateVitals(d) {
    // EAR
    const ear = d.ear || 0;
    document.getElementById('earValue').textContent = ear.toFixed(2);
    const earPct = Math.min(ear / 0.35 * 100, 100);
    document.getElementById('earBar').style.width = earPct + '%';
    const earCard = document.getElementById('earCard');
    const earStatus = document.getElementById('earStatus');
    if (ear < 0.2) {
        earCard.classList.add('border-hospital-red', 'card-glow-critical');
        earCard.classList.remove('border-hospital-light');
        earStatus.textContent = 'Eyes Closed';
        earStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-red-light text-hospital-red font-medium';
        document.getElementById('earBar').className = 'bg-hospital-red rounded-full h-2 transition-all';
    } else {
        earCard.classList.remove('border-hospital-red', 'card-glow-critical');
        earCard.classList.add('border-hospital-light');
        earStatus.textContent = 'Normal';
        earStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-green-light text-hospital-green font-medium';
        document.getElementById('earBar').className = 'bg-hospital-green rounded-full h-2 transition-all';
    }

    // Breathing
    const br = d.breathing_rate || 0;
    document.getElementById('brValue').textContent = br;
    const brStatus = document.getElementById('brStatus');
    const brCard = document.getElementById('brCard');
    if (br > 0 && br < 10) {
        brStatus.textContent = 'Low'; brStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-orange-light text-orange-600 font-medium';
        brCard.classList.add('card-glow-warning');
    } else if (br > 25) {
        brStatus.textContent = 'High'; brStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-red-light text-hospital-red font-medium';
    } else {
        brStatus.textContent = 'Normal'; brStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-green-light text-hospital-green font-medium';
        brCard.classList.remove('card-glow-warning');
    }

    // SpO2
    const spo2 = d.spo2 || 98;
    document.getElementById('spo2Value').textContent = spo2;
    document.getElementById('spo2Bar').style.width = spo2 + '%';
    const spo2Status = document.getElementById('spo2Status');
    const spo2Card = document.getElementById('spo2Card');
    if (spo2 < 90) {
        spo2Status.textContent = 'Critical'; spo2Status.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-red-light text-hospital-red font-medium';
        spo2Card.classList.add('card-glow-critical');
        document.getElementById('spo2Bar').className = 'bg-hospital-red rounded-full h-2 transition-all';
    } else if (spo2 < 95) {
        spo2Status.textContent = 'Low'; spo2Status.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-orange-light text-orange-600 font-medium';
        spo2Card.classList.remove('card-glow-critical');
        document.getElementById('spo2Bar').className = 'bg-hospital-orange rounded-full h-2 transition-all';
    } else {
        spo2Status.textContent = 'Normal'; spo2Status.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-green-light text-hospital-green font-medium';
        spo2Card.classList.remove('card-glow-critical');
        document.getElementById('spo2Bar').className = 'bg-hospital-teal rounded-full h-2 transition-all';
    }

    // Consciousness
    const cons = (d.consciousness || 'AWAKE').toUpperCase();
    const consEl = document.getElementById('consValue');
    const consCard = document.getElementById('consCard');
    consEl.textContent = cons;
    if (cons === 'UNCONSCIOUS') {
        consEl.className = 'text-2xl font-bold text-hospital-red';
        consCard.classList.add('card-glow-critical', 'border-hospital-red');
    } else if (cons === 'DROWSY') {
        consEl.className = 'text-2xl font-bold text-orange-600';
        consCard.classList.add('card-glow-warning');
        consCard.classList.remove('card-glow-critical', 'border-hospital-red');
    } else {
        consEl.className = 'text-2xl font-bold text-hospital-green';
        consCard.classList.remove('card-glow-critical', 'card-glow-warning', 'border-hospital-red');
    }
    document.getElementById('headPos').textContent = d.head_position || 'NORMAL';
    document.getElementById('gazeDir').textContent = d.gaze || 'CENTER';

    // Apnea
    const apStatus = (d.apnea_status || 'NORMAL').toUpperCase();
    const apEl = document.getElementById('apneaStatus');
    const apCard = document.getElementById('apneaCard');
    apEl.textContent = apStatus;
    if (apStatus === 'APNEA_DETECTED') {
        apEl.className = 'text-2xl font-bold text-hospital-red';
        apCard.classList.add('card-glow-critical', 'border-hospital-red');
    } else if (apStatus === 'HYPOPNEA') {
        apEl.className = 'text-2xl font-bold text-orange-600';
        apCard.classList.add('card-glow-warning');
        apCard.classList.remove('card-glow-critical', 'border-hospital-red');
    } else {
        apEl.className = 'text-2xl font-bold text-hospital-green';
        apCard.classList.remove('card-glow-critical', 'card-glow-warning', 'border-hospital-red');
    }
    document.getElementById('apneaCount').textContent = d.apnea_count || 0;
    document.getElementById('hypopneaCount').textContent = d.hypopnea_count || 0;
    document.getElementById('timeSinceBreath').textContent = (d.time_since_breath || 0) + 's';

    const ahiBadge = document.getElementById('ahiBadge');
    ahiBadge.textContent = 'AHI: ' + (d.ahi || 0);
    const sev = (d.severity || 'NORMAL').toUpperCase();
    document.getElementById('severityLevel').textContent = sev;
    if (sev === 'SEVERE') {
        ahiBadge.className = 'text-xs px-2 py-0.5 rounded-full font-medium bg-hospital-red-light text-hospital-red';
        document.getElementById('severityLevel').className = 'text-hospital-red font-bold';
    } else if (sev === 'MODERATE') {
        ahiBadge.className = 'text-xs px-2 py-0.5 rounded-full font-medium bg-hospital-orange-light text-orange-600';
        document.getElementById('severityLevel').className = 'text-orange-600 font-bold';
    } else if (sev === 'MILD') {
        ahiBadge.className = 'text-xs px-2 py-0.5 rounded-full font-medium bg-yellow-50 text-yellow-600';
        document.getElementById('severityLevel').className = 'text-yellow-600 font-bold';
    } else {
        ahiBadge.className = 'text-xs px-2 py-0.5 rounded-full font-medium bg-hospital-green-light text-hospital-green';
        document.getElementById('severityLevel').className = 'text-hospital-green font-bold';
    }

    // Stress / Anxiety
    const stress = (d.stress_level || 'NORMAL').toUpperCase();
    const stressEl = document.getElementById('stressValue');
    const stressStatus = document.getElementById('stressStatus');
    const stressCard = document.getElementById('stressCard');
    stressEl.textContent = stress;
    if (stress === 'SEVERE') {
        stressEl.className = 'text-2xl font-bold text-hospital-red';
        stressStatus.textContent = 'Severe';
        stressStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-red-light text-hospital-red font-medium';
        stressCard.classList.add('card-glow-critical', 'border-hospital-red');
        stressCard.classList.remove('border-hospital-light');
    } else if (stress === 'MODERATE') {
        stressEl.className = 'text-2xl font-bold text-orange-600';
        stressStatus.textContent = 'Moderate';
        stressStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-orange-light text-orange-600 font-medium';
        stressCard.classList.add('card-glow-warning');
        stressCard.classList.remove('card-glow-critical', 'border-hospital-red');
    } else if (stress === 'MILD') {
        stressEl.className = 'text-2xl font-bold text-yellow-600';
        stressStatus.textContent = 'Mild';
        stressStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-yellow-50 text-yellow-600 font-medium';
        stressCard.classList.remove('card-glow-critical', 'card-glow-warning', 'border-hospital-red');
    } else {
        stressEl.className = 'text-2xl font-bold text-hospital-green';
        stressStatus.textContent = 'Normal';
        stressStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-hospital-green-light text-hospital-green font-medium';
        stressCard.classList.remove('card-glow-critical', 'card-glow-warning', 'border-hospital-red');
    }

    // Update patient name/room from vitals data
    if (d.patient_name) {
        document.getElementById('patientNameBar').textContent = d.patient_name;
    }
    if (d.patient_room) {
        document.getElementById('patientRoomBar').textContent = d.patient_room;
    }

    // Feed overlay
    const overlay = document.getElementById('feedOverlay');
    const overlayStatus = document.getElementById('overlayStatus');
    overlay.classList.remove('hidden');
    overlayStatus.textContent = cons + ' · ' + apStatus;
    if (cons === 'UNCONSCIOUS' || apStatus === 'APNEA_DETECTED') {
        overlayStatus.className = 'px-2 py-0.5 rounded-full bg-red-500/80 font-medium text-white text-xs';
    } else if (cons === 'DROWSY' || apStatus === 'HYPOPNEA') {
        overlayStatus.className = 'px-2 py-0.5 rounded-full bg-orange-500/80 font-medium text-white text-xs';
    } else {
        overlayStatus.className = 'px-2 py-0.5 rounded-full bg-green-500/80 font-medium text-white text-xs';
    }
    document.getElementById('overlayTime').textContent = d.timestamp || '';

    // Status bar
    document.getElementById('monitorStatus').textContent = '▶ Monitoring';
    document.getElementById('monitorStatus').className = 'font-medium text-hospital-green';
    document.getElementById('frameCount').textContent = 'Frame: ' + (d.frame || 0);

    // Charts
    const now = d.timestamp || new Date().toLocaleTimeString();
    brData.labels.push(now);
    brData.data.push(br);
    if (brData.labels.length > 150) { brData.labels.shift(); brData.data.shift(); }
    breathingChart.update();

    spData.labels.push(now);
    spData.data.push(spo2);
    if (spData.labels.length > 150) { spData.labels.shift(); spData.data.shift(); }
    spo2Chart.update();
}

// ── Toast notifications ─────────────────────────────────────
const activeToasts = {}; // track one toast per alert type

function showToast(alert) {
    const container = document.getElementById('toastContainer');
    const toastKey = alert.type;
    const duration = (alert.severity === 'CRITICAL' || alert.severity === 'EMERGENCY') ? 5000 : 3000;

    const bgMap = {
        'CRITICAL':  'from-red-600 to-red-700',
        'EMERGENCY': 'from-red-700 to-red-800',
        'WARNING':   'from-orange-500 to-orange-600',
        'INFO':      'from-hospital-blue to-blue-700',
    };
    const iconMap = {
        'CRITICAL': '🚨', 'EMERGENCY': '🆘', 'WARNING': '⚠️', 'INFO': 'ℹ️'
    };

    // Remove existing toast of same type
    if (activeToasts[toastKey]) {
        activeToasts[toastKey].remove();
        delete activeToasts[toastKey];
    }

    const div = document.createElement('div');
    div.className = `alert-slide bg-gradient-to-r ${bgMap[alert.severity] || bgMap.INFO} text-white rounded-2xl shadow-2xl overflow-hidden`;
    div.style.cssText = 'min-width:320px; max-width:380px;';
    div.innerHTML = `
        <div class="px-4 pt-3 pb-2">
            <div class="flex items-start justify-between gap-2">
                <div class="flex items-center gap-2">
                    <span class="text-lg leading-none">${iconMap[alert.severity] || 'ℹ️'}</span>
                    <div>
                        <div class="font-bold text-sm tracking-wide">${alert.severity}: ${alert.type.replace(/_/g,' ')}</div>
                        <div class="text-xs mt-0.5 opacity-90 leading-snug">${alert.message}</div>
                    </div>
                </div>
                <button onclick="dismissToast('${toastKey}')" class="flex-shrink-0 opacity-60 hover:opacity-100 transition text-white text-lg leading-none mt-0.5">&times;</button>
            </div>
            <div class="text-xs mt-2 opacity-60">${alert.time}</div>
        </div>
        <div class="toast-bar h-1 bg-white/30 origin-left" id="toast-bar-${toastKey.replace(/[^a-z0-9]/gi,'_')}"></div>
    `;

    container.prepend(div);
    activeToasts[toastKey] = div;

    // Animate progress bar shrinking
    const bar = div.querySelector('.toast-bar');
    bar.style.transition = `transform ${duration}ms linear`;
    requestAnimationFrame(() => requestAnimationFrame(() => {
        bar.style.transform = 'scaleX(0)';
    }));

    // Auto dismiss
    const timer = setTimeout(() => dismissToast(toastKey), duration);
    div.__timer = timer;

    // Play alert sound for critical
    if (alert.severity === 'CRITICAL' || alert.severity === 'EMERGENCY') {
        playAlertSound();
    }
}

function dismissToast(key) {
    const div = activeToasts[key];
    if (!div) return;
    clearTimeout(div.__timer);
    div.style.transition = 'transform 0.3s ease, opacity 0.3s ease';
    div.style.transform = 'translateX(110%)';
    div.style.opacity = '0';
    setTimeout(() => { if (div.parentNode) div.remove(); }, 320);
    delete activeToasts[key];
}

function playAlertSound() {
    try {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.frequency.setValueAtTime(800, ctx.currentTime);
        gain.gain.setValueAtTime(0.3, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.5);
        osc.start(ctx.currentTime);
        osc.stop(ctx.currentTime + 0.5);
    } catch(e) {}
}

// ── Control functions ───────────────────────────────────────
function startMonitoring() {
    fetch('/api/start', { method: 'POST' })
        .then(r => r.json())
        .then(data => {
            isMonitoring = true;
            updateButtons();
            // Show the random patient name/room immediately
            if (data.patient) {
                document.getElementById('patientNameBar').textContent = data.patient;
            }
            if (data.room) {
                document.getElementById('patientRoomBar').textContent = data.room;
            }
            // Load full patient info
            loadPatientInfo();
            startVideoFeed();
        });
}

function stopMonitoring() {
    fetch('/api/stop', { method: 'POST' })
        .then(r => r.json())
        .then(() => {
            isMonitoring = false;
            updateButtons();
            stopVideoFeed();
            resetUI();
        });
}

function resetSystem() {
    if (!confirm('Reset all monitoring data?')) return;
    fetch('/api/reset', { method: 'POST' }).then(() => {
        location.reload();
    });
}

function testSMS() {
    fetch('/api/twilio/test', { method: 'POST' })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                showToast({ severity: 'INFO', type: 'SMS Test', message: 'Test SMS sent successfully!', time: new Date().toLocaleTimeString() });
            } else {
                showToast({ severity: 'WARNING', type: 'SMS Test', message: data.error || 'Failed to send SMS', time: new Date().toLocaleTimeString() });
            }
        });
}

function updateButtons() {
    const start = document.getElementById('btnStart');
    const stop = document.getElementById('btnStop');
    if (isMonitoring) {
        start.disabled = true; start.classList.add('opacity-50', 'cursor-not-allowed');
        stop.disabled = false; stop.classList.remove('opacity-50', 'cursor-not-allowed');
    } else {
        start.disabled = false; start.classList.remove('opacity-50', 'cursor-not-allowed');
        stop.disabled = true; stop.classList.add('opacity-50', 'cursor-not-allowed');
    }
}

function startVideoFeed() {
    const feed = document.getElementById('videoFeed');
    const placeholder = document.getElementById('videoPlaceholder');
    feed.src = '/video_feed_poll?' + Date.now();
    feed.classList.remove('hidden');
    placeholder.classList.add('hidden');
    document.getElementById('liveDot').classList.add('bg-hospital-red');
}

function stopVideoFeed() {
    const feed = document.getElementById('videoFeed');
    const placeholder = document.getElementById('videoPlaceholder');
    feed.src = '';
    feed.classList.add('hidden');
    placeholder.classList.remove('hidden');
    document.getElementById('monitorStatus').textContent = '⏸ Stopped';
    document.getElementById('monitorStatus').className = 'font-medium text-gray-400';
    document.getElementById('liveDot').classList.remove('bg-hospital-red');
}

function resetUI() {
    // ── Reset EAR card ──
    document.getElementById('earValue').textContent = '0.00';
    document.getElementById('earBar').style.width = '0%';
    document.getElementById('earBar').className = 'bg-hospital-green rounded-full h-2 transition-all';
    const earCard = document.getElementById('earCard');
    earCard.classList.remove('border-hospital-red', 'card-glow-critical');
    earCard.classList.add('border-hospital-light');
    const earStatus = document.getElementById('earStatus');
    earStatus.textContent = '--';
    earStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-400 font-medium';

    // ── Reset Breathing Rate card ──
    document.getElementById('brValue').textContent = '0';
    const brStatus = document.getElementById('brStatus');
    const brCard = document.getElementById('brCard');
    brStatus.textContent = '--';
    brStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-400 font-medium';
    brCard.classList.remove('card-glow-warning');

    // ── Reset SpO2 card ──
    document.getElementById('spo2Value').textContent = '--';
    document.getElementById('spo2Bar').style.width = '0%';
    document.getElementById('spo2Bar').className = 'bg-hospital-teal rounded-full h-2 transition-all';
    const spo2Status = document.getElementById('spo2Status');
    const spo2Card = document.getElementById('spo2Card');
    spo2Status.textContent = '--';
    spo2Status.className = 'text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-400 font-medium';
    spo2Card.classList.remove('card-glow-critical');

    // ── Reset Consciousness card ──
    const consEl = document.getElementById('consValue');
    const consCard = document.getElementById('consCard');
    consEl.textContent = '--';
    consEl.className = 'text-2xl font-bold text-gray-400';
    consCard.classList.remove('card-glow-critical', 'card-glow-warning', 'border-hospital-red');
    document.getElementById('headPos').textContent = '--';
    document.getElementById('gazeDir').textContent = '--';

    // ── Reset Stress/Anxiety card ──
    const stressEl = document.getElementById('stressValue');
    const stressStatus = document.getElementById('stressStatus');
    const stressCard = document.getElementById('stressCard');
    stressEl.textContent = '--';
    stressEl.className = 'text-2xl font-bold text-gray-400';
    stressStatus.textContent = '--';
    stressStatus.className = 'text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-400 font-medium';
    stressCard.classList.remove('card-glow-critical', 'card-glow-warning', 'border-hospital-red');
    stressCard.classList.add('border-hospital-light');

    // ── Reset Apnea card ──
    const apEl = document.getElementById('apneaStatus');
    const apCard = document.getElementById('apneaCard');
    apEl.textContent = '--';
    apEl.className = 'text-2xl font-bold text-gray-400';
    apCard.classList.remove('card-glow-critical', 'card-glow-warning', 'border-hospital-red');
    document.getElementById('apneaCount').textContent = '0';
    document.getElementById('hypopneaCount').textContent = '0';
    document.getElementById('timeSinceBreath').textContent = '0s';
    const ahiBadge = document.getElementById('ahiBadge');
    ahiBadge.textContent = 'AHI: 0';
    ahiBadge.className = 'text-xs px-2 py-0.5 rounded-full font-medium bg-gray-100 text-gray-400';
    document.getElementById('severityLevel').textContent = '--';
    document.getElementById('severityLevel').className = 'text-gray-400 font-bold';

    // ── Reset feed overlay ──
    const overlay = document.getElementById('feedOverlay');
    if (overlay) overlay.classList.add('hidden');

    // ── Reset frame counter ──
    document.getElementById('frameCount').textContent = 'Frame: 0';

    // ── Clear charts ──
    brData.labels.length = 0;
    brData.data.length = 0;
    breathingChart.update();
    spData.labels.length = 0;
    spData.data.length = 0;
    spo2Chart.update();

    // ── Clear alerts list ──
    const alertList = document.getElementById('alertList');
    if (alertList) alertList.innerHTML = '<p class="text-sm text-gray-400">No alerts</p>';
    const alertBadge = document.getElementById('alertCountBadge');
    if (alertBadge) alertBadge.textContent = '0 alerts';

    // ── Clear toasts ──
    const toastContainer = document.getElementById('toastContainer');
    if (toastContainer) toastContainer.innerHTML = '';

    // ── Reset patient name/room to default ──
    document.getElementById('patientNameBar').textContent = 'Patient';
    document.getElementById('patientRoomBar').textContent = 'Room';

    console.log('UI fully reset');
}

// ── Patient info ────────────────────────────────────────────
function savePatient() {
    const data = {
        name: document.getElementById('patientName').value,
        room: document.getElementById('patientRoom').value,
        age: parseInt(document.getElementById('patientAge').value) || 0,
        conditions: document.getElementById('patientConditions').value,
        doctor: document.getElementById('patientDoctor').value,
        emergency_contact: document.getElementById('patientEmergency').value,
    };
    fetch('/api/patient', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
    }).then(() => {
        document.getElementById('patientNameBar').textContent = data.name;
        document.getElementById('patientRoomBar').textContent = data.room;
        showToast({ severity: 'INFO', type: 'Patient', message: 'Patient info saved', time: new Date().toLocaleTimeString() });
    });
}

// ── Load alerts ─────────────────────────────────────────────
function loadAlerts() {
    fetch('/api/alerts?n=20')
        .then(r => r.json())
        .then(alerts => {
            const el = document.getElementById('alertList');
            const badge = document.getElementById('alertCountBadge');
            badge.textContent = alerts.length + ' alerts';
            if (!alerts.length) return;
            el.innerHTML = alerts.map(a => {
                const dot = a.severity === 'CRITICAL' ? 'bg-hospital-red' :
                            a.severity === 'WARNING' ? 'bg-hospital-orange' : 'bg-hospital-blue';
                return `
                    <div class="flex items-start gap-3 py-2.5 border-b border-gray-100 last:border-0">
                        <span class="mt-1 w-2.5 h-2.5 rounded-full flex-shrink-0 ${dot}"></span>
                        <div class="flex-1 min-w-0">
                            <div class="flex items-center gap-2">
                                <span class="text-sm font-semibold text-hospital-dark">${a.type}</span>
                                <span class="text-xs px-1.5 py-0.5 rounded font-medium ${
                                    a.severity === 'CRITICAL' ? 'bg-hospital-red-light text-hospital-red' :
                                    a.severity === 'WARNING' ? 'bg-hospital-orange-light text-orange-600' :
                                    'bg-hospital-blue-light text-hospital-blue'
                                }">${a.severity}</span>
                                ${a.sms_sent ? '<span class="text-xs">📱</span>' : ''}
                            </div>
                            <div class="text-xs text-gray-500 mt-0.5">${a.message}</div>
                            <div class="text-xs text-gray-400 mt-0.5">${a.time_str}</div>
                        </div>
                    </div>
                `;
            }).join('');
        });
}

// ── Load apnea events table ────────────────────────────────
function loadApneaEvents() {
    fetch('/api/apnea/events')
        .then(r => r.json())
        .then(events => {
            const tbody = document.getElementById('apneaEventsTable');
            if (!events.length) return;
            tbody.innerHTML = events.map((e, i) => `
                <tr class="hover:bg-hospital-cream">
                    <td class="px-4 py-2 text-gray-500">${i + 1}</td>
                    <td class="px-4 py-2">
                        <span class="px-2 py-0.5 rounded text-xs font-medium ${
                            e.type === 'APNEA' ? 'bg-hospital-red-light text-hospital-red' : 'bg-hospital-orange-light text-orange-600'
                        }">${e.type}</span>
                    </td>
                    <td class="px-4 py-2 font-medium text-hospital-dark">${e.duration}s</td>
                    <td class="px-4 py-2 text-gray-500">${e.timestamp_str || '--'}</td>
                </tr>
            `).join('');
        });
}

// ── Clock & status ──────────────────────────────────────────
function updateClock() {
    document.getElementById('currentTime').textContent = new Date().toLocaleTimeString();
}

function loadStatus() {
    fetch('/api/status').then(r => r.json()).then(s => {
        if (s.monitoring_active && !isMonitoring) {
            isMonitoring = true;
            updateButtons();
            startVideoFeed();
        }
        const mins = Math.floor(s.uptime_sec / 60);
        const secs = Math.floor(s.uptime_sec % 60);
        document.getElementById('uptimeBar').textContent =
            String(mins).padStart(2, '0') + ':' + String(secs).padStart(2, '0');
    });

    // SMS status
    fetch('/api/twilio/status').then(r => r.json()).then(s => {
        const el = document.getElementById('smsStatus');
        if (s.twilio_client_ok) {
            el.textContent = 'SMS: Active ✅';
            el.className = 'px-3 py-1.5 rounded-full text-xs font-medium bg-hospital-green-light text-hospital-green';
        } else if (s.sms_enabled) {
            el.textContent = 'SMS: Error ⚠️';
            el.className = 'px-3 py-1.5 rounded-full text-xs font-medium bg-hospital-orange-light text-orange-600';
        } else {
            el.textContent = 'SMS: Off';
            el.className = 'px-3 py-1.5 rounded-full text-xs font-medium bg-gray-100 text-gray-500';
        }
    });
}

// Load patient info
function loadPatientInfo() {
    fetch('/api/patient').then(r => r.json()).then(p => {
        document.getElementById('patientName').value = p.name || '';
        document.getElementById('patientRoom').value = p.room || '';
        document.getElementById('patientAge').value = p.age || '';
        document.getElementById('patientConditions').value = p.conditions || '';
        document.getElementById('patientDoctor').value = p.doctor || '';
        document.getElementById('patientEmergency').value = p.emergency_contact || '';
        document.getElementById('patientNameBar').textContent = p.name || 'Patient 001';
        document.getElementById('patientRoomBar').textContent = p.room || 'Room 101';
    });
}

// ── Init ────────────────────────────────────────────────────
initCharts();
loadStatus();
loadPatientInfo();
loadAlerts();
setInterval(updateClock, 1000);
setInterval(loadStatus, 5000);
setInterval(loadAlerts, 5000);
setInterval(loadApneaEvents, 5000);
