/* ===================================================================
   AM DEVELOPERS - AI Website Customer Assistant Widget
   =================================================================== */

(function () {
  const STORAGE_KEY = 'am_ai_session_token';
  const VOICE_OUT_KEY = 'am_ai_voice_out';

  document.addEventListener('DOMContentLoaded', function () {
    const launcherBtn = document.getElementById('amAiLauncherBtn');
    const panel = document.getElementById('amAiPanel');
    const closeBtn = document.getElementById('amAiCloseBtn');
    const resetBtn = document.getElementById('amAiResetBtn');
    const voiceOutBtn = document.getElementById('amAiVoiceOutBtn');
    const leadToggleBtn = document.getElementById('amAiLeadToggleBtn');
    const leadCloseBtn = document.getElementById('amAiLeadCloseBtn');
    const leadDrawer = document.getElementById('amAiLeadDrawer');
    const leadForm = document.getElementById('amAiLeadForm');
    const messagesEl = document.getElementById('amAiMessages');
    const quickRepliesEl = document.getElementById('amAiQuickReplies');
    const chatForm = document.getElementById('amAiForm');
    const inputEl = document.getElementById('amAiInput');
    const micBtn = document.getElementById('amAiMicBtn');
    const engineLabelEl = document.getElementById('amAiEngineLabel');

    if (!launcherBtn || !panel || !messagesEl) return;

    let sessionToken = localStorage.getItem(STORAGE_KEY) || '';
    let voiceOutEnabled = localStorage.getItem(VOICE_OUT_KEY) === '1';
    let historyLoaded = false;
    let isSending = false;

    function updateVoiceOutIcon() {
      if (!voiceOutBtn) return;
      voiceOutBtn.classList.toggle('active', voiceOutEnabled);
      voiceOutBtn.innerHTML = voiceOutEnabled
        ? '<i class="bi bi-volume-up-fill"></i>'
        : '<i class="bi bi-volume-mute-fill"></i>';
    }
    updateVoiceOutIcon();

    function speakText(text) {
      if (!voiceOutEnabled || !('speechSynthesis' in window)) return;
      try {
        window.speechSynthesis.cancel();
        const plain = text
          .replace(/\*\*(.*?)\*\*/g, '$1')
          .replace(/\*(.*?)\*/g, '$1')
          .replace(/`(.*?)`/g, '$1')
          .replace(/[•🎉👋💰🧮📁📞🔍💬]/g, '');
        const utter = new SpeechSynthesisUtterance(plain);
        utter.rate = 1.03;
        utter.lang = 'en-IN';
        window.speechSynthesis.speak(utter);
      } catch (_) {}
    }

    function escapeHtml(str) {
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function formatMarkdownLite(raw) {
      let html = escapeHtml(raw || '');
      html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
      html = html.replace(/\*(.+?)\*/g, '<em>$1</em>');
      html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
      html = html.replace(/\n/g, '<br>');
      return html;
    }

    function scrollToBottom() {
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function renderCards(cards) {
      if (!Array.isArray(cards) || cards.length === 0) return null;
      const stack = document.createElement('div');
      stack.className = 'ai-cards-stack';

      cards.forEach(card => {
        const box = document.createElement('div');
        box.className = 'ai-card';

        if (card.type === 'quote') {
          box.innerHTML = `
            <div class="d-flex justify-content-between align-items-center mb-1">
              <strong class="text-white">${escapeHtml(card.title)}</strong>
              <span class="badge bg-info text-dark fw-bold">${escapeHtml(card.price)}</span>
            </div>
            <div class="text-muted mb-2" style="font-size: 0.76rem;">
              <i class="bi bi-clock text-cyan me-1"></i>${escapeHtml(card.timeline)} • ${escapeHtml(card.details)}
            </div>
            <div class="d-flex gap-2">
              <button type="button" class="btn btn-gradient btn-sm py-1 px-2 flex-grow-1 justify-content-center ai-open-lead-btn" style="font-size: 0.76rem;">
                ${escapeHtml(card.cta_label || 'Book Quote')}
              </button>
              ${card.wa_url ? `<a href="${escapeHtml(card.wa_url)}" target="_blank" class="btn btn-whatsapp btn-sm py-1 px-2" style="font-size: 0.76rem;"><i class="bi bi-whatsapp"></i></a>` : ''}
            </div>
          `;
        } else if (card.type === 'inquiry_status') {
          box.innerHTML = `
            <div class="d-flex justify-content-between align-items-center mb-1">
              <strong class="text-cyan">Inquiry #${escapeHtml(card.id)}</strong>
              <span class="badge bg-success">${escapeHtml(card.status)}</span>
            </div>
            <div class="text-white small fw-semibold">${escapeHtml(card.service)}</div>
            <div class="text-muted mb-2" style="font-size: 0.75rem;">Budget: ${escapeHtml(card.budget)}</div>
            <div class="d-flex gap-2">
              <a href="${escapeHtml(card.cta_url)}" class="btn btn-outline-glow btn-sm py-1 px-2 flex-grow-1 justify-content-center" style="font-size: 0.76rem;">
                <i class="bi bi-box-arrow-up-right me-1"></i>${escapeHtml(card.cta_label)}
              </a>
              ${card.wa_url ? `<a href="${escapeHtml(card.wa_url)}" target="_blank" class="btn btn-whatsapp btn-sm py-1 px-2" style="font-size: 0.76rem;"><i class="bi bi-whatsapp"></i></a>` : ''}
            </div>
          `;
        } else if (card.type === 'lead_form_prompt') {
          box.innerHTML = `
            <div class="text-white fw-semibold mb-1">${escapeHtml(card.title)}</div>
            <div class="text-muted mb-2" style="font-size: 0.75rem;">${escapeHtml(card.subtitle)}</div>
            <button type="button" class="btn btn-gradient btn-sm py-1 px-3 w-100 justify-content-center ai-open-lead-btn" style="font-size: 0.76rem;">
              <i class="bi bi-telephone-plus-fill me-1"></i> Open Quick Callback Form
            </button>
          `;
        } else {
          const targetAttr = card.external ? ' target="_blank" rel="noopener"' : '';
          box.innerHTML = `
            <div class="text-white fw-semibold">${escapeHtml(card.title)}</div>
            ${card.subtitle ? `<div class="text-muted mb-2" style="font-size: 0.75rem;">${escapeHtml(card.subtitle)}</div>` : ''}
            ${card.cta_url ? `<a href="${escapeHtml(card.cta_url)}"${targetAttr} class="btn btn-outline-glow btn-sm py-1 px-3 w-100 justify-content-center mt-1" style="font-size: 0.76rem;">${escapeHtml(card.cta_label || 'Open')}</a>` : ''}
          `;
        }

        stack.appendChild(box);
      });

      stack.querySelectorAll('.ai-open-lead-btn').forEach(btn => {
        btn.addEventListener('click', function () {
          if (leadDrawer) leadDrawer.classList.remove('d-none');
        });
      });

      return stack;
    }

    function appendMessage(role, content, cards) {
      const row = document.createElement('div');
      row.className = `ai-msg-row ${role === 'user' ? 'user' : 'assistant'}`;

      const bubble = document.createElement('div');
      bubble.className = 'ai-msg-bubble';
      bubble.innerHTML = formatMarkdownLite(content);
      row.appendChild(bubble);

      if (role !== 'user' && Array.isArray(cards) && cards.length > 0) {
        const cardsStack = renderCards(cards);
        if (cardsStack) row.appendChild(cardsStack);
      }

      messagesEl.appendChild(row);
      scrollToBottom();
    }

    function renderQuickReplies(items) {
      quickRepliesEl.innerHTML = '';
      if (!Array.isArray(items) || items.length === 0) {
        quickRepliesEl.classList.add('d-none');
        return;
      }
      quickRepliesEl.classList.remove('d-none');
      items.forEach(label => {
        const chip = document.createElement('button');
        chip.type = 'button';
        chip.className = 'ai-quick-chip';
        chip.textContent = label;
        chip.addEventListener('click', function () {
          sendMessage(label);
        });
        quickRepliesEl.appendChild(chip);
      });
    }

    function showTyping() {
      const row = document.createElement('div');
      row.id = 'amAiTypingRow';
      row.className = 'ai-msg-row assistant';
      row.innerHTML = '<div class="ai-msg-bubble"><div class="ai-typing-dots"><span></span><span></span><span></span></div></div>';
      messagesEl.appendChild(row);
      scrollToBottom();
    }

    function hideTyping() {
      const el = document.getElementById('amAiTypingRow');
      if (el) el.remove();
    }

    function updateEngineLabel(mode) {
      if (!engineLabelEl) return;
      if (mode === 'gemini') {
        engineLabelEl.textContent = 'Gemini AI • Instant Help';
      } else if (mode === 'openai') {
        engineLabelEl.textContent = 'OpenAI • Instant Help';
      } else {
        engineLabelEl.textContent = 'Smart AI • Online 24/7';
      }
    }

    async function loadHistory() {
      if (historyLoaded) return;
      try {
        const url = `/api/assistant/history?session_token=${encodeURIComponent(sessionToken)}&page_context=${encodeURIComponent(window.location.pathname)}`;
        const res = await fetch(url);
        const data = await res.json();
        if (data.status === 'success') {
          sessionToken = data.session_token;
          localStorage.setItem(STORAGE_KEY, sessionToken);
          updateEngineLabel(data.engine_mode);
          messagesEl.innerHTML = '';
          let lastQuickReplies = [];
          (data.messages || []).forEach(msg => {
            appendMessage(msg.role, msg.content, msg.cards);
            if (msg.role === 'assistant' && Array.isArray(msg.quick_replies)) {
              lastQuickReplies = msg.quick_replies;
            }
          });
          renderQuickReplies(lastQuickReplies);
          historyLoaded = true;
        }
      } catch (err) {
        console.error('AI Assistant history load failed:', err);
      }
    }

    async function sendMessage(text) {
      const trimmed = (text || '').trim();
      if (!trimmed || isSending) return;
      isSending = true;

      appendMessage('user', trimmed, []);
      if (inputEl) inputEl.value = '';
      showTyping();

      try {
        const res = await fetch('/api/assistant/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            message: trimmed,
            session_token: sessionToken,
            page_context: window.location.pathname
          })
        });
        const data = await res.json();
        hideTyping();

        if (data.status === 'success') {
          sessionToken = data.session_token;
          localStorage.setItem(STORAGE_KEY, sessionToken);
          updateEngineLabel(data.engine_mode);
          appendMessage('assistant', data.reply, data.cards || []);
          renderQuickReplies(data.quick_replies || []);
          speakText(data.reply);
        } else {
          appendMessage('assistant', data.message || 'Sorry, something went wrong. Please try again.', []);
        }
      } catch (err) {
        hideTyping();
        appendMessage('assistant', 'Connection issue—please check your internet or reach us on WhatsApp (`8971987220`).', []);
      } finally {
        isSending = false;
      }
    }

    function openPanel(prefillText) {
      panel.classList.remove('d-none');
      launcherBtn.classList.add('d-none');
      loadHistory().then(() => {
        if (prefillText) {
          sendMessage(prefillText);
        } else if (inputEl) {
          inputEl.focus();
        }
      });
    }

    function closePanel() {
      panel.classList.add('d-none');
      launcherBtn.classList.remove('d-none');
    }

    window.openAMAssistant = openPanel;

    launcherBtn.addEventListener('click', () => openPanel());
    if (closeBtn) closeBtn.addEventListener('click', closePanel);

    if (voiceOutBtn) {
      voiceOutBtn.addEventListener('click', function () {
        voiceOutEnabled = !voiceOutEnabled;
        localStorage.setItem(VOICE_OUT_KEY, voiceOutEnabled ? '1' : '0');
        updateVoiceOutIcon();
        if (!voiceOutEnabled && 'speechSynthesis' in window) {
          window.speechSynthesis.cancel();
        }
      });
    }

    if (leadToggleBtn && leadDrawer) {
      leadToggleBtn.addEventListener('click', function () {
        leadDrawer.classList.toggle('d-none');
      });
    }
    if (leadCloseBtn && leadDrawer) {
      leadCloseBtn.addEventListener('click', function () {
        leadDrawer.classList.add('d-none');
      });
    }

    if (leadForm) {
      leadForm.addEventListener('submit', async function (e) {
        e.preventDefault();
        const name = document.getElementById('amAiLeadName').value.trim();
        const phone = document.getElementById('amAiLeadPhone').value.trim();
        const email = document.getElementById('amAiLeadEmail').value.trim();
        const service = document.getElementById('amAiLeadService').value;
        if (!name || !phone) return;

        try {
          const res = await fetch('/api/assistant/submit-lead', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              session_token: sessionToken,
              page_context: window.location.pathname,
              name,
              phone,
              email,
              service
            })
          });
          const data = await res.json();
          if (data.status === 'success') {
            sessionToken = data.session_token;
            localStorage.setItem(STORAGE_KEY, sessionToken);
            leadDrawer.classList.add('d-none');
            leadForm.reset();
            appendMessage('assistant', data.reply, data.cards || []);
            renderQuickReplies(data.quick_replies || []);
            speakText(data.reply);
          } else {
            appendMessage('assistant', data.message || 'Could not submit form. Please check your details.', []);
          }
        } catch (_) {
          appendMessage('assistant', 'Network error while submitting callback request.', []);
        }
      });
    }

    if (resetBtn) {
      resetBtn.addEventListener('click', async function () {
        try {
          const res = await fetch('/api/assistant/reset', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ page_context: window.location.pathname })
          });
          const data = await res.json();
          if (data.status === 'success') {
            sessionToken = data.session_token;
            localStorage.setItem(STORAGE_KEY, sessionToken);
            updateEngineLabel(data.engine_mode);
            messagesEl.innerHTML = '';
            (data.messages || []).forEach(msg => {
              appendMessage(msg.role, msg.content, msg.cards);
              renderQuickReplies(msg.quick_replies || []);
            });
            historyLoaded = true;
          }
        } catch (err) {
          console.error('Reset failed:', err);
        }
      });
    }

    if (chatForm) {
      chatForm.addEventListener('submit', function (e) {
        e.preventDefault();
        sendMessage(inputEl ? inputEl.value : '');
      });
    }

    // Optional Browser Voice Input (Web Speech API)
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRec && micBtn) {
      micBtn.classList.remove('d-none');
      const recognition = new SpeechRec();
      recognition.lang = 'en-IN';
      recognition.interimResults = false;

      micBtn.addEventListener('click', function () {
        if (micBtn.classList.contains('listening')) {
          recognition.stop();
          return;
        }
        micBtn.classList.add('listening');
        recognition.start();
      });

      recognition.onresult = function (event) {
        const transcript = event.results[0][0].transcript;
        if (transcript) {
          sendMessage(transcript);
        }
      };

      recognition.onend = function () {
        micBtn.classList.remove('listening');
      };

      recognition.onerror = function () {
        micBtn.classList.remove('listening');
      };
    }
  });
})();
