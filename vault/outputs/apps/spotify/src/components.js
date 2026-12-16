import { APP_CONFIG, ROUTES, CATEGORIES, COLLECTIONS } from './data.js';

export function renderNav(state) {
  return `
    <aside class="app-sidebar" aria-label="Navegação principal">
      <div class="sidebar-brand">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z"></path>
          <path d="M5 18v2h14v-2"></path>
        </svg>
        <span class="brand-name">Spotify</span>
      </div>
      <nav class="sidebar-nav" aria-label="Navegação principal">
        ${ROUTES.map((route, idx) => `
          <button type="button" class="nav-item" data-nav="${route.id}" aria-label="${route.label}" role="button">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="${route.id === 'criar' ? 'M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z' : route.id === 'criar_playlist' ? 'M12 5v14M5 12h14' : route.id === 'explore_podcasts' ? 'M12 5v14M5 12h14' : route.id === 'podcasts_web' ? 'M12 2v20M4.93 4.93l1.41 1.41' : 'M12 5v14M5 12h14'}"></path>
            </svg>
            <span>${route.label}</span>
          </button>
        `).join('')}
        <button type="button" class="nav-item" data-nav="profile" aria-label="Perfil" role="button">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="10"></circle>
            <path d="M8 14s1.5 2 4 2 4-2 4-2"></path>
          </svg>
          Perfil
        </button>
      </nav>
      <div class="sidebar-footer">
        <span class="nav-badge" data-queue-count>${state ? state.queue.length : 0}</span>
      </div>
    </aside>
  `;
}

export function renderHeader(state) {
  const liveCount = state && state.liveCharts ? state.liveCharts.length : 0;
  return `
    <header class="app-topbar" role="banner">
      <div class="search-shell">
        <input type="search" class="search-input" data-search-input placeholder="Buscar..." aria-label="Buscar no catálogo" value="">
        <button type="button" class="search-btn" aria-label="Limpar busca">×</button>
      </div>
      <span class="live-pill" data-live-badge>${liveCount > 0 ? liveCount : 'Live'}</span>
    </header>
  `;
}

export function renderItemCard(item, state = {}) {
  const isFav = Boolean(state && Array.isArray(state.favorites) && state.favorites.includes(item.id));
  return `
    <article class="item-card" data-item-id="${item.id}" data-item-title="${item.title}">
      <img class="card-cover" src="${item.cover}" alt="${item.title}" width="200" height="200" onerror="this.src='./assets/cover_01.svg'" />
      <div class="card-body">
        <h3 class="card-title">${item.title}</h3>
        <p class="card-artist">${item.artist}</p>
      </div>
      <div class="card-actions">
        <button type="button" class="icon-btn" data-action="play" data-id="${item.id}" aria-label="Tocar ${item.title}">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polygon points="5 3 19 12 5 21"></polygon>
          </svg>
        </button>
        <button type="button" class="icon-btn" data-action="favorite" data-id="${item.id}" aria-pressed="${isFav ? 'true' : 'false'}">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"></path>
          </svg>
        </button>
        <button type="button" class="icon-btn" data-action="queue" data-id="${item.id}">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 2l-2 2h-6a2 2 0 0 0-2 2v2a2 2 0 0 0 2 2h4l2 2h-6v6a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2v-6a2 2 0 0 0-2-2h-6l-2-2z"></path>
          </svg>
        </button>
      </div>
    </article>
  `;
}

export function renderPlayerBar(currentItem, state) {
  if (!state || !state.requiresMedia) return '';
  return `
    <div class="player-bar" data-player-bar aria-label="Barra de reprodução">
      <button type="button" class="player-btn prev-btn" data-player-action="prev" aria-label="Anterior" disabled>⏮</button>
      <button type="button" class="player-btn toggle-btn" data-player-action="toggle" aria-pressed="${state && state.isPlaying !== false ? 'true' : 'false'}" aria-label="Pause">⏸️</button>
      <button type="button" class="player-btn next-btn" data-player-action="next" aria-label="Próximo" disabled>⏭</button>
      <input type="range" class="player-seek" min="0" max="100" value="0" aria-label="Progresso da música">
      <div class="player-volume">
        <button type="button" class="volume-btn" aria-label="Volume">🔊</button>
        <input type="range" class="volume-slider" min="0" max="1" step="0.1" value="1" aria-label="Volume">
      </div>
      <button type="button" class="icon-btn" data-action="lyrics" title="Ver Letra">🎤 Letra</button>
      <span class="queue-count" data-queue-count>${state && state.queue ? state.queue.length : 0}</span>
    </div>
  `;
}

export function renderModal(state) {
  if (!state || !['profile', 'settings', 'lyrics'].includes(state.modalType)) return '';
  
  const modalData = {
    profile: { title: 'Perfil', content: 'Informações do perfil' },
    settings: { title: 'Configurações', content: 'Preferências da aplicação' },
    lyrics: { title: 'Letra', content: 'Letra da música atual' }
  };
  
  const data = modalData[state.modalType] || modalData.lyrics;
  return `
    <div class="modal-overlay" role="dialog" aria-modal="true" aria-label="${data.title}">
      <div class="modal-content">
        <h2>${data.title}</h2>
        <div class="modal-body">${data.content}</div>
        <button type="button" class="modal-close" aria-label="Fechar">×</button>
      </div>
    </div>
  `;
}