/**
 * admin.js – VisionBot Admin Dashboard JavaScript
 */

// ── Section Switching ─────────────────────────────────────────────────────────
const SECTION_META = {
  enroll:  { title: 'Enroll New Person',    desc: 'Add a new person\'s NFC card and face photo to the system' },
  persons: { title: 'Enrolled Persons',     desc: 'Manage all persons registered in the system' },
  logs:    { title: 'Entry Logs',           desc: 'View all access attempts and their outcomes' },
};

function showSection(name) {
  // Hide all
  document.querySelectorAll('.dash-section').forEach(s => s.style.display = 'none');
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));

  // Show target
  const section = document.getElementById(`${name}-section`);
  if (section) section.style.display = 'block';

  // Update header
  const meta = SECTION_META[name];
  if (meta) {
    document.getElementById('section-title').textContent = meta.title;
    document.getElementById('section-desc').textContent = meta.desc;
  }

  // Mark nav active
  const navLinks = document.querySelectorAll('.nav-item');
  navLinks.forEach(link => {
    if (link.getAttribute('href') === `#${name}-section`) {
      link.classList.add('active');
    }
  });

  // Prevent page jump
  return false;
}

// ── Image Preview & Cameras ───────────────────────────────────────────────────
let currentEnrollFile = null;
let webcamStream = null;

function setEnrollFile(file, previewUrl) {
  currentEnrollFile = file;
  document.getElementById('upload-zone').style.display = 'flex';
  document.getElementById('cam-container').style.display = 'none';

  const preview = document.getElementById('preview-img');
  const zone = document.getElementById('upload-zone');
  
  preview.src = previewUrl;
  preview.style.display = 'block';
  zone.querySelector('.upload-icon').style.display = 'none';
  zone.querySelector('p').style.display = 'none';
  zone.querySelector('span').style.display = 'none';
}

function previewImage(input) {
  const file = input.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = (e) => setEnrollFile(file, e.target.result);
  reader.readAsDataURL(file);
}

async function startLaptopCam() {
  document.getElementById('upload-zone').style.display = 'none';
  document.getElementById('cam-container').style.display = 'block';
  try {
    webcamStream = await navigator.mediaDevices.getUserMedia({ video: true });
    document.getElementById('laptop-video').srcObject = webcamStream;
  } catch(err) {
    alert("Could not access laptop webcam. Please ensure camera permissions are granted in your browser.");
  }
}

function takeLaptopPhoto() {
  const video = document.getElementById('laptop-video');
  const canvas = document.createElement('canvas');
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);

  canvas.toBlob(blob => {
    const file = new File([blob], "laptop_cam.jpg", { type: "image/jpeg" });
    setEnrollFile(file, canvas.toDataURL('image/jpeg'));
  }, 'image/jpeg');

  // Stop stream
  if (webcamStream) webcamStream.getTracks().forEach(t => t.stop());
}

async function captureEspCam() {
  const msg = document.getElementById('enroll-msg');
  showMsg(msg, '', '📸 Snapping photo from ESP32 camera... please look at the lens!');
  try {
    const res = await fetch(`${window.ESP32_URL}/capture`);
    if(!res.ok) throw new Error("Failed to fetch");
    const blob = await res.blob();
    const file = new File([blob], "esp_cam.jpg", { type: "image/jpeg" });
    const previewUrl = URL.createObjectURL(blob);
    setEnrollFile(file, previewUrl);
    showMsg(msg, 'success', 'Photo captured successfully!');
    setTimeout(() => showMsg(msg, '', ''), 2000);
  } catch(err) {
    showMsg(msg, 'error', "Could not capture. Is the ESP32 powered on and connected?");
  }
}

// ── Enroll Person ─────────────────────────────────────────────────────────────
async function handleEnroll(e) {
  e.preventDefault();
  const btn = document.getElementById('enroll-btn');
  const msg = document.getElementById('enroll-msg');

  const name   = document.getElementById('e-name').value.trim();
  const rfid   = document.getElementById('e-rfid').value.trim();
  const file   = currentEnrollFile;

  if (!name)  { showMsg(msg, 'error', 'Please enter a full name.'); return; }
  if (!rfid)  { showMsg(msg, 'error', 'Please enter the NFC card UID.'); return; }
  if (!file)  { showMsg(msg, 'error', 'Please upload a face photo.'); return; }

  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> <span>Enrolling...</span>';
  showMsg(msg, '', '');

  const form = new FormData();
  form.append('name', name);
  form.append('rfid_uid', rfid);
  form.append('file', file);

  try {
    const res  = await fetch('/admin/enroll', { method: 'POST', body: form });
    const data = await res.json();

    if (data.success) {
      showMsg(msg, 'success', data.message);
      document.getElementById('enroll-form').reset();
      resetUploadZone();
      // Update count
      setTimeout(() => location.reload(), 1500);
    } else {
      showMsg(msg, 'error', data.message || data.detail);
    }
  } catch (err) {
    showMsg(msg, 'error', 'Server error. Please check the console.');
    console.error(err);
  }

  btn.disabled = false;
  btn.innerHTML = `
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2"/>
      <circle cx="9" cy="7" r="4"/>
      <line x1="19" y1="8" x2="19" y2="14"/>
      <line x1="22" y1="11" x2="16" y2="11"/>
    </svg>
    <span>Enroll Person</span>`;
}

function resetUploadZone() {
  currentEnrollFile = null;
  const preview = document.getElementById('preview-img');
  const zone = document.getElementById('upload-zone');
  document.getElementById('cam-container').style.display = 'none';
  zone.style.display = 'flex';
  preview.style.display = 'none';
  preview.src = '';
  zone.querySelector('.upload-icon').style.display = 'flex';
  zone.querySelector('p').style.display = 'block';
  zone.querySelector('span').style.display = 'block';
}

// ── Delete Person ─────────────────────────────────────────────────────────────
async function deletePerson(id, name) {
  if (!confirm(`Remove "${name}" from the system? This cannot be undone.`)) return;

  try {
    const res = await fetch(`/admin/person/${id}`, { method: 'DELETE' });
    const data = await res.json();
    if (data.success) {
      const card = document.getElementById(`pcard-${id}`);
      if (card) {
        card.style.opacity = '0';
        card.style.transform = 'scale(0.9)';
        card.style.transition = '0.3s';
        setTimeout(() => card.remove(), 300);
      }
    } else {
      alert(data.message || 'Failed to remove person.');
    }
  } catch (err) {
    alert('Server error while deleting person.');
    console.error(err);
  }
}

// ── Refresh Logs ──────────────────────────────────────────────────────────────
async function refreshLogs() {
  try {
    const res  = await fetch('/admin/logs?limit=100');
    const data = await res.json();
    const tbody = document.querySelector('#logs-table tbody');
    if (!tbody) return;

    if (!data.logs || data.logs.length === 0) {
      tbody.innerHTML = '<tr><td colspan="7" class="empty-cell">No entry logs yet.</td></tr>';
      return;
    }

    tbody.innerHTML = data.logs.map(log => `
      <tr>
        <td>${log.id}</td>
        <td>${log.name || '—'}</td>
        <td><code>${log.rfid_uid}</code></td>
        <td>
          ${log.face_matched
            ? '<span class="badge success">✓ Yes</span>'
            : '<span class="badge danger">✗ No</span>'}
        </td>
        <td>${(log.confidence * 100).toFixed(1)}%</td>
        <td>
          <span class="badge ${log.status.includes('GRANTED') ? 'success' : 'danger'}">
            ${log.status}
          </span>
        </td>
        <td>${log.timestamp}</td>
      </tr>
    `).join('');
  } catch(err) {
    console.error('Failed to refresh logs:', err);
  }
}

// ── Refresh Persons ───────────────────────────────────────────────────────────
async function refreshPersons() {
  try {
    const res  = await fetch('/admin/persons');
    const data = await res.json();
    const grid = document.getElementById('persons-grid');
    if (!grid) return;

    if (!data.persons || data.persons.length === 0) {
      grid.innerHTML = `
        <div class="empty-state">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/>
          </svg>
          <p>No persons enrolled yet.</p>
          <button class="btn-primary" onclick="showSection('enroll')">Enroll First Person</button>
        </div>`;
      return;
    }

    grid.innerHTML = data.persons.map(p => {
      const safe = p.name.replace(/ /g, '_').toLowerCase();
      return `
        <div class="person-card" id="pcard-${p.id}">
          <div class="person-avatar">
            <img src="/faces/${safe}.jpg"
                 onerror="this.src='/static/img/avatar.svg'" alt="${p.name}"/>
          </div>
          <div class="person-info">
            <h4>${p.name}</h4>
            <div class="rfid-badge">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/>
              </svg>
              ${p.rfid_uid}
            </div>
            <span class="enrolled-date">Enrolled: ${p.enrolled_at.slice(0,10)}</span>
          </div>
          <button class="btn-danger-sm" onclick="deletePerson(${p.id}, '${p.name}')">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polyline points="3 6 5 6 21 6"/>
              <path d="M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6"/>
              <path d="M10 11v6"/><path d="M14 11v6"/>
              <path d="M9 6V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
            </svg>
          </button>
        </div>`;
    }).join('');
  } catch(err) {
    console.error('Failed to refresh persons:', err);
  }
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function showMsg(el, type, text) {
  el.className = 'form-message' + (type ? ` ${type}` : '');
  el.textContent = text;
}

// Auto-refresh logs every 15 seconds when on logs section
// AND Poll for scanned NFC cards when on enroll section
setInterval(async () => {
  // Logs auto-refresh
  const logsSection = document.getElementById('logs-section');
  if (logsSection && logsSection.style.display !== 'none') {
    refreshLogs();
  }

  // NFC Auto-fill functionality
  const enrollSection = document.getElementById('enroll-section');
  if (enrollSection && enrollSection.style.display !== 'none') {
    const rfidInput = document.getElementById('e-rfid');
    // Only auto-fill if user hasn't typed anything yet
    if (rfidInput && rfidInput.value === '') {
      try {
        const res = await fetch('/admin/poll-rfid');
        const data = await res.json();
        if (data.success && data.rfid_uid) {
          rfidInput.value = data.rfid_uid;
          
          // Stop animations
          const badge = document.getElementById('scan-badge');
          if (badge) badge.style.display = 'none';
          const wrap = document.getElementById('rfid-wrap');
          if (wrap) wrap.classList.remove('scanning');

          rfidInput.style.borderColor = '#22c55e'; // Highlight green momentarily
          rfidInput.style.boxShadow = '0 0 10px rgba(34, 197, 94, 0.4)';
          setTimeout(() => {
            rfidInput.style.borderColor = 'rgba(255, 255, 255, 0.1)';
            rfidInput.style.boxShadow = 'none';
          }, 2000);
        }
      } catch (err) {} // ignore background polling errors
    }
  }
}, 1500);
