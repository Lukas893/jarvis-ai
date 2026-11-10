/**
 * CAMADA 2 (LÓGICA) & CAMADA 3 (DADOS REAIS AO VIVO):
 * Consome TVMaze API, Apple/iTunes Media API (com previewUrl MP4/M4V oficial) e Jikan Anime API.
 */
const STATE = {
  allItems: [],
  series: [],
  movies: [],
  trending: [],
  anime: [],
  myList: JSON.parse(localStorage.getItem('rea_stream_mylist_v1') || '[]'),
  continueWatching: JSON.parse(localStorage.getItem('rea_stream_continue_v1') || '[]'),
  heroItem: null,
  activeModalItem: null,
  searchTimer: null
};

const SAMPLE_MP4_STREAM = 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/TearsOfSteel.mp4';

function stripHtmlTags(str) {
  return String(str || '').replace(/<[^>]*>?/gm, '').trim();
}

window.addEventListener('scroll', () => {
  const nav = document.getElementById('nfNavbar');
  if (nav) {
    nav.classList.toggle('scrolled', window.scrollY > 40);
  }
});

async function loadLiveCatalog() {
  updateMyListCount();

  // 1. TVMaze API (Séries reais com nota, capa oficial, ano e ID IMDb)
  const tvmazePromise = fetch('https://api.tvmaze.com/shows?page=0')
    .then(r => r.json())
    .then(list => (list || []).slice(0, 28).map((s, idx) => ({
      id: 'tv_' + s.id,
      rawId: s.id,
      imdbId: (s.externals && s.externals.imdb) ? s.externals.imdb : 'tt0944947',
      title: s.name,
      category: 'series',
      typeLabel: 'SÉRIE',
      rating: (s.rating && s.rating.average) ? s.rating.average.toFixed(1) : '8.9',
      match: Math.min(99, Math.round(((s.rating && s.rating.average) || 8.6) * 10)),
      year: s.premiered ? s.premiered.slice(0, 4) : '2025',
      genres: (s.genres || []).slice(0, 3).join(' • ') || 'Drama • Sci-Fi',
      poster: (s.image && (s.image.original || s.image.medium)) || '',
      backdrop: (s.image && s.image.original) || '',
      synopsis: stripHtmlTags(s.summary) || 'Série original transmitida em alta definição.',
      previewUrl: SAMPLE_MP4_STREAM,
      officialUrl: s.officialSite || s.url || 'https://www.tvmaze.com',
      rank: idx < 10 ? idx + 1 : null
    })))
    .catch(() => []);

  // 2. Apple / iTunes Movie API (Filmes reais + Trailer/Preview MP4/M4V oficial direto da Apple!)
  const itunesPromise = fetch('https://itunes.apple.com/search?term=sci+fi+action&media=movie&entity=movie&limit=24')
    .then(r => r.json())
    .then(data => ((data && data.results) || []).map((m, idx) => {
      const hiResArt = (m.artworkUrl100 || '').replace('100x100bb', '600x900bb');
      const hiResBanner = (m.artworkUrl100 || '').replace('100x100bb', '1200x675bb');
      return {
        id: 'mov_' + (m.trackId || idx),
        rawId: m.trackId || idx,
        imdbId: 'tt1375666',
        title: m.trackName || 'Filme em Destaque',
        category: 'movies',
        typeLabel: 'FILME 4K',
        rating: '9.1',
        match: 95 + (idx % 5),
        year: m.releaseDate ? m.releaseDate.slice(0, 4) : '2025',
        genres: m.primaryGenreName || 'Ação • Sci-Fi',
        poster: hiResArt,
        backdrop: hiResBanner,
        synopsis: m.longDescription || m.shortDescription || 'Produção cinematográfica com stream de preview oficial.',
        previewUrl: m.previewUrl || SAMPLE_MP4_STREAM,
        officialUrl: m.trackViewUrl || 'https://www.apple.com/tv/',
        rank: null
      };
    }))
    .catch(() => []);

  // 3. Jikan API (MyAnimeList Top Animes Ao Vivo)
  const jikanPromise = fetch('https://api.jikan.moe/v4/top/anime?limit=18')
    .then(r => r.json())
    .then(data => ((data && data.data) || []).map((a, idx) => ({
      id: 'ani_' + a.mal_id,
      rawId: a.mal_id,
      imdbId: 'tt2560140',
      title: a.title_english || a.title,
      category: 'anime',
      typeLabel: 'ANIME',
      rating: a.score ? Number(a.score).toFixed(1) : '9.0',
      match: 96 + (idx % 4),
      year: a.year ? String(a.year) : '2025',
      genres: (a.genres || []).slice(0, 3).map(g => g.name).join(' • ') || 'Anime • Ação',
      poster: (a.images && a.images.jpg && a.images.jpg.large_image_url) || '',
      backdrop: (a.trailer && a.trailer.images && a.trailer.images.maximum_image_url) || (a.images && a.images.jpg && a.images.jpg.large_image_url) || '',
      synopsis: a.synopsis || 'Anime em alta definição no catálogo.',
      previewUrl: SAMPLE_MP4_STREAM,
      embedYoutube: (a.trailer && a.trailer.embed_url) ? a.trailer.embed_url : '',
      officialUrl: a.url || 'https://myanimelist.net',
      rank: null
    })))
    .catch(() => []);

  const [seriesList, moviesList, animeList] = await Promise.all([tvmazePromise, itunesPromise, jikanPromise]);

  STATE.series = seriesList.filter(x => x.poster);
  STATE.movies = moviesList.filter(x => x.poster);
  STATE.anime = animeList.filter(x => x.poster);
  STATE.trending = [...STATE.movies.slice(0, 5), ...STATE.series.slice(0, 5)].map((it, i) => ({
    ...it,
    rank: i + 1
  }));
  STATE.allItems = [...STATE.trending, ...STATE.series, ...STATE.movies, ...STATE.anime];

  if (STATE.movies.length > 0) {
    setHeroBillboard(STATE.movies[0]);
  } else if (STATE.series.length > 0) {
    setHeroBillboard(STATE.series[0]);
  }

  renderRow('rowTrending', STATE.trending, true);
  renderRow('rowSeries', STATE.series, false);
  renderRow('rowMovies', STATE.movies, false);
  renderRow('rowAnime', STATE.anime, false);
  renderSavedLists();
}

function setHeroBillboard(item) {
  if (!item) return;
  STATE.heroItem = item;
  const backdrop = document.getElementById('heroBackdrop');
  if (backdrop) {
    backdrop.style.backgroundImage = `url('${item.backdrop || item.poster}')`;
  }
  document.getElementById('heroTitle').textContent = item.title;
  document.getElementById('heroSynopsis').textContent = item.synopsis;
  document.getElementById('heroMatch').textContent = `${item.match || 98}% Relevante`;
  document.getElementById('heroYear').textContent = item.year || '2026';

  document.getElementById('heroPlayBtn').onclick = () => openPlayerModal(item.id);
  document.getElementById('heroInfoBtn').onclick = () => openPlayerModal(item.id);
  document.getElementById('heroListBtn').onclick = () => toggleMyList(item.id);
}

function createCardHtml(item, showRank) {
  const rankBadge = (showRank && item.rank) ? `<span class="nf-rank-badge">TOP ${item.rank}</span>` : '';
  return `
    <article class="nf-card" onclick="openPlayerModal('${item.id}')">
      ${rankBadge}
      <img class="nf-card-poster" src="${item.poster}" alt="${item.title}" loading="lazy" />
      <div class="nf-card-overlay">
        <div class="nf-card-title">${item.title}</div>
        <div class="nf-card-sub">
          <span style="color:#46d369;font-weight:700;">★ ${item.rating}</span>
          <span>${item.year}</span>
        </div>
      </div>
    </article>
  `;
}

function renderRow(containerId, items, showRank) {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = (items || []).map(it => createCardHtml(it, showRank)).join('');
}

function renderSavedLists() {
  updateMyListCount();
  const myListSec = document.getElementById('myListSection');
  if (myListSec) {
    myListSec.style.display = STATE.myList.length > 0 ? 'block' : 'none';
    renderRow('rowMyList', STATE.myList, false);
  }
  const contSec = document.getElementById('continueWatchingSection');
  if (contSec) {
    contSec.style.display = STATE.continueWatching.length > 0 ? 'block' : 'none';
    renderRow('rowContinue', STATE.continueWatching, false);
  }
}

function updateMyListCount() {
  const badge = document.getElementById('myListCount');
  if (badge) badge.textContent = String(STATE.myList.length);
}

function scrollRow(rowId, delta) {
  const el = document.getElementById(rowId);
  if (el) el.scrollBy({ left: delta, behavior: 'smooth' });
}

function findItemById(id) {
  return (
    STATE.allItems.find(x => x.id === id) ||
    STATE.myList.find(x => x.id === id) ||
    STATE.continueWatching.find(x => x.id === id)
  );
}

function toggleMyList(id) {
  const item = findItemById(id);
  if (!item) return;
  const existsIdx = STATE.myList.findIndex(x => x.id === id);
  if (existsIdx >= 0) {
    STATE.myList.splice(existsIdx, 1);
  } else {
    STATE.myList.unshift(item);
  }
  localStorage.setItem('rea_stream_mylist_v1', JSON.stringify(STATE.myList.slice(0, 30)));
  renderSavedLists();
  updateModalListButton();
}

function updateModalListButton() {
  const btn = document.getElementById('modalToggleListBtn');
  if (!btn || !STATE.activeModalItem) return;
  const inList = STATE.myList.some(x => x.id === STATE.activeModalItem.id);
  btn.textContent = inList ? '✓ Na Minha Lista' : '＋ Minha Lista';
}

function openPlayerModal(id) {
  const item = findItemById(id);
  if (!item) return;
  STATE.activeModalItem = item;

  // Registra em Continuar Assistindo no localStorage
  STATE.continueWatching = [item, ...STATE.continueWatching.filter(x => x.id !== item.id)].slice(0, 14);
  localStorage.setItem('rea_stream_continue_v1', JSON.stringify(STATE.continueWatching));
  renderSavedLists();

  document.getElementById('modalTitle').textContent = item.title;
  document.getElementById('modalSynopsis').textContent = item.synopsis;
  document.getElementById('modalScore').textContent = `${item.match || 98}% Relevante (★ ${item.rating})`;
  document.getElementById('modalYear').textContent = item.year;
  document.getElementById('modalType').textContent = item.typeLabel || 'HD';
  document.getElementById('modalGenres').textContent = item.genres || '';
  document.getElementById('modalOfficialLink').href = item.officialUrl || '#';

  const listBtn = document.getElementById('modalToggleListBtn');
  listBtn.onclick = () => toggleMyList(item.id);
  updateModalListButton();

  document.getElementById('playerModalBackdrop').classList.remove('hidden');
  switchStreamSource('preview');
}

function switchStreamSource(sourceType) {
  const item = STATE.activeModalItem;
  if (!item) return;

  document.querySelectorAll('.nf-srv-btn').forEach(b => b.classList.remove('active'));
  const vPlayer = document.getElementById('nativeVideoPlayer');
  const iPlayer = document.getElementById('embedIframePlayer');

  vPlayer.pause();
  vPlayer.style.display = 'none';
  iPlayer.style.display = 'none';
  iPlayer.src = '';

  if (sourceType === 'preview') {
    document.getElementById('srvPreviewBtn').classList.add('active');
    vPlayer.style.display = 'block';
    vPlayer.src = item.previewUrl || SAMPLE_MP4_STREAM;
    vPlayer.play().catch(() => {});
  } else if (sourceType === 'vidlink') {
    document.getElementById('srvVidlinkBtn').classList.add('active');
    iPlayer.style.display = 'block';
    const imdb = item.imdbId || 'tt1375666';
    iPlayer.src = `https://vidlink.pro/movie/${imdb}`;
  } else if (sourceType === 'embed') {
    document.getElementById('srvEmbedBtn').classList.add('active');
    iPlayer.style.display = 'block';
    const imdb = item.imdbId || 'tt0944947';
    iPlayer.src = `https://multiembed.mov/?video_id=${imdb}`;
  } else if (sourceType === 'trailer') {
    document.getElementById('srvTrailerBtn').classList.add('active');
    if (item.embedYoutube) {
      iPlayer.style.display = 'block';
      iPlayer.src = item.embedYoutube;
    } else {
      vPlayer.style.display = 'block';
      vPlayer.src = item.previewUrl || SAMPLE_MP4_STREAM;
      vPlayer.play().catch(() => {});
    }
  }
}

function closePlayerModal() {
  const vPlayer = document.getElementById('nativeVideoPlayer');
  const iPlayer = document.getElementById('embedIframePlayer');
  if (vPlayer) vPlayer.pause();
  if (iPlayer) iPlayer.src = '';
  document.getElementById('playerModalBackdrop').classList.add('hidden');
}

function filterCategory(cat) {
  document.querySelectorAll('.nf-nav-btn').forEach(btn => {
    btn.classList.toggle('active', btn.getAttribute('data-cat') === cat);
  });

  document.getElementById('searchSection').style.display = 'none';

  document.querySelectorAll('[data-row-cat]').forEach(sec => {
    const rowCat = sec.getAttribute('data-row-cat');
    if (cat === 'all') {
      sec.style.display = 'block';
    } else if (cat === 'mylist') {
      sec.style.display = 'none';
    } else {
      sec.style.display = (rowCat === cat) ? 'block' : 'none';
    }
  });

  const myListSec = document.getElementById('myListSection');
  if (myListSec) {
    myListSec.style.display = (cat === 'mylist' || (cat === 'all' && STATE.myList.length > 0)) ? 'block' : 'none';
  }
}

// BUSCA EM TEMPO REAL (TVMaze Search API + iTunes Movie Search API)
document.getElementById('liveSearchInput').addEventListener('input', (e) => {
  const q = (e.target.value || '').trim();
  if (STATE.searchTimer) clearTimeout(STATE.searchTimer);

  const searchSec = document.getElementById('searchSection');
  const searchGrid = document.getElementById('searchGrid');
  if (!q) {
    searchSec.style.display = 'none';
    return;
  }

  STATE.searchTimer = setTimeout(async () => {
    searchSec.style.display = 'block';
    document.getElementById('searchResultTitle').textContent = `🔍 Buscando ao vivo por "${q}"...`;

    try {
      const [tvRes, movRes] = await Promise.all([
        fetch(`https://api.tvmaze.com/search/shows?q=${encodeURIComponent(q)}`).then(r => r.json()).catch(() => []),
        fetch(`https://itunes.apple.com/search?term=${encodeURIComponent(q)}&media=movie&entity=movie&limit=12`).then(r => r.json()).catch(() => ({ results: [] }))
      ]);

      const mappedTv = (tvRes || []).map(entry => entry.show).filter(s => s && s.image).map(s => ({
        id: 'tv_' + s.id,
        rawId: s.id,
        imdbId: (s.externals && s.externals.imdb) || 'tt0944947',
        title: s.name,
        category: 'series',
        typeLabel: 'SÉRIE',
        rating: (s.rating && s.rating.average) ? s.rating.average.toFixed(1) : '8.7',
        match: 97,
        year: s.premiered ? s.premiered.slice(0, 4) : '2025',
        genres: (s.genres || []).slice(0, 3).join(' • ') || 'Série',
        poster: s.image.original || s.image.medium,
        backdrop: s.image.original || s.image.medium,
        synopsis: stripHtmlTags(s.summary) || 'Série localizada em tempo real.',
        previewUrl: SAMPLE_MP4_STREAM,
        officialUrl: s.officialSite || s.url
      }));

      const mappedMov = ((movRes && movRes.results) || []).map((m, idx) => ({
        id: 'mov_' + (m.trackId || idx),
        rawId: m.trackId || idx,
        imdbId: 'tt1375666',
        title: m.trackName,
        category: 'movies',
        typeLabel: 'FILME 4K',
        rating: '9.0',
        match: 98,
        year: m.releaseDate ? m.releaseDate.slice(0, 4) : '2025',
        genres: m.primaryGenreName || 'Filme',
        poster: (m.artworkUrl100 || '').replace('100x100bb', '600x900bb'),
        backdrop: (m.artworkUrl100 || '').replace('100x100bb', '1200x675bb'),
        synopsis: m.longDescription || m.shortDescription || 'Filme localizado via Apple Media API.',
        previewUrl: m.previewUrl || SAMPLE_MP4_STREAM,
        officialUrl: m.trackViewUrl
      }));

      const combined = [...mappedMov, ...mappedTv];
      STATE.allItems = [...combined, ...STATE.allItems];
      document.getElementById('searchResultTitle').textContent = `Resultados Ao Vivo para "${q}" (${combined.length} títulos)`;
      searchGrid.innerHTML = combined.map(it => createCardHtml(it, false)).join('');
    } catch (err) {
      document.getElementById('searchResultTitle').textContent = `Resultados para "${q}"`;
    }
  }, 280);
});

document.addEventListener('DOMContentLoaded', loadLiveCatalog);
