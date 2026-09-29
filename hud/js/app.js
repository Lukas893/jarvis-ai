const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const socket = new WebSocket(`${protocol}//${window.location.host}/ws`);
const messagesContainer = document.getElementById('chat-messages');
const commandInput = document.getElementById('command-input');
const sendBtn = document.getElementById('send-btn');
const micBtn = document.getElementById('mic-btn');
const statusIndicator = document.getElementById('status');

function formatMarkdown(text) {
  return text
    .replace(/#{1,6}\s*(.*?)(?:\n|$)/g, '<strong style="color: #00e5ff; display: block; margin: 6px 0 2px 0;">$1</strong>')
    .replace(/\*\*(.*?)\*\*/g, '<strong style="color: #fff;">$1</strong>') // Transforma **texto** em negrito
    .replace(/\*(.*?)\*/g, '<em>$1</em>')                                   // Transforma *texto* em itálico
    .replace(/\n/g, '<br>');                                               // Pula linhas corretamente
}

function appendMessage(sender, text) {
  const msgDiv = document.createElement('div');
  msgDiv.className = `msg ${sender.toLowerCase()}`;
  msgDiv.innerHTML = `<strong>${sender}:</strong> ${formatMarkdown(text)}`;
  messagesContainer.appendChild(msgDiv);
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Fala com a voz do navegador caso o áudio falhe
function speak(text) {
  if ('speechSynthesis' in window) {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'pt-BR';
    utterance.rate = 1.05;
    window.speechSynthesis.speak(utterance);
  }
}

function playAudioResponse(base64Audio, fallbackText) {
  if (base64Audio) {
    const audio = new Audio("data:audio/mp3;base64," + base64Audio);
    audio.play().catch(() => speak(fallbackText));
  } else {
    speak(fallbackText);
  }
}

socket.onmessage = (event) => {
  const data = JSON.parse(event.data);
  appendMessage(data.sender, data.text);
  playAudioResponse(data.audio, data.text);
};

function sendCommand() {
  const text = commandInput.value.trim();
  if (text && socket.readyState === WebSocket.OPEN) {
    appendMessage('VOCÊ', text);
    socket.send(JSON.stringify({ text }));
    commandInput.value = '';
  }
}

if (sendBtn) sendBtn.addEventListener('click', sendCommand);
if (commandInput) {
  commandInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendCommand();
  });
}

// MICROFONE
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
    if (micBtn) micBtn.style.background = "#ff0055";
    if (statusIndicator) {
      statusIndicator.textContent = "OUVINDO...";
      statusIndicator.style.borderColor = "#ff0055";
      statusIndicator.style.color = "#ff0055";
    }
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    commandInput.value = transcript;
    sendCommand();
  };

  recognition.onerror = (event) => {
    console.warn("Erro no reconhecimento:", event.error);
    resetMicUI();
  };

  recognition.onend = () => {
    resetMicUI();
  };
}

function resetMicUI() {
  isListening = false;
  if (statusIndicator) {
    statusIndicator.textContent = "ONLINE";
    statusIndicator.style.borderColor = "#00e5ff";
    statusIndicator.style.color = "#00e5ff";
  }
  if (micBtn) micBtn.style.background = "#7b2cbf";
}

async function handleMicClick() {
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
    alert("Erro ao acessar microfone. Verifique as permissões!");
    console.error(err);
  }
}

if (micBtn) micBtn.addEventListener('click', handleMicClick);

window.addEventListener('keydown', (e) => {
  if ((e.key === 'z' || e.key === 'Z') && document.activeElement !== commandInput && !e.repeat) {
    handleMicClick();
  }
});