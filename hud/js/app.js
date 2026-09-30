const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const socket = new WebSocket(`${protocol}//${window.location.host}/ws`);

const commandInput = document.getElementById('command-input');
const sendBtn = document.getElementById('send-btn');
const micBtn = document.getElementById('mic-btn');
const modePill = document.getElementById('hud-mode');
const capsuleSub = document.getElementById('capsule-sub');
const capsuleTitle = document.getElementById('capsule-title');
const cardsStage = document.getElementById('cards-stage');

// 🎵 TRILHA SONORA AMBIENTE SCI-FI (Sintetizador Web Audio API)
let audioCtx = null;
let bgMusicGain = null;
let bgOscillators = [];

function initAudioSystem() {
  if (!audioCtx) {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  }
}

// Inicia a música ambiente suave estilo filme
function startBackgroundMusic() {
  try {
    initAudioSystem();
    if (bgOscillators.length > 0) return; // Já tocando

    bgMusicGain = audioCtx.createGain();
    bgMusicGain.gain.setValueAtTime(0.01, audioCtx.currentTime);
    bgMusicGain.gain.exponentialRampToValueAtTime(0.07, audioCtx.currentTime + 2.0); // Volume suave de fundo
    bgMusicGain.connect(audioCtx.destination);

    // Acorde atmosférico sci-fi suave (Frequências harmônicas profundas)
    const freqs = [65.41, 98.00, 130.81, 196.00]; // C2, G2, C3, G3
    freqs.forEach(f => {
      const osc = audioCtx.createOscillator();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(f, audioCtx.currentTime);
      osc.connect(bgMusicGain);
      osc.start();
      bgOscillators.push(osc);
    });
  } catch (e) {}
}

// Diminui suavemente e encerra a música
function stopBackgroundMusic() {
  try {
    if (bgMusicGain && audioCtx) {
      bgMusicGain.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + 3.0);
      setTimeout(() => {
        bgOscillators.forEach(o => {
          try { o.stop(); } catch(e){}
        });
        bgOscillators = [];
      }, 3000);
    }
  } catch (e) {}
}

function playTechChime() {
  try {
    initAudioSystem();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(880, audioCtx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(1760, audioCtx.currentTime + 0.12);
    gain.gain.setValueAtTime(0.08, audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.12);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start();
    osc.stop(audioCtx.currentTime + 0.12);
  } catch (e) {}
}

function updateCapsule(sub, title) {
  if (capsuleSub) capsuleSub.textContent = sub;
  if (capsuleTitle) capsuleTitle.textContent = title;
}

// Janelinhas animadas que surgem ao som da música
function renderWindows(cards) {
  if (!cardsStage || !cards || cards.length === 0) return;
  cardsStage.innerHTML = '';
  cards.forEach((card, index) => {
    setTimeout(() => {
      playTechChime();
      const win = document.createElement('div');
      win.className = 'hud-window active';
      win.innerHTML = `
        <div class="window-header">${card.badge || 'STATUS'}</div>
        <div class="window-title">${card.title}</div>
        <div class="window-desc">${card.desc}</div>
      `;
      cardsStage.appendChild(win);
      setTimeout(() => win.classList.remove('active'), 2500);
    }, index * 1200);
  });
}

function playAudioResponse(base64Audio, text, cards) {
  startBackgroundMusic(); // Inicia a trilha sonora de fundo

  if (cards && cards.length > 0) {
    renderWindows(cards);
  }
  updateCapsule('TRANSMISSÃO DE ÁUDIO', text);

  if (base64Audio) {
    const audio = new Audio("data:audio/mp3;base64," + base64Audio);
    audio.onplay = () => {
      setMode('SPEAKING');
      if (window.setOrbState) window.setOrbState('SPEAKING');
    };
    audio.onended = () => {
      setMode('IDLE');
      if (window.setOrbState) window.setOrbState('IDLE');
      stopBackgroundMusic(); // Desliga a música suavemente no fim
    };
    audio.play().catch(() => {
      stopBackgroundMusic();
    });
  } else {
    stopBackgroundMusic();
  }
}

function setMode(mode) {
  if (!modePill) return;
  if (mode === 'SPEAKING') {
    modePill.innerHTML = '[ F A L A N D O ]';
    modePill.style.borderColor = '#00d4ff';
    modePill.style.color = '#00d4ff';
  } else if (mode === 'LISTENING') {
    modePill.innerHTML = '[ O U V I N D O ]';
    modePill.style.borderColor = '#ff0055';
    modePill.style.color = '#ff0055';
  } else {
    modePill.innerHTML = '[ E M &nbsp; E S P E R A ]';
    modePill.style.borderColor = 'rgba(0, 212, 255, 0.4)';
    modePill.style.color = '#00d4ff';
  }
}

socket.onmessage = (event) => {
  const data = JSON.parse(event.data);
  playAudioResponse(data.audio, data.text, data.cards);
};

function sendCommand() {
  const text = commandInput.value.trim();
  if (text && socket.readyState === WebSocket.OPEN) {
    playTechChime();
    updateCapsule('PROCESSANDO COMANDO', text);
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

// MICROFONE MULTIPLATAFORMA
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
    playTechChime();
    setMode('LISTENING');
    updateCapsule('MICROFONE ATIVO', 'Ouvindo suas instruções, senhor...');
    if (window.setOrbState) window.setOrbState('LISTENING');
    if (micBtn) micBtn.style.background = "#ff0055";
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    commandInput.value = transcript;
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
    initAudioSystem();
    await navigator.mediaDevices.getUserMedia({ audio: true });
    if (recognition) {
      if (!isListening) recognition.start();
      else recognition.stop();
    }
  } catch (err) {
    alert("Autorize o microfone para falar com o Jarvis!");
  }
}

if (micBtn) micBtn.addEventListener('click', handleMicToggle);

window.addEventListener('keydown', (e) => {
  if ((e.key === 'z' || e.key === 'Z') && document.activeElement !== commandInput && !e.repeat) {
    handleMicToggle();
  }
});