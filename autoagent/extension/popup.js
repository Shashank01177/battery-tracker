// popup.js

const SERVER = 'http://127.0.0.1:8000';

let isRunning = false;

// ── Tab switching ─────────────────────────────────────────────────────────────
function switchTab(name) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.getElementById(`tab-${name}`).classList.add('active');
  document.getElementById(`panel-${name}`).classList.add('active');
}

// ── Check server status ───────────────────────────────────────────────────────
async function checkServer() {
  const dot   = document.getElementById('serverDot');
  const label = document.getElementById('serverLabel');
  try {
    const r = await fetch(`${SERVER}/ping`, { signal: AbortSignal.timeout(2000) });
    if (r.ok) {
      dot.className = 'server-dot online';
      label.textContent = 'Server online';
      return true;
    }
  } catch {}
  dot.className = 'server-dot offline';
  label.textContent = 'Server offline';
  return false;
}

// ── Grab selected text from the active ChatGPT tab ───────────────────────────
async function grabFromPage() {
  const btn = document.getElementById('grabBtn');
  btn.textContent = '⏳ Grabbing…';

  // Check pending text from context menu first
  const stored = await chrome.storage.local.get('pendingText');
  if (stored.pendingText) {
    document.getElementById('responseText').value = stored.pendingText;
    chrome.storage.local.remove('pendingText');
    btn.textContent = '✅ Grabbed from context menu!';
    setTimeout(() => btn.textContent = '📋 Grab selected text from ChatGPT', 2000);
    return;
  }

  // Otherwise message the content script
  const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  if (!tab || (!tab.url?.includes('chatgpt.com') && !tab.url?.includes('chat.openai.com'))) {
    btn.textContent = '⚠️ Open ChatGPT first!';
    setTimeout(() => btn.textContent = '📋 Grab selected text from ChatGPT', 2000);
    return;
  }

  try {
    const res = await chrome.tabs.sendMessage(tab.id, { type: 'GET_SELECTION' });
    if (res?.text) {
      document.getElementById('responseText').value = res.text;
      chrome.tabs.sendMessage(tab.id, { type: 'FLASH' });
      btn.textContent = '✅ Grabbed!';
    } else {
      btn.textContent = '⚠️ No text selected — select the response first';
    }
  } catch {
    btn.textContent = '⚠️ Could not reach page';
  }

  setTimeout(() => btn.textContent = '📋 Grab selected text from ChatGPT', 2500);
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function esc(s) {
  return String(s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;')
    .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

const logEl  = document.getElementById('logPanel');
const emptyEl = document.getElementById('logEmpty');

function hideEmpty() { if (emptyEl) emptyEl.style.display = 'none'; }

function addLog(el) {
  el.classList.add('fade-in');
  logEl.appendChild(el);
  logEl.scrollTop = logEl.scrollHeight;
  return el;
}

function statusLog(msg, color) {
  const d = document.createElement('div');
  d.className = 'log-status';
  if (color) d.style.color = color;
  d.innerHTML = msg;
  return addLog(d);
}

function notify(title, message) {
  chrome.runtime.sendMessage({ type: 'NOTIFY', title, message });
}

// ── Main run function ─────────────────────────────────────────────────────────
async function runIt() {
  const pasted = document.getElementById('responseText').value.trim();
  const goal   = document.getElementById('goalInput').value.trim();
  const maxIter = parseInt(document.getElementById('maxIter').value) || 20;

  if (!pasted) {
    document.getElementById('responseText').style.borderColor = '#ef4444';
    setTimeout(() => document.getElementById('responseText').style.borderColor = '', 1500);
    return;
  }

  if (isRunning) return;

  const online = await checkServer();
  if (!online) {
    alert('AutoAgent server is offline!\n\nRun start.bat in the autoagent folder first.');
    return;
  }

  isRunning = true;
  const btn     = document.getElementById('runBtn');
  const spinner = document.getElementById('spinner');
  const btnTxt  = document.getElementById('runBtnTxt');
  btn.disabled = true;
  spinner.style.display = 'block';
  btnTxt.textContent = 'Running…';

  // Switch to log panel
  switchTab('log');
  hideEmpty();

  let currentActionEl = null;
  let currentActionRow = null;
  let currentOutput = null;
  let healEl = null;
  let confirmEl = null;
  let stats = { ok: 0, fail: 0, healed: 0 };

  try {
    const res = await fetch(`${SERVER}/run-loop`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ response: pasted, goal, max_iterations: maxIter })
    });

    const reader  = res.body.getReader();
    const decoder = new TextDecoder();
    let buf = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const lines = buf.split('\n');
      buf = lines.pop();

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        const raw = line.slice(6).trim();
        if (raw === '[DONE]') continue;

        let evt;
        try { evt = JSON.parse(raw); } catch { continue; }

        // ── Status ──
        if (evt.type === 'status') {
          statusLog(`<span class="dots"><span></span><span></span><span></span></span> ${esc(evt.message)}`);
        }

        // ── Parsing complete ──
        else if (evt.type === 'parse_done') {
          statusLog(`🧠 Understood: <strong>${esc(evt.summary || 'processing…')}</strong> — <strong>${evt.count}</strong> steps found`);
        }

        // ── Action starts ──
        else if (evt.type === 'action_start') {
          healEl = null; confirmEl = null;
          currentActionEl = document.createElement('div');
          currentActionEl.className = 'action-entry';

          currentActionRow = document.createElement('div');
          currentActionRow.className = 'action-row run';
          currentActionRow.innerHTML = `
            <div class="a-icon"><span class="dots"><span></span><span></span><span></span></span></div>
            <div class="a-desc">${esc(evt.description)}</div>
          `;

          currentOutput = document.createElement('div');
          currentOutput.className = 'a-out';

          currentActionRow.onclick = () => {
            currentOutput.style.display = currentOutput.style.display === 'none' ? 'block' : 'none';
          };

          currentActionEl.appendChild(currentActionRow);
          currentActionEl.appendChild(currentOutput);
          addLog(currentActionEl);
        }

        // ── Action result ──
        else if (evt.type === 'action_result') {
          if (currentActionRow) {
            const icon = currentActionRow.querySelector('.a-icon');
            currentActionRow.className = `action-row ${evt.success ? 'ok' : 'fail'}`;
            icon.innerHTML = evt.success ? '✅' : '❌';
            if (currentOutput) {
              currentOutput.textContent = evt.output;
              if (!evt.success) {
                currentOutput.classList.add('fail-txt');
                currentOutput.style.display = 'block';
              }
            }
            if (evt.success) stats.ok++; else stats.fail++;
          }
        }

        // ── Healing ──
        else if (evt.type === 'healing_start') {
          healEl = document.createElement('div');
          healEl.className = 'heal-entry';
          healEl.innerHTML = `🔧 <strong>Failure detected</strong> — sending error to ChatGPT for a fix… (attempt ${evt.attempt}/${evt.max})`;
          addLog(healEl);
        }

        else if (evt.type === 'heal_ready') {
          if (healEl) {
            healEl.innerHTML = `🔧 <strong>Fix found</strong> — ${esc(evt.fix || 'retrying with corrected steps')} (${evt.count} new step${evt.count > 1 ? 's' : ''})`;
          }
          stats.healed++;
        }

        else if (evt.type === 'heal_failed') {
          if (healEl) healEl.innerHTML = `❌ <strong>Could not auto-fix:</strong> ${esc(evt.diagnosis || 'Unknown error')}`;
        }

        // ── ChatGPT confirmation check ──
        else if (evt.type === 'confirm_start') {
          confirmEl = document.createElement('div');
          confirmEl.className = 'confirm-entry';
          confirmEl.innerHTML = `<span class="dots"><span></span><span></span><span></span></span> Asking ChatGPT to verify the results…`;
          addLog(confirmEl);
        }

        else if (evt.type === 'confirm_result') {
          if (confirmEl) {
            if (evt.confirmed) {
              confirmEl.innerHTML = `✅ <strong>ChatGPT confirmed:</strong> ${esc(evt.message)}`;
              confirmEl.style.borderColor = 'rgba(34,197,94,0.3)';
              confirmEl.style.background = 'rgba(34,197,94,0.05)';
              confirmEl.style.color = 'var(--green)';
            } else {
              confirmEl.innerHTML = `🔄 <strong>ChatGPT wants more steps:</strong> ${esc(evt.message)}`;
            }
          }
        }

        // ── Max retries reached ──
        else if (evt.type === 'max_reached') {
          const d = document.createElement('div');
          d.className = 'summary-entry';
          d.innerHTML = `
            <div class="summary-title fail-title">⚠️ Stopped after ${evt.iterations} ChatGPT interactions</div>
            <div style="font-size:0.72rem;color:var(--muted);margin-bottom:6px">${esc(evt.message)}</div>
            <div class="stat-chips">
              <div class="chip chip-ok">✓ ${stats.ok} succeeded</div>
              ${stats.fail ? `<div class="chip chip-fail">✗ ${stats.fail} failed</div>` : ''}
              ${stats.healed ? `<div class="chip chip-healed">🔧 ${stats.healed} healed</div>` : ''}
            </div>
          `;
          addLog(d);
          notify('AutoAgent — Stopped', `Reached ${evt.iterations} iterations. Some steps could not complete.`);
        }

        // ── All done ──
        else if (evt.type === 'exec_done') {
          const s = evt.stats || stats;
          const allOk = !s.fail || s.healed >= s.fail;
          const doneEl = document.createElement('div');
          doneEl.className = 'summary-entry';
          doneEl.innerHTML = `
            <div class="summary-title ${allOk ? 'ok-title' : 'fail-title'}">${allOk ? '✅ All Done!' : '⚠️ Completed with issues'}</div>
            <div class="stat-chips">
              <div class="chip chip-ok">✓ ${s.ok || 0} succeeded</div>
              ${s.fail ? `<div class="chip chip-fail">✗ ${s.fail} failed</div>` : ''}
              ${s.healed ? `<div class="chip chip-healed">🔧 ${s.healed} self-healed</div>` : ''}
            </div>
          `;
          addLog(doneEl);

          if (allOk) {
            notify('✅ AutoAgent — Done!', 'All steps completed successfully. ChatGPT confirmed everything is working.');
          } else {
            notify('⚠️ AutoAgent — Done with issues', `${s.fail} step(s) failed. Check the log for details.`);
          }
        }

        else if (evt.type === 'error') {
          statusLog(`❌ ${esc(evt.content)}`, '#fca5a5');
        }

        logEl.scrollTop = logEl.scrollHeight;
      }
    }

  } catch (err) {
    statusLog(`❌ Connection error: ${esc(err.message)}`, '#fca5a5');
  }

  isRunning = false;
  btn.disabled = false;
  spinner.style.display = 'none';
  btnTxt.textContent = '▶ Run & Auto-Fix Everything';
}

// ── On load ───────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
  checkServer();

  // Load any pending text from context menu
  const stored = await chrome.storage.local.get('pendingText');
  if (stored.pendingText) {
    document.getElementById('responseText').value = stored.pendingText;
    chrome.storage.local.remove('pendingText');
  }
});
