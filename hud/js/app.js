// ═══════════════════════════════════════════════════════════════
// J.A.R.V.I.S. Core — Frontend Controller (app.js)
// ═══════════════════════════════════════════════════════════════

const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const socket = new WebSocket(`${protocol}//${window.location.host}/ws`);

// Elementos da Interface
const commandInput = document.getElementById('command-input');
const sendBtn = document.getElementById('send-btn');
const micBtn = document.getElementById('mic-btn');
const briefingBtn = document.getElementById('briefing-quick-btn');
const modePill = document.getElementById('hud-mode');
const panelTag = document.getElementById('panel-tag') || document.querySelector('.panel-tag');
const panelTitle = document.getElementById('panel-title');
const panelDesc = document.getElementById('panel-desc');
const clockEl = document.getElementById('hud-clock');
const cardsContainer = document.getElementById('dynamic-cards-layer');

// 1. Relógio em Tempo Real (Horário de Brasília / Anápolis)
function updateClock() {
  if (!clockEl) return;
  const now = new Date();
  const timeStr = now.toLocaleTimeString('pt-BR', { hour12: false });
  clockEl.textContent = `16°19'36"S 48°57'10"W — ${timeStr}`;
}
setInterval(updateClock, 1000);
updateClock();

// 2. Câmera com Tratamento Seguro (Sem travar se não houver webcam)
async function initUserCamera() {
  const video = document.getElementById('user-camera');
  if (!video) return;
  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 400, height: 400 } });
      video.srcObject = stream;
    } catch (e) {
      console.log("Câmera desativada ou não encontrada. Mantendo retículo tático.");
    }
  }
}
window.addEventListener('load', initUserCamera);

// 3. Ruído Desligado (Silêncio absoluto para o som ficar limpo)
function startBackgroundMusic() { /* Desativado para eliminar ruídos */ }
function stopBackgroundMusic() { /* Desativado */ }

// 4. Animação das Barras de Áudio
let waveInterval = null;
function animateWaveBars(active) {
  const bars = document.querySelectorAll('.audio-wave-bars span');
  bars.forEach(b => {
    b.style.height = active ? (Math.random() * 16 + 4) + 'px' : '4px';
  });
}

function setMode(mode) {
  if (!modePill) return;
  if (mode === 'SPEAKING') {
    modePill.innerHTML = '[ F A L A N D O ]';
    modePill.className = 'status-pill speaking';
    if (!waveInterval) waveInterval = setInterval(() => animateWaveBars(true), 120);
  } else if (mode === 'LISTENING') {
    modePill.innerHTML = '[ O U V I N D O ]';
    modePill.className = 'status-pill listening';
  } else {
    modePill.innerHTML = '[ E M &nbsp; E S P E R A ]';
    modePill.className = 'status-pill waiting';
    if (waveInterval) { clearInterval(waveInterval); waveInterval = null; }
    animateWaveBars(false);
  }
}

// 5. Renderização dos Cards Dinâmicos Holográficos
function renderDynamicCards(cards) {
  if (!cardsContainer || !cards || cards.length === 0) return;

  cardsContainer.innerHTML = ''; // Limpa cards antigos

  cards.forEach((card, index) => {
    const cardEl = document.createElement('div');
    const badgeText = (card.badge || 'INFO').toUpperCase();
    let themeClass = 'weather-card';

    if (badgeText.includes('AGENDA') || badgeText.includes('CALENDAR')) themeClass = 'calendar-card';
    else if (badgeText.includes('TAREFA') || badgeText.includes('TASK') || badgeText.includes('STATUS')) themeClass = 'tasks-card';
    else if (badgeText.includes('NOTÍCIA') || badgeText.includes('NEWS')) themeClass = 'news-card';

    cardEl.className = `hud-dynamic-card ${themeClass}`;
    cardEl.innerHTML = `
      <div class="hud-card-header">
        <span class="hud-card-type">${card.badge || 'SISTEMA'}</span>
        <span class="hud-card-time">SINCRONIZADO</span>
      </div>
      <div class="hud-card-title">${card.title || 'Alerta J.A.R.V.I.S.'}</div>
      <div class="hud-card-body">${card.desc || ''}</div>
    `;

    cardsContainer.appendChild(cardEl);

    // Entrada cinematográfica escalonada
    setTimeout(() => {
      cardEl.classList.add('visible');
    }, index * 250);
  });
}

// 6. Tocar a Voz do J.A.R.V.I.S. (100% à prova de falhas)
function playAudioResponse(base64Audio, text, cards) {
  try {
    // Atualiza o painel esquerdo com segurança
    if (cards && cards.length > 0) {
      if (panelTag) panelTag.textContent = '/// ' + (cards[0].badge || 'TELEMETRIA');
      if (panelTitle) panelTitle.textContent = cards[0].title;
      if (panelDesc) panelDesc.textContent = cards[0].desc;
      renderDynamicCards(cards);
    } else {
      if (panelTag) panelTag.textContent = '/// RESPOSTA OPERACIONAL';
      if (panelTitle) panelTitle.textContent = 'Análise Concluída';
      if (panelDesc) panelDesc.textContent = text || 'Comando executado.';
    }

    // Toca o áudio se recebido
    if (base64Audio) {
      const audio = new Audio("data:audio/mp3;base64," + base64Audio);
      
      audio.onplay = () => {
        setMode('SPEAKING');
        if (window.setOrbState) window.setOrbState('SPEAKING');
      };
      
      audio.onended = () => {
        setMode('IDLE');
        if (window.setOrbState) window.setOrbState('IDLE');
      };
      
      audio.onerror = (err) => {
        console.warn("Erro ao reproduzir áudio:", err);
        setMode('IDLE');
      };

      const playPromise = audio.play();
      if (playPromise !== undefined) {
        playPromise.catch(() => {
          console.log("Clique na tela uma vez para habilitar a reprodução automática de áudio do navegador.");
          setMode('IDLE');
        });
      }
    } else {
      setMode('IDLE');
    }
  } catch (err) {
    console.error("Erro interno ao processar resposta:", err);
    setMode('IDLE');
  }
}

// 7. WebSocket Listener
socket.onmessage = (event) => {
  try {
    const data = JSON.parse(event.data);
    playAudioResponse(data.audio, data.text, data.cards);
  } catch (e) {
    console.error("Erro ao ler dados do WebSocket:", e);
  }
};

// 8. Envio de Comandos
function sendCommand() {
  if (!commandInput) return;
  const text = commandInput.value.trim();
  if (text && socket.readyState === WebSocket.OPEN) {
    if (panelTag) panelTag.textContent = '/// COMANDO ENVIADO';
    if (panelTitle) panelTitle.textContent = 'Processando...';
    if (panelDesc) panelDesc.textContent = text;
    
    socket.send(JSON.stringify({ text }));
    commandInput.value = '';
    setMode('LISTENING');
    if (window.setOrbState) window.setOrbState('PROCESSING');
  }
}

if (sendBtn) sendBtn.addEventListener('click', sendCommand);
if (commandInput) {
  commandInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendCommand();
  });
}

// 9. Botão de Briefing Matinal Rápido (⚡ BOM DIA)
if (briefingBtn) {
  briefingBtn.addEventListener('click', () => {
    if (socket.readyState === WebSocket.OPEN) {
      if (panelTag) panelTag.textContent = '/// BRIEFING MATINAL';
      if (panelTitle) panelTitle.textContent = 'Sincronizando Anápolis...';
      if (panelDesc) panelDesc.textContent = 'Obtendo clima, agenda e pendências do dia.';
      socket.send(JSON.stringify({ text: "Jarvis, bom dia! Iniciar briefing matinal completo." }));
      setMode('LISTENING');
    }
  });
}

// 10. Reconhecimento de Voz (Microfone)
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
let isListening = false;

if (SpeechRecognition) {
  recognition = new SpeechRecognition();
  recognition.lang = 'pt-BR';
  recognition.continuous = false;
  recognition.interimResults = false;

  recognition.onstart = () => {
    isListening = true;
    setMode('LISTENING');
    if (panelTag) panelTag.textContent = '/// ESCUTA ATIVA';
    if (panelTitle) panelTitle.textContent = 'Ouvindo...';
    if (panelDesc) panelDesc.textContent = 'Fale seu comando próximo ao microfone, senhor.';
    if (window.setOrbState) window.setOrbState('LISTENING');
    if (micBtn) micBtn.style.background = "#ff0055";
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    if (commandInput) commandInput.value = transcript;
    sendCommand();
  };

  recognition.onerror = () => resetMicUI();
  recognition.onend = () => resetMicUI();
}

function resetMicUI() {
  isListening = false;
  setMode('IDLE');
  if (window.setOrbState) window.setOrbState('IDLE');
  if (micBtn) micBtn.style.background = "#7b2cbf";
}

async function handleMicToggle() {
  try {
    await navigator.mediaDevices.getUserMedia({ audio: true });
    if (recognition) {
      if (!isListening) recognition.start();
      else recognition.stop();
    }
  } catch (err) {
    alert("Autorize o microfone no navegador para falar com o Jarvis!");
  }
}

if (micBtn) micBtn.addEventListener('click', handleMicToggle);

window.addEventListener('keydown', (e) => {
  if ((e.key === 'z' || e.key === 'Z') && document.activeElement !== commandInput && !e.repeat) {
    handleMicToggle();
  }
});