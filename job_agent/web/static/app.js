/**
 * app.js — shared helpers for Job Application Agent
 * Handles drag-and-drop resume upload and general UI utilities.
 */

// ── Resume drag-and-drop ──────────────────────────────────────────────────────

function showFileName(input) {
  if (input.files.length > 0) {
    const nameEl = document.getElementById('file-name-text');
    const badge = document.getElementById('file-name');
    if (nameEl) nameEl.textContent = input.files[0].name;
    if (badge) badge.classList.remove('hidden');
  }
}

function handleDrop(event) {
  event.preventDefault();
  const zone = event.currentTarget;
  zone.classList.remove('border-brand', 'bg-indigo-50');
  const file = event.dataTransfer.files[0];
  if (file && file.type === 'application/pdf') {
    const input = document.getElementById('resume-file');
    const dt = new DataTransfer();
    dt.items.add(file);
    input.files = dt.files;
    showFileName(input);

    // Auto-upload via HTMX after drop
    const form = document.getElementById('upload-form');
    if (form) htmx.trigger(form, 'submit');
  }
}

// ── Job selection counter ─────────────────────────────────────────────────────

function updateCount() {
  const n = document.querySelectorAll('input[name="job_ids"]:checked').length;
  const countEl = document.getElementById('selected-count');
  const btnCount = document.getElementById('btn-count');
  const applyBtn = document.getElementById('apply-btn');
  if (countEl) countEl.textContent = n;
  if (btnCount) btnCount.textContent = n;
  if (applyBtn) applyBtn.disabled = n === 0;
}

function selectAll(val) {
  document.querySelectorAll('input[name="job_ids"]').forEach(cb => cb.checked = val);
  updateCount();
}

// ── Job detail expansion ──────────────────────────────────────────────────────

function toggleDetail(id) {
  const el = document.getElementById(id);
  if (!el) return;
  const idx = id.split('-').pop();
  const chev = document.getElementById('chevron-' + idx);
  const open = !el.classList.contains('hidden');
  el.classList.toggle('hidden', open);
  if (chev) chev.style.transform = open ? '' : 'rotate(180deg)';
}

// ── Org row removal ───────────────────────────────────────────────────────────

function removeOrg(btn) {
  btn.closest('.org-row')?.remove();
}
