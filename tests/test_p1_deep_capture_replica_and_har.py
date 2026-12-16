"""
Suíte P1.5–P1.7 — Captura Profunda CSS/Layout, Schemas JSON Sanitizados, Replica Skill Real,
Streaming yt-dlp Resiliente, Detecção Centralizada de FFmpeg, HAR Opt-in, CDP Loopback e Ghostscan Honesto.

Categorias claramente separadas:
  - Unitários: media_tools, sanitização de schema/URL, validação HAR/CDP, fórmulas WCAG, Ghostscan.
  - Integração Local: Playwright contra servidor HTTP local (127.0.0.1), scripts reais Replica Skill,
    QA Gate sem mascaramento, Chromium CDP local, servidor Node local com resolver controlado.
  - Integração Externa: teste real de resolução `yt-dlp` (sem expor URLs assinadas; marca BLOCKED se rede bloquear).
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import http.server
import io
import json
import os
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "server") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "server"))

from PIL import Image, ImageDraw

from server.core.media_tools import detect_media_tools
from server.core.playwright_qa_gate import (
    PlaywrightBehavioralQAGate,
    REPLICA_CONTRAST_SCRIPT,
    REPLICA_IMGDIFF_SCRIPT,
    REPLICA_PARITY_SCRIPT,
)
from server.core.reverse_pipeline import ReversePipelineEngine
from server.rea_bridge import ReaReverseEngineeringEngine


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wcag_relative_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))

    def _lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _wcag_contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _wcag_relative_luminance(fg_hex)
    l2 = _wcag_relative_luminance(bg_hex)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _make_sample_png(path: Path, bg_rgb: Tuple[int, int, int], box_rgb: Tuple[int, int, int], *, size=(320, 200)) -> Path:
    im = Image.new("RGB", size, bg_rgb)
    draw = ImageDraw.Draw(im)
    draw.rectangle([20, 20, size[0] - 20, 64], fill=box_rgb)
    draw.rectangle([20, 84, 140, size[1] - 20], fill=box_rgb)
    draw.rectangle([160, 84, size[0] - 20, size[1] - 20], fill=(220, 226, 238))
    im.save(path, format="PNG")
    return path


def _build_minimal_valid_modular_app(staging_dir: Path, *, low_contrast: bool = False) -> None:
    """Cria um app modular mínimo válido para testar QA Gate + Replica Skill sem depender de LLM."""
    (staging_dir / "styles").mkdir(parents=True, exist_ok=True)
    (staging_dir / "src").mkdir(parents=True, exist_ok=True)
    (staging_dir / "assets").mkdir(parents=True, exist_ok=True)

    for i in range(1, 5):
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180" viewBox="0 0 320 180">'
            f'<rect width="320" height="180" fill="#162238"/><text x="20" y="96" fill="#f8fafc" font-size="22">Item {i}</text></svg>'
        )
        (staging_dir / "assets" / f"cover_0{i}.svg").write_text(svg, encoding="utf-8")

    text_hex = "#1b2430" if low_contrast else "#f8fafc"
    muted_hex = "#202a38" if low_contrast else "#cbd5e1"
    (staging_dir / "styles" / "tokens.css").write_text(
        f""":root {{
  --bg: #0f172a;
  --surface: #1e293b;
  --text: {text_hex};
  --text-muted: {muted_hex};
  --accent: #38bdf8;
  --radius: 12px;
  --font-sans: "Segoe UI", system-ui, sans-serif;
}}
""",
        encoding="utf-8",
    )
    (staging_dir / "styles" / "app.css").write_text(
        """* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: var(--font-sans); overflow-x: hidden; }
.app-shell { display: grid; grid-template-columns: 220px 1fr; min-height: 100vh; }
.sidebar { background: var(--surface); padding: 16px; display: flex; flex-direction: column; gap: 8px; }
.nav-btn { background: transparent; color: var(--text); border: 1px solid #334155; padding: 10px 12px; border-radius: 8px; cursor: pointer; text-align: left; }
.nav-btn.active { background: var(--accent); color: #0f172a; font-weight: 700; }
.main-area { padding: 20px; min-width: 0; }
.topbar { display: flex; gap: 12px; align-items: center; justify-content: space-between; margin-bottom: 16px; flex-wrap: wrap; }
.search-input { width: 260px; max-width: 100%; height: 38px; padding: 8px 12px; border-radius: 8px; border: 1px solid #334155; background: var(--surface); color: var(--text); }
.chips { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
.chip { padding: 6px 12px; border-radius: 999px; border: 1px solid #334155; background: var(--surface); color: var(--text); cursor: pointer; }
.chip.active { background: var(--accent); color: #0f172a; }
.cards-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.card-item { background: var(--surface); border-radius: var(--radius); padding: 12px; border: 1px solid #334155; }
.card-cover { width: 100%; height: 110px; object-fit: cover; border-radius: 8px; display: block; }
.card-title { margin: 10px 0 4px; font-size: 16px; }
.card-sub { margin: 0 0 10px; color: var(--text-muted); font-size: 13px; }
.card-actions { display: flex; gap: 8px; }
.act-btn { padding: 6px 10px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: var(--text); cursor: pointer; }
.page-404 { padding: 24px; background: var(--surface); border-radius: 12px; }
.badge-q { padding: 4px 10px; background: var(--surface); border-radius: 999px; font-size: 13px; }
.empty-msg { color: var(--text-muted); padding: 16px; }
@media (max-width: 768px) {
  .app-shell { grid-template-columns: 1fr; }
  .sidebar { flex-direction: row; overflow-x: auto; }
  .cards-grid { grid-template-columns: 1fr; }
}
""",
        encoding="utf-8",
    )
    (staging_dir / "index.html").write_text(
        """<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Atlas QA Fixture</title>
  <link rel="stylesheet" href="./styles/tokens.css" />
  <link rel="stylesheet" href="./styles/app.css" />
</head>
<body>
  <div id="app"></div>
  <script type="module" src="./src/main.js"></script>
</body>
</html>
""",
        encoding="utf-8",
    )
    (staging_dir / "src" / "data.js").write_text(
        """export const ROUTES = [
  { id: 'overview', label: 'Visão Geral', path: '/overview' },
  { id: 'incidents', label: 'Incidentes', path: '/incidents' },
  { id: 'metrics', label: 'Métricas', path: '/metrics' },
];
export const CATEGORIES = ['Todos', 'Infra', 'Rede'];
export const CATALOG = [
  { id: 'item_01', title: 'Cluster Alpha', subtitle: 'Região Sul', category: 'Infra', cover: './assets/cover_01.svg' },
  { id: 'item_02', title: 'Gateway Beta', subtitle: 'Borda Principal', category: 'Rede', cover: './assets/cover_02.svg' },
  { id: 'item_03', title: 'Banco Gamma', subtitle: 'Réplica Ativa', category: 'Infra', cover: './assets/cover_03.svg' },
  { id: 'item_04', title: 'Firewall Delta', subtitle: 'Filtro L7', category: 'Rede', cover: './assets/cover_04.svg' },
];
""",
        encoding="utf-8",
    )
    (staging_dir / "src" / "store.js").write_text(
        """import { CATALOG, ROUTES } from './data.js';
const LS_KEY = 'atlas_qa_fixture_state_v1';
let saved = {};
try { saved = JSON.parse(localStorage.getItem(LS_KEY) || '{}') || {}; } catch (e) {}
const state = {
  route: ROUTES[0].id,
  search: '',
  category: 'Todos',
  favorites: Array.isArray(saved.favorites) ? saved.favorites : [],
  queue: Array.isArray(saved.queue) ? saved.queue : [],
};
const listeners = new Set();
function persist() {
  try { localStorage.setItem(LS_KEY, JSON.stringify({ favorites: state.favorites, queue: state.queue })); } catch (e) {}
}
function notify() { listeners.forEach((fn) => fn(state)); }
export function getState() { return state; }
export function subscribe(fn) { listeners.add(fn); }
export function setRoute(r) { state.route = r; notify(); }
export function setSearch(q) { state.search = q; notify(); }
export function setCategory(c) { state.category = c; notify(); }
export function toggleFavorite(id) {
  if (state.favorites.includes(id)) state.favorites = state.favorites.filter((x) => x !== id);
  else state.favorites = [...state.favorites, id];
  persist(); notify();
}
export function addToQueue(id) {
  if (!state.queue.includes(id)) state.queue = [...state.queue, id];
  persist(); notify();
}
export function getFilteredCatalog() {
  const q = state.search.trim().toLowerCase();
  return CATALOG.filter((item) => {
    const catOk = state.category === 'Todos' || item.category === state.category;
    const qOk = !q || item.title.toLowerCase().includes(q) || item.subtitle.toLowerCase().includes(q);
    return catOk && qOk;
  });
}
""",
        encoding="utf-8",
    )
    (staging_dir / "src" / "components.js").write_text(
        """import { ROUTES, CATEGORIES } from './data.js';
export function renderNav(state) {
  return `<aside class="sidebar"><nav>${ROUTES.map((r) =>
    `<button class="nav-btn ${state.route === r.id ? 'active' : ''}" data-nav="${r.id}">${r.label}</button>`
  ).join('')}</nav></aside>`;
}
export function renderHeader(state) {
  return `<header class="topbar">
    <input class="search-input" type="search" data-search-input value="${state.search}" placeholder="Buscar recursos..." />
    <span class="badge-q">Fila: <strong data-queue-count>${state.queue.length}</strong></span>
  </header>`;
}
export function renderChips(state) {
  return `<div class="chips">${CATEGORIES.map((c) =>
    `<button class="chip ${state.category === c ? 'active' : ''}" data-category="${c}" aria-pressed="${state.category === c ? 'true' : 'false'}">${c}</button>`
  ).join('')}</div>`;
}
export function renderItemCard(item, state) {
  const fav = state.favorites.includes(item.id);
  return `<article class="card-item" data-item-id="${item.id}" data-item-title="${item.title}">
    <img class="card-cover" src="${item.cover}" alt="${item.title}" />
    <h3 class="card-title">${item.title}</h3>
    <p class="card-sub">${item.subtitle} · ${item.category}</p>
    <div class="card-actions">
      <button class="act-btn" data-action="favorite" data-id="${item.id}" aria-pressed="${fav ? 'true' : 'false'}">${fav ? 'Salvo' : 'Favoritar'}</button>
      <button class="act-btn" data-action="queue" data-id="${item.id}">+ Fila</button>
    </div>
  </article>`;
}
""",
        encoding="utf-8",
    )
    (staging_dir / "src" / "pages.js").write_text(
        """import { ROUTES } from './data.js';
import { getFilteredCatalog } from './store.js';
import { renderChips, renderItemCard } from './components.js';
export function renderPage(state) {
  if (state.route === '__404__') {
    return `<section class="page-404" data-page-404="true"><h1>404 - Rota não encontrada</h1><p>O caminho solicitado não existe neste painel operacional.</p></section>`;
  }
  const routeObj = ROUTES.find((r) => r.id === state.route) || ROUTES[0];
  const items = getFilteredCatalog();
  const body = items.length
    ? `<div class="cards-grid">${items.map((it) => renderItemCard(it, state)).join('')}</div>`
    : `<p class="empty-msg">Nenhum recurso encontrado para o filtro aplicado.</p>`;
  return `<section data-section="${routeObj.id}">
    <h1>${routeObj.label}</h1>
    <p>Painel operacional dedicado com inventário e estado persistente em tempo real.</p>
    ${renderChips(state)}
    ${body}
  </section>`;
}
""",
        encoding="utf-8",
    )
    (staging_dir / "src" / "main.js").write_text(
        """import { ROUTES } from './data.js';
import { getState, subscribe, setRoute, setSearch, setCategory, toggleFavorite, addToQueue } from './store.js';
import { renderNav, renderHeader } from './components.js';
import { renderPage } from './pages.js';
const root = document.getElementById('app');
function render() {
  const st = getState();
  document.body.setAttribute('data-route', st.route);
  const activeSearch = document.activeElement && document.activeElement.matches('[data-search-input]');
  const selStart = activeSearch ? document.activeElement.selectionStart : null;
  root.innerHTML = `<div class="app-shell">${renderNav(st)}<main class="main-area">${renderHeader(st)}${renderPage(st)}</main></div>`;
  if (activeSearch) {
    const inp = root.querySelector('[data-search-input]');
    if (inp) { inp.focus(); if (selStart !== null) inp.setSelectionRange(selStart, selStart); }
  }
}
function syncHash() {
  const raw = (window.location.hash || '').replace(/^#\\/?/, '').trim();
  if (!raw) return;
  const match = ROUTES.find((r) => r.id === raw || r.path === '/' + raw);
  setRoute(match ? match.id : '__404__');
}
root.addEventListener('click', (ev) => {
  const navBtn = ev.target.closest('[data-nav]');
  if (navBtn) { setRoute(navBtn.getAttribute('data-nav')); return; }
  const chip = ev.target.closest('[data-category]');
  if (chip) { setCategory(chip.getAttribute('data-category')); return; }
  const act = ev.target.closest('[data-action]');
  if (act) {
    const action = act.getAttribute('data-action');
    const id = act.getAttribute('data-id');
    if (action === 'favorite') toggleFavorite(id);
    if (action === 'queue') addToQueue(id);
  }
});
root.addEventListener('input', (ev) => {
  if (ev.target.matches('[data-search-input]')) setSearch(ev.target.value);
});
window.addEventListener('hashchange', syncHash);
subscribe(render);
render();
""",
        encoding="utf-8",
    )


class _LocalTargetServer:
    """Servidor HTTP local controlado (127.0.0.1) com CSS tokens, landmarks e JSON contendo segredos canários."""

    CANARIES: Tuple[str, ...] = (
        "CANARY_TOKEN_9981",
        "CANARY_COOKIE_7742",
        "canary@secret.invalid",
        "CANARY_PASS_5531",
        "CANARY_BEARER_1122",
        "CANARY_QKEY_9901",
        "CANARY_QTOK_9902",
        "CANARY_AUTH_ONLY_4411",
        "CANARY_SID_4412",
        "onlypii@secret.invalid",
    )

    def __init__(self) -> None:
        self.port = _find_free_port()
        self.httpd: Optional[socketserver.ThreadingTCPServer] = None
        self.thread: Optional[threading.Thread] = None

    def __enter__(self) -> str:
        html_doc = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="theme-color" content="#2f81f7" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Atlas Ops Local Target</title>
  <style>
    :root {
      --bg: #0d1117;
      --surface: #161b22;
      --accent: #2f81f7;
      --text: #f0f6fc;
      --radius-md: 12px;
      --space-md: 16px;
    }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: "Segoe UI", system-ui, sans-serif;
      font-size: 15px;
      line-height: 1.5;
    }
    header { height: 64px; background: var(--surface); display: flex; align-items: center; justify-content: space-between; padding: 0 24px; }
    nav { display: flex; gap: 16px; }
    nav a { color: var(--text); text-decoration: none; }
    aside { width: 220px; background: var(--surface); padding: 16px; }
    main { padding: 24px; }
    .cards-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-top: 16px; }
    .card { background: var(--surface); border-radius: var(--radius-md); padding: 16px; border: 1px solid #30363d; }
    .btn-primary { background: var(--accent); color: #ffffff; border: none; padding: 10px 16px; border-radius: 8px; }
    footer { padding: 16px 24px; background: var(--surface); margin-top: 24px; }
  </style>
</head>
<body>
  <header>
    <strong>Atlas Ops</strong>
    <nav>
      <a href="/overview">Overview</a>
      <a href="/deployments">Deployments</a>
      <a href="/alerts">Alerts</a>
    </nav>
    <button class="btn-primary">Deploy Now</button>
  </header>
  <div style="display:flex;">
    <aside>
      <h3>Environments</h3>
      <p>Production & Staging</p>
    </aside>
    <main>
      <h1>Atlas Operations Control</h1>
      <p id="status-line">Loading telemetry...</p>
      <div class="cards-grid">
        <article class="card"><h2>Cluster A</h2><p>Healthy nodes online</p></article>
        <article class="card"><h2>Cluster B</h2><p>Zero errors in window</p></article>
        <article class="card"><h2>Cluster C</h2><p>Replica synced cleanly</p></article>
      </div>
    </main>
  </div>
  <footer>Atlas Ops Local Fixture</footer>
  <script>
    (async () => {
      try {
        const r = await fetch('/api/catalog?category=ops&api_key=CANARY_QKEY_9901&token=CANARY_QTOK_9902');
        const data = await r.json();
        document.getElementById('status-line').textContent = 'Loaded items: ' + (data.total || 0);
        await fetch('/api/auth_only');
      } catch (e) {}
    })();
  </script>
</body>
</html>
"""
        catalog_json = json.dumps({
            "total": 3,
            "meta": {"region": "sa-east-1", "healthy": True},
            "items": [
                {"id": "svc-1", "name": "Gateway", "latency_ms": 18, "access_token": "CANARY_TOKEN_9981"},
                {"id": "svc-2", "name": "Ledger", "latency_ms": 24, "email": "canary@secret.invalid"},
            ],
            "cookie": "CANARY_COOKIE_7742",
            "password": "CANARY_PASS_5531",
            "authorization": "Bearer CANARY_BEARER_1122",
        })
        auth_only_json = json.dumps({
            "access_token": "CANARY_AUTH_ONLY_4411",
            "session_id": "CANARY_SID_4412",
            "email": "onlypii@secret.invalid",
        })

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def do_GET(self) -> None:
                if self.path.startswith("/api/catalog"):
                    body = catalog_json.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Set-Cookie", "sid=CANARY_COOKIE_7742; HttpOnly")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if self.path.startswith("/api/auth_only"):
                    body = auth_only_json.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                body = html_doc.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        class ThreadedTCP(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

        self.httpd = ThreadedTCP(("127.0.0.1", self.port), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return f"http://127.0.0.1:{self.port}/"

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if self.httpd is not None:
            self.httpd.shutdown()
            self.httpd.server_close()
        if self.thread is not None:
            self.thread.join(timeout=2.0)


class TestP1DeepCaptureReplicaAndHar(unittest.TestCase):
    """Testes P1.5, P1.6 e P1.7 cobrindo unitários, integração local e integração externa yt-dlp."""

    # =========================================================================
    # 6.1 CAPTURA PLAYWRIGHT LOCAL + SANITIZAÇÃO CANÁRIA + LIMITAÇÕES DE REDE
    # =========================================================================
    def test_6_1_local_playwright_deep_capture_and_zero_canary_leak(self):
        """[Integração Local] Captura CSS vars, estilos computados, geometria, paletas separadas e schemas sanitizados sem vazamento canário."""
        slug = "p1_local_target_capture_test"
        with _LocalTargetServer() as url:
            dossier = ReversePipelineEngine.execute_reverse_analysis(
                user_prompt=f"Analisar {url}",
                clean_entity="Atlas Ops Local Target",
                slug=slug,
                domain="general_web",
                capture_mobile_viewport=True,
                run_rea_cdp=False,
            )

        ir = dossier["reverse_ir"]
        dt = ir["design_tokens"]

        # Tokens CSS declarados em :root com proveniência
        decl_vars = dt.get("declared_css_variables") or {}
        self.assertIn("--bg", decl_vars)
        self.assertEqual(decl_vars["--bg"]["value"], "#0d1117")
        self.assertEqual(decl_vars["--bg"]["source"], "declared_css")
        self.assertEqual(decl_vars["--bg"]["selector"], ":root")
        self.assertEqual(decl_vars["--bg"]["confidence"], "observed")

        # Estilos computados por elemento
        comp_styles = dt.get("computed_element_styles") or []
        roles = {c.get("role") for c in comp_styles if isinstance(c, dict)}
        self.assertIn("body", roles)
        self.assertIn("header", roles)
        self.assertIn("main", roles)

        # Paletas estritamente separadas por fonte (declared_css vs computed_styles vs screenshot_estimated)
        pal_by_src = dt.get("palettes_by_source") or {}
        self.assertTrue(len(pal_by_src.get("declared_css") or []) >= 3)
        self.assertTrue(len(pal_by_src.get("computed_styles") or []) >= 1)
        self.assertTrue(len(pal_by_src.get("screenshot_estimated") or []) >= 1)
        for item in pal_by_src["screenshot_estimated"]:
            self.assertEqual(item["source"], "screenshot_pixels")
            self.assertEqual(item["confidence"], "estimated")

        # Viewport, color_scheme e estado responsivo mobile (390x844)
        self.assertEqual((dt.get("viewport") or {}).get("width"), 1440)
        self.assertIn(dt.get("color_scheme"), ("light", "dark"))
        self.assertIsNotNone(dt.get("responsive_state"))
        self.assertEqual((dt["responsive_state"].get("mobile_390x844") or {}).get("width"), 390)

        # Layout sections com landmarks e containers grid/flex com proveniência e bbox relativo ao viewport
        layout_secs = ir.get("layout_sections") or []
        kinds = [s.get("kind", "") for s in layout_secs]
        self.assertTrue(any(k.startswith("landmark:") for k in kinds))
        self.assertTrue(any("grid" in k for k in kinds))
        for sec in layout_secs:
            if sec.get("kind", "").startswith(("landmark:", "container:")):
                self.assertIn("relative_to_viewport", sec)
                self.assertIn("capture_method", sec)

        # API schemas: /api/catalog capturado e sanitizado; /api/auth_only descartado (SKIPPED)
        apis = ir.get("api_schemas") or []
        by_path = {a.get("path"): a for a in apis}
        self.assertIn("/api/catalog", by_path)
        cat_api = by_path["/api/catalog"]
        self.assertEqual(cat_api["schema_status"], "CAPTURED")
        self.assertGreaterEqual(cat_api["omitted_sensitive_fields_count"], 3)
        self.assertIn("category", cat_api.get("safe_query_keys") or [])
        self.assertGreaterEqual(cat_api.get("omitted_query_keys_count", 0), 2)
        props = (cat_api["schema"] or {}).get("properties") or {}
        self.assertIn("total", props)
        self.assertIn("items", props)
        self.assertNotIn("cookie", props)
        self.assertNotIn("password", props)
        self.assertNotIn("authorization", props)

        self.assertIn("/api/auth_only", by_path)
        self.assertEqual(by_path["/api/auth_only"]["schema_status"], "SKIPPED")
        self.assertEqual(by_path["/api/auth_only"]["schema"], {})

        # Auditoria canária: ZERO valores canários no dossiê, no ReverseIR e no arquivo gravado em disco
        serialized_dossier = json.dumps(dossier, ensure_ascii=False)
        saved_path = Path(dossier["saved_dossier_path"])
        saved_text = saved_path.read_text(encoding="utf-8")
        try:
            for canary in _LocalTargetServer.CANARIES:
                self.assertNotIn(canary, serialized_dossier, f"Canário vazou no dossiê: {canary}")
                self.assertNotIn(canary, saved_text, f"Canário vazou no arquivo salvo: {canary}")
        finally:
            # Limpa artefatos temporários de teste
            saved_path.unlink(missing_ok=True)
            ref_shot = (dossier.get("captured_from_reference") or {}).get("reference_screenshot")
            if ref_shot and Path(ref_shot).exists():
                Path(ref_shot).unlink(missing_ok=True)

    def test_6_1b_network_failure_records_honest_limitation(self):
        """[Integração Local] Alvo local inalcançável falha honestamente com limitação explícita."""
        closed_port = _find_free_port()
        res = ReversePipelineEngine._run_playwright_dom_capture(
            f"http://127.0.0.1:{closed_port}/",
            slug="p1_unreachable_test",
            run_rea_cdp=False,
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["capture_status"], "FAIL")
        self.assertTrue(len(res["limitations"]) >= 1)

    # =========================================================================
    # 6.2 REPLICA SKILL REAL (imgdiff.py, contrast.py, parity.py) & QA GATE
    # =========================================================================
    def test_6_2a_replica_imgdiff_real_scripts_and_error_cases(self):
        """[Integração Local] Execução real de `imgdiff.py` com PNGs válidos, falha de threshold, inválido, ausente e timeout."""
        self.assertTrue(REPLICA_IMGDIFF_SCRIPT.is_file())
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            p1 = _make_sample_png(td_p / "orig.png", (15, 23, 42), (56, 189, 248))
            p2_same = _make_sample_png(td_p / "same.png", (15, 23, 42), (56, 189, 248))
            p3_diff = _make_sample_png(td_p / "diff.png", (250, 250, 250), (220, 38, 38))
            bad_png = td_p / "corrupt.png"
            bad_png.write_bytes(b"NOT_A_PNG_FILE")

            # 1. Idênticos -> PASS score 100
            r_same = PlaywrightBehavioralQAGate.run_replica_imgdiff(
                p1, p2_same, out_diff_png=td_p / "diff_out.png", out_json_path=td_p / "imgdiff.json"
            )
            self.assertEqual(r_same["status"], "PASS")
            self.assertEqual(r_same["exit_code"], 0)
            self.assertAlmostEqual(r_same["metrics"]["score"], 100.0, places=1)
            self.assertTrue((td_p / "diff_out.png").is_file())
            self.assertTrue((td_p / "imgdiff.json").is_file())

            # 2. Diferentes com fail-under rigoroso -> FAIL exit 1
            r_diff = PlaywrightBehavioralQAGate.run_replica_imgdiff(p1, p3_diff, fail_under=99.0)
            self.assertEqual(r_diff["status"], "FAIL")
            self.assertEqual(r_diff["exit_code"], 1)
            self.assertLess(r_diff["metrics"]["score"], 99.0)

            # 3. PNG corrompido -> FAIL exit 2
            r_bad = PlaywrightBehavioralQAGate.run_replica_imgdiff(p1, bad_png)
            self.assertEqual(r_bad["status"], "FAIL")
            self.assertEqual(r_bad["exit_code"], 2)

            # 4. Sem referência -> SKIPPED honesto
            r_skip = PlaywrightBehavioralQAGate.run_replica_imgdiff(None, p2_same)
            self.assertEqual(r_skip["status"], "SKIPPED")
            self.assertEqual(r_skip["skipped_reason"], "no_reference_screenshot")

            # 5. Script ausente -> BLOCKED
            r_blk = PlaywrightBehavioralQAGate.run_replica_imgdiff(p1, p2_same, script_path=td_p / "missing_imgdiff.py")
            self.assertEqual(r_blk["status"], "BLOCKED")

            # 6. Timeout controlado -> FAIL + processo encerrado
            slow_script = td_p / "slow_tool.py"
            slow_script.write_text("import time; time.sleep(5)\n", encoding="utf-8")
            r_to = PlaywrightBehavioralQAGate.run_replica_imgdiff(p1, p2_same, timeout_sec=0.35, script_path=slow_script)
            self.assertEqual(r_to["status"], "FAIL")
            self.assertIn("timeout_after_", r_to["error"])

    def test_6_2b_replica_contrast_wcag_boundaries_and_formula_cross_check(self):
        """[Integração Local] Execução real de `contrast.py` validando fronteiras WCAG 2.2 contra fórmula independente."""
        self.assertTrue(REPLICA_CONTRAST_SCRIPT.is_file())
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            # Fronteira AA pass: #767676 em #ffffff (~4.54:1) e #ffffff em #000000 (21.0:1)
            tok_pass = td_p / "tokens_pass.json"
            tok_pass.write_text(
                json.dumps({
                    "color": {"fg_max": "#ffffff", "bg_dark": "#000000", "fg_border": "#767676", "bg_light": "#ffffff"},
                    "pairs": [["fg_max", "bg_dark", "normal"], ["fg_border", "bg_light", "normal"]],
                }),
                encoding="utf-8",
            )
            r_pass = PlaywrightBehavioralQAGate.run_replica_contrast(tok_pass, out_json_path=td_p / "c_pass.json")
            self.assertEqual(r_pass["status"], "PASS")
            self.assertEqual(r_pass["exit_code"], 0)
            for pair in r_pass["metrics"]["pairs"]:
                expected = _wcag_contrast_ratio(pair["fg_hex"], pair["bg_hex"])
                self.assertAlmostEqual(pair["ratio"], expected, delta=0.03)
                self.assertTrue(pair["aa"])

            # Fronteira AA fail: #777777 em #ffffff (~4.48:1 < 4.50)
            tok_fail = td_p / "tokens_fail.json"
            tok_fail.write_text(
                json.dumps({
                    "color": {"fg_fail": "#777777", "bg_light": "#ffffff"},
                    "pairs": [["fg_fail", "bg_light", "normal"]],
                }),
                encoding="utf-8",
            )
            r_fail = PlaywrightBehavioralQAGate.run_replica_contrast(tok_fail)
            self.assertEqual(r_fail["status"], "FAIL")
            self.assertEqual(r_fail["exit_code"], 1)
            p0 = r_fail["metrics"]["pairs"][0]
            self.assertAlmostEqual(p0["ratio"], _wcag_contrast_ratio("#777777", "#ffffff"), delta=0.03)
            self.assertFalse(p0["aa"])

            # JSON inválido -> FAIL exit 2
            bad_json = td_p / "broken.json"
            bad_json.write_text("{broken json", encoding="utf-8")
            r_bad = PlaywrightBehavioralQAGate.run_replica_contrast(bad_json)
            self.assertEqual(r_bad["status"], "FAIL")
            self.assertEqual(r_bad["exit_code"], 2)

    def test_6_2c_replica_parity_and_qa_gate_non_masking(self):
        """[Integração Local] Execução real de `parity.py` e QA Gate provando que ferramenta auxiliar com falha NUNCA vira PASS global."""
        self.assertTrue(REPLICA_PARITY_SCRIPT.is_file())
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            csv_p = td_p / "features.csv"
            csv_p.write_text(
                "feature,area,priority,original,clone,notes\n"
                "route:overview,navigation,must,yes,done,ok\n"
                "route:alerts,navigation,must,yes,missing,todo\n",
                encoding="utf-8",
            )
            r_par_fail = PlaywrightBehavioralQAGate.run_replica_parity(csv_p, fail_under=90.0)
            self.assertEqual(r_par_fail["status"], "FAIL")
            self.assertEqual(r_par_fail["exit_code"], 1)
            self.assertEqual(r_par_fail["metrics"]["must_have_done"], 1)
            self.assertEqual(r_par_fail["metrics"]["must_have_total"], 2)

            # QA Gate completo em app modular válido SEM referência -> imgdiff SKIPPED, contrast/parity PASS, passed=True
            app_ok = td_p / "app_ok"
            _build_minimal_valid_modular_app(app_ok, low_contrast=False)
            rep_ok = PlaywrightBehavioralQAGate.run_behavioral_qa(
                app_ok,
                requires_playable_media=False,
                save_screenshots=True,
                run_impeccable=False,
                reference_screenshot=None,
                run_replica_skill=True,
            )
            self.assertTrue(rep_ok["passed"], f"QA deveria passar: {rep_ok.get('errors')}")
            self.assertEqual(rep_ok["replica_skill"]["tools"]["imgdiff"]["status"], "SKIPPED")
            self.assertEqual(rep_ok["replica_skill"]["tools"]["imgdiff"]["skipped_reason"], "no_reference_screenshot")
            self.assertEqual(rep_ok["replica_skill"]["tools"]["contrast"]["status"], "PASS")
            self.assertEqual(rep_ok["replica_skill"]["tools"]["parity"]["status"], "PASS")
            self.assertTrue((app_ok / "QA_BEHAVIORAL_REPORT.json").is_file())

            # QA Gate com ferramenta auxiliar BLOCKED -> NUNCA pode mascarar como PASS global!
            rep_blocked = PlaywrightBehavioralQAGate.run_behavioral_qa(
                app_ok,
                requires_playable_media=False,
                save_screenshots=True,
                run_impeccable=False,
                reference_screenshot=None,
                run_replica_skill=True,
                replica_script_overrides={"contrast": td_p / "nonexistent_contrast.py"},
            )
            self.assertFalse(rep_blocked["passed"])
            self.assertEqual(rep_blocked["replica_skill"]["status"], "BLOCKED")
            self.assertIn("replica_skill", rep_blocked["failed_groups"])

            # QA Gate com contraste WCAG reprovado -> FAIL explícito (nunca PASS)
            app_low_c = td_p / "app_low_contrast"
            _build_minimal_valid_modular_app(app_low_c, low_contrast=True)
            rep_low_c = PlaywrightBehavioralQAGate.run_behavioral_qa(
                app_low_c,
                requires_playable_media=False,
                save_screenshots=True,
                run_impeccable=False,
                reference_screenshot=None,
                run_replica_skill=True,
            )
            self.assertFalse(rep_low_c["passed"])
            self.assertEqual(rep_low_c["replica_skill"]["tools"]["contrast"]["status"], "FAIL")
            self.assertIn("replica_skill", rep_low_c["failed_groups"])

    # =========================================================================
    # 6.3 MEDIA TOOLS (FFMPEG/FFPROBE) + YT-DLP RESILIENTE (UNIT + REAL)
    # =========================================================================
    def test_6_3a_media_tools_honest_detection_and_imageio_separation(self):
        """[Unitário] Detecção centralizada de ffmpeg/ffprobe sem mentir quando ausentes."""
        real_info = detect_media_tools()
        bridge_info = ReaReverseEngineeringEngine.check_media_tools()
        self.assertEqual(real_info["ffmpeg_available"], bridge_info["ffmpeg_available"])
        self.assertEqual(
            real_info["ffmpeg_available"],
            bool(real_info["ffmpeg"]["usable"] and real_info["ffprobe"]["usable"]),
        )
        # Força PATH vazio para garantir degradação limpa e que imageio_ffmpeg não se passa por ffmpeg+ffprobe
        empty_info = detect_media_tools(path_override="", check_imageio=True)
        self.assertFalse(empty_info["ffmpeg_available"])
        self.assertFalse(empty_info["remux_supported"])
        self.assertTrue(empty_info["progressive_fallback_mode"])
        self.assertIn("winget install", empty_info["recommended_install_command"])

    def test_6_3b_ytdlp_single_flight_ttl_invalidation_timeout_and_itunes_fallback(self):
        """[Integração Local] Testa single-flight, cache TTL, invalidação em HTTP 403, timeout e fallback iTunes honesto no server.js real."""
        node_port = _find_free_port()
        mock_media_port = _find_free_port()

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            count_file = td_p / "ytdlp_calls.log"
            fake_ytdlp = td_p / "fake_ytdlp.py"
            fake_ytdlp.write_text(
                f"""import sys, time
from pathlib import Path
q = sys.argv[-1].lower()
cnt_p = Path({repr(str(count_file))})
with cnt_p.open('a', encoding='utf-8') as f:
    f.write(q + '\\n')
n = len(cnt_p.read_text(encoding='utf-8').splitlines())
if 'slow_timeout_track' in q:
    time.sleep(4.0)
    print('http://127.0.0.1:{mock_media_port}/audio/late.mp3')
    sys.exit(0)
if 'expire_track' in q:
    # 1a chamada devolve URL expirada (403); 2a chamada devolve URL válida (200)
    if sum(1 for l in cnt_p.read_text(encoding='utf-8').splitlines() if 'expire_track' in l) == 1:
        print('http://127.0.0.1:{mock_media_port}/audio/expired_403')
    else:
        print('http://127.0.0.1:{mock_media_port}/audio/fresh_200')
    sys.exit(0)
time.sleep(0.25)
print(f'http://127.0.0.1:{mock_media_port}/audio/full_{{n}}.mp3')
""",
                encoding="utf-8",
            )

            # Servidor local simulando upstream de áudio e API iTunes
            class MockMediaHandler(http.server.BaseHTTPRequestHandler):
                def log_message(self, format: str, *args: Any) -> None:
                    return

                def do_GET(self) -> None:
                    if self.path.startswith("/search"):
                        payload = json.dumps({
                            "results": [{"previewUrl": f"http://127.0.0.1:{mock_media_port}/audio/itunes_preview.mp3"}]
                        }).encode("utf-8")
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(payload)))
                        self.end_headers()
                        self.wfile.write(payload)
                        return
                    if self.path == "/audio/expired_403":
                        self.send_response(403)
                        self.end_headers()
                        self.wfile.write(b"Expired signed URL")
                        return
                    data = b"ID3_FAKE_AUDIO_BYTES_P1_TEST"
                    self.send_response(200)
                    self.send_header("Content-Type", "audio/mpeg")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)

            class ThreadedMock(socketserver.ThreadingTCPServer):
                allow_reuse_address = True
                daemon_threads = True

            mock_srv = ThreadedMock(("127.0.0.1", mock_media_port), MockMediaHandler)
            mock_thr = threading.Thread(target=mock_srv.serve_forever, daemon=True)
            mock_thr.start()

            env = os.environ.copy()
            env.update({
                "PORT": str(node_port),
                "HOST": "127.0.0.1",
                "YTDLP_RESOLVER_SCRIPT": str(fake_ytdlp),
                "YTDLP_TIMEOUT_MS": "900",
                "MUSIC_STREAM_CACHE_TTL_MS": "1100",
                "ITUNES_API_BASE": f"http://127.0.0.1:{mock_media_port}",
            })
            node_proc = subprocess.Popen(
                ["node", str(PROJECT_ROOT / "server" / "server.js")],
                cwd=str(PROJECT_ROOT),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            try:
                base = f"http://127.0.0.1:{node_port}"
                # Aguarda servidor Node responder em /api/media/status
                ready = False
                for _ in range(40):
                    try:
                        with urllib.request.urlopen(f"{base}/api/media/status", timeout=2) as r:
                            if r.status == 200:
                                st_data = json.loads(r.read().decode("utf-8"))
                                self.assertTrue(st_data["ok"])
                                self.assertIn("ffmpeg_available", st_data)
                                ready = True
                                break
                    except Exception:
                        time.sleep(0.2)
                self.assertTrue(ready, "server.js de teste não subiu a tempo.")

                # 1. Single-flight deduplication (3 chamadas paralelas com case/espaços variados -> 1 único spawn!)
                def _call_info(q_val: str) -> Dict[str, Any]:
                    url = f"{base}/api/music_stream_info?q={urllib.parse.quote(q_val)}"
                    with urllib.request.urlopen(url, timeout=8) as r:
                        return json.loads(r.read().decode("utf-8"))

                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                    futs = [
                        pool.submit(_call_info, "Daft Punk One More Time"),
                        pool.submit(_call_info, "  daft   punk  one more time "),
                        pool.submit(_call_info, "DAFT PUNK ONE MORE TIME"),
                    ]
                    results = [f.result() for f in futs]

                for res in results:
                    self.assertTrue(res["ok"])
                    self.assertEqual(res["source"], "yt-dlp")
                    self.assertFalse(res["is_limited_preview"])
                    self.assertIsNone(res["fallback_reason"])
                    self.assertIn("ffmpeg_available", res)

                calls_so_far = [l for l in count_file.read_text(encoding="utf-8").splitlines() if "daft" in l]
                self.assertEqual(len(calls_so_far), 1, f"Single-flight falhou: {calls_so_far}")

                # 2. Cache hit imediato + expiração após TTL (1.1s)
                res_hit = _call_info("daft punk one more time")
                self.assertTrue(res_hit["cache_hit"])
                time.sleep(1.25)
                res_miss = _call_info("daft punk one more time")
                self.assertFalse(res_miss["cache_hit"])
                calls_after_ttl = [l for l in count_file.read_text(encoding="utf-8").splitlines() if "daft" in l]
                self.assertEqual(len(calls_after_ttl), 2)

                # 3. Invalidação de cache em erro 403 no streaming + recuperação com nova URL
                info_exp = _call_info("expire_track")
                self.assertIn("/audio/expired_403", info_exp["direct_url"])
                with urllib.request.urlopen(f"{base}/api/music_stream?q=expire_track", timeout=8) as r_st:
                    self.assertEqual(r_st.status, 200)
                    self.assertEqual(r_st.headers.get("X-Media-Source"), "yt-dlp")
                    self.assertEqual(r_st.headers.get("X-Media-Cache-Invalidated"), "true")
                    self.assertEqual(r_st.headers.get("X-Media-Limited-Preview"), "false")
                    self.assertEqual(r_st.read(), b"ID3_FAKE_AUDIO_BYTES_P1_TEST")

                # 4. Timeout do yt-dlp -> cancela subprocesso e faz fallback explícito para iTunes preview
                res_fb = _call_info("slow_timeout_track")
                self.assertTrue(res_fb["ok"])
                self.assertEqual(res_fb["source"], "itunes-preview-fallback")
                self.assertTrue(res_fb["is_limited_preview"])
                self.assertEqual(res_fb["fallback_reason"], "yt_dlp_timeout")
            finally:
                try:
                    node_proc.terminate()
                    node_proc.wait(timeout=5)
                except Exception:
                    try:
                        node_proc.kill()
                    except Exception:
                        pass
                mock_srv.shutdown()
                mock_srv.server_close()
                mock_thr.join(timeout=2.0)

    def test_6_3c_real_ytdlp_integration(self):
        """[Integração Externa] Execução real de `python -m yt_dlp` com timeout e sem expor URL assinada."""
        proc = subprocess.Popen(
            [
                sys.executable, "-m", "yt_dlp",
                "-f", "bestaudio[ext=m4a]/bestaudio",
                "--no-playlist", "--no-warnings", "-g",
                "ytsearch1:Daft Punk Around the World official audio",
            ],
            cwd=str(PROJECT_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        try:
            out, err = proc.communicate(timeout=25)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            self.skipTest("BLOCKED: integração externa yt-dlp excedeu timeout de rede (25s).")
            return
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=3)

        urls = [ln.strip() for ln in (out or "").splitlines() if ln.strip().startswith("http")]
        if proc.returncode != 0 or not urls:
            self.skipTest(f"BLOCKED: serviço externo YouTube/yt-dlp bloqueou ou indisponível (rc={proc.returncode}).")
        # Valida apenas protocolo/host sem logar a URL assinada
        parsed = urllib.parse.urlparse(urls[0])
        self.assertIn(parsed.scheme, ("http", "https"))
        self.assertTrue(bool(parsed.hostname))

    # =========================================================================
    # 6.4 HAR OPT-IN + CDP LOOPBACK + GHOSTSCAN HONESTO
    # =========================================================================
    def test_6_4a_har_opt_in_sanitization_and_negative_validations(self):
        """[Unitário] HAR opt-in sanitiza cookies/tokens/postData/canários e rejeita inválido, grande, ausente e traversal."""
        har_canaries = (
            "CANARY_HAR_BEARER",
            "CANARY_HAR_SETCOOKIE",
            "CANARY_HAR_QTOK",
            "CANARY_HAR_POSTPASS",
            "CANARY_HAR_RESPSECRET",
            "har@canary.invalid",
            "CANARY_HAR_COOKIE_VAL",
        )
        har_doc = {
            "log": {
                "version": "1.2",
                "entries": [
                    {
                        "startedDateTime": "2026-12-15T20:00:00.000Z",
                        "request": {
                            "method": "POST",
                            "url": "https://api.example.test/v1/orders?page=2&token=CANARY_HAR_QTOK",
                            "headers": [
                                {"name": "Authorization", "value": "Bearer CANARY_HAR_BEARER"},
                                {"name": "Cookie", "value": "sid=CANARY_HAR_COOKIE_VAL"},
                            ],
                            "cookies": [{"name": "sid", "value": "CANARY_HAR_COOKIE_VAL"}],
                            "postData": {"mimeType": "application/json", "text": '{"password":"CANARY_HAR_POSTPASS"}'},
                        },
                        "response": {
                            "status": 200,
                            "headers": [
                                {"name": "Content-Type", "value": "application/json"},
                                {"name": "Set-Cookie", "value": "session=CANARY_HAR_SETCOOKIE"},
                            ],
                            "content": {
                                "mimeType": "application/json",
                                "text": json.dumps({
                                    "order_id": "ord-100",
                                    "amount_cents": 4990,
                                    "secret_key": "CANARY_HAR_RESPSECRET",
                                    "email": "har@canary.invalid",
                                }),
                            },
                        },
                    }
                ],
            }
        }
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            valid_har = td_p / "capture.har"
            valid_har.write_text(json.dumps(har_doc), encoding="utf-8")
            sha_before = hashlib.sha256(valid_har.read_bytes()).hexdigest()

            res = ReversePipelineEngine.import_har_sanitized(valid_har, allowed_base_dirs=[td_p])
            self.assertEqual(res["status"], "PASS")
            self.assertEqual(res["source"], "har")
            self.assertEqual(res["entries_observed"], 1)
            self.assertEqual(res["entries_accepted"], 1)
            self.assertEqual(len(res["apis"]), 1)
            api0 = res["apis"][0]
            self.assertEqual(api0["url"], "https://api.example.test/v1/orders")
            self.assertEqual(api0["safe_query_keys"], ["page"])
            self.assertEqual(api0["omitted_query_keys_count"], 1)
            self.assertEqual(api0["schema_status"], "CAPTURED")
            self.assertIn("order_id", api0["schema"]["properties"])
            self.assertNotIn("secret_key", api0["schema"]["properties"])
            self.assertNotIn("email", api0["schema"]["properties"])
            # Arquivo HAR original permanece intocado
            self.assertEqual(hashlib.sha256(valid_har.read_bytes()).hexdigest(), sha_before)

            # Verifica integração no ReverseIR + zero canários
            ir = ReversePipelineEngine.build_reverse_ir(
                slug="har_test",
                app_name="HAR Test",
                input_classification={"input_kind": "url_reference", "target_url": "https://api.example.test/"},
                domain_category="general_web",
                captured_evidence={"har_import": res},
            )
            blob = json.dumps({"har": res, "ir": ir}, ensure_ascii=False)
            for c in har_canaries:
                self.assertNotIn(c, blob, f"Canário HAR vazou: {c}")

            # Casos negativos obrigatórios
            bad_har = td_p / "broken.har"
            bad_har.write_text("{not_json", encoding="utf-8")
            self.assertEqual(ReversePipelineEngine.import_har_sanitized(bad_har)["error"], "malformed_har_json")
            self.assertEqual(ReversePipelineEngine.import_har_sanitized(td_p / "missing.har")["error"], "har_file_not_found")
            self.assertIn("har_file_size_invalid", ReversePipelineEngine.import_har_sanitized(valid_har, max_bytes=32)["error"])
            self.assertEqual(ReversePipelineEngine.import_har_sanitized(str(td_p / ".." / "escape.har"))["error"], "path_traversal_rejected")
            other_dir = td_p / "allowed_only"
            other_dir.mkdir()
            self.assertEqual(
                ReversePipelineEngine.import_har_sanitized(valid_har, allowed_base_dirs=[other_dir])["error"],
                "har_path_outside_authorized_scope",
            )

    def test_6_4b_cdp_loopback_validation_and_non_destructive_attach(self):
        """[Integração Local] CDP aceita somente loopback, rejeita hosts externos e nunca fecha o browser do usuário."""
        for bad in ("http://example.com:9222", "http://192.168.1.10:9222", "http://user:pass@127.0.0.1:9222", "ftp://127.0.0.1:9222"):
            with self.subTest(bad_cdp=bad):
                with self.assertRaises(ValueError):
                    ReversePipelineEngine.validate_loopback_cdp_url(bad)
        for good in ("http://127.0.0.1:9222", "http://localhost:9222", "http://[::1]:9222"):
            with self.subTest(good_cdp=good):
                info = ReversePipelineEngine.validate_loopback_cdp_url(good)
                self.assertEqual(info["port"], 9222)

        # Sobe Chromium local controlado com --remote-debugging-port e verifica attach + preservação do browser
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            chromium_exe = p.chromium.executable_path
        self.assertTrue(Path(chromium_exe).is_file())

        cdp_port = _find_free_port()
        with tempfile.TemporaryDirectory() as prof_dir, _LocalTargetServer() as target_url:
            chrome_proc = subprocess.Popen(
                [
                    chromium_exe,
                    "--headless=new",
                    f"--remote-debugging-port={cdp_port}",
                    f"--user-data-dir={prof_dir}",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "about:blank",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                cdp_base = f"http://127.0.0.1:{cdp_port}"
                ready = False
                for _ in range(40):
                    try:
                        with urllib.request.urlopen(f"{cdp_base}/json/version", timeout=1.5) as r:
                            if r.status == 200:
                                ready = True
                                break
                    except Exception:
                        time.sleep(0.15)
                self.assertTrue(ready, "Chromium local CDP não respondeu em /json/version.")

                cap = ReversePipelineEngine._run_playwright_dom_capture(
                    target_url,
                    slug="p1_cdp_attach_test",
                    run_rea_cdp=False,
                    attach_cdp_url=cdp_base,
                )
                try:
                    self.assertTrue(cap["ok"])
                    self.assertTrue(cap["attached_to_user_browser"])
                    # Browser preexistente DEVE continuar vivo após desconexão!
                    self.assertIsNone(chrome_proc.poll())
                    with urllib.request.urlopen(f"{cdp_base}/json/version", timeout=2.0) as r_after:
                        self.assertEqual(r_after.status, 200)
                finally:
                    ref_s = cap.get("reference_screenshot")
                    if ref_s and Path(ref_s).exists():
                        Path(ref_s).unlink(missing_ok=True)
            finally:
                try:
                    chrome_proc.terminate()
                    chrome_proc.wait(timeout=5)
                except Exception:
                    chrome_proc.kill()

    def test_6_4c_ghostscan_honesty_and_urllib_http_recon_label(self):
        """[Unitário + Local] Ghostscan nunca é executado nem declarado como usado em recon passivo."""
        health = ReversePipelineEngine.check_tools_health()
        self.assertFalse(health["tools"]["ghostscan"]["ready"])
        self.assertEqual(health["tools"]["ghostscan"]["status"], "SKIPPED")
        self.assertFalse(health["tools"]["ghostscan"]["executed_in_passive_recon"])
        self.assertTrue(health["tools"]["urllib_http_recon"]["ready"])
        self.assertEqual(health["tools"]["urllib_http_recon"]["status"], "PASS")

        with _LocalTargetServer() as url:
            recon = ReversePipelineEngine._run_urllib_http_recon(url)
            self.assertTrue(recon["ok"])
            self.assertEqual(recon["tool"], "urllib_http_recon")
            self.assertFalse(recon["ghostscan_executed"])

            dossier = ReversePipelineEngine.execute_reverse_analysis(
                user_prompt=f"Recon {url}",
                clean_entity="Ghostscan Honesty Target",
                slug="p1_ghostscan_honesty_test",
                domain="general_web",
                run_rea_cdp=False,
            )
            try:
                self.assertIn("urllib_http_recon", dossier["tools_selected"])
                self.assertNotIn("ghostscan_http_recon", dossier["tools_selected"])
                self.assertFalse(dossier["raw_evidence"]["ghostscan_audit"]["executed"])
                self.assertEqual(dossier["raw_evidence"]["ghostscan_audit"]["status"], "SKIPPED")
            finally:
                if dossier.get("saved_dossier_path"):
                    Path(dossier["saved_dossier_path"]).unlink(missing_ok=True)
                ref_s = (dossier.get("captured_from_reference") or {}).get("reference_screenshot")
                if ref_s and Path(ref_s).exists():
                    Path(ref_s).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
