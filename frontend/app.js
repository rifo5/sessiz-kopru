'use strict';

const API = window.location.origin;
const WS_BASE = API.replace(/^http/, 'ws');

let gestureWS = null;
let avatarWS = null;
let cameraStream = null;
let frameInterval = null;
let mediaRecorder = null;
let audioChunks = [];
let isRecording = false;
let gestureGuideData = [];

// Kategori ikon ve etiketleri
const CAT_META = {
  temel:   { icon: '👋', label: 'Temel İfadeler' },
  semptom: { icon: '🤒', label: 'Semptomlar' },
  acil:    { icon: '🆘', label: 'Acil Durumlar' },
  soru:    { icon: '❓', label: 'Sorular' },
  ihtiyac: { icon: '💊', label: 'İhtiyaçlar' },
};

const CAT_EMOJIS = {
  evet: '👍', hayir: '👎', iyi: '👌', tesekkur: '🙏', anlamadim: '🤷', lutfen: '🤲',
  agri: '✊', bas_agrisi: '🤕', karin_agrisi: '😣', gogus_agrisi: '💔',
  sirt_agrisi: '🔙', boyun_agrisi: '😖', nefes_darligi: '😮‍💨',
  ates: '🤒', bulanti: '🤢', bas_donmesi: '💫', yorgunluk: '😴', uyku: '😪',
  acil: '🚨', yardim: '☝️', dusme: '⬇️',
  nerede: '📍', ne_zaman: '⏰', nasil: '🤔',
  ilac: '💊', su: '💧', tuvalete: '🚻', oturmak: '🪑',
};

// ─── INIT ─────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  addToastDiv();
  connectGestureWS();
  connectAvatarWS();
  loadGestureGuide();
});

function addToastDiv() {
  const t = document.createElement('div');
  t.id = 'toast';
  document.body.appendChild(t);
}

// ─── MODE SWITCH ───────────────────────────────────────────────────────────────
function switchMode(mode) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.getElementById(`tab-${mode}`).classList.add('active');
  document.getElementById(`panel-${mode}`).classList.add('active');
}

// ─── WEBSOCKET ────────────────────────────────────────────────────────────────
function connectGestureWS() {
  setConnStatus('connecting');
  try {
    gestureWS = new WebSocket(`${WS_BASE}/ws/gesture`);
    gestureWS.onopen = () => setConnStatus('connected');
    gestureWS.onclose = () => { setConnStatus('disconnected'); setTimeout(connectGestureWS, 3000); };
    gestureWS.onerror = () => setConnStatus('disconnected');
    gestureWS.onmessage = e => handleGestureMessage(JSON.parse(e.data));
  } catch { setConnStatus('disconnected'); setTimeout(connectGestureWS, 3000); }
}

function connectAvatarWS() {
  try {
    avatarWS = new WebSocket(`${WS_BASE}/ws/avatar`);
    avatarWS.onmessage = e => handleAvatarMessage(JSON.parse(e.data));
    avatarWS.onclose = () => setTimeout(connectAvatarWS, 3000);
  } catch { setTimeout(connectAvatarWS, 3000); }
}

function setConnStatus(state) {
  const dot = document.getElementById('conn-status');
  const lbl = document.getElementById('conn-label');
  dot.className = `status-dot ${state}`;
  lbl.textContent = state === 'connected' ? 'Bağlı' : state === 'connecting' ? 'Bağlanıyor...' : 'Bağlantı Yok';
}

// ─── GESTURE GUIDE ────────────────────────────────────────────────────────────
async function loadGestureGuide() {
  try {
    const res = await fetch(`${API}/api/gesture-guide`);
    const data = await res.json();
    gestureGuideData = data.gestures || [];
    renderGuide(gestureGuideData);
    renderQuickButtons(gestureGuideData);
  } catch (e) {
    console.warn('Jest rehberi yüklenemedi:', e);
  }
}

function renderGuide(gestures) {
  const container = document.getElementById('guide-categories');
  if (!container) return;

  // Kategoriye göre grupla
  const groups = {};
  for (const g of gestures) {
    if (!groups[g.category]) groups[g.category] = [];
    groups[g.category].push(g);
  }

  container.innerHTML = '';
  const catOrder = ['temel', 'semptom', 'acil', 'soru', 'ihtiyac'];
  for (const cat of catOrder) {
    if (!groups[cat]) continue;
    const meta = CAT_META[cat] || { icon: '•', label: cat };
    const sec = document.createElement('div');
    sec.className = 'guide-category';
    sec.innerHTML = `
      <div class="guide-cat-title">
        <span class="guide-cat-dot" style="background:${groups[cat][0].color}"></span>
        ${meta.icon} ${meta.label}
      </div>
      <div class="guide-items">
        ${groups[cat].map(g => `
          <div class="guide-item" onclick="demoGesture('${g.text.replace(/'/g,"\\'")}')">
            <span class="guide-item-hand">${CAT_EMOJIS[g.code] || '🤚'}</span>
            <span class="guide-item-text">${g.text}</span>
            <span class="guide-item-desc">${g.description}</span>
          </div>
        `).join('')}
      </div>`;
    container.appendChild(sec);
  }
}

function renderQuickButtons(gestures) {
  const grid = document.getElementById('quick-gesture-grid');
  if (!grid) return;
  // Semptom ve acil olanları öne çıkar
  const priority = gestures.filter(g => ['semptom','acil'].includes(g.category));
  grid.innerHTML = priority.map(g => `
    <button class="gesture-btn" onclick="demoGesture('${g.text.replace(/'/g,"\\'")}')">
      ${CAT_EMOJIS[g.code] || '🤚'} ${g.text}
    </button>
  `).join('');
}

function toggleGuide() {
  const panel = document.getElementById('gesture-guide-panel');
  const btn = document.getElementById('btn-guide');
  const visible = panel.style.display !== 'none';
  panel.style.display = visible ? 'none' : 'block';
  btn.textContent = visible ? '📖 TİD Jest Rehberini Göster' : '📖 Jest Rehberini Kapat';
}

// ─── CAMERA ───────────────────────────────────────────────────────────────────
async function startCamera() {
  try {
    cameraStream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480, facingMode: 'user' } });
    const video = document.getElementById('patient-video');
    video.srcObject = cameraStream;
    document.getElementById('patient-overlay').style.display = 'none';
    document.getElementById('btn-start-camera').style.display = 'none';
    document.getElementById('btn-stop-camera').style.display = 'inline-flex';
    startFrameCapture(video);
  } catch (e) {
    addToast('Kamera erişimi reddedildi: ' + e.message);
  }
}

function stopCamera() {
  if (cameraStream) { cameraStream.getTracks().forEach(t => t.stop()); cameraStream = null; }
  clearInterval(frameInterval); frameInterval = null;
  const video = document.getElementById('patient-video');
  video.srcObject = null;
  document.getElementById('patient-overlay').style.display = 'flex';
  document.getElementById('btn-start-camera').style.display = 'inline-flex';
  document.getElementById('btn-stop-camera').style.display = 'none';
  document.getElementById('gesture-badge').style.display = 'none';
  clearLandmarks();
}

function startFrameCapture(video) {
  const canvas = document.getElementById('patient-canvas');
  const ctx = canvas.getContext('2d');
  frameInterval = setInterval(() => {
    if (!gestureWS || gestureWS.readyState !== WebSocket.OPEN) return;
    canvas.width = 320; canvas.height = 240;
    ctx.drawImage(video, 0, 0, 320, 240);
    const b64 = canvas.toDataURL('image/jpeg', 0.75).split(',')[1];
    gestureWS.send(JSON.stringify({ type: 'frame', image: b64 }));
  }, 150);
}

// ─── GESTURE MESSAGES ─────────────────────────────────────────────────────────
let lastShownGesture = null;

function handleGestureMessage(msg) {
  if (msg.landmarks?.length) drawLandmarks(msg.landmarks);

  if (msg.type === 'gesture_result' && msg.gesture !== 'none') {
    if (msg.gesture !== lastShownGesture) {
      lastShownGesture = msg.gesture;
      showGestureBadge(msg.tid_text, msg.confidence);
      showPatientResult(msg.translation);
      setTimeout(() => { lastShownGesture = null; }, 3500);
    }
  }
}

function showGestureBadge(text, conf) {
  const badge = document.getElementById('gesture-badge');
  const pct = conf ? Math.round(conf * 100) : '';
  badge.innerHTML = `${text} <small style="opacity:.7">${pct ? pct+'%' : ''}</small>`;
  badge.style.display = 'block';
  setTimeout(() => { badge.style.display = 'none'; }, 3500);
}

// ─── LANDMARKS ────────────────────────────────────────────────────────────────
const CONNECTIONS = [
  [0,1],[1,2],[2,3],[3,4],
  [0,5],[5,6],[6,7],[7,8],
  [0,9],[9,10],[10,11],[11,12],
  [0,13],[13,14],[14,15],[15,16],
  [0,17],[17,18],[18,19],[19,20],
  [5,9],[9,13],[13,17],
];

function drawLandmarks(landmarks) {
  const svg = document.getElementById('landmark-svg');
  svg.innerHTML = '';
  if (!landmarks.length) return;

  const { width: W, height: H } = svg.getBoundingClientRect();
  const perHand = 21;
  const handCount = Math.floor(landmarks.length / perHand);

  for (let h = 0; h < handCount; h++) {
    const pts = landmarks.slice(h * perHand, (h + 1) * perHand);
    const color = h === 0 ? 'rgba(96,165,250,0.85)' : 'rgba(167,139,250,0.85)';
    const dotColor = h === 0 ? '#60a5fa' : '#a78bfa';

    CONNECTIONS.forEach(([a, b]) => {
      if (!pts[a] || !pts[b]) return;
      const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
      line.setAttribute('x1', pts[a].x * W); line.setAttribute('y1', pts[a].y * H);
      line.setAttribute('x2', pts[b].x * W); line.setAttribute('y2', pts[b].y * H);
      line.setAttribute('stroke', color); line.setAttribute('stroke-width', '2.5');
      svg.appendChild(line);
    });

    pts.forEach((p, i) => {
      const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      c.setAttribute('cx', p.x * W); c.setAttribute('cy', p.y * H);
      c.setAttribute('r', i === 0 ? 6 : i % 4 === 0 ? 4 : 3);
      c.setAttribute('fill', i === 0 ? '#f59e0b' : dotColor);
      svg.appendChild(c);
    });
  }
}

function clearLandmarks() {
  document.getElementById('landmark-svg').innerHTML = '';
}

// ─── PATIENT TEXT ─────────────────────────────────────────────────────────────
async function sendPatientText() {
  const input = document.getElementById('patient-text-input');
  const text = input.value.trim();
  if (!text) return;
  input.value = '';

  try {
    const res = await fetch(`${API}/api/translate/text`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, role: 'patient' }),
    });
    const data = await res.json();
    showPatientResult(data);
  } catch {
    addToast('Sunucuya bağlanılamadı.');
  }
}

function showPatientResult(data) {
  if (!data) return;
  const box = document.getElementById('patient-result');
  box.style.display = 'block';
  box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });

  document.getElementById('r-patient-words').textContent = data.patient_words || '';
  document.getElementById('r-clinical-summary').textContent = data.clinical_summary || '';

  const urgency = (data.urgency || 'orta').toLowerCase();
  const urgEl = document.getElementById('r-urgency');
  urgEl.textContent = urgency.charAt(0).toUpperCase() + urgency.slice(1);
  urgEl.className = `urgency-badge urgency-${urgency}`;

  document.getElementById('r-conditions').innerHTML =
    (data.possible_conditions || []).map(c => `<li>${c}</li>`).join('');
  document.getElementById('r-questions').innerHTML =
    (data.follow_up_questions || []).map(q => `<li>${q}</li>`).join('');
}

function clearPatientResult() {
  document.getElementById('patient-result').style.display = 'none';
  document.getElementById('patient-text-input').value = '';
  lastShownGesture = null;
}

// ─── DOCTOR ───────────────────────────────────────────────────────────────────
async function sendDoctorText() {
  const text = document.getElementById('doctor-text').value.trim();
  if (!text) return;

  if (avatarWS && avatarWS.readyState === WebSocket.OPEN) {
    avatarWS.send(JSON.stringify({ type: 'doctor_text', text }));
  } else {
    try {
      const res = await fetch(`${API}/api/translate/text`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, role: 'doctor' }),
      });
      const data = await res.json();
      handleAvatarMessage({ type: 'avatar_sequence', ...data });
    } catch { addToast('Sunucuya bağlanılamadı.'); }
  }
}

function handleAvatarMessage(msg) {
  if (msg.type !== 'avatar_sequence') return;
  showDoctorResult(msg);
  playAvatarAnimation(msg.animation_sequence || [], msg.tid_words || []);
}

function showDoctorResult(data) {
  document.getElementById('doctor-result').style.display = 'block';
  document.getElementById('r-simplified').textContent = data.simplified_text || '';
  document.getElementById('r-tid-words').innerHTML =
    (data.tid_words || []).map(w => `<span class="tid-chip">${w}</span>`).join('');
  document.getElementById('r-key-points').innerHTML =
    (data.key_points || []).map(p => `<li>${p}</li>`).join('');
}

function clearDoctorResult() {
  document.getElementById('doctor-result').style.display = 'none';
  document.getElementById('doctor-text').value = '';
  document.getElementById('avatar-caption').textContent = 'Avatar burada TİD hareketlerini gösterecek';
  document.getElementById('tid-word-display').textContent = '';
  resetAvatarArms();
}

// ─── AVATAR ───────────────────────────────────────────────────────────────────
const ARM_POSES = {
  rest:       { l: 'rotate(20deg)',   r: 'rotate(-20deg)' },
  wave:       { l: 'rotate(-40deg)',  r: 'rotate(-60deg)' },
  point_up:   { l: 'rotate(-75deg)',  r: 'rotate(-75deg)' },
  cross:      { l: 'rotate(-30deg)',  r: 'rotate(30deg)'  },
  open:       { l: 'rotate(-55deg)',  r: 'rotate(55deg)'  },
  fist:       { l: 'rotate(10deg)',   r: 'rotate(-10deg)' },
  thumbs_up:  { l: 'rotate(-85deg)',  r: 'rotate(20deg)'  },
  both_up:    { l: 'rotate(-85deg)',  r: 'rotate(-85deg)' },
  left_chest: { l: 'rotate(-20deg)',  r: 'rotate(-50deg)' },
  right_out:  { l: 'rotate(-60deg)',  r: 'rotate(60deg)'  },
};

function resetAvatarArms() {
  setArms('rest');
  document.getElementById('arm-left').classList.remove('wave');
  document.getElementById('arm-right').classList.remove('wave');
}

function setArms(pose) {
  const p = ARM_POSES[pose] || ARM_POSES.rest;
  document.getElementById('arm-left').style.transform = p.l;
  document.getElementById('arm-right').style.transform = p.r;
}

async function playAvatarAnimation(sequence, words) {
  const caption = document.getElementById('avatar-caption');
  const wordDisplay = document.getElementById('tid-word-display');
  const chips = document.querySelectorAll('.tid-chip');

  caption.textContent = 'TİD animasyonu oynatılıyor...';

  for (let i = 0; i < sequence.length; i++) {
    const step = sequence[i];
    setArms(step.gesture || 'rest');
    wordDisplay.textContent = step.word || words[i] || '';
    chips.forEach((c, ci) => c.classList.toggle('active', ci === i));
    await sleep(step.duration_ms || 800);
  }

  resetAvatarArms();
  wordDisplay.textContent = '✓';
  caption.textContent = 'Animasyon tamamlandı';
  chips.forEach(c => c.classList.remove('active'));
}

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

// ─── MİKROFON ─────────────────────────────────────────────────────────────────
async function toggleMic() {
  const btn = document.getElementById('btn-mic');
  if (isRecording) {
    mediaRecorder.stop(); isRecording = false;
    btn.textContent = '🎙 Kayıt'; btn.classList.remove('recording');
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaRecorder = new MediaRecorder(stream);
    audioChunks = [];
    mediaRecorder.ondataavailable = e => audioChunks.push(e.data);
    mediaRecorder.onstop = async () => {
      const blob = new Blob(audioChunks, { type: 'audio/wav' });
      const buf = await blob.arrayBuffer();
      const b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));
      try {
        const res = await fetch(`${API}/api/asr`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ audio_base64: b64 }),
        });
        const data = await res.json();
        if (data.text) document.getElementById('doctor-text').value = data.text;
      } catch { addToast('Ses tanıma başarısız.'); }
      stream.getTracks().forEach(t => t.stop());
    };
    mediaRecorder.start(); isRecording = true;
    btn.textContent = '⏹ Durdur'; btn.classList.add('recording');
  } catch { addToast('Mikrofon erişimi reddedildi.'); }
}

// ─── DEMO ─────────────────────────────────────────────────────────────────────
async function demoGesture(text) {
  switchMode('patient');
  document.getElementById('patient-text-input').value = text;
  await sendPatientText();
}

// ─── TTS ──────────────────────────────────────────────────────────────────────
function speakText(elementId) {
  const text = document.getElementById(elementId)?.textContent;
  if (!text || !window.speechSynthesis) return;
  speechSynthesis.cancel();
  const utt = new SpeechSynthesisUtterance(text);
  utt.lang = 'tr-TR';
  speechSynthesis.speak(utt);
}

// ─── TOAST ────────────────────────────────────────────────────────────────────
function addToast(msg, duration = 3000) {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = msg; t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), duration);
}
