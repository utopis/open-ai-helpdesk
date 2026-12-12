"""Embeddable zero-dependency live chat widget served at /widget.js."""

from __future__ import annotations

import json


def render_widget_js(brand_name: str) -> str:
    """Return a self-contained vanilla JS live chat widget that posts into /api/webhooks/live-chat."""
    brand_json = json.dumps(brand_name)
    return f"""(function () {{
  if (window.__openAiHelpdeskLoaded) return;
  window.__openAiHelpdeskLoaded = true;

  var scriptEl = document.currentScript;
  var baseUrl = '';
  if (scriptEl && scriptEl.src) {{
    try {{
      var u = new URL(scriptEl.src);
      baseUrl = u.origin;
    }} catch (e) {{}}
  }}
  var brandName = (scriptEl && scriptEl.getAttribute('data-brand')) || {brand_json};
  var storageKey = 'oah_chat_ticket_id';
  var ticketId = null;
  try {{ ticketId = localStorage.getItem(storageKey); }} catch (e) {{}}

  var root = document.createElement('div');
  root.id = 'open-ai-helpdesk-widget';
  root.style.cssText = 'position:fixed;bottom:20px;right:20px;z-index:2147483000;font-family:Inter,system-ui,-apple-system,sans-serif;';

  var btn = document.createElement('button');
  btn.type = 'button';
  btn.setAttribute('aria-label', 'Open live support chat');
  btn.textContent = 'Chat with ' + brandName;
  btn.style.cssText = 'background:#6366f1;color:#fff;border:none;border-radius:999px;padding:12px 18px;font-size:14px;font-weight:600;cursor:pointer;box-shadow:0 10px 25px rgba(0,0,0,0.35);';

  var panel = document.createElement('div');
  panel.style.cssText = 'display:none;width:340px;max-width:calc(100vw - 32px);height:460px;background:#111114;color:#f4f4f6;border:1px solid rgba(255,255,255,0.12);border-radius:14px;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,0.55);flex-direction:column;margin-bottom:12px;';

  panel.innerHTML =
    '<div style="padding:14px 16px;background:#18181d;border-bottom:1px solid rgba(255,255,255,0.08);display:flex;align-items:center;justify-content:space-between;">' +
      '<div><div style="font-size:13px;font-weight:600;">' + brandName + ' Support</div><div style="font-size:11px;color:#9496a1;">Live AI + Human Helpdesk</div></div>' +
      '<button id="oah-close" type="button" style="background:none;border:none;color:#9496a1;font-size:18px;cursor:pointer;">&times;</button>' +
    '</div>' +
    '<div id="oah-messages" style="flex:1;overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:8px;font-size:13px;">' +
      '<div style="background:#18181d;border:1px solid rgba(255,255,255,0.08);padding:10px 12px;border-radius:10px;max-width:85%;">Hi! Ask about your order status, returns, or any product question.</div>' +
    '</div>' +
    '<form id="oah-form" style="padding:10px;border-top:1px solid rgba(255,255,255,0.08);background:#18181d;display:flex;flex-direction:column;gap:6px;">' +
      '<div style="display:flex;gap:6px;">' +
        '<input id="oah-name" type="text" placeholder="Your name" required style="flex:1;min-width:0;background:#111114;color:#f4f4f6;border:1px solid rgba(255,255,255,0.12);border-radius:8px;padding:7px 9px;font-size:12px;" />' +
        '<input id="oah-email" type="email" placeholder="Email (optional)" style="flex:1;min-width:0;background:#111114;color:#f4f4f6;border:1px solid rgba(255,255,255,0.12);border-radius:8px;padding:7px 9px;font-size:12px;" />' +
      '</div>' +
      '<div style="display:flex;gap:6px;">' +
        '<input id="oah-body" type="text" placeholder="Type a message..." required style="flex:1;min-width:0;background:#111114;color:#f4f4f6;border:1px solid rgba(255,255,255,0.12);border-radius:8px;padding:8px 10px;font-size:13px;" />' +
        '<button type="submit" style="background:#6366f1;color:#fff;border:none;border-radius:8px;padding:8px 14px;font-size:13px;font-weight:600;cursor:pointer;">Send</button>' +
      '</div>' +
    '</form>';

  root.appendChild(panel);
  root.appendChild(btn);
  document.body.appendChild(root);

  var msgList = panel.querySelector('#oah-messages');
  var form = panel.querySelector('#oah-form');
  var closeBtn = panel.querySelector('#oah-close');
  var nameInput = panel.querySelector('#oah-name');
  var emailInput = panel.querySelector('#oah-email');
  var bodyInput = panel.querySelector('#oah-body');

  function renderMessages(messages) {{
    if (!messages || !messages.length) return;
    msgList.innerHTML = '';
    messages.forEach(function (m) {{
      if (m.is_internal) return;
      var bubble = document.createElement('div');
      var isCust = m.sender_type === 'customer';
      bubble.style.cssText = 'padding:9px 11px;border-radius:10px;max-width:85%;white-space:pre-wrap;line-height:1.4;' +
        (isCust
          ? 'align-self:flex-end;background:#6366f1;color:#fff;'
          : 'align-self:flex-start;background:#18181d;border:1px solid rgba(255,255,255,0.08);color:#f4f4f6;');
      bubble.textContent = m.body;
      msgList.appendChild(bubble);
    }});
    msgList.scrollTop = msgList.scrollHeight;
  }}

  function pollThread() {{
    if (!ticketId) return;
    fetch(baseUrl + '/api/widget/thread/' + encodeURIComponent(ticketId))
      .then(function (r) {{ return r.ok ? r.json() : null; }})
      .then(function (data) {{
        if (data && data.messages) renderMessages(data.messages);
      }})
      .catch(function () {{}});
  }}

  btn.addEventListener('click', function () {{
    var open = panel.style.display === 'flex';
    panel.style.display = open ? 'none' : 'flex';
    if (!open && ticketId) pollThread();
  }});

  closeBtn.addEventListener('click', function () {{
    panel.style.display = 'none';
  }});

  form.addEventListener('submit', function (e) {{
    e.preventDefault();
    var text = bodyInput.value.trim();
    var name = nameInput.value.trim() || 'Store Visitor';
    var email = emailInput.value.trim() || null;
    if (!text) return;
    bodyInput.value = '';

    fetch(baseUrl + '/api/webhooks/live-chat', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{
        ticket_id: ticketId,
        customer_name: name,
        customer_email: email,
        body: text
      }})
    }})
      .then(function (r) {{ return r.json(); }})
      .then(function (data) {{
        if (data && data.ticket && data.ticket.id) {{
          ticketId = data.ticket.id;
          try {{ localStorage.setItem(storageKey, ticketId); }} catch (err) {{}}
          renderMessages(data.ticket.messages || []);
        }}
      }})
      .catch(function () {{}});
  }});

  setInterval(function () {{
    if (panel.style.display === 'flex' && ticketId) pollThread();
  }}, 8000);
}})();
"""
