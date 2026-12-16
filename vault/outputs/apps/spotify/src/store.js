import { CATALOG, COLLECTIONS } from './data.js';

const STORAGE_KEY = 'jarvis_app_spotify_v1';
export const KERNEL_ROUTES = [{"id": "criar", "label": "Criar", "path": "/criar", "component": "page_criar", "source": "dom"}, {"id": "criar_playlist", "label": "Criar playlist", "path": "/criar_playlist", "component": "page_criar_playlist", "source": "dom"}, {"id": "explore_podcasts", "label": "Explore podcasts", "path": "/explore_podcasts", "component": "page_explore_podcasts", "source": "dom"}, {"id": "podcasts_web", "label": "Podcasts Web", "path": "/intl-pt/genre/podcasts-web", "component": "page_podcasts_web", "source": "dom"}];
export const VALID_ROUTES = ["criar", "criar_playlist", "explore_podcasts", "podcasts_web"];
export const ROUTE_PATH_TO_ID = {"/criar": "criar", "/criar_playlist": "criar_playlist", "/explore_podcasts": "explore_podcasts", "/intl-pt/genre/podcasts-web": "podcasts_web"};
export const ROUTE_ID_TO_PATH = {"criar": "/criar", "criar_playlist": "/criar_playlist", "explore_podcasts": "/explore_podcasts", "podcasts_web": "/intl-pt/genre/podcasts-web"};
export const DEFAULT_ROUTE = "criar";
export const ALLOWED_MODALS = ["profile", "settings", "lyrics"];
export const LIVE_CONNECTOR = "music_charts";
export const LEGACY_FALLBACK_USED = false;
export const NOT_FOUND_ROUTE = '__404__';

export function resolveRouteTarget(rawTarget) {
  const raw = String(rawTarget || '').trim();
  if (!raw || raw === '/' || raw === '#/' || raw === '#') {
    return { route: DEFAULT_ROUTE, notFoundPath: null };
  }
  const stripped = raw.replace(/^#/, '').split('?')[0].trim();
  if (VALID_ROUTES.includes(stripped)) {
    return { route: stripped, notFoundPath: null };
  }
  const normalizedPath = stripped.startsWith('/') ? stripped : '/' + stripped;
  if (ROUTE_PATH_TO_ID[normalizedPath]) {
    return { route: ROUTE_PATH_TO_ID[normalizedPath], notFoundPath: null };
  }
  const idFromPath = normalizedPath.replace(/^\/+|\/+$/g, '');
  if (VALID_ROUTES.includes(idFromPath)) {
    return { route: idFromPath, notFoundPath: null };
  }
  return { route: NOT_FOUND_ROUTE, notFoundPath: normalizedPath };
}

function getDefaultState() {
  return {
    route: DEFAULT_ROUTE,
    notFoundPath: null,
    searchQuery: '',
    activeCategory: 'Todos',
    activeCollectionId: null,
    activeModal: null,
    modalContent: '',
    liveItems: [],
    liveSource: 'app_catalog',
    loadingLive: false,
    favorites: [],
    queue: [],
    history: [],
    currentId: (CATALOG[0] && CATALOG[0].id) || 'item_01',
    isPlaying: false
  };
}

function loadState() {
  const defaults = getDefaultState();
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaults;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object') return defaults;
    return {
      ...defaults,
      route: VALID_ROUTES.includes(parsed.route) ? parsed.route : defaults.route,
      favorites: Array.isArray(parsed.favorites) ? parsed.favorites.filter((x) => typeof x === 'string') : [],
      queue: Array.isArray(parsed.queue) ? parsed.queue.filter((x) => typeof x === 'string') : [],
      history: Array.isArray(parsed.history) ? parsed.history.filter((x) => typeof x === 'string') : [],
      currentId: typeof parsed.currentId === 'string' && parsed.currentId ? parsed.currentId : defaults.currentId
    };
  } catch {
    return defaults;
  }
}

const state = loadState();
const listeners = new Set();

function save() {
  try {
    const persisted = {
      route: VALID_ROUTES.includes(state.route) ? state.route : DEFAULT_ROUTE,
      favorites: state.favorites,
      queue: state.queue,
      history: state.history,
      currentId: state.currentId
    };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(persisted));
  } catch {
    // Ignore storage quota errors
  }
}

function notify() {
  const snap = getState();
  listeners.forEach((fn) => {
    try {
      fn(snap);
    } catch (err) {
      console.error('Store subscriber error:', err);
    }
  });
}

export function getState() {
  return {
    ...state,
    favorites: [...state.favorites],
    queue: [...state.queue],
    history: [...state.history],
    liveItems: [...state.liveItems]
  };
}

export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function setRoute(routeOrPath) {
  const resolved = resolveRouteTarget(routeOrPath);
  state.route = resolved.route;
  state.notFoundPath = resolved.notFoundPath;
  state.activeCollectionId = null;
  state.activeModal = null;
  if (resolved.route !== NOT_FOUND_ROUTE) {
    save();
  }
  notify();
}

export function setSearchQuery(query) {
  state.searchQuery = String(query || '');
  notify();
}

export function setCategory(category) {
  state.activeCategory = String(category || 'Todos');
  state.activeCollectionId = null;
  notify();
}

export function setCollection(colId) {
  state.activeCollectionId = colId || null;
  state.route = DEFAULT_ROUTE;
  state.notFoundPath = null;
  state.activeCategory = 'Todos';
  state.searchQuery = '';
  notify();
}

export function setModal(modalName, content = '') {
  if (modalName && !ALLOWED_MODALS.includes(String(modalName))) {
    return;
  }
  state.activeModal = modalName || null;
  state.modalContent = String(content || '');
  notify();
}

export function setLiveItems(items, source = 'live') {
  if (LIVE_CONNECTOR !== 'music_charts') {
    state.loadingLive = false;
    notify();
    return;
  }
  if (Array.isArray(items) && items.length > 0) {
    state.liveItems = items;
    state.liveSource = source || 'live';
    if (!getItemById(state.currentId)) {
      state.currentId = items[0].id;
    }
  } else {
    state.liveItems = [];
    state.liveSource = 'app_catalog';
  }
  state.loadingLive = false;
  notify();
}

export function setLoadingLive(flag) {
  state.loadingLive = Boolean(flag);
  notify();
}

export function toggleFavorite(id) {
  if (!id) return;
  const idx = state.favorites.indexOf(id);
  if (idx === -1) state.favorites.push(id);
  else state.favorites.splice(idx, 1);
  save();
  notify();
}

export function addToQueue(id) {
  if (!id) return;
  if (!state.queue.includes(id)) {
    state.queue.push(id);
    save();
    notify();
  }
}

export function removeFromQueue(id) {
  if (!id) return;
  const idx = state.queue.indexOf(id);
  if (idx !== -1) {
    state.queue.splice(idx, 1);
    save();
    notify();
  }
}

export function playItem(id) {
  if (!id) return;
  state.currentId = id;
  state.isPlaying = true;
  state.history = [id, ...state.history.filter((x) => x !== id)].slice(0, 24);
  save();
  notify();
}

export function setPlaying(flag) {
  state.isPlaying = Boolean(flag);
  notify();
}

export function getActiveCatalog() {
  return (LIVE_CONNECTOR === 'music_charts' && state.liveItems.length > 0) ? state.liveItems : CATALOG;
}

export function getItemById(id) {
  if (!id) return getActiveCatalog()[0] || CATALOG[0] || null;
  return state.liveItems.find((x) => x.id === id) || CATALOG.find((x) => x.id === id) || null;
}

export function getFilteredCatalog() {
  let list = getActiveCatalog();
  if (state.activeCollectionId && Array.isArray(COLLECTIONS)) {
    const col = COLLECTIONS.find((c) => c.id === state.activeCollectionId);
    if (col && Array.isArray(col.itemIds) && col.itemIds.length > 0) {
      const colSet = new Set(col.itemIds);
      const matched = [...state.liveItems, ...CATALOG].filter((it) => colSet.has(it.id));
      if (matched.length > 0) list = matched;
    }
  }
  if (state.activeCategory && state.activeCategory !== 'Todos') {
    const catLow = state.activeCategory.toLowerCase();
    list = list.filter((it) => String(it.category || '').toLowerCase() === catLow);
  }
  const q = (state.searchQuery || '').trim().toLowerCase();
  if (q) {
    list = list.filter((it) =>
      `${it.title || ''} ${it.artist || ''} ${it.album || ''} ${it.category || ''} ${it.description || ''}`
        .toLowerCase()
        .includes(q)
    );
  }
  return list;
}
