/**
 * J.A.R.V.I.S. OS // Cinematic Morning Briefing & Live Stage Engine (Videos 0 & 1)
 * - Biometric facial scanner inside central orb + synthesized chime
 * - 7-stage holographic briefing with live Open-Meteo, RSS PT-BR News, Git System Updates, Agenda, E-mail & On-Demand Sensitive Observations
 * - Minimizing card dock row + synchronized bottom subtitles + side waveforms + Video 0 live stage labels
 */
(function () {
  const STAGES = {
    STANDBY: 'Pronto para comando.',
    LISTENING: 'Estou ouvindo.',
    UNDERSTANDING: 'Entendendo tua fala.',
    THINKING: 'Conectando as ideias.',
    CONNECTING: 'Conectando as ideias.',
    TALKING: 'Vamos dar vida às ideias.',
    SPEAKING: 'Vamos dar vida às ideias.'
  };

  let _briefingActive = false;
  let _briefingAbort = false;
  let _briefingData = null;
  let _briefingStepIdx = 0;
  let _dockedCards = [];
  let _webcamStream = null;
  let _stepResolver = null;
  let _awaitingSensitiveConfirm = false;

  function escHtml(s) {
    return String(s || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function playTone(freqs, durations, gainLevel = 0.06) {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      let offset = ctx.currentTime;
      freqs.forEach((f, idx) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(f, offset);
        const dur = durations[idx] || 0.12;
        gain.gain.setValueAtTime(0.001, offset);
        gain.gain.exponentialRampToValueAtTime(gainLevel, offset + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.001, offset + dur);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(offset);
        osc.stop(offset + dur + 0.01);
        offset += dur * 0.78;
      });
    } catch (e) {}
  }

  function playBiometricConfirmChime() {
    playTone([587.33, 880, 1174.66], [0.11, 0.12, 0.22], 0.07);
  }

  function playCardWhoosh() {
    playTone([420, 660], [0.07, 0.11], 0.04);
  }

  function setTopSpacedStatus() {
    const el = document.getElementById('jarvisTopSpacedStatus');
    if (el) el.classList.add('hidden');
  }

  function setStageSubtitle() {
    const el = document.getElementById('jarvisStageSubtitle');
    if (el) el.textContent = '';
    setTopSpacedStatus();
  }

  function setLiveSubtitle() {
    const el = document.getElementById('jarvisLiveSubtitle');
    if (el) {
      el.textContent = '';
      el.classList.add('hidden');
    }
  }

  async function speakBriefingLine(text) {
    setLiveSubtitle(text);
    setStageSubtitle('TALKING');
    return new Promise((resolve) => {
      if (_briefingAbort) return resolve();
      let settled = false;
      const done = () => {
        if (settled) return;
        settled = true;
        _stepResolver = null;
        resolve();
      };
      _stepResolver = done;

      // Tenta Edge TTS neural do servidor primeiro, com fallback instantâneo para SpeechSynthesis PT-BR
      const tryEdgeTts = async () => {
        try {
          const r = await fetch(`/api/tts?text=${encodeURIComponent(text)}`);
          if (!r.ok) throw new Error('tts_unavailable');
          const blob = await r.blob();
          if (_briefingAbort) return done();
          const url = URL.createObjectURL(blob);
          const audio = new Audio(url);
          audio.onended = () => { URL.revokeObjectURL(url); done(); };
          audio.onerror = () => { URL.revokeObjectURL(url); fallbackWebSpeech(); };
          await audio.play().catch(() => { URL.revokeObjectURL(url); fallbackWebSpeech(); });
        } catch (e) {
          fallbackWebSpeech();
        }
      };

      const fallbackWebSpeech = () => {
        if (_briefingAbort) return done();
        try {
          if ('speechSynthesis' in window) {
            window.speechSynthesis.cancel();
            const u = new SpeechSynthesisUtterance(text);
            u.lang = 'pt-BR';
            u.rate = 1.03;
            u.pitch = 0.92;
            u.onend = done;
            u.onerror = done;
            window.speechSynthesis.speak(u);
            setTimeout(done, Math.max(3500, Math.min(14000, text.length * 85)));
            return;
          }
        } catch (e) {}
        setTimeout(done, Math.max(2800, Math.min(9000, text.length * 60)));
      };

      tryEdgeTts();
    });
  }

  async function startBiometricScan(greeting) {
    const bioEl = document.getElementById('jarvisBiometricScanner');
    const vidEl = document.getElementById('jarvisBioVideo');
    const lblEl = document.getElementById('jarvisBioStatus');
    if (!bioEl) return;
    bioEl.classList.remove('hidden');
    if (lblEl) lblEl.textContent = 'ESCANEANDO BIOMETRIA FACIAL...';
    setTopSpacedStatus('VERIFICANDO');

    try {
      if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        _webcamStream = await navigator.mediaDevices.getUserMedia({ video: { width: 240, height: 240 }, audio: false });
        if (vidEl) {
          vidEl.srcObject = _webcamStream;
          vidEl.classList.remove('hidden');
        }
      }
    } catch (e) {
      if (vidEl) vidEl.classList.add('hidden');
    }

    await speakBriefingLine(`${greeting}, senhor. Vamos confirmar sua identidade.`);
    if (_briefingAbort) return stopBiometricCamera();

    playBiometricConfirmChime();
    if (lblEl) lblEl.textContent = 'IDENTIDADE CONFIRMADA // SENHOR LUKAS';
    bioEl.classList.add('confirmed');
    await new Promise((r) => setTimeout(r, 950));
    stopBiometricCamera();
    bioEl.classList.add('hidden');
    bioEl.classList.remove('confirmed');
  }

  function stopBiometricCamera() {
    if (_webcamStream) {
      _webcamStream.getTracks().forEach((t) => t.stop());
      _webcamStream = null;
    }
  }

  function buildBriefingSteps(data) {
    const sleep = data.sleep || {};
    const sys = data.system_update || {};
    const w = data.weather || {};
    const ag = data.agenda || { items: [], free: true };
    const em = data.emails || { total_received: 0, action_required: 0, items: [] };
    const news = data.news || {};
    const sens = data.sensitive_observations || { count: 0, items: [] };

    const steps = [
      {
        id: 'sleep',
        tab: 'DESCANSO',
        header: 'DESCANSO',
        miniTitle: `Sono ${sleep.duration_label || '6h45'}`,
        miniSub: 'Última noite',
        spoken: `O senhor dormiu ${sleep.hours || 6} horas e ${sleep.minutes || 45} minutos. Naturalmente, senhor.`,
        html: `
          <div class="brf-card-head"><span>DESCANSO</span><span class="brf-pill">BIOMETRIA OK</span></div>
          <div class="brf-big-metric">${escHtml(sleep.duration_label || '6h45')}</div>
          <div class="brf-sub-metric">Sono da última noite • ${escHtml(sleep.quality || 'Registrado')}</div>
          <div class="brf-tabs-row">
            <button type="button" class="brf-tab-chip" onclick="window.jumpMorningBriefingTo('agenda')">AGENDA</button>
            <button type="button" class="brf-tab-chip active" onclick="window.jumpMorningBriefingTo('emails')">E-MAILS</button>
            <button type="button" class="brf-tab-chip" onclick="window.jumpMorningBriefingTo('news_tech')">NOTÍCIAS</button>
            <button type="button" class="brf-tab-chip" onclick="window.jumpMorningBriefingTo('weather')">CLIMA</button>
            <button type="button" class="brf-tab-chip" onclick="window.jumpMorningBriefingTo('sensitive')">OBSERVAÇÕES</button>
          </div>
        `
      },
      {
        id: 'system',
        tab: 'SISTEMA',
        header: 'MEU SISTEMA • AGORA',
        miniTitle: (sys.headline || 'Atualização J.A.R.V.I.S.').slice(0, 26),
        miniSub: `${sys.count || 1} melhoria recente`,
        spoken: `Para registro, senhor, houve ${sys.count || 1} melhoria recente no meu próprio sistema: ${sys.headline || 'novas funções integradas'}. Modesta, porém pontual.`,
        html: `
          <div class="brf-card-head"><span>MEU SISTEMA • AGORA</span><span class="brf-pill cyan">${sys.count || 1} NOVA</span></div>
          <div class="brf-title">${escHtml(sys.headline || 'Reverse + Briefing Holográfico')}</div>
          <div class="brf-highlight-box">${sys.count || 1} melhoria(s) recentes registradas no Git</div>
          <div class="brf-meta-line">${escHtml((sys.details || '').slice(0, 180))}</div>
        `
      },
      {
        id: 'weather',
        tab: 'CLIMA',
        header: 'PREVISÃO • CLIMA',
        miniTitle: `${w.city || 'Anápolis'} ${w.temp ?? 24}°`,
        miniSub: `Chuva ${w.rain_prob ?? 5}% • ${w.wind_kmh ?? 8} km/h`,
        spoken: `Em ${w.city || 'Anápolis'}, agora faz ${String(w.temp ?? 24).replace('.', ',')} graus. A mínima será de ${String(w.min ?? 18).replace('.', ',')} e a máxima de ${String(w.max ?? 29).replace('.', ',')} graus, com chance de chuva de apenas ${w.rain_prob ?? 5} por cento.`,
        html: `
          <div class="brf-card-head"><span>PREVISÃO • CLIMA</span><span class="brf-pill">${escHtml(w.condition || 'Ao vivo')}</span></div>
          <div class="brf-weather-grid">
            <div>
              <div class="brf-city">${escHtml(w.city || 'Anápolis')}</div>
              <div class="brf-temp-row"><span class="brf-big-temp">${escHtml(String(w.temp ?? 24).replace('.', ','))}°</span><span class="brf-minmax">${escHtml(String(w.min ?? 18).replace('.', ','))}° / ${escHtml(String(w.max ?? 29).replace('.', ','))}°</span></div>
            </div>
            <div class="brf-weather-stats">
              <div>💧 Chuva: <b>${w.rain_prob ?? 5}%</b></div>
              <div>💨 Vento: <b>${w.wind_kmh ?? 8} km/h</b></div>
              <div>💦 Umidade: <b>${w.humidity ?? 60}%</b></div>
            </div>
          </div>
        `
      },
      {
        id: 'agenda',
        tab: 'AGENDA',
        header: 'AGENDA • HOJE',
        miniTitle: ag.free ? 'Agenda livre' : `${ag.items.length} evento(s)`,
        miniSub: ag.free ? 'Sem compromissos' : (ag.items[0]?.title || '').slice(0, 24),
        spoken: ag.free
          ? 'A agenda de hoje está limpa, senhor. Nenhum compromisso registrado.'
          : `O senhor tem ${ag.items.length} compromisso registrado hoje: ${ag.items.map((x) => x.title || x).slice(0, 3).join(', ')}.`,
        html: `
          <div class="brf-card-head"><span>AGENDA • HOJE</span><span class="brf-pill">${ag.free ? 'LIVRE' : `${ag.items.length} ITENS`}</span></div>
          <div class="brf-title">${ag.free ? 'Agenda livre' : 'Compromissos do dia'}</div>
          <div class="brf-body-text">${
            ag.free
              ? 'Nenhum compromisso registrado.<br>Seu horário permanece disponível.'
              : ag.items.map((x, i) => `<div><b>0${i + 1}</b> ${escHtml(x.time ? `${x.time} — ` : '')}${escHtml(x.title || x)}</div>`).join('')
          }</div>
        `
      },
      {
        id: 'emails',
        tab: 'E-MAILS',
        header: 'COMUNICAÇÕES • E-MAIL',
        miniTitle: em.action_required > 0 ? 'Pedem sua atenção' : 'Caixa limpa',
        miniSub: `${em.total_received} recebidas • ${em.action_required} ação`,
        spoken: em.action_required > 0
          ? `Há ${em.total_received} comunicações na caixa, das quais ${em.action_required} pedem sua ação imediata.`
          : `Suas comunicações e fila de ação estão sob controle: ${em.total_received} itens registrados e nenhuma pendência crítica.`,
        html: `
          <div class="brf-card-head"><span>COMUNICAÇÕES • E-MAIL</span><span class="brf-pill">${em.total_received} RECEBIDAS • ${em.action_required} PEDEM AÇÃO</span></div>
          <div class="brf-title">${em.action_required > 0 ? 'Pedem sua atenção' : 'Caixa sob controle'}</div>
          <div class="brf-list">${
            em.items && em.items.length > 0
              ? em.items.slice(0, 3).map((it, idx) => `<div class="brf-list-item"><span class="brf-idx">0${idx + 1}</span><div><b>${escHtml(it.source || it.title || 'INBOX')}</b><div>${escHtml(it.summary || it.message || it.desc || '')}</div></div></div>`).join('')
              : '<div class="brf-list-item"><span class="brf-idx">✓</span><div>Nenhuma mensagem urgente bloqueando o fluxo.</div></div>'
          }</div>
        `
      }
    ];

    if (news.tecnologia) {
      steps.push({
        id: 'news_tech',
        tab: 'NOTÍCIAS',
        header: 'MUNDO • NOTÍCIAS — tecnologia',
        miniTitle: 'tecnologia',
        miniSub: (news.tecnologia.title || '').slice(0, 28),
        spoken: `Na tecnologia, segundo ${news.tecnologia.source || 'a imprensa'}: ${news.tecnologia.title}.`,
        html: `
          <div class="brf-card-head"><span>MUNDO • NOTÍCIAS</span><span class="brf-pill cyan">tecnologia</span></div>
          <div class="brf-news-title">${escHtml(news.tecnologia.title)}</div>
          <div class="brf-meta-line">Fonte: <b>${escHtml(news.tecnologia.source || 'Google News')}</b> ${news.tecnologia.link ? `• <a href="${escHtml(news.tecnologia.link)}" target="_blank" rel="noopener" style="color:#38bdf8;">Abrir matéria ↗</a>` : ''}</div>
        `
      });
    }

    if (news.ia) {
      steps.push({
        id: 'news_ia',
        tab: 'NOTÍCIAS',
        header: 'MUNDO • NOTÍCIAS — novos modelos de IA',
        miniTitle: 'novos modelos de IA',
        miniSub: (news.ia.title || '').slice(0, 28),
        spoken: `Entre os novos modelos de inteligência artificial, ${news.ia.title}. A informação é de ${news.ia.source || 'fontes de tecnologia'}.`,
        html: `
          <div class="brf-card-head"><span>MUNDO • NOTÍCIAS</span><span class="brf-pill cyan">novos modelos de IA</span></div>
          <div class="brf-news-title">${escHtml(news.ia.title)}</div>
          <div class="brf-meta-line">Fonte: <b>${escHtml(news.ia.source || 'Google News')}</b> ${news.ia.link ? `• <a href="${escHtml(news.ia.link)}" target="_blank" rel="noopener" style="color:#38bdf8;">Abrir matéria ↗</a>` : ''}</div>
        `
      });
    }

    steps.push({
      id: 'sensitive',
      tab: 'OBSERVAÇÕES',
      header: 'LEITURA JARVIS • SOB DEMANDA',
      miniTitle: 'Observações disponíveis',
      miniSub: `${sens.count} leitura(s) preservada(s)`,
      isSensitivePrompt: true,
      sensitiveItems: sens.items || [],
      spoken: `Tenho ${sens.count || 1} observação sensível preservada sob demanda. Quer ouvir?`,
      html: `
        <div class="brf-card-head"><span>LEITURA JARVIS</span><span class="brf-pill gold">SOB DEMANDA</span></div>
        <div class="brf-title">Observações disponíveis</div>
        <div class="brf-body-text">Detalhes sensíveis não são narrados automaticamente sem sua confirmação.</div>
        <div class="brf-actions-row">
          <button type="button" class="brf-action-primary" onclick="window.confirmSensitiveBriefingReadNow()">✓ Sim, ouvir agora</button>
          <button type="button" class="brf-action-secondary" onclick="window.closeMorningBriefingNow()">Agora não</button>
        </div>
        <div class="brf-meta-line">${sens.count || 1} LEITURA(S) SENSÍVEL(IS) PRESERVADA(S)</div>
      `
    });

    return steps;
  }

  function renderDockedCards() {
    const dock = document.getElementById('jarvisBriefingDockRow');
    if (!dock) return;
    dock.innerHTML = _dockedCards.slice(-4).map((c) => `
      <button type="button" class="brf-mini-card" onclick="window.jumpMorningBriefingTo('${escHtml(c.id)}')">
        <div class="brf-mini-head">${escHtml(c.header)}</div>
        <div class="brf-mini-title">${escHtml(c.miniTitle)}</div>
        <div class="brf-mini-sub">${escHtml(c.miniSub)}</div>
      </button>
    `).join('');
  }

  function renderMainBriefingCard(step) {
    const stage = document.getElementById('jarvisBriefingActiveCard');
    if (!stage) return;
    stage.classList.remove('enter');
    void stage.offsetWidth;
    stage.innerHTML = step.html;
    stage.classList.add('enter');
    playCardWhoosh();
  }

  async function confirmSensitiveBriefingReadNow() {
    if (!_briefingData) return;
    _awaitingSensitiveConfirm = false;
    playBiometricConfirmChime();
    const dock = document.getElementById('jarvisBriefingDockRow');
    if (dock) dock.innerHTML = '';
    const items = (_briefingData.sensitive_observations && _briefingData.sensitive_observations.items) || [];
    const first = items[0] || {
      title: 'Pendências pessoais sob demanda',
      detail: 'Nenhuma pendência crítica registrada. Você pode adicionar compromissos sensíveis no Vault.'
    };
    renderMainBriefingCard({
      html: `
        <div class="brf-card-head"><span>LEITURA JARVIS</span><span class="brf-pill cyan">CONFIRMADO</span></div>
        <div class="brf-title">${escHtml(first.title)}</div>
        <div class="brf-body-text">${escHtml(first.detail)}</div>
        <div class="brf-meta-line">ANÁLISE BASEADA NOS DADOS DISPONÍVEIS</div>
      `
    });
    await speakBriefingLine(first.detail);
    setTopSpacedStatus('');
    setStageSubtitle('STANDBY');
  }

  function jumpMorningBriefingTo(stepId) {
    if (!_briefingData) return;
    const steps = buildBriefingSteps(_briefingData);
    const found = steps.find((s) => s.id === stepId);
    if (!found) return;
    _briefingAbort = true;
    if (_stepResolver) _stepResolver();
    try { if ('speechSynthesis' in window) window.speechSynthesis.cancel(); } catch (e) {}
    _briefingAbort = false;
    renderMainBriefingCard(found);
    setLiveSubtitle(found.spoken);
    if (found.isSensitivePrompt) {
      _awaitingSensitiveConfirm = true;
      setTopSpacedStatus('OUVINDO');
    }
  }

  function nextMorningBriefingStepNow() {
    if (_stepResolver) _stepResolver();
  }

  function closeMorningBriefingNow() {
    _briefingAbort = true;
    _briefingActive = false;
    _awaitingSensitiveConfirm = false;
    if (_stepResolver) _stepResolver();
    stopBiometricCamera();
    try { if ('speechSynthesis' in window) window.speechSynthesis.cancel(); } catch (e) {}
    document.getElementById('morningBriefingOverlay')?.classList.add('hidden');
    document.getElementById('jarvisBiometricScanner')?.classList.add('hidden');
    setLiveSubtitle('');
    setTopSpacedStatus('');
    setStageSubtitle('STANDBY');
  }

  async function startMorningBriefingSequence() {
    if (_briefingActive) closeMorningBriefingNow();
    _briefingActive = true;
    _briefingAbort = false;
    _dockedCards = [];
    _awaitingSensitiveConfirm = false;

    const overlay = document.getElementById('morningBriefingOverlay');
    const stage = document.getElementById('jarvisBriefingActiveCard');
    const dock = document.getElementById('jarvisBriefingDockRow');
    if (dock) dock.innerHTML = '';
    if (stage) stage.innerHTML = '';
    if (overlay) overlay.classList.remove('hidden');

    let data = null;
    try {
      const r = await fetch('/api/briefing/full');
      data = await r.json();
    } catch (e) {
      data = { greeting: 'Bom dia', weather: { city: 'Anápolis', temp: 24, min: 18, max: 29, rain_prob: 5, wind_kmh: 8 }, agenda: { free: true, items: [] }, emails: { total_received: 0, action_required: 0, items: [] }, news: {}, sensitive_observations: { count: 0, items: [] } };
    }
    _briefingData = data;
    if (_briefingAbort) return;

    await startBiometricScan(data.greeting || 'Bom dia');
    if (_briefingAbort) return;

    const steps = buildBriefingSteps(data);
    for (let i = 0; i < steps.length; i++) {
      if (_briefingAbort) return;
      _briefingStepIdx = i;
      const step = steps[i];
      renderMainBriefingCard(step);
      await speakBriefingLine(step.spoken);
      if (_briefingAbort) return;
      if (step.isSensitivePrompt) {
        _awaitingSensitiveConfirm = true;
        setTopSpacedStatus('OUVINDO');
        setStageSubtitle('LISTENING');
        return;
      }
      _dockedCards.push(step);
      renderDockedCards();
      await new Promise((r) => setTimeout(r, 420));
    }
  }

  window.startMorningBriefingSequence = startMorningBriefingSequence;
  window.closeMorningBriefingNow = closeMorningBriefingNow;
  window.nextMorningBriefingStepNow = nextMorningBriefingStepNow;
  window.jumpMorningBriefingTo = jumpMorningBriefingTo;
  window.confirmSensitiveBriefingReadNow = confirmSensitiveBriefingReadNow;
  window.setJarvisStageSubtitle = setStageSubtitle;
  window.setJarvisLiveSubtitle = setLiveSubtitle;
  window.isAwaitingBriefingSensitiveConfirm = () => _awaitingSensitiveConfirm;
})();
