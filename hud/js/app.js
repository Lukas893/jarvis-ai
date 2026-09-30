// ═══════════════════════════════════════════════════════════════
// J.A.R.V.I.S. Core — Frontend Controller Completo
// ═══════════════════════════════════════════════════════════════

const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const socket = new WebSocket(`${protocol}//${window.location.host}/ws`);

// Elementos da Interface
const commandInput = document.getElementById('command-input');
const sendBtn = document.getElementById('send-btn');
const micBtn = document.getElementById('mic-btn');
const briefingBtn = document.getElementById('briefing-quick-btn');
const screensBtn = document.getElementById('screens-btn');
const customizeBtn = document.getElementById('customize-btn');
const fullscreenBtn = document.getElementById('fullscreen-btn');
const chatMessages = document.getElementById('chat-messages');
const cardsDeck = document.getElementById('dynamic-cards-deck');
const hudMode = document.getElementById('hud-mode');
const aiStatus = document.getElementById('ai-status');

const panelTag = document.getElementById('panel-tag');
const panelTitle = document.getElementById('panel-title');
const panelDesc = document.getElementById('panel-desc');

// Círculos de Telemetria SVG
const cpuRing = document.getElementById('cpu-ring');
const ramRing = document.getElementById('ram-ring');
const diskRing = document.getElementById('disk-ring');
const cpuVal = document.getElementById('cpu-val');
const ramVal = document.getElementById('ram-val');
const netVal = document.getElementById('net-val');
const diskVal = document.getElementById('disk-val');
const liveTempBadge = document.getElementById('live-temp-badge');

const CIRCUMFERENCE = 163.36; // 2 * PI * 26

function setCirclePercent(circle, percent) {
  if (!circle) return;
  const p = Math.max(0, Math.min(100, percent));
  const offset = CIRCUMFERENCE - (p / 100) * CIRCUMFERENCE;
  circle.style.strokeDashoffset = offset;
}

// 1. Cronômetro de Sessão
let sessionSeconds = 0;
setInterval(() => {
  sessionSeconds++;
  const h = String(Math.floor(sessionSeconds / 3600)).padStart(2, '0');
  const m = String(Math.floor((sessionSeconds % 3600) / 60)).padStart(2, '0');
  const s = String(sessionSeconds % 60).padStart(2, '0');
  const clock = document.getElementById('session-clock');
  if (clock) clock.textContent = `${h}:${m}:${s}`;
}, 1000);

// 2. Tela Cheia (F11)
if (fullscreenBtn) {
  fullscreenBtn.addEventListener('click', () => {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen();
    else document.exitFullscreen();
  });
}

// 3. Abrir Nova Tela em Outro Monitor (Botão TELAS)
if (screensBtn) {
  screensBtn.addEventListener('click', () => {
    window.open(window.location.href, '_blank', 'width=1280,height=800');
  });
}

// 4. Modal "Personalizar Tela"
const modal = document.getElementById('customize-modal');
const closeModalBtn = document.getElementById('close-modal-btn');
const saveWidgetsBtn = document.getElementById('save-widgets-btn');

if (customizeBtn && modal) {
  customizeBtn.addEventListener('click', () => { modal.style.display = 'flex'; });
}
if (closeModalBtn && modal) {
  closeModalBtn.addEventListener('click', () => { modal.style.display = 'none'; });
}
if (saveWidgetsBtn && modal) {
  saveWidgetsBtn.addEventListener('click', () => {
    const showTelem = document.getElementById('toggle-telemetry')?.checked;
    const showCam = document.getElementById('toggle-camera')?.checked;
    const showChat = document.getElementById('toggle-chat')?.checked;
    const showDeck = document.getElementById('toggle-deck')?.checked;

    const modTelem = document.getElementById('module-telemetry');
    const modCam = document.getElementById('module-camera');
    const modChat = document.getElementById('module-chat');

    if (modTelem) modTelem.style.display = showTelem ? 'block' : 'none';
    if (modCam) modCam.style.display = showCam ? 'block' : 'none';
    if (modChat) modChat.style.display = showChat ? 'flex' : 'none';
    if (cardsDeck) cardsDeck.style.display = showDeck ? 'flex' : 'none';

    modal.style.display = 'none';
  });
}

// 5. Câmera
async function initUserCamera() {
  const video = document.getElementById('user-camera');
  if (!video) return;
  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 300, height: 300 } });
      video.srcObject = stream;
    } catch (e) {
      console.log("Câmera desativada ou não autorizada.");
    }
  }
}
window.addEventListener('load', initUserCamera);

// 6. Barras de Áudio
let waveInterval = null;
function animateWaveBars(active) {
  document.querySelectorAll('.audio-wave-bars span').forEach(b => {
    b.style.height = active ? (Math.random() * 20 + 4) + 'px' : '4px';
  });
}

// 7. Renderização dos Cards no Deck Horizontal Central
function renderCardsDeck(cards) {
  if (!cardsDeck) return;
  cardsDeck.innerHTML = '';
  if (!cards || cards.length === 0) return;

  cards.forEach((card, i) => {
    const cardEl = document.createElement('div');
    cardEl.className = 'deck-card';
    cardEl.style.animationDelay = `${i * 0.15}s`;
    cardEl.innerHTML = `
      <div class="deck-card-badge">${card.badge || 'TELEMETRIA'}</div>
      <div class="deck-card-title">${card.title || ''}</div>
      <div class="deck-card-desc">${card.desc || ''}</div>
    `;
    cardsDeck.appendChild(cardEl);
  });
}

// 8. Mensagens no Console do Chat
function appendChatMessage(sender, text) {
  if (!chatMessages) return;
  const msgEl = document.createElement('div');
  msgEl.className = `chat-entry ${sender.toLowerCase()}`;
  msgEl.innerHTML = `<span class="sender">${sender} •</span> ${text}`;
  chatMessages.appendChild(msgEl);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

// 9. WebSocket Listener
socket.onmessage = (event) => {
  try {
    const data = JSON.parse(event.data);

    // Telemetria em Tempo Real (CPU, RAM, DISK, NET)
    if (data.type === 'telemetry' && data.data) {
      const d = data.data;
      if (cpuVal) cpuVal.textContent = `${d.cpu}%`;
      if (ramVal) ramVal.textContent = `${d.ram}%`;
      if (diskVal) diskVal.textContent = `${d.disk}%`;
      if (netVal) netVal.textContent = d.net_speed;

      setCirclePercent(cpuRing, d.cpu);
      setCirclePercent(ramRing, d.ram);
      setCirclePercent(diskRing, d.disk);
      return;
    }

    // Inicialização da tela
    if (data.type === 'welcome') {
      if (data.weather && liveTempBadge) {
        liveTempBadge.textContent = `${data.weather.temp} (${data.weather.condition})`;
      }
      return;
    }

    // Resposta de Voz e Cards
    if (data.type === 'response') {
      appendChatMessage('JARVIS', data.text);
      if (panelDesc) panelDesc.textContent = data.text;
      renderCardsDeck(data.cards);
      if (aiStatus) aiStatus.textContent = 'PRONTO';

      if (data.audio) {
        const audio = new Audio("data:audio/mp3;base64," + data.audio);
        audio.onplay = () => {
          if (hudMode) hudMode.textContent = 'FALANDO';
          if (!waveInterval) waveInterval = setInterval(() => animateWaveBars(true), 120);
          if (window.setOrbState) window.setOrbState('SPEAKING');
        };
        audio.onended = () => {
          if (hudMode) hudMode.textContent = 'EM ESPERA';
          if (waveInterval) { clearInterval(waveInterval); waveInterval = null; }
          animateWaveBars(false);
          if (window.setOrbState) window.setOrbState('IDLE');
        };
        audio.play().catch(() => {});
      }
    }
  } catch (e) {
    console.error("Erro WebSocket:", e);
  }
};

// 10. Enviar Comandos
function sendCommand() {
  const text = commandInput?.value.trim();
  if (text && socket.readyState === WebSocket.OPEN) {
    appendChatMessage('VOCÊ', text);
    if (panelTitle) panelTitle.textContent = 'Processando...';
    if (panelDesc) panelDesc.textContent = text;
    socket.send(JSON.stringify({ text }));
    commandInput.value = '';
    if (aiStatus) aiStatus.textContent = 'PROCESSANDO...';
    if (window.setOrbState) window.setOrbState('LISTENING');
  }
}

if (sendBtn) sendBtn.addEventListener('click', sendCommand);
if (commandInput) {
  commandInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendCommand();
  });
}

// 11. Botão ⚡ BOM DIA
if (briefingBtn) {
  briefingBtn.addEventListener('click', () => {
    if (socket.readyState === WebSocket.OPEN) {
      appendChatMessage('VOCÊ', 'Jarvis, bom dia! Iniciar briefing matinal.');
      socket.send(JSON.stringify({ text: "Jarvis, bom dia! Iniciar briefing matinal." }));
      if (aiStatus) aiStatus.textContent = 'SINCRONIZANDO...';
    }
  });
}

// 12. Microfone
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRecognition && micBtn) {
  const recognition = new SpeechRecognition();
  recognition.lang = 'pt-BR';
  recognition.onresult = (e) => {
    if (commandInput) commandInput.value = e.results[0][0].transcript;
    sendCommand();
  };
  micBtn.addEventListener('click', () => {
    try { recognition.start(); } catch (err) {}
  });
}