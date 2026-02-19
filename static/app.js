/* ═══════════════════════════════════════════════
   Dash — Shared Frontend Logic
   ═══════════════════════════════════════════════ */

const API_BASE = '';
let USER_ID = localStorage.getItem('dash_customer_id') || 'CUST-0001';
let chatSessionId = null;
let chatOpen = false;

/* ─── DARK MODE ─── */

function initTheme() {
  const saved = localStorage.getItem('dash_theme');
  if (saved === 'dark') document.documentElement.setAttribute('data-theme', 'dark');
}
initTheme();

function toggleTheme() {
  const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
  if (isDark) {
    document.documentElement.removeAttribute('data-theme');
    localStorage.setItem('dash_theme', 'light');
  } else {
    document.documentElement.setAttribute('data-theme', 'dark');
    localStorage.setItem('dash_theme', 'dark');
  }
  const btn = document.querySelector('.theme-toggle');
  if (btn) btn.textContent = isDark ? '🌙' : '☀️';
}

/* ─── AUTH NAV + THEME + CART + NOTIFICATIONS + LANGUAGE ─── */

(function injectNavExtras() {
  const token = localStorage.getItem('dash_token');
  const navLinks = document.querySelector('.nav-links');
  if (!navLinks) return;

  const existing = navLinks.querySelector('.auth-link');
  if (existing) return;

  // Language selector
  const LANG_LABELS = { en: 'English', es: 'Espanol', tr: 'Turkce', fr: 'Francais', de: 'Deutsch' };
  const lang = document.createElement('select');
  lang.className = 'lang-select';
  lang.innerHTML = '<option value="en">EN</option><option value="es">ES</option><option value="tr">TR</option><option value="fr">FR</option><option value="de">DE</option>';
  lang.value = localStorage.getItem('dash_lang') || 'en';
  lang.onchange = () => {
    localStorage.setItem('dash_lang', lang.value);
    showToast(`Language: ${LANG_LABELS[lang.value] || lang.value}`);
  };
  navLinks.appendChild(lang);

  // Theme toggle
  const themeBtn = document.createElement('button');
  themeBtn.className = 'theme-toggle';
  themeBtn.textContent = document.documentElement.getAttribute('data-theme') === 'dark' ? '☀️' : '🌙';
  themeBtn.onclick = toggleTheme;
  navLinks.appendChild(themeBtn);

  // Notification bell
  if (token) {
    const notifWrap = document.createElement('div');
    notifWrap.style.cssText = 'position:relative;display:inline-block';
    notifWrap.innerHTML = `<button class="notif-btn" onclick="toggleNotifications(this)">🔔<span class="notif-badge" id="notif-count" style="display:none">0</span></button><div class="notif-dropdown" id="notif-dropdown"></div>`;
    navLinks.appendChild(notifWrap);
    loadNotificationCount();
  }

  // Cart icon
  const cartA = document.createElement('a');
  cartA.href = '/cart';
  cartA.className = 'cart-link';
  cartA.innerHTML = '🛒<span class="cart-count" id="cart-count" style="display:none">0</span>';
  navLinks.appendChild(cartA);
  if (token) loadCartCount();

  // Auth link
  const a = document.createElement('a');
  a.className = 'auth-link';
  if (token) {
    a.href = '/profile';
    a.textContent = localStorage.getItem('dash_name')?.split(' ')[0] || 'Account';
    a.style.fontWeight = '600';
  } else {
    a.href = '/login';
    a.textContent = 'Sign In';
  }
  navLinks.appendChild(a);
})();

async function loadCartCount() {
  const token = localStorage.getItem('dash_token');
  if (!token) return;
  try {
    const res = await fetch(`${API_BASE}/v1/cart?token=${token}`);
    const data = await res.json();
    const badge = document.getElementById('cart-count');
    if (badge && data.item_count > 0) {
      badge.textContent = data.item_count;
      badge.style.display = 'grid';
    }
  } catch {}
}

async function loadNotificationCount() {
  const token = localStorage.getItem('dash_token');
  if (!token) return;
  try {
    const res = await fetch(`${API_BASE}/v1/notifications?token=${token}&limit=10`);
    const data = await res.json();
    const badge = document.getElementById('notif-count');
    if (badge && data.unread_count > 0) {
      badge.textContent = data.unread_count;
      badge.style.display = 'grid';
    }
  } catch {}
}

async function toggleNotifications(btn) {
  const dd = document.getElementById('notif-dropdown');
  if (dd.classList.contains('show')) {
    dd.classList.remove('show');
    return;
  }
  const token = localStorage.getItem('dash_token');
  if (!token) return;
  try {
    const res = await fetch(`${API_BASE}/v1/notifications?token=${token}&limit=15`);
    const data = await res.json();
    if (!data.notifications.length) {
      dd.innerHTML = '<div style="padding:20px;text-align:center;color:var(--text-tertiary);font-size:13px">No notifications yet</div>';
    } else {
      dd.innerHTML = data.notifications.map(n => `
        <div class="notif-item ${n.is_read ? '' : 'unread'}" onclick="${n.reference_id ? `window.location='/order/${n.reference_id}'` : ''}">
          <h4>${escapeHtml(n.title)}</h4>
          <p>${escapeHtml(n.body || '')}</p>
          <div class="time">${timeAgo(n.created_at)}</div>
        </div>
      `).join('');
    }
    dd.classList.add('show');
    if (data.unread_count > 0) {
      fetch(`${API_BASE}/v1/notifications/read?token=${token}`, { method: 'POST' });
      const badge = document.getElementById('notif-count');
      if (badge) badge.style.display = 'none';
    }
  } catch {}
}

document.addEventListener('click', (e) => {
  const dd = document.getElementById('notif-dropdown');
  if (dd && !e.target.closest('.notif-btn') && !e.target.closest('.notif-dropdown')) {
    dd.classList.remove('show');
  }
});

function timeAgo(dateStr) {
  const d = new Date(dateStr);
  const diff = Math.floor((Date.now() - d.getTime()) / 1000);
  if (diff < 60) return 'Just now';
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

/* ─── CORE UTILS ─── */

async function api(path) {
  const res = await fetch(`${API_BASE}${path}`);
  return res.json();
}

function formatPrice(n) {
  return `$${Number(n).toFixed(2)}`;
}

function renderProductCard(p) {
  const hasSale = p.sale_price && p.sale_price < p.price;
  const colorDots = (p.colors || []).slice(0, 5).map(c => {
    const hex = guessColorHex(c);
    return `<span class="color-dot" style="background:${hex}" title="${c}"></span>`;
  }).join('');

  return `
    <a href="/product/${p.product_id}" class="product-card">
      <div class="product-img">
        <div class="product-img-placeholder">📦</div>
        ${hasSale ? '<span class="product-badge">Sale</span>' : ''}
      </div>
      <div class="product-info">
        <div class="product-brand">${p.brand}</div>
        <div class="product-name">${p.name}</div>
        <div class="product-price">
          <span class="current ${hasSale ? 'sale' : ''}">${formatPrice(hasSale ? p.sale_price : p.price)}</span>
          ${hasSale ? `<span class="original">${formatPrice(p.price)}</span>` : ''}
        </div>
        <div class="product-meta">
          <span class="product-rating"><span class="star">★</span> ${p.rating}</span>
          <span>${p.review_count.toLocaleString()} reviews</span>
          ${p.is_free_shipping ? '<span>Free shipping</span>' : ''}
        </div>
        ${colorDots ? `<div class="product-colors">${colorDots}</div>` : ''}
      </div>
    </a>
  `;
}

const COLOR_HEX_MAP = {
  'black': '#1d1d1f', 'white': '#f5f5f7', 'silver': '#c0c0c0', 'gray': '#8e8e93',
  'red': '#ff3b30', 'blue': '#007aff', 'green': '#34c759', 'navy': '#1a2a5e',
  'pink': '#ff6b8a', 'gold': '#d4a853', 'brown': '#8b6f47', 'orange': '#ff9500',
  'purple': '#af52de', 'cream': '#f5f0e8', 'beige': '#e8dcc8', 'olive': '#6d7c3a',
  'burgundy': '#800020', 'charcoal': '#36454f', 'rose': '#e8a0bf', 'teal': '#008080',
  'graphite': '#5c5c5e', 'platinum': '#d9d9d9', 'titanium': '#a0a0a5',
  'indigo': '#3f51b5', 'sage': '#87ae73', 'sand': '#c2b280', 'coral': '#ff7f50',
  'walnut': '#5c4033', 'bamboo': '#d4c5a9', 'steel': '#71797e',
};

function guessColorHex(name) {
  const lower = name.toLowerCase();
  for (const [key, hex] of Object.entries(COLOR_HEX_MAP)) {
    if (lower.includes(key)) return hex;
  }
  return '#d2d2d7';
}

/* ─── ADD TO CART ─── */

async function addToCart(productId, color, size) {
  const token = localStorage.getItem('dash_token');
  if (!token) { window.location = '/login'; return; }
  try {
    const res = await fetch(`${API_BASE}/v1/cart?token=${token}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ product_id: productId, quantity: 1, selected_color: color || null, selected_size: size || null }),
    });
    if (res.ok) {
      const badge = document.getElementById('cart-count');
      if (badge) {
        const cur = parseInt(badge.textContent) || 0;
        badge.textContent = cur + 1;
        badge.style.display = 'grid';
      }
      showToast('Added to cart');
    }
  } catch {}
}

/* ─── WISHLIST TOGGLE ─── */

async function toggleWishlist(productId, btn) {
  const token = localStorage.getItem('dash_token');
  if (!token) { window.location = '/login'; return; }
  const isFav = btn.classList.contains('is-fav');
  try {
    if (isFav) {
      await fetch(`${API_BASE}/v1/wishlist/${productId}?token=${token}`, { method: 'DELETE' });
      btn.classList.remove('is-fav');
      showToast('Removed from wishlist');
    } else {
      await fetch(`${API_BASE}/v1/wishlist?token=${token}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: productId }),
      });
      btn.classList.add('is-fav');
      showToast('Added to wishlist');
    }
  } catch {}
}

/* ─── TOAST ─── */

function showToast(msg) {
  let toast = document.getElementById('toast-msg');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'toast-msg';
    toast.style.cssText = 'position:fixed;bottom:100px;left:50%;transform:translateX(-50%);background:var(--text-primary);color:var(--bg);padding:10px 24px;border-radius:980px;font-size:14px;font-weight:500;z-index:10000;opacity:0;transition:opacity 0.3s;pointer-events:none';
    document.body.appendChild(toast);
  }
  toast.textContent = msg;
  toast.style.opacity = '1';
  setTimeout(() => { toast.style.opacity = '0'; }, 2000);
}

/* ─── AUTOCOMPLETE ─── */

let acTimeout = null;
function initAutocomplete(inputEl, listEl) {
  if (!inputEl || !listEl) return;
  inputEl.addEventListener('input', () => {
    clearTimeout(acTimeout);
    const q = inputEl.value.trim();
    if (q.length < 2) { listEl.classList.remove('show'); return; }
    acTimeout = setTimeout(async () => {
      try {
        const res = await fetch(`${API_BASE}/v1/suggestions?q=${encodeURIComponent(q)}`);
        const data = await res.json();
        if (!data.suggestions.length) { listEl.classList.remove('show'); return; }
        listEl.innerHTML = data.suggestions.map(s => `
          <div class="autocomplete-item" onclick="handleSuggestion('${escapeHtml(s.text)}', '${s.type}')">
            <span>${escapeHtml(s.text)}</span>
            <span class="type-tag">${s.type}</span>
          </div>
        `).join('');
        listEl.classList.add('show');
      } catch {}
    }, 200);
  });
  inputEl.addEventListener('blur', () => {
    setTimeout(() => listEl.classList.remove('show'), 200);
  });
}

function handleSuggestion(text, type) {
  const searchInput = document.getElementById('store-search');
  if (searchInput) {
    searchInput.value = text;
    searchInput.dispatchEvent(new Event('input', { bubbles: true }));
  }
}

/* ─── CHAT WIDGET ─── */

const QUICK_ACTIONS = [
  { icon: '📦', label: 'Where is my order?', msg: 'Where is my order?' },
  { icon: '🔄', label: 'Return an item', msg: 'I want to return an item' },
  { icon: '❌', label: 'Cancel order', msg: 'I want to cancel my order' },
  { icon: '💳', label: 'Payment info', msg: 'What is my payment status?' },
  { icon: '🛍️', label: 'My orders', msg: 'Show me my orders' },
  { icon: '📋', label: 'Shipping policy', msg: 'What is your shipping policy?' },
];

function toggleChat() {
  chatOpen = !chatOpen;
  const panel = document.getElementById('chat-panel');
  const fab = document.getElementById('chat-fab');
  panel.classList.toggle('visible', chatOpen);
  fab.textContent = chatOpen ? '✕' : '💬';

  if (chatOpen) {
    setTimeout(() => document.getElementById('chat-input').focus(), 100);
    loadChatSessions();
  }
}

function buildChatPanel() {
  const existing = document.getElementById('chat-panel');
  if (!existing) return;

  const token = localStorage.getItem('dash_token');
  const userName = localStorage.getItem('dash_name')?.split(' ')[0] || '';

  const quickActionsHtml = QUICK_ACTIONS.map(a =>
    `<button class="quick-action-btn" onclick="sendQuickAction('${escapeHtml(a.msg)}')"><span class="qa-icon">${a.icon}</span>${a.label}</button>`
  ).join('');

  existing.innerHTML = `
    <div class="chat-header">
      <div class="chat-avatar">D</div>
      <div class="chat-header-info">
        <h3>Dash AI</h3>
        <p>Online — ready to help</p>
      </div>
      <div class="chat-header-actions">
        <button class="chat-header-btn" onclick="startNewChat()" title="New chat">＋</button>
      </div>
    </div>
    ${token ? `<div class="chat-sessions-wrapper">
      <button class="chat-sessions-toggle" onclick="toggleHistoryPanel(this)">
        <span>Chat History</span><span class="arrow">▼</span>
      </button>
      <div class="chat-sessions" id="chat-sessions"></div>
    </div>` : ''}
    <div class="chat-quick-actions" id="chat-quick-actions">${quickActionsHtml}</div>
    <div class="chat-messages" id="chat-messages">
      <div class="chat-msg bot">Hi${userName ? ' ' + userName : ''}! I'm Dash AI. How can I help you today?</div>
    </div>
    <div class="chat-input-area">
      <input class="chat-input" id="chat-input" placeholder="Type your message…" onkeydown="if(event.key==='Enter')sendMessage()">
      <button class="chat-send" id="chat-send" onclick="sendMessage()">➤</button>
    </div>
  `;
}

function toggleHistoryPanel(btn) {
  btn.classList.toggle('open');
  const list = document.getElementById('chat-sessions');
  if (list) list.classList.toggle('open');
}

function sendQuickAction(msg) {
  const input = document.getElementById('chat-input');
  if (input) {
    input.value = msg;
    sendMessage();
  }
  const qa = document.getElementById('chat-quick-actions');
  if (qa) qa.style.display = 'none';
}

async function loadChatSessions() {
  const token = localStorage.getItem('dash_token');
  if (!token) return;
  const sessionsEl = document.getElementById('chat-sessions');
  if (!sessionsEl) return;
  try {
    const res = await fetch(`${API_BASE}/v1/chat-sessions?token=${token}`);
    const data = await res.json();
    if (!data.sessions.length) {
      sessionsEl.innerHTML = '<div style="padding:10px 20px;font-size:12px;color:var(--text-tertiary)">No past chats</div>';
    } else {
      sessionsEl.innerHTML = data.sessions.slice(0, 8).map(s => `
        <div class="chat-session-item ${s.session_id === chatSessionId ? 'active' : ''}" onclick="loadChatSession('${s.session_id}')">
          <span class="chat-session-title">${escapeHtml(s.title)}</span>
          <span class="chat-session-date">${s.message_count} msgs</span>
        </div>
      `).join('');
    }
  } catch {}
}

async function loadChatSession(sid) {
  const token = localStorage.getItem('dash_token');
  if (!token) return;
  try {
    const res = await fetch(`${API_BASE}/v1/chat-sessions/${sid}?token=${token}`);
    const data = await res.json();
    chatSessionId = sid;
    const container = document.getElementById('chat-messages');
    container.innerHTML = '';
    for (const m of data.messages || []) {
      const cls = m.role === 'user' ? 'user' : 'bot';
      const formatted = cls === 'bot' ? formatBotMessage(m.content) : escapeHtml(m.content);
      container.innerHTML += `<div class="chat-msg ${cls}">${formatted}</div>`;
    }
    container.scrollTop = container.scrollHeight;
    const qa = document.getElementById('chat-quick-actions');
    if (qa) qa.style.display = 'none';
    loadChatSessions();
  } catch {}
}

function startNewChat() {
  chatSessionId = null;
  const userName = localStorage.getItem('dash_name')?.split(' ')[0] || '';
  const container = document.getElementById('chat-messages');
  if (container) {
    container.innerHTML = `<div class="chat-msg bot">Hi${userName ? ' ' + userName : ''}! I'm Dash AI. How can I help you today?</div>`;
  }
  const qa = document.getElementById('chat-quick-actions');
  if (qa) qa.style.display = 'flex';
  loadChatSessions();
}

async function sendMessage() {
  const input = document.getElementById('chat-input');
  const msg = input.value.trim();
  if (!msg) return;

  input.value = '';

  const qa = document.getElementById('chat-quick-actions');
  if (qa) qa.style.display = 'none';

  const container = document.getElementById('chat-messages');
  container.innerHTML += `<div class="chat-msg user">${escapeHtml(msg)}</div>`;
  container.innerHTML += `<div class="chat-msg typing" id="typing-indicator"><div class="typing-dots"><span></span><span></span><span></span></div></div>`;
  container.scrollTop = container.scrollHeight;

  document.getElementById('chat-send').disabled = true;

  const token = localStorage.getItem('dash_token');
  if (token && chatSessionId) {
    fetch(`${API_BASE}/v1/chat-sessions/save?token=${token}&session_id=${chatSessionId || 'tmp'}&role=user&content=${encodeURIComponent(msg)}`, { method: 'POST' }).catch(() => {});
  }

  try {
    const chosenLang = localStorage.getItem('dash_lang') || 'en';
    const langMap = { en: 'English', es: 'Spanish', tr: 'Turkish', fr: 'French', de: 'German' };
    let finalMsg = msg;
    if (chosenLang !== 'en') {
      finalMsg = `[System note: please reply in ${langMap[chosenLang] || 'English'}]\n\n${msg}`;
    }
    const body = { message: finalMsg, user_id: USER_ID };
    if (chatSessionId) body.session_id = chatSessionId;

    const res = await fetch(`${API_BASE}/v1/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const data = await res.json();

    chatSessionId = data.session_id;

    const typing = document.getElementById('typing-indicator');
    if (typing) typing.remove();

    const formatted = formatBotMessage(data.reply);
    container.innerHTML += `<div class="chat-msg bot">${formatted}</div>`;

    if (data.needs_human_escalation) {
      container.innerHTML += `<div class="chat-msg bot" style="background:#fff3cd;border:1px solid #ffc107;color:#856404;font-size:13px">⚠️ This conversation has been flagged for human review.</div>`;
    }

    if (token) {
      const title = msg.substring(0, 60);
      fetch(`${API_BASE}/v1/chat-sessions/save?token=${token}&session_id=${chatSessionId}&role=bot&content=${encodeURIComponent(data.reply)}&title=${encodeURIComponent(title)}`, { method: 'POST' }).catch(() => {});
    }
  } catch (err) {
    const typing = document.getElementById('typing-indicator');
    if (typing) typing.remove();
    container.innerHTML += `<div class="chat-msg bot">Sorry, I'm having trouble connecting. Please try again.</div>`;
  }

  document.getElementById('chat-send').disabled = false;
  container.scrollTop = container.scrollHeight;
}

document.addEventListener('DOMContentLoaded', buildChatPanel);

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

function formatBotMessage(text) {
  let html = escapeHtml(text);
  html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
  html = html.replace(/\[([^\]]+)\]\((https?:\/\/[^\)]+)\)/g, '<a href="$2" target="_blank" style="color:var(--accent)">$1</a>');
  html = html.replace(/\n/g, '<br>');
  return html;
}
