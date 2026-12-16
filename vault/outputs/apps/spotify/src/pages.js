import { APP_CONFIG, ROUTES, CATEGORIES, CATALOG, COLLECTIONS } from './data.js';
import { getActiveCatalog, getFilteredCatalog, getItemById } from './store.js';
import { renderItemCard } from './components.js';

export function renderPage(state) {
  const route = state.route || 'criar';
  const searchQuery = (state.searchQuery || '').trim();
  const hasSearch = searchQuery.length > 0;
  const activeCollectionId = state.activeCollectionId || null;
  const activeCategory = state.activeCategory || 'Todos';
  const catalog = getFilteredCatalog(state);

  if (route === 'criar') {
    return `
      <section class="page-section page-criar-playlist">
        <div class="hero-banner">
          <div class="hero-content">
            <h1 class="hero-subtitle">Criar Playlist</h1>
            <p class="hero-description">Monte sua coleção pessoal com itens do catálogo.</p>
          </div>
        </div>
        <div class="page-section">
          <h2 class="section-sub">Catálogo Disponível</h2>
          <div class="items-grid">
            ${catalog.map((item) => renderItemCard(item, state)).join('')}
          </div>
        </div>
      </section>
    `;
  }

  if (route === 'criar_playlist') {
    return `
      <section class="page-section page-criar-playlist">
        <div class="hero-banner">
          <div class="hero-content">
            <h1 class="hero-subtitle">Nova Playlist</h1>
            <p class="hero-description">Adicione faixas e organize sua reprodução.</p>
          </div>
        </div>
        <div class="page-section">
          <h2 class="section-sub">Escolha Faixas</h2>
          <div class="items-grid">
            ${catalog.map((item) => renderItemCard(item, state)).join('')}
          </div>
        </div>
      </section>
    `;
  }

  if (route === 'explore_podcasts') {
    return `
      <section class="page-section page-explore-podcasts">
        <div class="hero-banner">
          <div class="hero-content">
            <h1 class="hero-subtitle">Explore Podcasts</h1>
            <p class="hero-description">Descubra novos conteúdos de áudio.</p>
          </div>
        </div>
        <div class="page-section">
          <h2 class="section-sub">Em Destaque</h2>
          <div class="items-grid">
            ${catalog.map((item) => renderItemCard(item, state)).join('')}
          </div>
        </div>
      </section>
    `;
  }

  if (route === 'podcasts_web') {
    return `
      <section class="page-section page-podcasts-web">
        <div class="hero-banner">
          <div class="hero-content">
            <h1 class="hero-subtitle">Podcasts Web</h1>
            <p class="hero-description">Conteúdo web integrado ao player.</p>
          </div>
        </div>
        <div class="page-section">
          <h2 class="section-sub">Canais</h2>
          <div class="items-grid">
            ${catalog.map((item) => renderItemCard(item, state)).join('')}
          </div>
        </div>
      </section>
    `;
  }

  return `
    <section class="page-section page-not-found" role="alert">
      <h1>Página não encontrada</h1>
      <p class="section-sub">A rota "${escapeHtml(route)}" não está disponível.</p>
    </section>
  `;
}

function escapeHtml(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}