import { APP_CONFIG, CATALOG } from './data.js';
import {
  ALLOWED_MODALS,
  DEFAULT_ROUTE,
  LIVE_CONNECTOR,
  NOT_FOUND_ROUTE,
  ROUTE_ID_TO_PATH,
  getState,
  subscribe,
  setRoute,
  setSearchQuery,
  setCategory,
  setCollection,
  setModal,
  setLiveItems,
  setLoadingLive,
  toggleFavorite,
  addToQueue,
  removeFromQueue,
  playItem,
  setPlaying,
  getActiveCatalog,
  getItemById
} from './store.js';
import { renderNav, renderHeader, renderPlayerBar, renderModal } from './components.js';
import { renderPage } from './pages.js';

const APP_SLUG = "spotify";
const DEFAULT_ROUTE_LABEL = "Criar";
const IS_LIVE_BACKEND =
  window.location.port === '8080' ||
  (window.location.hostname !== '127.0.0.1' && window.location.protocol.startsWith('http'));

const audio = document.getElementById('audioPlayer');
let searchTimer = null;

function formatTime(sec) {
  const s = Math.max(0, Math.floor(Number(sec) || 0));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${m}:${String(r).padStart(2, '0')}`;
}

function escapeHtml(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function renderNotFoundPage(notFoundPath) {
  const safePath = escapeHtml(notFoundPath || '/unknown');
  return `
    <section class="page-section page-404" data-page-404="true" role="alert">
      <h1>404 — Página não encontrada</h1>
      <p class="section-sub">A rota <code>${safePath}</code> não existe em ${escapeHtml((APP_CONFIG && APP_CONFIG.name) || APP_SLUG)}.</p>
      <button type="button" class="btn-primary" data-nav="${DEFAULT_ROUTE}">Voltar para ${escapeHtml(DEFAULT_ROUTE_LABEL)}</button>
    </section>
  `;
}

function mountShell() {
  const app = document.getElementById('app');
  if (!app) return;
  const state = getState();
  app.innerHTML =
    `<div class="app-shell">${renderNav(state)}` +
    `<div class="app-workspace">${renderHeader(state)}<main id="mainView" class="app-main"></main></div>` +
    `<div id="playerRoot" class="player-root"></div><div id="modalRoot"></div></div>`;
  document.title = `${(APP_CONFIG && APP_CONFIG.name) || APP_SLUG} — J.A.R.V.I.S. OS`;
}

function render() {
  const state = getState();
  document.body.setAttribute('data-route', state.route);
  document.body.setAttribute('data-live-connector', LIVE_CONNECTOR);

  const mainView = document.getElementById('mainView');
  if (mainView) {
    mainView.innerHTML = state.route === NOT_FOUND_ROUTE
      ? renderNotFoundPage(state.notFoundPath)
      : renderPage(state);
  }

  const currentItem = getItemById(state.currentId) || getActiveCatalog()[0] || CATALOG[0];
  const playerRoot = document.getElementById('playerRoot');
  if (playerRoot && typeof renderPlayerBar === 'function') {
    playerRoot.innerHTML = renderPlayerBar(currentItem, state);
  }

  const modalRoot = document.getElementById('modalRoot');
  if (modalRoot && typeof renderModal === 'function') {
    modalRoot.innerHTML = ALLOWED_MODALS.length > 0 ? renderModal(state) : '';
  }

  document.querySelectorAll('[data-queue-count]').forEach((el) => {
    el.textContent = String(state.queue.length);
  });

  document.querySelectorAll('[data-nav]').forEach((el) => {
    const active = el.getAttribute('data-nav') === state.route;
    el.classList.toggle('active', active);
    el.setAttribute('aria-current', active ? 'page' : 'false');
  });

  document.querySelectorAll('[data-live-badge]').forEach((el) => {
    if (LIVE_CONNECTOR !== 'music_charts') {
      el.textContent = `Catálogo Próprio • ${CATALOG.length} itens`;
    } else if (state.loadingLive) {
      el.textContent = 'Buscando ao vivo...';
    } else if (state.liveItems.length > 0) {
      el.textContent = `Ao Vivo • ${state.liveItems.length} itens`;
    } else {
      el.textContent = IS_LIVE_BACKEND ? 'Conectando...' : 'Catálogo Local';
    }
  });
}

function handlePlay(id) {
  playItem(id);
  const item = getItemById(id) || getActiveCatalog()[0] || CATALOG[0];
  if (!item || !audio) return;

  let targetSrc = item.audioUrl || './assets/audio/track_01.wav';
  if (IS_LIVE_BACKEND && LIVE_CONNECTOR === 'music_charts') {
    if (item.audioUrl && item.audioUrl.startsWith('/api/music_stream')) {
      targetSrc = item.audioUrl;
    } else {
      targetSrc = '/api/music_stream?q=' + encodeURIComponent(`${item.title || ''} ${item.artist || ''}`.trim());
    }
  }

  audio.onerror = () => {
    if (!audio.src.includes('track_01.wav')) {
      audio.src = './assets/audio/track_01.wav';
      audio.load();
      audio.play().catch(() => {});
    }
  };
  audio.src = targetSrc;
  audio.load();
  audio.play().catch(() => {});
  setPlaying(true);
}

async function handleLyrics() {
  if (!ALLOWED_MODALS.includes('lyrics')) return;
  const state = getState();
  const cur = getItemById(state.currentId) || getActiveCatalog()[0] || CATALOG[0];
  if (!cur) return;
  const fallbackTxt = `${cur.title} — ${cur.artist}\nÁlbum: ${cur.album || 'Single'}\n\n${cur.description || 'Letra sincronizada disponível ao vivo via /api/lyrics na porta 8080.'}`;
  if (!IS_LIVE_BACKEND || LIVE_CONNECTOR !== 'music_charts') {
    setModal('lyrics', fallbackTxt);
    return;
  }
  setModal('lyrics', `Buscando letra oficial de "${cur.title}" (${cur.artist})...`);
  try {
    const r = await fetch('/api/lyrics?q=' + encodeURIComponent(`${cur.title} ${cur.artist}`));
    if (r.ok) {
      const d = await r.json();
      const txt = d.plainLyrics || d.syncedLyrics || '';
      if (txt) {
        setModal('lyrics', `${cur.title} — ${cur.artist}\n\n${txt}`);
        return;
      }
    }
  } catch {}
  setModal('lyrics', fallbackTxt);
}

async function loadLiveCharts() {
  if (LIVE_CONNECTOR !== 'music_charts') return;
  const chartsUrl = APP_CONFIG && APP_CONFIG.liveEndpoints && APP_CONFIG.liveEndpoints.charts;
  if (!IS_LIVE_BACKEND || !chartsUrl) return;
  const sep = chartsUrl.includes('?') ? '&' : '?';
  const authorizedUrl = `${chartsUrl}${sep}app_slug=${encodeURIComponent(APP_SLUG)}`;
  setLoadingLive(true);
  try {
    const r = await fetch(authorizedUrl);
    if (r.ok) {
      const d = await r.json();
      if (d && d.ok && Array.isArray(d.items) && d.items.length > 0) {
        setLiveItems(d.items, d.source || 'live_charts');
        return;
      }
    }
  } catch {}
  setLoadingLive(false);
}

async function runLiveSearch(query) {
  if (LIVE_CONNECTOR !== 'music_charts') return;
  const searchTpl = APP_CONFIG && APP_CONFIG.liveEndpoints && APP_CONFIG.liveEndpoints.search;
  if (!IS_LIVE_BACKEND || !searchTpl) return;
  const trimmed = String(query || '').trim();
  if (!trimmed) {
    loadLiveCharts();
    return;
  }
  if (trimmed.length < 2) return;
  setLoadingLive(true);
  try {
    const baseUrl = searchTpl.replace('{query}', encodeURIComponent(trimmed));
    const sep = baseUrl.includes('?') ? '&' : '?';
    const r = await fetch(`${baseUrl}${sep}app_slug=${encodeURIComponent(APP_SLUG)}`);
    if (r.ok) {
      const d = await r.json();
      if (d && d.ok && Array.isArray(d.items) && d.items.length > 0) {
        setLiveItems(d.items, d.source || 'live_search');
        return;
      }
    }
  } catch {}
  setLoadingLive(false);
}

if (audio) {
  audio.addEventListener('timeupdate', () => {
    const seekEl = document.querySelector('[data-player-seek]');
    const timeEl = document.querySelector('[data-player-time]');
    if (seekEl && Number.isFinite(audio.duration) && audio.duration > 0) {
      seekEl.value = String(Math.round((audio.currentTime / audio.duration) * 100));
    }
    if (timeEl) {
      const durStr = Number.isFinite(audio.duration) && audio.duration > 0 ? ` / ${formatTime(audio.duration)}` : '';
      timeEl.textContent = `${formatTime(audio.currentTime)}${durStr}`;
    }
  });
  audio.addEventListener('ended', () => {
    const list = getActiveCatalog();
    const idx = list.findIndex((x) => x.id === getState().currentId);
    const next = list[(idx + 1) % list.length];
    if (next) handlePlay(next.id);
  });
}

function syncRouteFromHash() {
  if (window.location.hash) {
    setRoute(window.location.hash);
  }
}

window.addEventListener('hashchange', syncRouteFromHash);

document.addEventListener('click', (e) => {
  const navBtn = e.target.closest('[data-nav]');
  if (navBtn) {
    const targetRoute = navBtn.getAttribute('data-nav');
    setRoute(targetRoute);
    const knownPath = ROUTE_ID_TO_PATH[targetRoute];
    if (knownPath && window.history && window.history.replaceState) {
      window.history.replaceState(null, '', '#' + knownPath);
    }
    return;
  }
  const catBtn = e.target.closest('[data-category]');
  if (catBtn) {
    setCategory(catBtn.getAttribute('data-category'));
    return;
  }
  const colBtn = e.target.closest('[data-collection]');
  if (colBtn) {
    setCollection(colBtn.getAttribute('data-collection'));
    return;
  }
  const playerBtn = e.target.closest('[data-player-action]');
  if (playerBtn) {
    const pAct = playerBtn.getAttribute('data-player-action');
    const list = getActiveCatalog();
    const curIdx = Math.max(0, list.findIndex((x) => x.id === getState().currentId));
    if (pAct === 'toggle') {
      if (audio) {
        if (!audio.src) {
          const cur = list[curIdx] || CATALOG[0];
          if (cur) handlePlay(cur.id);
        } else if (audio.paused) {
          audio.play().catch(() => {});
          setPlaying(true);
        } else {
          audio.pause();
          setPlaying(false);
        }
      }
    } else if (pAct === 'next' && list.length) {
      handlePlay(list[(curIdx + 1) % list.length].id);
    } else if (pAct === 'prev' && list.length) {
      handlePlay(list[(curIdx - 1 + list.length) % list.length].id);
    }
    return;
  }
  const actionBtn = e.target.closest('[data-action]');
  if (actionBtn) {
    const act = actionBtn.getAttribute('data-action');
    const id = actionBtn.getAttribute('data-id');
    if (act === 'favorite' && id) toggleFavorite(id);
    else if ((act === 'queue' || act === 'add-queue') && id) addToQueue(id);
    else if (act === 'remove-queue' && id) removeFromQueue(id);
    else if (act === 'play' && id) handlePlay(id);
    else if (act === 'clear-collection') setCollection(null);
    else if (act === 'profile' && ALLOWED_MODALS.includes('profile')) setModal('profile');
    else if (act === 'settings' && ALLOWED_MODALS.includes('settings')) setModal('settings');
    else if (act === 'lyrics' && ALLOWED_MODALS.includes('lyrics')) handleLyrics();
    else if (act === 'close-modal') setModal(null);
    return;
  }
});

document.addEventListener('input', (e) => {
  const searchInput = e.target.closest('[data-search-input]');
  if (searchInput) {
    const val = searchInput.value;
    setSearchQuery(val);
    if (IS_LIVE_BACKEND && LIVE_CONNECTOR === 'music_charts') {
      if (searchTimer) clearTimeout(searchTimer);
      searchTimer = setTimeout(() => runLiveSearch(val), 380);
    }
    return;
  }
  const seekInput = e.target.closest('[data-player-seek]');
  if (seekInput && audio && Number.isFinite(audio.duration) && audio.duration > 0) {
    audio.currentTime = (Number(seekInput.value) / 100) * audio.duration;
    return;
  }
  const volInput = e.target.closest('[data-player-volume]');
  if (volInput && audio) {
    audio.volume = Math.max(0, Math.min(1, Number(volInput.value)));
  }
});

subscribe(render);
mountShell();
if (window.location.hash) {
  syncRouteFromHash();
} else {
  render();
}
if (LIVE_CONNECTOR === 'music_charts') {
  loadLiveCharts();
}
