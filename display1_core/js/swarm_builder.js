/**
 * ============================================================================
 * J.A.R.V.I.S. // SWARM BUILDER REAL HUD CONTROLLER (FASE 11 — SEÇÃO 6)
 * - Vinculado 100% a eventos reais do backend (/api/core/swarm/*)
 * - NUNCA exibe 281/281 ativados se isso não for verdade
 * - Conexões Bezier em Canvas 2D entre Diretores e Agentes Selecionados
 * ============================================================================
 */
(function () {
  'use strict';

  const els = {
    canvas: document.getElementById('bezierSwarmCanvas'),
    stageBanner: document.getElementById('pipelineStageBanner'),
    progressBar: document.getElementById('buildProgressBar'),
    mProgress: document.getElementById('mProgress'),
    mRegistered: document.getElementById('mRegistered'),
    mAvailable: document.getElementById('mAvailable'),
    mSelected: document.getElementById('mSelected'),
    mRunning: document.getElementById('mRunning'),
    mCompleted: document.getElementById('mCompleted'),
    mFailed: document.getElementById('mFailed'),
    mThroughput: document.getElementById('mThroughput'),
    inpClientName: document.getElementById('inpClientName'),
    inpNiche: document.getElementById('inpNiche'),
    inpCity: document.getElementById('inpCity'),
    inpWhatsapp: document.getElementById('inpWhatsapp'),
    inpBriefing: document.getElementById('inpBriefing'),
    btnRunSwarmBuild: document.getElementById('btnRunSwarmBuild'),
    btnToggleCleanHud: document.getElementById('btnToggleCleanHud'),
    btnDownloadReadyHtml: document.getElementById('btnDownloadReadyHtml'),
    btnCancelExecution: document.getElementById('btnCancelExecution'),
    btnViewLogs: document.getElementById('btnViewLogs'),
    btnRestartPreview: document.getElementById('btnRestartPreview'),
    paletteTypographyBox: document.getElementById('paletteTypographyBox'),
    squadsListContainer: document.getElementById('squadsListContainer'),
    selectedAgentsContainer: document.getElementById('selectedAgentsContainer'),
    tasksListContainer: document.getElementById('tasksListContainer'),
    codePreviewBox: document.getElementById('codePreviewBox'),
    logsEventsBox: document.getElementById('logsEventsBox'),
    historyListContainer: document.getElementById('historyListContainer'),
    sitePreviewIframe: document.getElementById('sitePreviewIframe'),
    previewUrlLabel: document.getElementById('previewUrlLabel'),
    btnOpenNewTab: document.getElementById('btnOpenNewTab'),
    rightLogsPanel: document.getElementById('rightLogsPanel')
  };

  let currentState = null;

  function renderHudState(st, historyList) {
    if (!st) return;
    currentState = st;
    const pct = Number(st.progress_pct || 0);
    if (els.progressBar) els.progressBar.style.width = `${pct}%`;
    if (els.mProgress) els.mProgress.textContent = `${pct}%`;
    if (els.mRegistered) els.mRegistered.textContent = String(st.total_registered ?? 281);
    if (els.mAvailable) els.mAvailable.textContent = String(st.available_count ?? 281);
    if (els.mSelected) els.mSelected.textContent = `${st.selected_count ?? 0}/${st.total_registered ?? 281}`;
    if (els.mRunning) els.mRunning.textContent = String(st.running_count ?? 0);
    if (els.mCompleted) els.mCompleted.textContent = String(st.completed_count ?? 0);
    if (els.mFailed) els.mFailed.textContent = String(st.failed_count ?? 0);
    if (els.mThroughput) {
      els.mThroughput.textContent = st.throughput_agents_per_sec
        ? `${st.throughput_agents_per_sec} ag/s`
        : 'N/A (idle)';
    }
    if (els.stageBanner) {
      els.stageBanner.textContent = `Status: ${st.status || 'IDLE'} • Estágio: ${(st.current_stage || 'standby').toUpperCase()} • Selecionados Reais: ${st.selected_count || 0}/${st.total_registered || 281}`;
    }

    // Paleta & Tipografia
    if (els.paletteTypographyBox && st.palette && st.palette.primary) {
      const p = st.palette;
      const t = st.typography || {};
      els.paletteTypographyBox.innerHTML = `
        <div style="display:flex;gap:6px;margin-bottom:6px;">
          <span style="display:inline-block;width:20px;height:20px;border-radius:4px;background:${p.bg};border:1px solid #fff;" title="BG ${p.bg}"></span>
          <span style="display:inline-block;width:20px;height:20px;border-radius:4px;background:${p.surface};" title="Surface ${p.surface}"></span>
          <span style="display:inline-block;width:20px;height:20px;border-radius:4px;background:${p.primary};" title="Primary ${p.primary}"></span>
          <span style="display:inline-block;width:20px;height:20px;border-radius:4px;background:${p.accent};" title="Accent ${p.accent}"></span>
        </div>
        <div><b>Heading:</b> ${t.heading || 'Syne'} • <b>Body:</b> ${t.body || 'Plus Jakarta Sans'} • <b>Mono:</b> ${t.mono || 'JetBrains Mono'}</div>
      `;
    }

    // 10 Esquadrões
    if (els.squadsListContainer && Array.isArray(st.squads)) {
      els.squadsListContainer.innerHTML = st.squads.map((sq) => `
        <div class="agent-window-card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <b>${sq.squad_id} — ${sq.director_title}</b>
            <span class="state-badge state-AVAILABLE">${sq.available_count}/${sq.count} disp.</span>
          </div>
          <span style="color:var(--muted);font-size:11px;">IDs: ${(sq.agent_ids || []).slice(0, 5).join(', ')}...</span>
        </div>
      `).join('');
    }

    // Janelas dos Agentes Selecionados Reais
    if (els.selectedAgentsContainer) {
      const sel = st.selected_agents || [];
      if (!sel.length) {
        els.selectedAgentsContainer.innerHTML = '<div style="color:var(--muted);font-size:12px;">Nenhum agente em execução no momento.</div>';
      } else {
        els.selectedAgentsContainer.innerHTML = sel.map((ag) => `
          <div class="agent-window-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <b>[${ag.agent_id}] ${ag.name}</b>
              <span class="state-badge state-${ag.state || 'SELECTED'}">${ag.state || 'SELECTED'}</span>
            </div>
            <div style="color:var(--primary);font-size:11px;">${ag.squad_id} • Diretor: ${ag.director_title}</div>
            <div style="color:var(--muted);font-size:11px;">${(ag.specialty || '').slice(0, 120)}</div>
          </div>
        `).join('');
      }
    }

    // Tarefas do Pipeline
    if (els.tasksListContainer) {
      const tasks = st.tasks || [];
      els.tasksListContainer.innerHTML = tasks.length
        ? tasks.map((tk) => `
          <div class="agent-window-card">
            <div style="display:flex;justify-content:space-between;">
              <b>${tk.task_id}: ${tk.title}</b>
              <span class="state-badge state-${tk.status}">${tk.status}</span>
            </div>
            <span style="color:var(--muted);font-size:11px;">Agente: ${tk.agent_id} (${tk.agent_name}) • ${tk.squad_id}</span>
          </div>
        `).join('')
        : '<div style="color:var(--muted);">Sem tarefas ativas.</div>';
    }

    // Código & Logs
    if (els.codePreviewBox && st.content_preview) {
      els.codePreviewBox.textContent = st.content_preview;
    }
    if (els.logsEventsBox && Array.isArray(st.logs)) {
      els.logsEventsBox.textContent = st.logs.length ? st.logs.join('\n') : 'Sem logs registrados.';
    }

    // Preview e botão de download real
    if (st.preview_url) {
      if (els.previewUrlLabel) els.previewUrlLabel.textContent = `PREVIEW REAL: ${st.preview_url}`;
      if (els.btnOpenNewTab) els.btnOpenNewTab.href = st.preview_url;
      if (els.sitePreviewIframe && els.sitePreviewIframe.dataset.loadedUrl !== st.preview_url) {
        els.sitePreviewIframe.src = st.preview_url;
        els.sitePreviewIframe.dataset.loadedUrl = st.preview_url;
      }
    }
    if (st.export_html_url && els.btnDownloadReadyHtml) {
      els.btnDownloadReadyHtml.href = st.export_html_url;
      els.btnDownloadReadyHtml.setAttribute('download', `${st.slug || 'site'}_pronto_para_vender.html`);
    }

    // Histórico
    if (els.historyListContainer && Array.isArray(historyList)) {
      els.historyListContainer.innerHTML = historyList.length
        ? historyList.map((h) => `
          <div class="agent-window-card">
            <b>${h.client_name} (${h.niche})</b>
            <span style="color:var(--muted);font-size:11px;">Agentes: ${(h.selected_agents || []).join(', ')} • ${h.duration_ms}ms</span>
            <div style="display:flex;gap:8px;margin-top:4px;">
              <a href="${h.preview_url}" target="_blank" style="color:var(--primary);font-size:11px;">Abrir Preview ↗</a>
              <a href="${h.export_html_url}" download style="color:var(--accent);font-size:11px;">Baixar HTML ⬇</a>
            </div>
          </div>
        `).join('')
        : '<div style="color:var(--muted);">Nenhum histórico ainda.</div>';
    }

    drawBezierConnections(st.selected_agents || []);
  }

  function drawBezierConnections(selectedAgents) {
    if (!els.canvas) return;
    const ctx = els.canvas.getContext('2d');
    const w = els.canvas.width = window.innerWidth;
    const h = els.canvas.height = window.innerHeight;
    ctx.clearRect(0, 0, w, h);
    if (!selectedAgents.length) return;

    const startX = 350;
    const endX = w - 360;
    selectedAgents.forEach((ag, idx) => {
      const y1 = 180 + (idx * 65) % (h - 240);
      const y2 = 160 + (idx * 75) % (h - 220);
      ctx.beginPath();
      ctx.moveTo(startX, y1);
      ctx.bezierCurveTo(startX + 180, y1, endX - 180, y2, endX, y2);
      ctx.strokeStyle = ag.state === 'COMPLETED' ? 'rgba(16, 185, 129, 0.38)' : 'rgba(56, 189, 248, 0.45)';
      ctx.lineWidth = 2;
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(endX, y2, 4, 0, Math.PI * 2);
      ctx.fillStyle = '#38bdf8';
      ctx.fill();
    });
  }

  async function fetchSwarmStatus() {
    try {
      const res = await fetch('/api/core/swarm/status');
      const data = await res.json();
      if (data && data.data) {
        renderHudState(data.data.state, data.data.history || []);
      }
    } catch (err) {
      if (els.logsEventsBox) els.logsEventsBox.textContent = `Erro ao consultar /api/core/swarm/status: ${err}`;
    }
  }

  async function triggerSwarmBuild() {
    if (els.btnRunSwarmBuild) els.btnRunSwarmBuild.disabled = true;
    try {
      const payload = {
        client_name: els.inpClientName ? els.inpClientName.value : 'Obsidian Auto Detail',
        niche: els.inpNiche ? els.inpNiche.value : 'estetica automotiva',
        city: els.inpCity ? els.inpCity.value : 'Anápolis - GO',
        whatsapp: els.inpWhatsapp ? els.inpWhatsapp.value : '',
        briefing: els.inpBriefing ? els.inpBriefing.value : ''
      };
      const res = await fetch('/api/core/swarm/build', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (data && data.data) {
        if (els.sitePreviewIframe) els.sitePreviewIframe.dataset.loadedUrl = '';
        renderHudState(data.data.state, data.data.history || []);
      }
    } catch (err) {
      if (els.logsEventsBox) els.logsEventsBox.textContent += `\nFalha na geração: ${err}`;
    } finally {
      if (els.btnRunSwarmBuild) els.btnRunSwarmBuild.disabled = false;
    }
  }

  async function triggerCancelBuild() {
    try {
      const res = await fetch('/api/core/swarm/cancel', { method: 'POST' });
      const data = await res.json();
      if (data && data.data && data.data.state) {
        renderHudState(data.data.state, []);
      }
    } catch (e) {}
  }

  function bindEvents() {
    if (els.btnRunSwarmBuild) els.btnRunSwarmBuild.addEventListener('click', triggerSwarmBuild);
    if (els.btnCancelExecution) els.btnCancelExecution.addEventListener('click', triggerCancelBuild);
    if (els.btnToggleCleanHud) {
      els.btnToggleCleanHud.addEventListener('click', () => {
        const clean = document.body.classList.toggle('clean-site-mode');
        els.btnToggleCleanHud.textContent = clean ? '👁 Mostrar HUD do Enxame' : '👁 Ocultar HUD (Ver Site Limpo)';
      });
    }
    if (els.btnViewLogs) {
      els.btnViewLogs.addEventListener('click', () => {
        document.body.classList.remove('clean-site-mode');
        if (els.logsEventsBox) els.logsEventsBox.scrollIntoView({ behavior: 'smooth' });
      });
    }
    if (els.btnRestartPreview) {
      els.btnRestartPreview.addEventListener('click', () => {
        if (els.sitePreviewIframe && currentState && currentState.preview_url) {
          els.sitePreviewIframe.src = `${currentState.preview_url}?t=${Date.now()}`;
        }
      });
    }
    window.addEventListener('resize', () => {
      if (currentState) drawBezierConnections(currentState.selected_agents || []);
    });
  }

  bindEvents();
  fetchSwarmStatus();
})();
