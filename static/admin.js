// SupportX AI — Admin Dashboard

// ── Admin login gate ──────────────────────────────────────────────────────────
// Server-side login: the token is sent with every /api/admin request.
const _origFetch = window.fetch.bind(window);
window.fetch = (url, opts = {}) => {
  const isAdminApi = typeof url === 'string' && url.startsWith('/api/admin/') && url !== '/api/admin/login';
  const hadToken = !!sessionStorage.getItem('adminToken');
  if (isAdminApi) {
    opts.headers = Object.assign({}, opts.headers, { 'X-Admin-Token': sessionStorage.getItem('adminToken') || '' });
  }
  return _origFetch(url, opts).then(r => {
    // Only a request that was sent WITH a token can mean "session expired"; requests fired before sign-in must not re-open the gate.
    if (r.status === 401 && isAdminApi && hadToken) {
      sessionStorage.removeItem('adminToken');
      document.getElementById('loginGate').style.display = 'flex';
    }
    return r;
  });
};

async function adminLogin() {
  const user = document.getElementById('loginUser').value.trim();
  const pass = document.getElementById('loginPass').value;
  const r = await _origFetch('/api/admin/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: user, password: pass })
  });
  if (r.ok) {
    const d = await r.json();
    sessionStorage.setItem('adminToken', d.token);
    document.getElementById('loginGate').style.display = 'none';
    document.getElementById('loginError').style.display = 'none';
    if (typeof loadOverview === 'function') { loadOverview(); loadChats(); loadTickets(); }
  } else {
    document.getElementById('loginError').style.display = 'block';
  }
}

// Allow Enter key on login form
sessionStorage.removeItem('adminToken'); // always require a fresh sign-in when the console is opened
document.addEventListener('DOMContentLoaded', () => {
  ['loginUser','loginPass'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('keydown', e => { if (e.key === 'Enter') adminLogin(); });
  });
  // If already authenticated this session, skip gate

});

const socket = io();
let currentAgentId   = null;
let currentAgentName = null;
let currentSessionId = null;
let currentTicketId  = null;
let sentimentChart   = null;
let resolutionChart  = null;

// ── Tab navigation ────────────────────────────────────────────────────────────
document.querySelectorAll('.nav-item').forEach(item => {
  item.addEventListener('click', e => {
    e.preventDefault();
    const tab = item.dataset.tab;
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
    item.classList.add('active');
    document.getElementById(`tab-${tab}`).classList.add('active');
    document.getElementById('tabTitle').textContent =
      item.querySelector('span').textContent;
    if (tab === 'overview')  loadOverview();
    if (tab === 'chats')     loadChats();
    if (tab === 'tickets')   loadTickets();
    if (tab === 'agents')    loadAgents();
    if (tab === 'settings')  loadSettings();
  });
});

// ── On load ───────────────────────────────────────────────────────────────────
window.addEventListener('DOMContentLoaded', () => {
  loadOverview();
  loadChats();
  loadTickets();
  loadAgents();
  loadSettings();
  // Refresh overview every 30s
  setInterval(loadOverview, 30000);
  setInterval(loadAgents,   15000);
});

// ── Overview ──────────────────────────────────────────────────────────────────
async function loadOverview() {
  try {
    const r = await fetch('/api/admin/stats');
    const d = await r.json();
    document.getElementById('statTotal').textContent     = d.total_sessions   || 0;
    document.getElementById('statResolved').textContent  = d.bot_resolved     || 0;
    document.getElementById('statEscalated').textContent = `${d.escalated||0} / ${d.open_tickets||0}`;
    document.getElementById('statAvgTime').textContent   = d.active_now !== undefined ? `${d.active_now} online` : '—';
    document.getElementById('liveCount').textContent     = `${d.active_now || 0} active users`;
    document.getElementById('chatBadge').textContent     = d.total_sessions   || 0;
    document.getElementById('ticketBadge').textContent   = d.open_tickets     || 0;
    // Sentiment breakdown
    const sc = d.sentiment_counts || {};
    document.getElementById('statPositive').textContent = sc.positive || 0;
    document.getElementById('statNegative').textContent = sc.negative || 0;
    document.getElementById('statNeutral').textContent  = sc.neutral  || 0;
    const total = d.total_sessions || 0;
    const resRate = total > 0 ? Math.round((d.bot_resolved / total) * 100) : 0;
    document.getElementById('statResRate').textContent = `${resRate}%`;
    renderSentimentChart(d.sentiment_trend || []);
    renderResolutionChart(d.bot_resolved || 0, d.escalated || 0);
  } catch(e) { console.error('Overview load failed', e); }
}

function renderSentimentChart(trend) {
  const ctx = document.getElementById('sentimentChart').getContext('2d');
  if (sentimentChart) sentimentChart.destroy();
  sentimentChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels: trend.map(t => t.hour || t.date || ''),
      datasets: [
        { label:'Positive', data: trend.map(t => t.positive||0), borderColor:'#10b981', tension:.4, fill:false },
        { label:'Negative', data: trend.map(t => t.negative||0), borderColor:'#ef4444', tension:.4, fill:false },
        { label:'Neutral',  data: trend.map(t => t.neutral||0),  borderColor:'#64748b', tension:.4, fill:false },
      ]
    },
    options: {
      responsive:true,
      plugins:{ legend:{ labels:{ color:'#5a6b85', font:{size:11} } } },
      scales:{
        x:{ ticks:{color:'#6b7a90'}, grid:{color:'#eef2f8'} },
        y:{ ticks:{color:'#6b7a90'}, grid:{color:'#e3e8f0'} }
      }
    }
  });
}

function renderResolutionChart(resolved, escalated) {
  const ctx = document.getElementById('resolutionChart').getContext('2d');
  if (resolutionChart) resolutionChart.destroy();
  resolutionChart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: ['Bot Resolved', 'Escalated'],
      datasets:[{ data:[resolved, escalated], backgroundColor:['#10b981','#ef4444'], borderWidth:0 }]
    },
    options: {
      responsive:true,
      plugins:{ legend:{ labels:{ color:'#5a6b85', font:{size:12} } } }
    }
  });
}

// ── Chats ─────────────────────────────────────────────────────────────────────
let allChats = [];
async function loadChats() {
  try {
    const r = await fetch('/api/admin/sessions');
    allChats = await r.json();
    renderChats(allChats);
  } catch(e) { console.error('Chats load failed', e); }
}

function renderChats(chats) {
  const el = document.getElementById('chatList');
  if (!chats.length) { el.innerHTML = '<p style="color:#64748b;text-align:center;padding:40px">No conversations yet</p>'; return; }
  el.innerHTML = chats.map(c => {
    const history = c.conversation_history || [];
    const last    = history.length ? history[history.length-1] : null;
    const preview = last ? (last.user || last.bot || '').substring(0,80) : 'No messages';
    const sentiments = (c.sentiment_history || []).map(s => s.sentiment);
    const dominant  = sentiments.length ? mostCommon(sentiments) : 'NEUTRAL';
    const time = c.last_activity ? new Date(c.last_activity*1000).toLocaleString() : '';
    return `
      <div class="chat-item ${c.is_escalated ? 'escalated':''}" onclick="openChat('${c.session_id}')">
        <div class="chat-meta">
          <span class="chat-id"><i class="fas fa-user" style="font-size:11px;margin-right:6px"></i>${c.session_id}</span>
          <span class="chat-preview">${escHtml(preview)}</span>
          <span class="chat-time">${time}</span>
        </div>
        <div class="chat-badges">
          ${c.is_escalated ? '<span class="badge-escalated">Escalated</span>' : ''}
          <span class="badge-sentiment ${dominant}">${dominant}</span>
          <span style="font-size:12px;color:#64748b">${history.length} msgs</span>
        </div>
      </div>`;
  }).join('');
}

function filterChats() {
  const q      = document.getElementById('chatSearch').value.toLowerCase();
  const filter = document.getElementById('chatFilter').value;
  let filtered = allChats;
  if (filter === 'escalated') filtered = filtered.filter(c => c.is_escalated);
  if (filter === 'active')    filtered = filtered.filter(c => {
    const age = Date.now()/1000 - (c.last_activity||0);
    return age < 300; // active in last 5 min
  });
  if (q) filtered = filtered.filter(c => c.session_id.toLowerCase().includes(q));
  renderChats(filtered);
}

async function openChat(sessionId) {
  currentSessionId = sessionId;
  try {
    const r = await fetch(`/api/admin/session/${sessionId}`);
    const d = await r.json();
    document.getElementById('modalTitle').textContent = `Session: ${sessionId}`;
    const body = document.getElementById('modalBody');
    const history = d.conversation_history || [];
    body.innerHTML = history.length ? history.map(msg => {
      if (msg.user) return msgRow('user', msg.user, msg.timestamp);
      if (msg.bot)  return msgRow('bot',  msg.bot,  msg.timestamp);
      if (msg.agent) return msgRow('agent', msg.agent, msg.timestamp);
      return '';
    }).join('') : '<p style="color:#64748b;text-align:center;padding:20px">No messages</p>';
    // Show agent reply panel if agent is online and session is escalated
    const replyPanel = document.getElementById('agentReplyPanel');
    replyPanel.style.display = (currentAgentId && d.is_escalated) ? 'block' : 'none';
    document.getElementById('chatModal').classList.add('open');
    body.scrollTop = body.scrollHeight;
  } catch(e) { console.error('Open chat failed', e); }
}

function msgRow(type, text, ts) {
  const time = ts ? new Date(ts*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}) : '';
  const label = type === 'bot' ? 'SupportX AI' : type === 'agent' ? 'Support Agent' : 'User';
  return `
    <div class="msg-row ${type}">
      <div>
        <div class="msg-label">${label}</div>
        <div class="msg-bubble">${escHtml(text)}</div>
        <div class="msg-time">${time}</div>
      </div>
    </div>`;
}

function closeChatModal(e) {
  if (!e || e.target.id === 'chatModal') {
    document.getElementById('chatModal').classList.remove('open');
    currentSessionId = null;
  }
}

async function deleteSession(sessionId) {
  if (!sessionId) return;
  if (!confirm(`Delete session ${sessionId}? This cannot be undone.`)) return;
  await fetch(`/api/admin/session/${sessionId}`, { method:'DELETE' });
  closeChatModal();
  loadChats();
  loadOverview();
}

async function deleteAllChats() {
  if (!confirm('Delete ALL conversations? This cannot be undone.')) return;
  await fetch('/api/admin/sessions', { method:'DELETE' });
  loadChats();
  loadOverview();
}

// ── Tickets ───────────────────────────────────────────────────────────────────
async function loadTickets() {
  try {
    const filter = document.getElementById('ticketFilter')?.value || 'all';
    const r = await fetch(`/api/admin/tickets?status=${filter}`);
    const tickets = await r.json();
    const el = document.getElementById('ticketList');
    if (!tickets.length) {
      el.innerHTML = '<p style="color:#64748b;text-align:center;padding:40px">No tickets</p>';
      return;
    }
    el.innerHTML = tickets.map(t => `
      <div class="ticket-item ${t.status}">
        <div class="ticket-info">
          <span class="ticket-id">🎫 ${t.ticket_id}</span>
          <span class="ticket-meta">Session: ${t.session_id} · Reason: ${t.trigger_reason||'—'} · ${t.agent_name ? 'Agent: '+t.agent_name : 'Unassigned'}</span>
          <span class="ticket-meta">${t.created_at ? new Date(t.created_at).toLocaleString() : ''}</span>
        </div>
        <div style="display:flex;gap:8px;align-items:center">
          <span class="ticket-status ${t.status}">${t.status}</span>
          <button class="btn-take" onclick="openChat('${t.session_id}')">View Chat</button>
          ${t.status !== 'resolved' && currentAgentId ? `<button class="btn-takeover" onclick="takeOverTicket('${t.ticket_id}','${t.session_id}')"><i class="fas fa-headset"></i> Take Over</button>` : ''}
          ${t.status !== 'resolved' ? `<button class="btn-take" style="background:#10b981" onclick="resolveTicket('${t.ticket_id}')">Resolve</button>` : ''}
        </div>
      </div>`).join('');
  } catch(e) { console.error('Tickets load failed', e); }
}

async function takeOverTicket(ticketId, sessionId) {
  if (!currentAgentId) { alert('You must be logged in as an agent to take over a ticket.'); return; }
  currentTicketId = ticketId;
  // Emit agent_takeover so user gets notified
  socket.emit('agent_takeover', {
    ticket_id:  ticketId,
    session_id: sessionId,
    agent_id:   currentAgentId,
    agent_name: currentAgentName
  });
  // Also call assign API
  await fetch(`/api/admin/ticket/${ticketId}/assign`, {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ agent_id: currentAgentId })
  });
  showToast(`✅ You've taken over ticket ${ticketId}`);
  loadTickets();
  // Open the chat so agent can reply immediately
  openChat(sessionId);
}

async function resolveTicket(ticketId) {
  await fetch(`/api/admin/ticket/${ticketId}/resolve`, { method:'POST' });
  loadTickets();
  loadOverview();
}

// ── Agents ────────────────────────────────────────────────────────────────────
async function loadAgents() {
  try {
    const r = await fetch('/api/admin/agents');
    const agents = await r.json();
    const el = document.getElementById('agentsGrid');
    el.innerHTML = agents.map(a => `
      <div class="agent-card">
        <div class="agent-avatar"><i class="fas fa-user-tie"></i></div>
        <div class="agent-name">${a.name}</div>
        <div class="agent-status">
          <span class="dot ${a.is_online ? 'online':'offline'}"></span>
          <span style="color:${a.is_online ? '#10b981':'#6b7280'}">${a.is_online ? 'Online':'Offline'}</span>
        </div>
        <div class="agent-tickets">${a.open_tickets || 0} open tickets</div>
      </div>`).join('');
  } catch(e) { console.error('Agents load failed', e); }
}

// ── Settings ──────────────────────────────────────────────────────────────────
async function loadSettings() {
  try {
    const r = await fetch('/api/admin/escalation-config');
    const d = await r.json();
    document.getElementById('cfgLimit').value       = d.failed_response_limit || 3;
    document.getElementById('cfgThreshold').value   = Math.round((d.sentiment_threshold||0.85)*100);
    document.getElementById('cfgOnNegative').checked = d.escalate_on_negative !== false;
    document.getElementById('cfgKeywords').value    = (d.escalate_on_keywords||[]).join('\n');
  } catch(e) {}
}

async function saveSettings() {
  const payload = {
    failed_response_limit: parseInt(document.getElementById('cfgLimit').value),
    sentiment_threshold:   parseInt(document.getElementById('cfgThreshold').value)/100,
    escalate_on_negative:  document.getElementById('cfgOnNegative').checked,
    escalate_on_keywords:  document.getElementById('cfgKeywords').value.split('\n').map(s=>s.trim()).filter(Boolean),
  };
  await fetch('/api/admin/escalation-config', {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)
  });
  const saved = document.getElementById('settingsSaved');
  saved.style.display = 'inline';
  setTimeout(() => saved.style.display = 'none', 2500);
}

// ── Agent login / logout ──────────────────────────────────────────────────────
async function agentLogin() {
  const agentId  = document.getElementById('agentSelect').value;
  const pwEl = document.getElementById('agentPassword');
  const auto = pwEl.dataset.auto === '1';
  if (!agentId || !pwEl.value) { alert('Select an agent first'); return; }
  const r = await fetch('/api/admin/agent/login', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify(auto ? { agent_id: agentId, auto: true } : { agent_id: agentId, password: pwEl.value })
  });
  const d = await r.json();
  if (d.success) {
    currentAgentId   = agentId;
    currentAgentName = d.name;
    document.getElementById('agentLoginArea').style.display  = 'none';
    document.getElementById('agentOnlineArea').style.display = 'block';
    document.getElementById('agentOnlineName').textContent   = `🟢 ${d.name} (Online)`;
    document.getElementById('agentStatusDot').classList.add('online');
    socket.emit('agent_online', { agent_id: agentId, name: d.name });
    loadAgents();
  } else {
    alert('Invalid credentials');
  }
}

async function agentLogout() {
  if (!currentAgentId) return;
  await fetch('/api/admin/agent/logout', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({ agent_id: currentAgentId })
  });
  socket.emit('agent_offline', { agent_id: currentAgentId });
  currentAgentId   = null;
  currentAgentName = null;
  document.getElementById('agentLoginArea').style.display  = 'block';
  document.getElementById('agentOnlineArea').style.display = 'none';
  document.getElementById('agentStatusDot').classList.remove('online');
  document.getElementById('agentPassword').value = '';
  loadAgents();
}

// ── Agent reply ───────────────────────────────────────────────────────────────
function sendAgentReply() {
  const text = document.getElementById('agentReplyText').value.trim();
  if (!text || !currentSessionId || !currentAgentId) return;
  socket.emit('agent_message', {
    session_id: currentSessionId,
    agent_id:   currentAgentId,
    message:    text
  });
  document.getElementById('agentReplyText').value = '';
  // Append to modal immediately
  const body = document.getElementById('modalBody');
  body.insertAdjacentHTML('beforeend', msgRow('agent', text, Date.now()/1000));
  body.scrollTop = body.scrollHeight;
}

function resolveAndHandBack() {
  if (!currentSessionId || !currentAgentId) return;
  if (!confirm('Mark this session as resolved and hand back to the bot?')) return;
  socket.emit('agent_resolve', {
    session_id: currentSessionId,
    ticket_id:  currentTicketId || null,
    agent_id:   currentAgentId
  });
  closeChatModal();
  loadTickets();
  loadOverview();
  showToast('✅ Session resolved — bot has taken over');
}

// ── Socket.IO events ──────────────────────────────────────────────────────────
socket.on('new_ticket', data => {
  showToast(`🎫 New ticket: ${data.ticket_id} — ${data.trigger_reason}`);
  loadTickets();
  loadOverview();
  document.getElementById('ticketBadge').textContent =
    parseInt(document.getElementById('ticketBadge').textContent||0) + 1;
});

socket.on('ticket_assigned', data => {
  showToast(`👤 ${data.agent_name} took over ticket ${data.ticket_id}`);
  loadTickets();
  loadAgents();
});

socket.on('session_update', () => {
  loadOverview();
});

// User replied while agent modal is open — show it live
socket.on('user_reply', data => {
  if (data.session_id === currentSessionId) {
    const body = document.getElementById('modalBody');
    if (body) {
      body.insertAdjacentHTML('beforeend', msgRow('user', data.message, Date.now()/1000));
      body.scrollTop = body.scrollHeight;
    }
  }
});

// ── Helpers ───────────────────────────────────────────────────────────────────
function showToast(msg) {
  document.getElementById('toastMsg').textContent = msg;
  const t = document.getElementById('toast');
  t.style.display = 'flex';
  setTimeout(() => t.style.display = 'none', 6000);
}
function dismissToast() { document.getElementById('toast').style.display = 'none'; }

function escHtml(str) {
  return String(str||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function mostCommon(arr) {
  const freq = {};
  arr.forEach(v => freq[v] = (freq[v]||0)+1);
  return Object.keys(freq).sort((a,b) => freq[b]-freq[a])[0] || 'NEUTRAL';
}


// Picking an agent fills the password box automatically (the console is already signed in as admin).
function autofillAgent() {
  const sel = document.getElementById('agentSelect');
  const pw = document.getElementById('agentPassword');
  if (sel.value) { pw.value = '••••••••'; pw.dataset.auto = '1'; }
  else { pw.value = ''; pw.dataset.auto = ''; }
}

// Hosted (serverless) deployments: show the info icon explaining the limits.
fetch('/api/config').then(r => r.json()).then(c => {
  if (c && c.realtime === false) document.getElementById('hostedInfo').style.display = 'inline-block';
}).catch(() => {});
document.addEventListener('click', e => {
  const w = document.getElementById('hostedInfo');
  if (w && !w.contains(e.target)) w.classList.remove('open');
});
