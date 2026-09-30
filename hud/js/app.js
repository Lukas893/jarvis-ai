const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const socket = new WebSocket(`${protocol}//${window.location.host}/ws`);

const commandInput = document.getElementById('command-input');
const sendBtn = document.getElementById('send-btn');
const micBtn = document.getElementById('mic-btn');
const modePill = document.getElementById('hud-mode');
const panelTag = document.getElementById('panel-tag');
const panelTitle = document.getElementById('panel-title');
const panelDesc = document.getElementById('panel-desc');

// Ativar Webcam no Centro do Anel
async function initUserCamera() {
  const video = document.getElementById('user-camera');
  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 400, height: 400 } });
      video.srcObject = stream;
    } catch (e) {
      console.warn("Câmera não autorizada ou indisponível:", e);
    }
  }
}
window.addEventListener('load', initUserCamera);

// 🎵 Trilha Sonora Sci-Fi Contínua de Fundo
let audioCtx = null;
let bgMusicGain = null;
let bgOscillators = [];

function initAudioSystem() {
  if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
}

function startBackgroundMusic() {
  try {
    initAudioSystem();
    if (bgOscillators.length > 0) return;

    bgMusicGain = audioCtx.createGain();
    bgMusicGain.gain.setValueAtTime(0.01, audioCtx.currentTime);
    bgMusicGain.gain.exponentialRampToValueAtTime(0.06, audioCtx.currentTime + 1.5);
    bgMusicGain.connect(audioCtx.destination);

    const freqs = [65.41, 98.00, 130.81, 196.00];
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

function stopBackgroundMusic() {
  try {
    if (bgMusicGain && audioCtx) {
      bgMusicGain.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + 2.5);
      setTimeout(() => {
        bgOscillators.forEach(o => { try { o.stop(); } catch(e){} });
        bgOscillators = [];
      }, 2500);
    }
  } catch (e) {}
}

function animateWaveBars(active) {
  const bars = document.querySelectorAll('.audio-wave-bars span');
  bars.forEach(b => {
    b.style.height = active ? (Math.random() * 14 + 3) + 'px' : '4px';
  });
}
let waveInterval = null;

function setMode(mode) {
  if (!modePill) return;
  if (mode === 'SPEAKING') {
    modePill.innerHTML = '[ F A L A N D O ]';
    modePill.style.borderColor = '#00d4ff';
    modePill.style.color = '#00d4ff';
    if (!waveInterval) waveInterval = setInterval(() => animateWaveBars(true), 150);
  } else if (mode === 'LISTENING') {
    modePill.innerHTML = '[ O U V I N D O ]';
    modePill.style.borderColor = '#ff0055';
    modePill.style.color = '#ff0055';
  } else {
    modePill.innerHTML = '[ E M &nbsp; E S P E R A ]';
    modePill.style.borderColor = 'rgba(0, 212, 255, 0.4)';
    modePill.style.color = '#00d4ff';
    if (waveInterval) { clearInterval(waveInterval); waveInterval = null; animateWaveBars(false); }
  }
}

// Acende os widgets conforme o assunto
function highlightWidget(topic) {
  document.querySelectorAll('.stark-widget').forEach(w => w.classList.remove('active'));
  const t = topic.toLowerCase();
  if (t.includes('coração') || t.includes('cardíaco') || t.includes('heart') || t.includes('bpm')) {
    document.getElementById('widget-heart').classList.add('active');
  } else if (t.includes('oxigênio') || t.includes('respiração') || t.includes('oxy') || t.includes('saturação')) {
    document.getElementById('widget-oxy').classList.add('active');
  } else if (t.includes('sono') || t.includes('cognitivo') || t.includes('mente') || t.includes('eficiência')) {
    document.getElementById('widget-mind').classList.add('active');
  } else {
    document.querySelectorAll('.stark-widget').forEach(w => w.classList.add('active'));
  }
}

function playAudioResponse(base64Audio, text, cards) {
  startBackgroundMusic();

  if (cards && cards.length > 0) {
    panelTag.textContent = '/// ' + (cards[0].badge || 'TELEMETRIA');
    panelTitle.textContent = cards[0].title;
    panelDesc.textContent = cards[0].desc;
    highlightWidget(cards[0].badge + ' ' + cards[0].title + ' ' + cards[0].desc);
  } else {
    panelTag.textContent = '/// RESPOSTA OPERACIONAL';
    panelTitle.textContent = 'Análise Concluída';
    panelDesc.textContent = text;
    highlightWidget(text);
  }

  if (base64Audio) {
    const audio = new Audio("data:audio/mp3;base64," + base64Audio);
    audio.onplay = () => {
      setMode('SPEAKING');
      if (window.setOrbState) window.setOrbState('SPEAKING');
    };
    audio.onended = () => {
      setMode('IDLE');
      if (window.setOrbState) window.setOrbState('IDLE');
      stopBackgroundMusic();
    };
    audio.play().catch(() => stopBackgroundMusic());
  } else {
    stopBackgroundMusic();
  }
}

socket.onmessage = (event) => {
  const data = JSON.parse(event.data);
  playAudioResponse(data.audio, data.text, data.cards);
};

function sendCommand() {
  const text = commandInput.value.trim();
  if (text && socket.readyState === WebSocket.OPEN) {
    panelTag.textContent = '/// COMANDO ENVIADO';
    panelTitle.textContent = 'Processando...';
    panelDesc.textContent = text;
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

// Microfone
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
    panelTag.textContent = '/// ESCUTA ATIVA';
    panelTitle.textContent = 'Ouvindo...';
    panelDesc.textContent = 'Fale seu comando próximo ao microfone, senhor.';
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
  initAudioSystem();
  try {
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