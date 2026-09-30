const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const socket = new WebSocket(`${protocol}//${window.location.host}/ws`);

const messagesContainer = document.getElementById('chat-messages');
const commandInput = document.getElementById('command-input');
const sendBtn = document.getElementById('send-btn');
const micBtn = document.getElementById('mic-btn');
const statusIndicator = document.getElementById('status');
const modePill = document.getElementById('hud-mode');
const cardsContainer = document.getElementById('briefing-cards');

// Formatação limpa de Markdown
function formatMarkdown(text) {
  return text
    .replace(/#{1,6}\s*(.*?)(?:\n|$)/g, '<strong style="color: #00d4ff; display: block; margin: 6px 0 2px 0;">$1</strong>')
    .replace(/\*\*(.*?)\*\*/g, '<strong style="color: #fff;">$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/\n/g, '<br>');
}

function appendMessage(sender, text) {
  const msgDiv = document.createElement('div');
  msgDiv.className = `msg ${sender.toLowerCase()}`;
  msgDiv.innerHTML = `<strong>${sender}:</strong> ${formatMarkdown(text)}`;
  messagesContainer.appendChild(msgDiv);
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Renderizar os cards dinâmicos do vídeo
function showBriefingCards(cards) {
  if (!cardsContainer || !cards || cards.length === 0) return;
  cardsContainer.innerHTML = '';
  cards.forEach(c => {
    const cardEl = document.createElement('div');
    cardEl.className = 'hud-card';
    cardEl.innerHTML = `
      <span class="card-badge">${c.badge || 'STATUS'}</span>
      <div class="card-title">${c.title}</div>
      <div class="card-desc">${c.desc}</div>
    `;
    cardsContainer.appendChild(cardEl);
  });
}

// Reprodução de voz desbloqueada para celular
let audioUnlocked = false;
function unlockMobileAudio() {
  if (audioUnlocked) return;
  const silent = new Audio("data:audio/mp3;base64,//uQxAAAAAAAAAAAAAAAAAAAAAAAWGluZwAAAA8AAAACAAACcQCA");
  silent.play().catch(() => {});
  audioUnlocked = true;
}
window.addEventListener('touchstart', unlockMobileAudio, { once: true });
window.addEventListener('click', unlockMobileAudio, { once: true });

function playAudioResponse(base64Audio, fallbackText) {
  unlockMobileAudio();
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
    audio.play().catch(() => speakFallback(fallbackText));
  } else {
    speakFallback(fallbackText);
  }
}

function speakFallback(text) {
  if ('speechSynthesis' in window) {
    window.speechSynthesis.cancel();
    const clean = text.replace(/[*#]/g, '');
    const utter = new SpeechSynthesisUtterance(clean);
    utter.lang = 'pt-BR';
    utter.rate = 0.96;
    utter.onstart = () => setMode('SPEAKING');
    utter.onend = () => setMode('IDLE');
    window.speechSynthesis.speak(utter);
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
    modePill.style.borderColor = 'rgba(0, 212, 255, 0.3)';
    modePill.style.color = '#00d4ff';
  }
}

socket.onmessage = (event) => {
  const data = JSON.parse(event.data);
  appendMessage(data.sender, data.text);
  if (data.cards) {
    showBriefingCards(data.cards);
  }
  playAudioResponse(data.audio, data.text);
};

function sendCommand() {
  const text = commandInput.value.trim();
  if (text && socket.readyState === WebSocket.OPEN) {
    unlockMobileAudio();
    appendMessage('VOCÊ', text);
    socket.send(JSON.stringify({ text }));
    commandInput.value = '';
    setMode('PROCESSING');
    if (window.setOrbState) window.setOrbState('PROCESSING');
  }
}

if (sendBtn) sendBtn.addEventListener('click', sendCommand);
if (commandInput) {
  commandInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendCommand();
  });
}

// MICROFONE MULTIPLATAFORMA (PC E CELULAR)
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
  unlockMobileAudio();
  try {
    await navigator.mediaDevices.getUserMedia({ audio: true });
    if (recognition) {
      if (!isListening) {
        recognition.start();
      } else {
        recognition.stop();
      }
    }
  } catch (err) {
    alert("Permita o acesso ao microfone no navegador para falar com o Jarvis!");
  }
}

if (micBtn) {
  micBtn.addEventListener('click', handleMicToggle);
}

window.addEventListener('keydown', (e) => {
  if ((e.key === 'z' || e.key === 'Z') && document.activeElement !== commandInput && !e.repeat) {
    handleMicToggle();
  }
});