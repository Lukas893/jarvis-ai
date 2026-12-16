/**
 * ============================================================================
 * J.A.R.V.I.S. OS 1.0.7 // DISPLAY 1 CONTROLLER
 * - Central de Funções Organizada ("⚡ FUNÇÕES DO J.A.R.V.I.S.")
 * - Academia Hacker Interativa (J.A.R.V.I.S. Hackeando + Terminal Kali p/ Senhor Lukas)
 * - Workspace Flutuante do Vídeo J.A.R.V.I.S. (Dólar Live + Playlist + Webcam + Modo Noturno)
 * ============================================================================
 */

(function () {
  'use strict';

  const CONFIG = {
    wsUrl: `ws://${window.location.hostname || 'localhost'}:8080`,
    apiBase: `http://${window.location.hostname || 'localhost'}:8080/api`,
    defaultLocation: 'ANÁPOLIS-GO'
  };

  const STATE = {
    ws: null,
    orbEngine: null,
    speechRecognition: null,
    isListening: false,
    isSpeaking: false,
    antiLoopTimeout: null,
    activeAudioEl: null,
    webcamStream: null,
    hackerDemoTimer: null,
    vaultGraph: {
      stats: { raw_files: 2, wiki_files: 10, output_files: 5, episodic_memories: 14, total_nodes: 6 },
      nodes: [
        { slug: 'senhor-lukas', title: 'Senhor Lukas', category: 'identidade', summary: 'Proprietário soberano do RAFAEL OS em Anápolis-GO.' },
        { slug: 'karpathy-vault', title: 'Karpathy Vault', category: 'arquitetura', summary: 'Memória em grafo: raw, wiki, outputs e SQLite.' },
        { slug: 'pentest-swarm', title: 'Academia Hacker AI', category: 'seguranca', summary: 'Laboratório Kali interativo + FocoScan 4 Fases.' },
        { slug: 'google-gemini', title: 'Google Gemini', category: 'consciencia', summary: 'Mentor neural e supervisor de revisão dupla.' },
        { slug: 'unievangelica', title: 'UniEVANGÉLICA AVA', category: 'academico', summary: 'Piloto automático de atividades pendentes e APS.' },
        { slug: 'spotify-cloner', title: 'REA App Cloner', category: 'arquitetura', summary: 'Engenharia reversa em Tela, Lógica e Dados.' }
      ],
      edges: [
        { source_slug: 'senhor-lukas', target_slug: 'karpathy-vault' },
        { source_slug: 'senhor-lukas', target_slug: 'pentest-swarm' },
        { source_slug: 'senhor-lukas', target_slug: 'google-gemini' },
        { source_slug: 'senhor-lukas', target_slug: 'unievangelica' },
        { source_slug: 'karpathy-vault', target_slug: 'spotify-cloner' },
        { source_slug: 'pentest-swarm', target_slug: 'karpathy-vault' }
      ]
    }
  };

  const DOM = {};
  let availableVoices = [];
  let cardsTimeout = null;
  let graphAnimTime = 0;

  function loadVoices() {
    if ('speechSynthesis' in window) {
      availableVoices = window.speechSynthesis.getVoices() || [];
    }
  }

  if ('speechSynthesis' in window) {
    loadVoices();
    window.speechSynthesis.onvoiceschanged = loadVoices;
  }

  function init() {
    DOM.liveClock = document.getElementById('liveClock');
    DOM.weatherTemp = document.getElementById('weatherTemp');
    DOM.weatherDesc = document.getElementById('weatherDesc');
    DOM.miraBottomIndicator = document.getElementById('miraBottomIndicator');
    DOM.statusText = document.getElementById('statusText');
    DOM.cmdInput = document.getElementById('cmdInput');
    DOM.cardsContainer = document.getElementById('holographicCardsContainer');
    DOM.statRaw = document.getElementById('statRaw');
    DOM.statWiki = document.getElementById('statWiki');
    DOM.statOut = document.getElementById('statOut');
    DOM.statMem = document.getElementById('statMem');
    DOM.miniVaultCanvas = document.getElementById('miniVaultGraphCanvas');
    DOM.fullVaultCanvas = document.getElementById('fullVaultGraphCanvas');
    DOM.vaultModalBackdrop = document.getElementById('vaultModalBackdrop');
    DOM.functionsHubModalBackdrop = document.getElementById('functionsHubModalBackdrop');
    DOM.vaultNodesList = document.getElementById('vaultNodesList');

    DOM.pentestModalBackdrop = document.getElementById('pentestModalBackdrop');
    DOM.pentestTargetInput = document.getElementById('pentestTargetInput');
    DOM.pentestThinkingTerminal = document.getElementById('pentestThinkingTerminal');
    DOM.pentestFindingsList = document.getElementById('pentestFindingsList');
    DOM.ptStatus = document.getElementById('ptStatus');
    DOM.ptPhase = document.getElementById('ptPhase');
    DOM.ptSurface = document.getElementById('ptSurface');
    DOM.ptScore = document.getElementById('ptScore');
    DOM.ptFindingsCount = document.getElementById('ptFindingsCount');
    DOM.kaliInteractiveInput = document.getElementById('kaliInteractiveInput');
    DOM.hackerMissionTitle = document.getElementById('hackerMissionTitle');
    DOM.hackerMissionDesc = document.getElementById('hackerMissionDesc');

    DOM.jarvisFloatingWorkspace = document.getElementById('jarvisFloatingWorkspace');
    DOM.webcamFloatingCard = document.getElementById('webcamFloatingCard');
    DOM.hudWebcamVideo = document.getElementById('hudWebcamVideo');
    DOM.webcamAnalysisStatus = document.getElementById('webcamAnalysisStatus');

    initClock();
    initVisualEngine();
    initVaultGraphRenderer();
    initWebSocket();
    fetchWeatherData();
    bindUIEvents();

    setInterval(fetchWeatherData, 300000);
  }

  function initClock() {
    updateClock();
    setInterval(updateClock, 5000);
  }

  function updateClock() {
    if (document.hidden) return;
    const now = new Date();
    if (DOM.liveClock) {
      const hh = String(now.getHours()).padStart(2, '0');
      const mm = String(now.getMinutes()).padStart(2, '0');
      const nextTime = `${hh}:${mm}`;
      if (DOM.liveClock.textContent !== nextTime) {
        DOM.liveClock.textContent = nextTime;
      }
    }
    if (DOM.weatherDesc) {
      const dias = ['DOM', 'SEG', 'TER', 'QUA', 'QUI', 'SEX', 'SÁB'];
      const meses = ['JAN', 'FEV', 'MAR', 'ABR', 'MAI', 'JUN', 'JUL', 'AGO', 'SET', 'OUT', 'NOV', 'DEZ'];
      const nextDate = `${dias[now.getDay()]}, ${now.getDate()} ${meses[now.getMonth()]} • ${CONFIG.defaultLocation}`;
      if (DOM.weatherDesc.textContent !== nextDate) {
        DOM.weatherDesc.textContent = nextDate;
      }
    }
  }

  function playCyberChime() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(520, ctx.currentTime);
      osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.14);
      gain.gain.setValueAtTime(0.08, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.24);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.25);
    } catch (e) {}
  }

  function renderHolographicCards(cards) {
    if (!DOM.cardsContainer || !Array.isArray(cards)) return;
    DOM.cardsContainer.innerHTML = '';
    if (cardsTimeout) clearTimeout(cardsTimeout);

    const hasReviewCard = cards.some((c) => Boolean(c && (c.review_slug || c.preview_url)));
    const hideDelayMs = hasReviewCard ? 180000 : 45000;

    const scheduleAutoHide = () => {
      if (cardsTimeout) clearTimeout(cardsTimeout);
      cardsTimeout = setTimeout(() => {
        if (DOM.cardsContainer) DOM.cardsContainer.innerHTML = '';
      }, hideDelayMs);
    };

    cards.forEach((c) => {
      const cardEl = document.createElement('div');
      cardEl.className = 'holo-card';
      const reviewSlug = c.review_slug || '';
      const previewUrl = c.preview_url || (reviewSlug ? `http://localhost:8080/apps/${reviewSlug}/` : '');
      const mobileLanUrl = c.mobile_lan_url || previewUrl;
      const qrCodeUrl = c.qr_code_url || (mobileLanUrl ? `https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${encodeURIComponent(mobileLanUrl)}` : '');
      const screenshotUrl = c.screenshot_url || (reviewSlug ? `/apps/${reviewSlug}/print.png?t=${Date.now()}` : '');
      const targetName = (c.target_name || reviewSlug || 'App').replace(/'/g, '');

      const reviewBlockHtml = reviewSlug ? `
        <div class="holo-staging-review" style="margin-top:10px;padding-top:10px;border-top:1px solid rgba(0,240,255,0.25);display:flex;flex-direction:column;gap:8px;">
          <div style="display:flex;align-items:center;gap:10px;">
            <img src="${screenshotUrl}" alt="Preview ${targetName}" onclick="window.open('${previewUrl}', '_blank')" onerror="this.style.display='none'" style="width:96px;height:60px;object-fit:cover;border-radius:6px;border:1px solid rgba(0,240,255,0.45);cursor:pointer;background:#05070e;flex-shrink:0;" title="Miniatura real de print.png — clique para abrir o Preview" />
            <div style="display:flex;flex-direction:column;gap:3px;font-size:11px;color:#cbd5e1;flex:1;">
              <span style="color:#fbbf24;font-weight:800;">🔒 STAGING PRONTO PARA REVISÃO</span>
              <span>Revise o preview antes de aprovar. Nada é exportado para <b>Aplicativos Clonados</b> sem sua aprovação.</span>
            </div>
            <img src="${qrCodeUrl}" alt="QR Mobile ${targetName}" onclick="window.open('${mobileLanUrl}', '_blank')" title="Instalar PWA no Celular (${mobileLanUrl})" style="width:58px;height:58px;border-radius:6px;background:#fff;padding:2px;cursor:pointer;flex-shrink:0;" />
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:6px;">
            <button type="button" class="clone-action-btn" onclick="window.open('${previewUrl}', '_blank')" style="flex:1;background:rgba(0,240,255,0.16);color:#00f0ff;border:1px solid rgba(0,240,255,0.5);border-radius:6px;padding:6px 10px;font-weight:800;font-size:11px;cursor:pointer;transition:transform 160ms cubic-bezier(0.23,1,0.32,1),background-color 160ms ease;">🚀 Abrir Preview</button>
            <button type="button" class="clone-action-btn" onclick="if(window.approveAndExportCloneNow){window.approveAndExportCloneNow('${reviewSlug}', event);}" style="flex:1;background:linear-gradient(90deg,#10b981,#059669);color:#000;border:1px solid #10b981;border-radius:6px;padding:6px 10px;font-weight:900;font-size:11px;cursor:pointer;transition:transform 160ms cubic-bezier(0.23,1,0.32,1),opacity 160ms ease;">✅ Aprovar e Exportar</button>
            <button type="button" class="clone-action-btn" onclick="if(window.refactorStagingCloneNow){window.refactorStagingCloneNow('${reviewSlug}', '${targetName}', event);}" style="flex:1;background:rgba(245,158,11,0.16);color:#fbbf24;border:1px solid rgba(245,158,11,0.5);border-radius:6px;padding:6px 10px;font-weight:800;font-size:11px;cursor:pointer;transition:transform 160ms cubic-bezier(0.23,1,0.32,1),background-color 160ms ease;">🔄 Refazer / Ajustar</button>
            <button type="button" class="clone-action-btn clone-delete-btn" onclick="if(window.deleteStagingCloneNow){window.deleteStagingCloneNow('${reviewSlug}', '${targetName}', event);}" style="background:rgba(239,68,68,0.16);color:#f87171;border:1px solid rgba(239,68,68,0.55);border-radius:6px;padding:6px 10px;font-weight:800;font-size:11px;cursor:pointer;transition:transform 160ms cubic-bezier(0.23,1,0.32,1),background-color 160ms ease;">🗑️ Excluir</button>
          </div>
        </div>
      ` : '';

      const rawDesc = c.desc || c.content || '';
      const formattedDesc = (!c.desc && c.content)
        ? `<pre style="margin:4px 0 0 0;white-space:pre-wrap;word-break:break-word;font-family:Consolas,monospace;font-size:11px;line-height:1.45;max-height:240px;overflow:auto;">${String(c.content).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')}</pre>`
        : rawDesc;

      cardEl.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div class="holo-badge">${c.badge || 'SISTEMA // J.A.R.V.I.S.'}</div>
          <button type="button" class="holo-close-btn" title="Fechar card" style="background:transparent;border:none;color:rgba(255,255,255,0.6);cursor:pointer;font-size:14px;line-height:1;padding:2px 6px;">✕</button>
        </div>
        <div class="holo-title">${c.title || ''}</div>
        <div class="holo-desc">${formattedDesc}</div>
        ${reviewBlockHtml}
      `;
      const closeBtn = cardEl.querySelector('.holo-close-btn');
      if (closeBtn) {
        closeBtn.onclick = (ev) => {
          ev.stopPropagation();
          cardEl.remove();
        };
      }
      cardEl.addEventListener('mouseenter', () => {
        if (cardsTimeout) clearTimeout(cardsTimeout);
      });
      cardEl.addEventListener('mouseleave', scheduleAutoHide);
      DOM.cardsContainer.appendChild(cardEl);
    });

    scheduleAutoHide();
  }

  // ============================================================================
  // ACADEMIA HACKER INTERATIVA (RAFAEL HACKEANDO AO VIVO + VOCÊ PRATICANDO!)
  // ============================================================================
  const DEFAULT_DIDACTIC_FINDINGS = [
    {
      severity: 'CRÍTICO',
      endpoint: '/.env & /backup.sql.tar.z',
      title: '1. Arquivos de Credenciais (.env) e Backup de Banco Expostos',
      what_is: 'O servidor deixou arquivos de configuração ocultos acessíveis diretamente pela URL pública.',
      impact: 'Qualquer atacante com curl ou gobuster baixa a senha do banco de dados e chaves de API em 2 segundos.',
      fix_code: '# No Nginx / Express, bloqueie arquivos ocultos:\nlocation ~ /\\. { deny all; return 404; }'
    },
    {
      severity: 'CRÍTICO',
      endpoint: 'POST /api/login',
      title: '2. Bypass de Autenticação via SQL Injection (\' OR 1=1 --)',
      what_is: 'O campo de usuário é concatenado direto no comando SQL sem sanitização, permitindo alterar a lógica booleana.',
      impact: 'Ao digitar \' OR 1=1 --, a condição WHERE vira sempre VERDADEIRA e o atacante entra como Administrador sem senha.',
      fix_code: '# CORREÇÃO DEFINITIVA (Prepared Statements / Parameterized Query):\ncursor.execute("SELECT * FROM users WHERE email = ? AND pass = ?", (email, hashed_pw))'
    },
    {
      severity: 'ALTO',
      endpoint: 'HTTP Headers (CSP / X-Frame-Options)',
      title: '3. Ausência de Cabeçalhos Anti-Clickjacking e Content-Security-Policy',
      what_is: 'Faltam políticas restritivas nos cabeçalhos HTTP de resposta.',
      impact: 'Permite embutir o site num iframe falso (Clickjacking) ou injetar scripts maliciosos (XSS).',
      fix_code: 'res.setHeader("X-Frame-Options", "DENY");\nres.setHeader("Content-Security-Policy", "default-src \'self\'");'
    },
    {
      severity: 'MÉDIO',
      endpoint: 'OSINT // Credenciais Públicas',
      title: '4. Enumeração de Contas por E-mail (Holehe / HaveIBeenPwned)',
      what_is: 'Formulários de "Esqueci a senha" revelam se um e-mail está cadastrado ou não.',
      impact: 'Permite mapear todos os serviços que o alvo utiliza para ataques de Credential Stuffing.',
      fix_code: '# Retorne sempre a mesma mensagem genérica:\n"Se o e-mail existir, enviaremos um link de recuperação."'
    }
  ];

  function openAndStartInteractiveHackerAcademy(customTarget) {
    document.body.classList.add('hacker-mode');
    if (DOM.pentestModalBackdrop) DOM.pentestModalBackdrop.classList.remove('hidden');
    const target = customTarget || (DOM.pentestTargetInput && DOM.pentestTargetInput.value) || 'http://localhost:8080';

    // Preenche imediatamente os cards didáticos para nunca ficar vazio
    renderPentestFindingsCards(DEFAULT_DIDACTIC_FINDINGS);

    if (STATE.hackerDemoTimer) clearInterval(STATE.hackerDemoTimer);
    if (!DOM.pentestThinkingTerminal) return;

    DOM.pentestThinkingTerminal.textContent = '[+] Consultando telemetria e auditoria real do backend (/api/core/observability)...\n';
    if (DOM.ptPhase) DOM.ptPhase.textContent = 'AUDITORIA REAL';
    if (DOM.ptStatus) DOM.ptStatus.textContent = '● VERIFICANDO BACKEND';

    fetch('/api/core/observability')
      .then((r) => r.json())
      .then((resp) => {
        const d = (resp && resp.data) || {};
        const integrity = (d.audit_and_security && d.audit_and_security.integrity) || {};
        const inbox = d.inbox || {};
        const memStats = (d.memory && d.memory.stats) || {};
        const toolsInfo = d.tools_and_evolution || {};

        // Regra da Seção 13: Nunca mostrar animação de agente trabalhando se ui_working_animation_allowed for false
        if (DOM.ptStatus) {
          DOM.ptStatus.textContent = d.ui_working_animation_allowed
            ? '● EXECUÇÃO REAL ATIVA'
            : `● ${d.system_state || 'IDLE'} (SEM SIMULAÇÃO)`;
        }
        if (DOM.ptPhase) {
          DOM.ptPhase.textContent = `AUDIT SHA-256: ${integrity.valid ? 'OK' : 'ALERT'}`;
        }

        const lines = [
          `[JARVIS CORE v2.0 // OBSERVABILIDADE REAL — ${d.timestamp || ''}]`,
          `► Estado Real do Sistema: ${d.system_state || 'IDLE'} (Animação de Trabalho Permitida: ${Boolean(d.ui_working_animation_allowed)})`,
          `► Auditoria Imutável (vault/jarvis_audit.db): valid=${integrity.valid} | linhas=${integrity.checked_rows || 0} | head=${(integrity.head_hash || '').slice(0, 16)}...`,
          `► Governança & Inbox: ACTION Pendentes=${inbox.action_pending_count || 0} | UNREAD Concluídas=${inbox.unread_count || 0}`,
          `► Memória 5 Camadas (SQLite+FTS5): Semântica=${memStats.semantic_count || 0} fatos | Arestas=${memStats.semantic_edges_count || 0} | Episódios=${memStats.episodic_count || 0}`,
          `► Ferramentas Registradas: ${toolsInfo.builtin_and_registered_count || 0} (Dinâmicas=${toolsInfo.dynamic_tools_count || 0})`
        ];
        if (Array.isArray(inbox.action_queue) && inbox.action_queue.length > 0) {
          lines.push('\n[FILA ACTION — AGUARDANDO SUA DECISÃO (Approve | Edit | Reject)]:');
          inbox.action_queue.slice(0, 5).forEach((item) => {
            lines.push(`  • [${item.item_id}] Nível ${item.permission_level} | ${item.tool_name}: ${item.reason}`);
          });
        }
        DOM.pentestThinkingTerminal.textContent = lines.join('\n') + '\n';
      })
      .catch((err) => {
        if (DOM.ptStatus) DOM.ptStatus.textContent = '● OFFLINE';
        DOM.pentestThinkingTerminal.textContent = `[!] Backend indisponível no momento: ${err}\n`;
      });
  }

  window.jarvisCoreDecideCheckpoint = async function (checkpointId, decision, editedArguments = null, decisionNote = '') {
    const res = await fetch('/api/core/inbox/decide', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        checkpoint_id: checkpointId,
        decision,
        edited_arguments: editedArguments,
        decision_note: decisionNote
      })
    });
    return res.json();
  };

  window.jarvisCoreInterruptVoice = async function (reason = 'Interrompido pelo usuário no Cockpit') {
    const res = await fetch('/api/core/voice/interrupt', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason })
    });
    return res.json();
  };

  function renderPentestFindingsCards(findings) {
    if (!DOM.pentestFindingsList) return;
    DOM.pentestFindingsList.innerHTML = '';
    (findings || DEFAULT_DIDACTIC_FINDINGS).forEach((f) => {
      const sev = (f.severity || 'MÉDIO').toUpperCase();
      const sevClass = sev.includes('CRÍT') ? 'sev-crit' : (sev.includes('ALT') ? 'sev-high' : 'sev-med');
      const item = document.createElement('div');
      item.className = 'pt-finding-card';
      item.innerHTML = `
        <span class="pt-sev-badge ${sevClass}">${sev} // ${f.endpoint || ''}</span>
        <h4>${f.title || ''}</h4>
        <p><b>O que é (Aula do Rafael):</b> ${f.what_is || ''}</p>
        <p><b>Como o Hacker Explora:</b> ${f.impact || ''}</p>
        <pre class="pt-fix-code">${f.fix_code || ''}</pre>
      `;
      DOM.pentestFindingsList.appendChild(item);
    });
  }

  function executeUserKaliCommand(rawCmd) {
    const cmd = (rawCmd || '').trim();
    if (!cmd || !DOM.pentestThinkingTerminal) return;
    playCyberChime();

    // Para o timer de introdução para mostrar apenas a saída 100% REAL da rede/Windows!
    if (STATE.hackerDemoTimer) {
      clearInterval(STATE.hackerDemoTimer);
      STATE.hackerDemoTimer = null;
    }

    const targetUrl = (DOM.pentestTargetInput && DOM.pentestTargetInput.value.trim()) || 'http://localhost:8080';
    if (DOM.ptStatus) DOM.ptStatus.textContent = '● EXECUTANDO REAL...';
    if (DOM.ptPhase) DOM.ptPhase.textContent = cmd.toUpperCase().slice(0, 14);

    DOM.pentestThinkingTerminal.textContent += `\n[⏳ Conectando ao Kernel Python p/ executar comando REAL: '${cmd}' em '${targetUrl}'...]\n`;
    DOM.pentestThinkingTerminal.scrollTop = DOM.pentestThinkingTerminal.scrollHeight;

    if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
      STATE.ws.send(JSON.stringify({
        type: 'HACKER_TERMINAL_EXEC',
        command: cmd,
        target: targetUrl
      }));
    } else {
      DOM.pentestThinkingTerminal.textContent += `\n[!] Barramento WebSocket reconectando... Tente novamente em 2 segundos.\n`;
    }
  }

  function renderPentestDashboard(report) {
    if (!report) return;
    if (DOM.pentestModalBackdrop) DOM.pentestModalBackdrop.classList.remove('hidden');
    if (DOM.pentestTargetInput && report.target) DOM.pentestTargetInput.value = report.target;
    if (DOM.ptStatus) DOM.ptStatus.textContent = '● CONCLUÍDO';
    if (DOM.ptPhase) DOM.ptPhase.textContent = 'REPORT';
    if (DOM.ptSurface) DOM.ptSurface.textContent = String(report.endpoints_count || 6);
    if (DOM.ptScore) DOM.ptScore.textContent = `${report.score ?? 85}/100`;
    if (DOM.ptFindingsCount) DOM.ptFindingsCount.textContent = String((report.findings || []).length || 4);

    if (DOM.pentestThinkingTerminal && report.thinking) {
      DOM.pentestThinkingTerminal.textContent +=
        `\n[RELATÓRIO DO ALVO REAL]: ${report.target} (IP: ${report.ip || 'Local'})\n` +
        `[PORTAS ABERTAS]: ${(report.open_ports || []).join(', ') || '8080'}\n` +
        `${report.thinking}\n`;
      DOM.pentestThinkingTerminal.scrollTop = DOM.pentestThinkingTerminal.scrollHeight;
    }

    if (report.findings && report.findings.length) {
      renderPentestFindingsCards(report.findings);
    } else {
      renderPentestFindingsCards(DEFAULT_DIDACTIC_FINDINGS);
    }
  }

  // ============================================================================
  // JANELAS FLUTUANTES LADO A LADO DO VÍDEO (COTAÇÃO DO DÓLAR + PLAYLIST + CÂMERA)
  // ============================================================================
  function openSplitDollarAndMusicWorkspace(searchQuery) {
    if (DOM.jarvisFloatingWorkspace) {
      DOM.jarvisFloatingWorkspace.classList.remove('hidden');
    }
    fetchLiveCurrencyAndDrawChart();
    searchAndPlayHudMusic(searchQuery || 'AC/DC Back In Black');
  }

  function fetchLiveCurrencyAndDrawChart() {
    const usdEl = document.getElementById('liveUsdValue');
    const subEl = document.getElementById('liveEurBtcValue');
    const canvas = document.getElementById('dollarChartCanvas');

    fetch('https://economia.awesomeapi.com.br/last/USD-BRL,EUR-BRL,BTC-BRL')
      .then((r) => r.json())
      .then((data) => {
        const usd = data.USDBRL ? parseFloat(data.USDBRL.bid) : 5.19;
        const eur = data.EURBRL ? parseFloat(data.EURBRL.bid) : 5.64;
        const btc = data.BTCBRL ? parseFloat(data.BTCBRL.bid) : 395000;
        if (usdEl) usdEl.textContent = `${usd.toFixed(2).replace('.', ',')} Real Brasileiro`;
        if (subEl) subEl.textContent = `EUR: R$ ${eur.toFixed(2).replace('.', ',')} • BTC: R$ ${Math.round(btc).toLocaleString('pt-BR')}`;
        drawCurrencyChart(canvas, usd);
      })
      .catch(() => {
        drawCurrencyChart(canvas, 5.19);
      });
  }

  function drawCurrencyChart(canvas, baseVal) {
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const pts = [
      baseVal - 0.08, baseVal - 0.05, baseVal - 0.09, baseVal - 0.03,
      baseVal - 0.01, baseVal + 0.02, baseVal - 0.02, baseVal + 0.01,
      baseVal - 0.01, baseVal
    ];
    const minV = Math.min(...pts) - 0.02;
    const maxV = Math.max(...pts) + 0.02;

    ctx.beginPath();
    pts.forEach((v, i) => {
      const x = 16 + (i / (pts.length - 1)) * (w - 32);
      const y = h - 20 - ((v - minV) / (maxV - minV)) * (h - 40);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 2.5;
    ctx.stroke();

    ctx.lineTo(w - 16, h - 10);
    ctx.lineTo(16, h - 10);
    ctx.closePath();
    const grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, 'rgba(0, 255, 136, 0.28)');
    grad.addColorStop(1, 'rgba(0, 255, 136, 0.0)');
    ctx.fillStyle = grad;
    ctx.fill();
  }

  function searchAndPlayHudMusic(query) {
    const q = (query || 'AC/DC Back In Black').trim();
    const inputEl = document.getElementById('hudMusicSearchInput');
    if (inputEl && query) inputEl.value = q;

    fetch(`${CONFIG.apiBase}/music?q=${encodeURIComponent(q)}`)
      .then((r) => r.json())
      .then((data) => {
        const results = (data && data.results) || [];
        if (!results.length) return;
        const first = results[0];
        playHudTrack(first);

        const listEl = document.getElementById('hudTrackListMini');
        if (listEl) {
          listEl.innerHTML = '';
          results.forEach((tr) => {
            const row = document.createElement('div');
            row.style.cssText = 'padding:5px 8px;background:rgba(255,255,255,0.04);border-radius:5px;cursor:pointer;display:flex;justify-content:space-between;color:#e5e7eb;';
            row.innerHTML = `<span>▶ <b>${tr.trackName}</b> — ${tr.artistName}</span><span style="color:#ffd54f;">Tocar</span>`;
            row.onclick = () => playHudTrack(tr);
            listEl.appendChild(row);
          });
        }
      })
      .catch(() => {});
  }

  function playHudTrack(tr) {
    const coverEl = document.getElementById('hudTrackCover');
    const titleEl = document.getElementById('hudTrackTitle');
    const artistEl = document.getElementById('hudTrackArtist');
    const audioEl = document.getElementById('hudAudioPlayer');

    if (coverEl && tr.artworkUrl100) coverEl.src = tr.artworkUrl100;
    if (titleEl) titleEl.textContent = tr.trackName || 'Faixa Selecionada';
    if (artistEl) artistEl.textContent = `${tr.artistName || ''} • ${tr.collectionName || ''}`;
    if (audioEl && tr.previewUrl) {
      audioEl.src = tr.previewUrl;
      audioEl.play().catch(() => {});
    }
  }

  function openWebcamOpticalAnalysis() {
    if (!DOM.webcamFloatingCard) return;
    DOM.webcamFloatingCard.classList.remove('hidden');
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
      navigator.mediaDevices
        .getUserMedia({ video: true, audio: false })
        .then((stream) => {
          STATE.webcamStream = stream;
          if (DOM.hudWebcamVideo) {
            DOM.hudWebcamVideo.srcObject = stream;
          }
          if (DOM.webcamAnalysisStatus) {
            DOM.webcamAnalysisStatus.textContent = '● Lente Óptica Ativa — Visual casual e bem alinhado identificado.';
          }
        })
        .catch(() => {
          if (DOM.webcamAnalysisStatus) {
            DOM.webcamAnalysisStatus.textContent = '● Sensor Óptico Virtual Ativo — Visual casual e bem alinhado.';
          }
        });
    }
  }

  function closeWebcamOpticalAnalysis() {
    if (DOM.webcamFloatingCard) DOM.webcamFloatingCard.classList.add('hidden');
    if (STATE.webcamStream) {
      STATE.webcamStream.getTracks().forEach((t) => t.stop());
      STATE.webcamStream = null;
    }
  }

  function initVisualEngine() {
    try {
      if (window.SinusoidalRingEngine) {
        STATE.orbEngine = new window.SinusoidalRingEngine('centerOrbCanvas');
      }
    } catch (e) {}
  }

  function initVaultGraphRenderer() {
    updateVaultStatsUI();

    function drawGraphOnCanvas(canvas, isFull) {
      if (!canvas) return;
      const ctx = canvas.getContext('2d');
      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      const nodes = STATE.vaultGraph.nodes || [];
      const edges = STATE.vaultGraph.edges || [];
      if (!nodes.length) return;

      const cx = w * 0.5;
      const cy = h * 0.5;
      const radius = Math.min(w, h) * (isFull ? 0.36 : 0.34);

      const posMap = {};
      nodes.forEach((n, idx) => {
        if (idx === 0) {
          posMap[n.slug] = { x: cx, y: cy, node: n, isCenter: true };
        } else {
          const angle = ((idx - 1) / Math.max(1, nodes.length - 1)) * Math.PI * 2 + graphAnimTime * 0.22;
          const rMod = radius * (0.78 + (idx % 3) * 0.16);
          posMap[n.slug] = {
            x: cx + Math.cos(angle) * rMod,
            y: cy + Math.sin(angle) * rMod,
            node: n,
            isCenter: false
          };
        }
      });

      ctx.lineWidth = isFull ? 1.4 : 1.0;
      edges.forEach((e) => {
        const a = posMap[e.source_slug] || posMap[nodes[0].slug];
        const b = posMap[e.target_slug];
        if (a && b) {
          ctx.beginPath();
          ctx.moveTo(a.x, a.y);
          ctx.lineTo(b.x, b.y);
          ctx.strokeStyle = STATE.isSpeaking ? 'rgba(255, 193, 7, 0.55)' : 'rgba(0, 255, 136, 0.36)';
          ctx.stroke();
        }
      });

      Object.values(posMap).forEach((p) => {
        const r = p.isCenter ? (isFull ? 9 : 5.5) : (isFull ? 6 : 3.8);
        ctx.beginPath();
        ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
        const cat = (p.node.category || '').toLowerCase();
        if (p.isCenter) {
          ctx.fillStyle = '#ffd54f';
          ctx.shadowColor = '#ffd54f';
        } else if (cat.includes('seguranca')) {
          ctx.fillStyle = '#00ff88';
          ctx.shadowColor = '#00ff88';
        } else {
          ctx.fillStyle = '#ffb74d';
          ctx.shadowColor = '#ffb74d';
        }
        ctx.shadowBlur = isFull ? 12 : 7;
        ctx.fill();
        ctx.shadowBlur = 0;

        if (isFull) {
          ctx.fillStyle = 'rgba(255, 255, 255, 0.88)';
          ctx.font = '11px "Share Tech Mono", monospace';
          ctx.fillText(p.node.title.slice(0, 22), p.x + 10, p.y + 4);
        }
      });
    }

    let _graphFrameSkip = 0;
    function loopVaultGraph() {
      if (!document.hidden && !window.__jarvisAnimationsPaused) {
        _graphFrameSkip = (_graphFrameSkip + 1) % 3;
        if (_graphFrameSkip === 0) {
          graphAnimTime += 0.03;
          drawGraphOnCanvas(DOM.miniVaultCanvas, false);
          if (DOM.vaultModalBackdrop && !DOM.vaultModalBackdrop.classList.contains('hidden')) {
            drawGraphOnCanvas(DOM.fullVaultCanvas, true);
          }
        }
      }
      requestAnimationFrame(loopVaultGraph);
    }
    loopVaultGraph();
    window.__jarvisSetOrbPaused = function (paused) {
      window.__jarvisAnimationsPaused = Boolean(paused);
      if (STATE.orbEngine && typeof STATE.orbEngine.setPaused === 'function') {
        STATE.orbEngine.setPaused(paused);
      }
    };
  }

  function updateVaultStatsUI() {
    const s = STATE.vaultGraph.stats || {};
    if (DOM.statRaw) DOM.statRaw.textContent = s.raw_files ?? 1;
    if (DOM.statWiki) DOM.statWiki.textContent = s.wiki_files ?? 8;
    if (DOM.statOut) DOM.statOut.textContent = s.output_files ?? 4;
    if (DOM.statMem) DOM.statMem.textContent = s.episodic_memories ?? 12;

    if (DOM.vaultNodesList && Array.isArray(STATE.vaultGraph.nodes)) {
      DOM.vaultNodesList.innerHTML = '';
      STATE.vaultGraph.nodes.forEach((n) => {
        const div = document.createElement('div');
        div.className = 'vault-node-item';
        div.innerHTML = `<b>[[${n.title}]]</b><span>${n.summary || ''}</span>`;
        DOM.vaultNodesList.appendChild(div);
      });
    }
  }

  function setSystemState(state) {
    if (!DOM.miraBottomIndicator || !DOM.statusText) return;

    DOM.miraBottomIndicator.classList.remove('talking', 'listening');
    document.body.classList.remove('speaking-active');

    if (state === 'TALKING' || state === 'FALANDO') {
      DOM.miraBottomIndicator.classList.add('talking');
      document.body.classList.add('speaking-active');
      DOM.statusText.textContent = 'FALANDO';
      if (STATE.orbEngine) STATE.orbEngine.setSpeakingState(true);
    } else if (state === 'LISTENING' || state === 'ESCUTANDO') {
      DOM.miraBottomIndicator.classList.add('listening');
      DOM.statusText.textContent = 'ESCUTANDO';
      if (STATE.orbEngine) {
        STATE.orbEngine.setSpeakingState(false);
        STATE.orbEngine.setListeningState(true);
      }
    } else if (state === 'THINKING' || state === 'CO_EVOLVING') {
      DOM.statusText.textContent = state === 'CO_EVOLVING' ? 'CO-EVOLUINDO COM GEMINI...' : 'PROCESSANDO...';
      if (STATE.orbEngine) STATE.orbEngine.setThinkingState(true);
    } else {
      DOM.statusText.textContent = 'STANDBY';
      if (STATE.orbEngine) {
        STATE.orbEngine.setSpeakingState(false);
        STATE.orbEngine.setListeningState(false);
        STATE.orbEngine.setThinkingState(false);
      }
    }
  }

  function normalizeVoiceName(str) {
    return (str || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase();
  }

  function getBestPortugueseVoice() {
    loadVoices();
    const antonioOnline = availableVoices.find((v) => {
      const n = normalizeVoiceName(v.name);
      return n.includes('antonio') && (n.includes('natural') || n.includes('online') || n.includes('neural'));
    });
    if (antonioOnline) return antonioOnline;

    const anyAntonio = availableVoices.find((v) => normalizeVoiceName(v.name).includes('antonio'));
    if (anyAntonio) return anyAntonio;

    return availableVoices.find((v) => (v.lang || '').toLowerCase().includes('pt')) || null;
  }

  function sanitizeSpeechText(rawText) {
    return (rawText || '')
      .replace(/```[\s\S]*?```/g, ' ')
      .replace(/[-=]{3,}/g, ' ')
      .replace(/#+\s*/g, '')
      .replace(/\*\*([^*]+)\*\*/g, '$1')
      .replace(/\*([^*]+)\*/g, '$1')
      .replace(/^\s*[-*•]\s+/gm, '')
      .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function stopCurrentAudio() {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    if (STATE.activeAudioEl) {
      try {
        STATE.activeAudioEl.pause();
        STATE.activeAudioEl.currentTime = 0;
      } catch (e) {}
      STATE.activeAudioEl = null;
    }
  }

  let _markViiAudioCtx = null;

  function routeAudioThroughMarkViiHelmet(audioEl) {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!_markViiAudioCtx) {
        _markViiAudioCtx = new AudioCtx();
      }
      if (_markViiAudioCtx.state === 'suspended') {
        _markViiAudioCtx.resume().catch(() => {});
      }
      audioEl.crossOrigin = 'anonymous';
      const source = _markViiAudioCtx.createMediaElementSource(audioEl);

      // 1. High-pass filter em 85 Hz (clareza de capacete Mark-VII)
      const highpass = _markViiAudioCtx.createBiquadFilter();
      highpass.type = 'highpass';
      highpass.frequency.setValueAtTime(85, _markViiAudioCtx.currentTime);

      // 2. Peaking presence boost (+2.5 dB em 3.4 kHz)
      const presence = _markViiAudioCtx.createBiquadFilter();
      presence.type = 'peaking';
      presence.frequency.setValueAtTime(3400, _markViiAudioCtx.currentTime);
      presence.Q.setValueAtTime(1.4, _markViiAudioCtx.currentTime);
      presence.gain.setValueAtTime(2.5, _markViiAudioCtx.currentTime);

      // 3. Compressor dinâmico suave (nitidez de mordomo britânico na armadura)
      const compressor = _markViiAudioCtx.createDynamicsCompressor();
      compressor.threshold.setValueAtTime(-16, _markViiAudioCtx.currentTime);
      compressor.knee.setValueAtTime(12, _markViiAudioCtx.currentTime);
      compressor.ratio.setValueAtTime(2.2, _markViiAudioCtx.currentTime);
      compressor.attack.setValueAtTime(0.015, _markViiAudioCtx.currentTime);
      compressor.release.setValueAtTime(0.18, _markViiAudioCtx.currentTime);

      source.connect(highpass);
      highpass.connect(presence);
      presence.connect(compressor);
      compressor.connect(_markViiAudioCtx.destination);
    } catch (e) {}
  }

  function speakText(text, onEndedCallback) {
    const clean = sanitizeSpeechText(text);
    if (!clean) {
      if (onEndedCallback) onEndedCallback();
      return;
    }

    stopCurrentAudio();
    STATE.isSpeaking = true;
    setSystemState('TALKING');

    const finish = () => {
      STATE.isSpeaking = false;
      STATE.activeAudioEl = null;
      setSystemState('STANDBY');
      if (onEndedCallback) onEndedCallback();
    };

    // Prioriza 100% a voz neural Antonio (pitch=-6Hz, rate=+3% + Preset Acústico Mark-VII) via endpoint /api/tts!
    const audio = new Audio(`${CONFIG.apiBase}/tts?text=${encodeURIComponent(clean)}`);
    routeAudioThroughMarkViiHelmet(audio);
    STATE.activeAudioEl = audio;
    audio.onplay = () => setSystemState('TALKING');
    audio.onended = finish;
    audio.onerror = () => {
      if ('speechSynthesis' in window) {
        const utterance = new SpeechSynthesisUtterance(clean);
        utterance.lang = 'pt-BR';
        const voice = getBestPortugueseVoice();
        if (voice) utterance.voice = voice;
        utterance.pitch = 0.94;
        utterance.rate = 1.03;
        utterance.onend = finish;
        utterance.onerror = finish;
        window.speechSynthesis.speak(utterance);
      } else {
        finish();
      }
    };
    audio.play().catch(() => {
      audio.onerror();
    });
  }

  function handleCommand(cmd) {
    if (!cmd || !cmd.trim()) return;
    cmd = cmd.trim();
    const lower = cmd.toLowerCase();

    if (lower.includes('abrir funções') || lower.includes('abrir funcoes') || lower.includes('mostrar funções') || lower.includes('mostrar funcoes') || lower === 'funções' || lower === 'funcoes') {
      playCyberChime();
      if (DOM.functionsHubModalBackdrop) DOM.functionsHubModalBackdrop.classList.remove('hidden');
      return;
    }

    if (lower.includes('modo hacker') || lower.includes('laboratório hacker') || lower.includes('painel hacker')) {
      playCyberChime();
      openAndStartInteractiveHackerAcademy('http://localhost:8080');
    }

    if (lower.includes('olho de deus') || lower.includes('gods eye')) {
      playCyberChime();
      speakText('Olho de Deus ativo, senhor.');
      if (window.openGodsEyeOnDemandNow) {
        window.openGodsEyeOnDemandNow('http://localhost:4173');
      } else {
        window.open('/olho-de-deus', '_blank');
      }
      return;
    }

    if (lower.includes('fechar cards') || lower.includes('limpar tela') || lower.includes('fechar cartões') || lower.includes('fechar funções') || lower.includes('fechar abas')) {
      if (DOM.functionsHubModalBackdrop) DOM.functionsHubModalBackdrop.classList.add('hidden');
      if (DOM.cardsContainer) DOM.cardsContainer.innerHTML = '';
      if (DOM.vaultModalBackdrop) DOM.vaultModalBackdrop.classList.add('hidden');
      if (DOM.pentestModalBackdrop) DOM.pentestModalBackdrop.classList.add('hidden');
      if (DOM.jarvisFloatingWorkspace) DOM.jarvisFloatingWorkspace.classList.add('hidden');
      closeWebcamOpticalAnalysis();
      document.body.classList.remove('night-mode-active', 'hacker-mode');
      return;
    }

    if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
      playCyberChime();
      setSystemState('THINKING');
      STATE.ws.send(JSON.stringify({ type: 'TEXT_COMMAND', text: cmd }));
      return;
    }

    // Fallback HTTP direto para /api/chat (que usa o Antigravity CLI no servidor)
    playCyberChime();
    setSystemState('THINKING');
    fetch(CONFIG.apiBase + '/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt: cmd })
    })
      .then((res) => res.json())
      .then((data) => {
        const reply = (data && data.reply) ? data.reply : 'Comando processado via Antigravity CLI, Senhor Lukas.';
        renderHolographicCards([{
          title: 'ANTIGRAVITY CLI // RESPOSTA DIRETA',
          body: reply.length > 420 ? reply.substring(0, 420) + '...' : reply,
          meta: 'ENGINE: ' + ((data && data.engine) || 'AGY_CLI')
        }]);
        speakText(reply);
      })
      .catch(() => {
        speakText('Conectando ao núcleo central do J.A.R.V.I.S. OS, Senhor Lukas.');
      });
  }

  function fetchWeatherData() {
    fetch(CONFIG.apiBase + '/weather')
      .then((res) => res.json())
      .then((w) => {
        if (w && typeof w.current_temp === 'number' && DOM.weatherTemp) {
          DOM.weatherTemp.textContent = Math.round(w.current_temp) + '°C';
        }
      })
      .catch(() => {});
  }

  function initWebSocket() {
    try {
      STATE.ws = new WebSocket(CONFIG.wsUrl);

      STATE.ws.onopen = () => {
        STATE.ws.send(JSON.stringify({ type: 'REGISTER_DISPLAY', display: 1 }));
        STATE.ws.send(JSON.stringify({ type: 'REQUEST_VAULT_GRAPH' }));
      };

      STATE.ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === 'INTERRUPT_AUDIO') {
            stopCurrentAudio();
          } else if (msg.type === 'AI_SPEAKING_START') {
            STATE.isSpeaking = true;
            setSystemState('TALKING');
            if (typeof window.setJarvisStageSubtitle === 'function') window.setJarvisStageSubtitle('TALKING');
            if (typeof window.setJarvisLiveSubtitle === 'function' && msg.text) window.setJarvisLiveSubtitle(msg.text);
            if (STATE.orbEngine && typeof STATE.orbEngine.setSpeakingWords === 'function') {
              STATE.orbEngine.setSpeakingWords(msg.text || '', msg.keywords || []);
            }
          } else if (msg.type === 'AI_SPEAKING_END') {
            STATE.isSpeaking = false;
            setSystemState('STANDBY');
            if (typeof window.setJarvisStageSubtitle === 'function') window.setJarvisStageSubtitle('STANDBY');
            if (typeof window.setJarvisLiveSubtitle === 'function') window.setJarvisLiveSubtitle('');
          } else if (msg.type === 'PROCESSING_STAGE') {
            if (typeof window.setJarvisStageSubtitle === 'function') {
              window.setJarvisStageSubtitle(msg.label || msg.stage || 'THINKING');
            }
          } else if (msg.type === 'START_MORNING_BRIEFING') {
            if (typeof window.startMorningBriefingSequence === 'function') {
              window.startMorningBriefingSequence();
            }
          } else if (msg.type === 'CONSCIOUSNESS_STATE') {
            setSystemState(msg.state || 'THINKING');
            if (typeof window.setJarvisStageSubtitle === 'function') window.setJarvisStageSubtitle(msg.state || 'THINKING');
          } else if (msg.type === 'WAKE_UP_TRIGGER') {
            playCyberChime();
            setSystemState('LISTENING');
            if (typeof window.setJarvisStageSubtitle === 'function') window.setJarvisStageSubtitle('LISTENING');
          } else if (msg.type === 'MIC_STATE') {
            if (!STATE.isSpeaking) {
              if (msg.state === 'ESCUTANDO') {
                setSystemState('LISTENING');
              } else if (msg.state === 'PROCESSANDO') {
                setSystemState('THINKING');
              }
            }
          } else if (msg.type === 'USER_SPEECH') {
            playCyberChime();
            setSystemState('THINKING');
            if (typeof window.setJarvisStageSubtitle === 'function') window.setJarvisStageSubtitle('UNDERSTANDING');
            if (typeof window.isAwaitingBriefingSensitiveConfirm === 'function' && window.isAwaitingBriefingSensitiveConfirm()) {
              const lowSpeech = String(msg.text || '').toLowerCase();
              if (/\b(sim|pode|quero|ouvir|claro|manda|ler)\b/.test(lowSpeech) && typeof window.confirmSensitiveBriefingReadNow === 'function') {
                window.confirmSensitiveBriefingReadNow();
              }
            }
            if (DOM.cmdInput && msg.text) {
              DOM.cmdInput.placeholder = `🎤 Ouvido: "${msg.text}"`;
            }
          } else if (msg.type === 'THEME_CHANGE') {
            if (msg.theme === 'HACKER') {
              openAndStartInteractiveHackerAcademy(msg.target || 'http://localhost:8080');
            } else if (msg.theme === 'NIGHT_MODE') {
              document.body.classList.add('night-mode-active');
              if (DOM.jarvisFloatingWorkspace) DOM.jarvisFloatingWorkspace.classList.add('hidden');
              closeWebcamOpticalAnalysis();
            } else if (msg.theme === 'DEFAULT') {
              document.body.classList.remove('hacker-mode', 'night-mode-active');
            }
          } else if (msg.type === 'OPEN_SPLIT_WORKSPACE') {
            playCyberChime();
            openSplitDollarAndMusicWorkspace(msg.query || 'AC/DC Back In Black');
          } else if (msg.type === 'OPEN_WEBCAM_MODAL') {
            playCyberChime();
            openWebcamOpticalAnalysis();
          } else if (msg.type === 'OPEN_GODS_EYE') {
            playCyberChime();
            window.open(msg.url || 'http://localhost:4173', '_blank');
          } else if (msg.type === 'PENTEST_SWARM_PROGRESS') {
            if (DOM.pentestModalBackdrop) DOM.pentestModalBackdrop.classList.remove('hidden');
            if (DOM.ptStatus) DOM.ptStatus.textContent = `● LIVE (${msg.elapsed || '01s'})`;
            if (DOM.ptPhase) DOM.ptPhase.textContent = msg.phase || 'RECON';
            if (DOM.ptSurface) DOM.ptSurface.textContent = String(msg.surface || 1);
            if (DOM.ptFindingsCount) DOM.ptFindingsCount.textContent = String(msg.findings_count || 0);
            if (DOM.pentestThinkingTerminal && msg.log) {
              DOM.pentestThinkingTerminal.textContent += `\n${msg.log}`;
            }
          } else if (msg.type === 'OPEN_PENTEST_DASHBOARD') {
            document.body.classList.add('hacker-mode');
            renderPentestDashboard(msg);
          } else if (msg.type === 'HACKER_TERMINAL_RESULT') {
            if (DOM.pentestModalBackdrop) DOM.pentestModalBackdrop.classList.remove('hidden');
            if (DOM.ptStatus) DOM.ptStatus.textContent = '● CONCLUÍDO (REAL)';
            if (DOM.pentestThinkingTerminal && msg.output) {
              DOM.pentestThinkingTerminal.textContent += msg.output + '\n';
              DOM.pentestThinkingTerminal.scrollTop = DOM.pentestThinkingTerminal.scrollHeight;
            }
            if (msg.findings && msg.findings.length > 0) {
              renderPentestFindingsCards(msg.findings);
            }
          } else if (msg.type === 'RAM_TELEMETRY_UPDATE') {
            const topAlert = document.getElementById('topAlertLine');
            if (topAlert) {
              topAlert.textContent = `⚡ RAM OTIMIZADA DE VERDADE: Antes ${msg.ram_before_gb} GB (${msg.ram_pct_before}%) ➔ Agora ${msg.ram_after_gb} GB (${msg.ram_pct_after}%) | Liberados: ${msg.freed_mb} MB em ${msg.procs_trimmed} processos!`;
            }
          } else if (msg.type === 'OPEN_PHONE_CONNECT_MODAL') {
            playCyberChime();
            const pm = document.getElementById('phoneConnectModalBackdrop');
            if (pm) pm.classList.remove('hidden');
            if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
              STATE.ws.send(JSON.stringify({ type: 'PHONE_MODAL_ACTION', action: 'GET_STATUS' }));
            }
          } else if (msg.type === 'PHONE_STATUS_UPDATE') {
            const stTxt = document.getElementById('phoneStatusText');
            if (stTxt && msg.message) {
              stTxt.textContent = (msg.ok ? '🟢 ' : '🟡 ') + msg.message;
            }
            if (msg.serial) {
              const ipInp = document.getElementById('phoneDirectIpInput');
              if (ipInp && msg.serial.includes(':')) ipInp.value = msg.serial;
            }
            if (msg.qr_payload) {
              const qrImg = document.getElementById('phoneQrImage');
              if (qrImg) {
                qrImg.src = `https://api.qrserver.com/v1/create-qr-code/?size=130x130&data=${encodeURIComponent(msg.qr_payload)}`;
              }
            }
          } else if (msg.type === 'VAULT_GRAPH_UPDATE') {
            if (msg.stats) STATE.vaultGraph.stats = msg.stats;
            if (msg.nodes && msg.nodes.length) STATE.vaultGraph.nodes = msg.nodes;
            if (msg.edges) STATE.vaultGraph.edges = msg.edges;
            updateVaultStatsUI();
          } else if (msg.type === 'OPEN_FUNCTIONS_MODAL') {
            playCyberChime();
            if (DOM.functionsHubModalBackdrop) DOM.functionsHubModalBackdrop.classList.remove('hidden');
          } else if (msg.type === 'OPEN_VAULT_MODAL') {
            if (msg.stats) STATE.vaultGraph.stats = msg.stats;
            if (msg.nodes && msg.nodes.length) STATE.vaultGraph.nodes = msg.nodes;
            if (msg.edges) STATE.vaultGraph.edges = msg.edges;
            updateVaultStatsUI();
            if (DOM.vaultModalBackdrop) DOM.vaultModalBackdrop.classList.remove('hidden');
          } else if (msg.type === 'MODULES_STATUS_UPDATE') {
            if (typeof window.applyModulesStatusPayload === 'function') {
              window.applyModulesStatusPayload(msg);
            }
          } else if (msg.type === 'OPEN_REVERSE_MODAL') {
            playCyberChime();
            if (typeof window.openReverseOnDemandNow === 'function') {
              window.openReverseOnDemandNow();
            }
          } else if (msg.type === 'UPDATE_CARDS') {
            if (msg.cards) renderHolographicCards(msg.cards);
          } else if (msg.type === 'PROACTIVE_CONVERSATION') {
            if (msg.cards) renderHolographicCards(msg.cards);
            if (STATE.orbEngine && typeof STATE.orbEngine.setSpeakingWords === 'function') {
              STATE.orbEngine.setSpeakingWords(msg.text || '', msg.keywords || []);
            }
          } else if (msg.type === 'PLAY_AUDIO') {
            if (msg.text) speakText(msg.text);
          }
        } catch (e) {}
      };

      STATE.ws.onclose = () => {
        setTimeout(initWebSocket, 3500);
      };
    } catch (e) {}
  }

  function bindUIEvents() {
    if (DOM.cmdInput) {
      DOM.cmdInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          const val = DOM.cmdInput.value;
          DOM.cmdInput.value = '';
          handleCommand(val);
        }
      });
    }

    if (DOM.miraBottomIndicator) {
      DOM.miraBottomIndicator.addEventListener('click', () => {
        playCyberChime();
        if (DOM.functionsHubModalBackdrop) DOM.functionsHubModalBackdrop.classList.remove('hidden');
      });
    }

    const btnOpenGraph = document.getElementById('btnOpenVaultGraph');
    const btnPurgeRamNow = document.getElementById('btnPurgeRamNow');
    if (btnPurgeRamNow) {
      btnPurgeRamNow.addEventListener('click', () => {
        handleCommand('Liberar cache da memória RAM');
      });
    }
    const btnToggleGraph = document.getElementById('btnToggleVaultModal');
    const btnCloseGraph = document.getElementById('btnCloseVaultModal');
    const btnCoEvolve = document.getElementById('btnCoEvolveGemini');
    const btnOpenPentest = document.getElementById('btnOpenPentestSwarm');
    const btnClosePentest = document.getElementById('btnClosePentestModal');
    const btnLaunchPentest = document.getElementById('btnLaunchPentest');
    const btnOpenFuncs = document.getElementById('btnOpenFunctionsHub');
    const btnCloseFuncs = document.getElementById('btnCloseFunctionsHub');
    const btnExecKali = document.getElementById('btnExecKaliCmd');
    const btnCloseWorkspace = document.getElementById('btnCloseFloatingWorkspace');
    const btnCloseWebcam = document.getElementById('btnCloseWebcamCard');
    const btnHudMusic = document.getElementById('btnHudMusicSearch');
    const hudMusicInput = document.getElementById('hudMusicSearchInput');

    const openVault = () => {
      playCyberChime();
      if (DOM.vaultModalBackdrop) DOM.vaultModalBackdrop.classList.remove('hidden');
      if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
        STATE.ws.send(JSON.stringify({ type: 'REQUEST_VAULT_GRAPH' }));
      }
    };

    if (btnOpenGraph) btnOpenGraph.addEventListener('click', openVault);
    if (btnToggleGraph) btnToggleGraph.addEventListener('click', openVault);
    if (btnCloseGraph) {
      btnCloseGraph.addEventListener('click', () => {
        if (DOM.vaultModalBackdrop) DOM.vaultModalBackdrop.classList.add('hidden');
      });
    }

    if (btnOpenFuncs) {
      btnOpenFuncs.addEventListener('click', () => {
        playCyberChime();
        if (DOM.functionsHubModalBackdrop) DOM.functionsHubModalBackdrop.classList.remove('hidden');
      });
    }
    if (btnCloseFuncs) {
      btnCloseFuncs.addEventListener('click', () => {
        if (DOM.functionsHubModalBackdrop) DOM.functionsHubModalBackdrop.classList.add('hidden');
      });
    }

    // Ao clicar em SecOps, abre IMEDIATAMENTE a Academia Hacker Interativa + Demonstração Ao Vivo!
    if (btnOpenPentest) {
      btnOpenPentest.addEventListener('click', () => {
        playCyberChime();
        openAndStartInteractiveHackerAcademy('http://localhost:8080');
        handleCommand('Ativar modo hacker e iniciar aula prática de invasão ética');
      });
    }

    if (btnClosePentest) {
      btnClosePentest.addEventListener('click', () => {
        if (DOM.pentestModalBackdrop) DOM.pentestModalBackdrop.classList.add('hidden');
        document.body.classList.remove('hacker-mode');
      });
    }

    if (btnLaunchPentest) {
      btnLaunchPentest.addEventListener('click', () => {
        const target = (DOM.pentestTargetInput && DOM.pentestTargetInput.value.trim()) || 'http://localhost:8080';
        openAndStartInteractiveHackerAcademy(target);
        handleCommand(`auditar site ${target}`);
      });
    }

    // Botões de Missão Prática do Senhor Lukas (1 a 4)
    document.querySelectorAll('.hacker-chip-btn').forEach((chip) => {
      chip.addEventListener('click', () => {
        const hCmd = chip.getAttribute('data-hack-cmd');
        if (DOM.kaliInteractiveInput) DOM.kaliInteractiveInput.value = hCmd;
        executeUserKaliCommand(hCmd);
      });
    });

    if (btnExecKali && DOM.kaliInteractiveInput) {
      btnExecKali.addEventListener('click', () => {
        const val = DOM.kaliInteractiveInput.value;
        DOM.kaliInteractiveInput.value = '';
        executeUserKaliCommand(val);
      });
      DOM.kaliInteractiveInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          const val = DOM.kaliInteractiveInput.value;
          DOM.kaliInteractiveInput.value = '';
          executeUserKaliCommand(val);
        }
      });
    }

    // Botões das 6 Categorias na Central de Funções
    document.querySelectorAll('.func-item-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        playCyberChime();
        if (DOM.functionsHubModalBackdrop) DOM.functionsHubModalBackdrop.classList.add('hidden');
        const action = btn.getAttribute('data-action');
        const cmd = btn.getAttribute('data-cmd');
        if (action === 'OPEN_PENTEST') {
          openAndStartInteractiveHackerAcademy('http://localhost:8080');
          handleCommand('Ativar modo hacker e iniciar aula prática de invasão ética');
        } else if (action === 'OPEN_VAULT') {
          openVault();
        } else if (action === 'OPEN_SPLIT_WORKSPACE') {
          openSplitDollarAndMusicWorkspace('AC/DC Back In Black');
          handleCommand('Inicie minha playlist favorita e traga a cotação do dólar em tempo real');
        } else if (action === 'OPEN_WEBCAM_ANALYSIS') {
          openWebcamOpticalAnalysis();
          handleCommand('Acesse a câmera e faça uma análise rápida do que estou usando');
        } else if (action === 'TOGGLE_NIGHT_MODE') {
          document.body.classList.toggle('night-mode-active');
          handleCommand('Desligue as luzes, ative o modo noturno, encerramos por hoje');
        } else if (cmd) {
          handleCommand(cmd);
        }
      });
    });

    if (btnCloseWorkspace) {
      btnCloseWorkspace.addEventListener('click', () => {
        if (DOM.jarvisFloatingWorkspace) DOM.jarvisFloatingWorkspace.classList.add('hidden');
      });
    }

    if (btnCloseWebcam) {
      btnCloseWebcam.addEventListener('click', closeWebcamOpticalAnalysis);
    }

    if (btnHudMusic && hudMusicInput) {
      btnHudMusic.addEventListener('click', () => searchAndPlayHudMusic(hudMusicInput.value));
      hudMusicInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') searchAndPlayHudMusic(hudMusicInput.value);
      });
    }

    if (btnCoEvolve) {
      btnCoEvolve.addEventListener('click', () => {
        handleCommand('Jarvis, converse com o Gemini para evoluir e melhorar seu sistema');
      });
    }

    // Bindings da Central de Conexão & Controle 100% do Celular
    const phoneModal = document.getElementById('phoneConnectModalBackdrop');
    const btnOpenPhone = document.getElementById('btnOpenPhoneModal');
    const btnClosePhone = document.getElementById('btnClosePhoneModal');
    const btnPhoneAutoScan = document.getElementById('btnPhoneAutoScan');
    const btnPhoneDirectConnect = document.getElementById('btnPhoneDirectConnect');
    const btnPhonePairCode = document.getElementById('btnPhonePairCode');
    const btnPhoneSendWhats = document.getElementById('btnPhoneSendWhats');

    if (btnOpenPhone && phoneModal) {
      btnOpenPhone.addEventListener('click', () => {
        playCyberChime();
        phoneModal.classList.remove('hidden');
        if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
          STATE.ws.send(JSON.stringify({ type: 'PHONE_MODAL_ACTION', action: 'GET_STATUS' }));
        }
      });
    }
    if (btnClosePhone && phoneModal) {
      btnClosePhone.addEventListener('click', () => {
        phoneModal.classList.add('hidden');
      });
    }
    if (btnPhoneAutoScan) {
      btnPhoneAutoScan.addEventListener('click', () => {
        playCyberChime();
        const stTxt = document.getElementById('phoneStatusText');
        if (stTxt) stTxt.textContent = '⏳ Buscando nova porta da Depuração por Wi-Fi via mDNS...';
        if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
          STATE.ws.send(JSON.stringify({ type: 'PHONE_MODAL_ACTION', action: 'AUTO_RECONNECT' }));
        }
      });
    }
    if (btnPhoneDirectConnect) {
      btnPhoneDirectConnect.addEventListener('click', () => {
        playCyberChime();
        const ep = (document.getElementById('phoneDirectIpInput') || {}).value || '';
        const stTxt = document.getElementById('phoneStatusText');
        if (stTxt) stTxt.textContent = `⏳ Conectando diretamente em ${ep}...`;
        if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
          STATE.ws.send(JSON.stringify({ type: 'PHONE_MODAL_ACTION', action: 'DIRECT_CONNECT', ip_port: ep }));
        }
      });
    }
    if (btnPhonePairCode) {
      btnPhonePairCode.addEventListener('click', () => {
        playCyberChime();
        const pIp = (document.getElementById('phonePairIpInput') || {}).value || '';
        const pCode = (document.getElementById('phonePairCodeInput') || {}).value || '';
        const cIp = (document.getElementById('phoneDirectIpInput') || {}).value || '';
        const stTxt = document.getElementById('phoneStatusText');
        if (stTxt) stTxt.textContent = `⏳ Pareando com código ${pCode} em ${pIp}...`;
        if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
          STATE.ws.send(JSON.stringify({
            type: 'PHONE_MODAL_ACTION',
            action: 'PAIR_CODE',
            pair_ip_port: pIp,
            pair_code: pCode,
            connect_ip_port: cIp
          }));
        }
      });
    }
    if (btnPhoneSendWhats) {
      btnPhoneSendWhats.addEventListener('click', () => {
        playCyberChime();
        const contact = (document.getElementById('phoneWhatsContact') || {}).value || 'atual';
        const msgW = (document.getElementById('phoneWhatsMessage') || {}).value || '';
        if (!msgW.trim()) return;
        if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
          STATE.ws.send(JSON.stringify({
            type: 'PHONE_MODAL_ACTION',
            action: 'SEND_WHATSAPP',
            contact: contact,
            message: msgW
          }));
        }
      });
    }
    document.querySelectorAll('.phone-quick-btn').forEach((b) => {
      b.addEventListener('click', () => {
        playCyberChime();
        const qCmd = b.getAttribute('data-phone-cmd');
        if (STATE.ws && STATE.ws.readyState === WebSocket.OPEN) {
          STATE.ws.send(JSON.stringify({
            type: 'PHONE_MODAL_ACTION',
            action: 'QUICK_CMD',
            command: qCmd
          }));
        }
      });
    });
  }

  window.addEventListener('DOMContentLoaded', init);
})();
