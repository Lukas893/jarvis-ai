/**
 * ============================================================================
 * RAFAEL OS // Display 2 Application Controller
 * Synchronization with Daemon Server (localhost:8080) & Display 1
 * ============================================================================
 */

(function () {
  'use strict';

  const CONFIG = {
    wsUrl: 'ws://localhost:8080'
  };

  const STATE = {
    ws: null,
    entityEngine: null,
    isSpeaking: false,
    currentMode: 'HUMANOID'
  };

  const DOM = {
    entityStatusPill: document.getElementById('entityStatusPill'),
    entityStatusLabel: document.getElementById('entityStatusLabel'),
    statusPulseDot: document.getElementById('statusPulseDot'),
    lblParticleCount: document.getElementById('lblParticleCount'),
    lblSyncStatus: document.getElementById('lblSyncStatus'),
    lblResonance: document.getElementById('lblResonance'),
    lblThermal: document.getElementById('lblThermal'),
    lblQuantum: document.getElementById('lblQuantum'),
    valLobFront: document.getElementById('valLobFront'),
    valCortVisual: document.getElementById('valCortVisual'),
    valLingSynth: document.getElementById('valLingSynth'),
    btnReassemble: document.getElementById('btnReassemble'),
    btnToggleMode: document.getElementById('btnToggleMode'),
    lblModeToggle: document.getElementById('lblModeToggle'),
    btnToggleWireframe: document.getElementById('btnToggleWireframe'),
    audioMeters: document.querySelectorAll('.entity-audio-meters .meter-bar')
  };

  function init() {
    console.log('[Rafael-OS] Display 2 Initializing...');
    initParticleEngine();
    initWebSocket();
    bindEvents();
    startTelemetrySimulation();
  }

  function initParticleEngine() {
    try {
      if (window.ParticleEntityEngine) {
        STATE.entityEngine = new window.ParticleEntityEngine('entityCanvas');
      }
    } catch (e) {
      console.error('[Rafael-OS] Failed to initialize particle entity:', e);
    }
  }

  function initWebSocket() {
    try {
      STATE.ws = new WebSocket(CONFIG.wsUrl);

      STATE.ws.onopen = () => {
        console.log('[Rafael-OS] Display 2 Connected to Central Daemon.');
        if (DOM.lblSyncStatus) {
          DOM.lblSyncStatus.textContent = 'DISPLAY 1 SINCRONIZADO';
        }
        sendWS({ type: 'REGISTER', client: 'DISPLAY_2_ENTITY' });
      };

      STATE.ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          handleServerMessage(msg);
        } catch (e) {
          console.warn('[Rafael-OS] WS Parse error:', e);
        }
      };

      STATE.ws.onclose = () => {
        console.log('[Rafael-OS] WS Disconnected. Reconnecting in 4s...');
        if (DOM.lblSyncStatus) {
          DOM.lblSyncStatus.textContent = 'DESCONECTADO // TENTANDO RECONEXÃO';
        }
        setTimeout(initWebSocket, 4000);
      };
    } catch (e) {
      console.warn('[Rafael-OS] WebSocket failure:', e);
    }
  }

  function sendWS(payload) {
    if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
      STATE.ws.send(JSON.stringify(payload));
    }
  }

  function handleServerMessage(msg) {
    if (!msg || !msg.type) return;

    if (msg.type === 'STATUS' || msg.type === 'STATUS_CHANGE') {
      updateEntityStatus(msg.status, msg.intensity);
    } else if (msg.type === 'AI_SPEAK' || msg.type === 'AI_SPEAKING_START') {
      updateEntityStatus('SPEAKING', 'HIGH');
    } else if (msg.type === 'AI_SPEAKING_END') {
      updateEntityStatus('STANDBY', 'IDLE');
    } else if (msg.type === 'MIC_STATE' && msg.state === 'ESCUTANDO') {
      updateEntityStatus('LISTENING', 'MED');
    } else if (msg.type === 'TOGGLE_MODE') {
      if (DOM.btnToggleMode) DOM.btnToggleMode.click();
    }
  }

  function updateEntityStatus(status, intensity) {
    if (!DOM.entityStatusPill || !DOM.entityStatusLabel) return;

    DOM.entityStatusPill.classList.remove('speaking', 'listening');

    if (status === 'SPEAKING') {
      STATE.isSpeaking = true;
      DOM.entityStatusPill.classList.add('speaking');
      DOM.entityStatusLabel.textContent = 'ESTADO: FALANDO // INTENSIDADE: ALTA';

      if (STATE.entityEngine) {
        STATE.entityEngine.setSpeakingState(true, 0.85);
      }

      // Spike telemetry meters
      if (DOM.lblResonance) DOM.lblResonance.textContent = '432.0 Hz';
      if (DOM.lblQuantum) DOM.lblQuantum.textContent = '2.48 GW';
      if (DOM.valLingSynth) DOM.valLingSynth.textContent = '100%';

    } else if (status === 'LISTENING') {
      STATE.isSpeaking = false;
      DOM.entityStatusPill.classList.add('listening');
      DOM.entityStatusLabel.textContent = 'ESTADO: ESCUTANDO // CAPTAÇÃO ATIVA';

      if (STATE.entityEngine) {
        STATE.entityEngine.setListeningState(true);
      }

    } else {
      STATE.isSpeaking = false;
      DOM.entityStatusLabel.textContent = 'ESTADO: OBSERVANDO';

      if (STATE.entityEngine) {
        STATE.entityEngine.setSpeakingState(false);
      }

      if (DOM.lblResonance) DOM.lblResonance.textContent = '142.8 Hz';
      if (DOM.lblQuantum) DOM.lblQuantum.textContent = '1.21 GW';
      if (DOM.valLingSynth) DOM.valLingSynth.textContent = '99.2%';
    }
  }

  function startTelemetrySimulation() {
    setInterval(() => {
      // Subtle organic fluctuations
      if (!STATE.isSpeaking && DOM.lblResonance) {
        const freq = (140 + Math.random() * 5).toFixed(1);
        DOM.lblResonance.textContent = `${freq} Hz`;
      }
      if (DOM.lblThermal) {
        const temp = (37.8 + Math.random() * 0.8).toFixed(1);
        DOM.lblThermal.textContent = `${temp} °C`;
      }

      // Animate equalizer bars
      if (DOM.audioMeters && DOM.audioMeters.length) {
        DOM.audioMeters.forEach((bar) => {
          const mult = STATE.isSpeaking ? 16 : 4;
          const h = Math.max(3, Math.random() * mult);
          bar.style.height = `${h}px`;
        });
      }
    }, 120);
  }

  function bindEvents() {
    // Reassemble / Formar Corpo Button
    if (DOM.btnReassemble) {
      DOM.btnReassemble.addEventListener('click', () => {
        if (STATE.entityEngine) {
          STATE.entityEngine.startAssemblyAnimation();
        }
      });
    }

    // Toggle Mode (Humanoid <-> Olho de Deus)
    if (DOM.btnToggleMode) {
      DOM.btnToggleMode.addEventListener('click', () => {
        if (STATE.entityEngine) {
          const newMode = STATE.entityEngine.toggleMode();
          STATE.currentMode = newMode;
          if (DOM.lblModeToggle) {
            DOM.lblModeToggle.textContent = newMode === 'HUMANOID' ? 'ALTERNAR: OLHO DE DEUS' : 'ALTERNAR: ENTIDADE HUMANA';
          }
        }
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
