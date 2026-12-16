"""
Suíte P0 — Etapa 1: ReverseIR Estruturado (P0.1) + Runtime Kernel Dinâmico e Contratos Honestos (P0.2).
Valida sem mocks falsos:
  7.1 ReverseIR determinístico, íntegro, SHA-256 estável, 100% rotas/tokens primários, omissões explícitas.
  7.2 Runtime Kernel dinâmico com 5 rotas próprias (overview, projects, analytics, billing, settings), 404 real e legado.
  7.3 Validação explícita de grafos de rotas inválidos.
  7.4 Conectores honestos (bloqueio frontend + backend 403 em apps não musicais; zero DummyJSON/TheMealDB; música autorizada).
  7.5 Contrato honesto de /api/resolve_stream_ids (encontrado, 404 Title not found sem tt0903747, 400 inválido, 503 externo indisponível).
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import shutil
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
from typing import Any, Dict, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = PROJECT_ROOT / "server"
for p in (str(PROJECT_ROOT), str(SERVER_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from server.core.legion_281_registry import Legion281Registry
from server.core.modular_app_assets import (
    RouteGraphValidationError,
    build_modular_runtime_kernel,
    build_verified_components_fallback,
    build_verified_pages_fallback,
    validate_routes_graph,
)
from server.core.quality_gates_and_superpowers import ModularQualityGate
from server.core.reverse_pipeline import ReversePipelineEngine


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _http_request(url: str, headers: Dict[str, str] | None = None, timeout: float = 15.0) -> Tuple[int, Dict[str, Any]]:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"raw": raw}
        return err.code, body


class _QuietStaticHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".svg": "image/svg+xml",
    }

    def log_message(self, format: str, *args: Any) -> None:
        return


class TestP0ReverseIRAndDynamicKernel(unittest.TestCase):
    # =========================================================================
    # 7.1 REVERSE_IR
    # =========================================================================
    def test_1_reverse_ir_integrity_determinism_and_wave_projections(self):
        captured = {
            "http_recon": {
                "ok": True,
                "theme_color": "#0F766E",
                "detected_hex_colors": ["#0F766E", "#134E4A", "#F8FAFC"],
                "technologies": ["React", "PWA Manifest"],
            },
            "playwright_dom": {
                "ok": True,
                "captured_fields": {
                    "title": "Acme Ops Console",
                    "computed_bg": "rgb(10, 14, 23)",
                    "computed_font": "Inter, system-ui, sans-serif",
                    "layout_geometry": {
                        "has_header": True,
                        "header_height_px": 64,
                        "has_sidebar": True,
                        "sidebar_width_px": 240,
                        "has_search_input": True,
                    },
                    "nav_items": ["Overview", "Projects", "Analytics"],
                    "dom_routes": ["/overview", "/projects", "/analytics", "/billing", "/settings"],
                    "headings": ["Workspace Overview", "Active Projects", "Telemetry"],
                    "inputs": [{"type": "search", "placeholder": "Buscar projeto"}],
                    "interactive_buttons": ["Novo Projeto", "Exportar CSV"],
                },
                "network_apis": [
                    {
                        "url": "https://api.acme.local/v1/projects?token=secret_123",
                        "method": "GET",
                        "status": 200,
                        "content_type": "application/json",
                        "sample_payload": {
                            "items": [{"id": 1}],
                            "total": 12,
                            "authorization": "Bearer MUST_BE_STRIPPED",
                            "cookie": "sid=MUST_BE_STRIPPED",
                        },
                    }
                ],
                "js_bundles": ["https://cdn.acme.local/app.bundle.js"],
            },
            "rea_web": {
                "ok": True,
                "commands_run": ["list-browser-targets", "inspect-web-page", "analyze-web-bundle"],
                "bundle_metrics": {
                    "scripts_observed": 5,
                    "scripts_analyzed": 5,
                    "routes_sample": ["/audit-logs"],
                    "endpoints_sample": ["/v1/billing/invoices"],
                },
            },
        }
        classification = {
            "input_kind": "url_reference",
            "target_url": "https://app.acme.local/",
            "local_path": None,
        }

        ir1 = ReversePipelineEngine.build_reverse_ir(
            slug="acme_ops",
            app_name="Acme Ops",
            input_classification=classification,
            domain_category="general_web",
            captured_evidence=captured,
            generated_at="2026-12-14T22:00:00",
        )
        ir2 = ReversePipelineEngine.build_reverse_ir(
            slug="acme_ops",
            app_name="Acme Ops",
            input_classification=classification,
            domain_category="general_web",
            captured_evidence=captured,
            generated_at="2026-12-14T22:05:00",
        )

        # JSON íntegro, schema_version, silent_truncation=False
        raw_json = json.dumps(ir1, ensure_ascii=False)
        parsed = json.loads(raw_json)
        self.assertEqual(parsed["schema_version"], "1.0.0")
        self.assertIs(parsed["budget_report"]["silent_truncation"], False)
        self.assertIs(parsed["evidence_integrity"]["silent_truncation"], False)

        # SHA-256 determinístico estável para a mesma entrada
        sha1 = ReversePipelineEngine.compute_reverse_ir_sha256(ir1)
        sha2 = ReversePipelineEngine.compute_reverse_ir_sha256(ir2)
        self.assertEqual(sha1, sha2)
        self.assertEqual(parsed["evidence_integrity"]["content_sha256"], sha1)

        # Target e live_connector estrito
        self.assertEqual(parsed["target"]["live_connector"], "none")
        self.assertEqual(parsed["target"]["input_kind"], "url_reference")

        # 100% dos tokens primários capturados preservados
        self.assertEqual(parsed["design_tokens"]["theme_color"], "#0F766E")
        self.assertEqual(parsed["design_tokens"]["computed_bg"], "rgb(10, 14, 23)")
        self.assertIn("#0F766E", parsed["design_tokens"]["palette"])
        self.assertIn("Inter", parsed["design_tokens"]["typography"])
        self.assertGreaterEqual(len(parsed["design_tokens"]["layout_geometry"]), 5)

        # 100% das rotas primárias capturadas preservadas com rastreabilidade real
        route_ids = {r["id"] for r in parsed["routes_graph"]}
        route_paths = {r["path"] for r in parsed["routes_graph"]}
        for expected_id in ("overview", "projects", "analytics", "billing", "settings", "audit_logs"):
            self.assertIn(expected_id, route_ids)
        for expected_path in ("/overview", "/projects", "/analytics", "/billing", "/settings", "/audit-logs"):
            self.assertIn(expected_path, route_paths)
        for r in parsed["routes_graph"]:
            self.assertIn(r["source"], ("dom", "rea"))
            self.assertIs(r["verified"], False)
            self.assertTrue(r["evidence_ref"])

        # API schemas sanitizados (zero token/cookie/authorization)
        apis_dump = json.dumps(parsed["api_schemas"])
        self.assertNotIn("secret_123", apis_dump)
        self.assertNotIn("MUST_BE_STRIPPED", apis_dump)
        self.assertIn("https://api.acme.local/v1/projects", apis_dump)

        # Projeção com orçamento reduzido: NUNCA quebra JSON, preserva 100% routes_graph/design_tokens e registra omissões
        proj = ReversePipelineEngine.project_reverse_ir_for_wave(ir1, "wave1_data", max_chars=2400)
        proj_parsed = json.loads(proj["projection_json"])
        self.assertIs(proj["silent_truncation"], False)
        self.assertEqual(proj["ir_sha256"], sha1)
        self.assertEqual(len(proj_parsed["routes_graph"]), len(ir1["routes_graph"]))
        self.assertEqual(proj_parsed["design_tokens"]["theme_color"], "#0F766E")
        self.assertGreater(len(proj["omitted_sections"]), 0)
        self.assertGreater(proj["evidence_integrity"]["omitted_items"], 0)

        # _derive_structured_architecture() consome o ReverseIR real
        arch = ReversePipelineEngine._derive_structured_architecture(
            clean_entity="Acme Ops",
            slug="acme_ops",
            domain="general_web",
            captured_evidence=captured,
            reverse_ir=ir1,
        )
        self.assertEqual(arch["live_connector"], "none")
        self.assertEqual(arch["visual_identity"]["primary"], "#0F766E")
        self.assertTrue(arch["routes_from_evidence"])
        arch_route_ids = [r["id"] for r in arch["routes"]]
        for expected_id in ("overview", "projects", "analytics", "billing", "settings"):
            self.assertIn(expected_id, arch_route_ids)
        self.assertEqual(arch["live_backend_endpoints"], {})

    def test_1b_reverse_ir_absence_and_domain_classification_no_false_music(self):
        # Podcast NÃO pode ser classificado como music_streaming nem ativar music_charts
        self.assertEqual(
            Legion281Registry.classify_app_domain("Criar plataforma de podcasts com player de áudio"),
            "podcast_media",
        )
        self.assertEqual(ReversePipelineEngine.resolve_live_connector("podcast_media"), "none")
        self.assertEqual(ReversePipelineEngine.resolve_live_connector("general_web"), "none")
        self.assertEqual(ReversePipelineEngine.resolve_live_connector("music_streaming"), "music_charts")

        # Sem dados capturados: tokens ficam None/[] sem invenção
        ir_empty = ReversePipelineEngine.build_reverse_ir(
            slug="empty_probe",
            app_name="Empty Probe",
            input_classification={"input_kind": "url_reference", "target_url": "https://example.invalid/"},
            domain_category="general_web",
            captured_evidence={},
        )
        self.assertIsNone(ir_empty["design_tokens"]["theme_color"])
        self.assertIsNone(ir_empty["design_tokens"]["computed_bg"])
        self.assertEqual(ir_empty["design_tokens"]["palette"], [])
        # Como input_kind != app_name_only, não aplica domain_default silencioso
        self.assertEqual(ir_empty["routes_graph"], [])

    # =========================================================================
    # 7.2 RUNTIME KERNEL DINÂMICO (5 ROTAS PRÓPRIAS + 404 REAL + LEGADO)
    # =========================================================================
    def test_2_dynamic_kernel_five_custom_routes_404_and_legacy_compat(self):
        five_routes = [
            {"id": "overview", "label": "Overview", "path": "/overview", "component": "page_overview", "source": "specialist"},
            {"id": "projects", "label": "Projects", "path": "/projects", "component": "page_projects", "source": "specialist"},
            {"id": "analytics", "label": "Analytics", "path": "/analytics", "component": "page_analytics", "source": "specialist"},
            {"id": "billing", "label": "Billing", "path": "/billing", "component": "page_billing", "source": "specialist"},
            {"id": "settings", "label": "Settings", "path": "/settings", "component": "page_settings", "source": "specialist"},
        ]
        kernel = build_modular_runtime_kernel(
            slug="orbit_ops_5routes",
            requires_media=False,
            domain="general_web",
            routes_graph=five_routes,
            live_connector="none",
            allowed_modals=[],
        )
        store_js = kernel["src/store.js"]
        main_js = kernel["src/main.js"]

        # Valida 5 rotas no store e ausência de injeção indevida de home/explore/library/queue
        self.assertIn('export const VALID_ROUTES = ["overview", "projects", "analytics", "billing", "settings"];', store_js)
        self.assertIn("export const LEGACY_FALLBACK_USED = false;", store_js)
        self.assertIn("export const ALLOWED_MODALS = [];", store_js)
        self.assertIn('export const LIVE_CONNECTOR = "none";', store_js)
        for forbidden_default in ('"home"', '"explore"', '"library"', '"queue"'):
            self.assertNotIn(forbidden_default, store_js)

        # Compatibilidade legada quando routes_graph=None
        legacy_kernel = build_modular_runtime_kernel(slug="legacy_app", requires_media=True, domain="music_streaming")
        self.assertIn("export const LEGACY_FALLBACK_USED = true;", legacy_kernel["src/store.js"])
        self.assertIn('export const VALID_ROUTES = ["home", "explore", "library", "queue"];', legacy_kernel["src/store.js"])
        self.assertIn('export const LIVE_CONNECTOR = "music_charts";', legacy_kernel["src/store.js"])

        # Teste real no navegador (Playwright): monta app completo com 5 rotas e valida navegação + 404 + zero Deezer/DummyJSON
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            (app_dir / "styles").mkdir()
            (app_dir / "src").mkdir()
            (app_dir / "assets").mkdir()
            (app_dir / "styles" / "tokens.css").write_text(":root{--bg:#0a0e17;--text:#f8fafc;}", encoding="utf-8")
            (app_dir / "styles" / "app.css").write_text("body{background:var(--bg);color:var(--text);}", encoding="utf-8")
            (app_dir / "assets" / "cover_01.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg' width='64' height='64'><rect width='64' height='64' fill='#0f766e'/></svg>", encoding="utf-8")

            for rel, code in kernel.items():
                (app_dir / rel).write_text(code, encoding="utf-8")

            data_js = (
                "export const APP_CONFIG = { name: 'OrbitOps Suite', slug: 'orbit_ops_5routes', tagline: 'Gestao de Projetos', domain: 'general_web', liveConnector: 'none', liveEndpoints: {} };\n"
                f"export const ROUTES = {json.dumps(five_routes, ensure_ascii=False)};\n"
                "export const CATEGORIES = ['Todos', 'Ativos', 'Faturamento'];\n"
                "export const CATALOG = ["
                "{ id: 'item_01', title: 'Migração Core API', artist: 'Squad Infra', category: 'Ativos', cover: './assets/cover_01.svg', description: 'Entrega Q4', audioUrl: '' },"
                "{ id: 'item_02', title: 'Painel de Faturas', artist: 'Squad FinOps', category: 'Faturamento', cover: './assets/cover_01.svg', description: 'Relatório mensal', audioUrl: '' }"
                "];\n"
                "export const COLLECTIONS = [{ id: 'col_1', title: 'Prioritários', subtitle: 'Sprint atual', itemIds: ['item_01'] }];\n"
            )
            (app_dir / "src" / "data.js").write_text(data_js, encoding="utf-8")
            (app_dir / "src" / "components.js").write_text(
                build_verified_components_fallback("OrbitOps Suite", "general_web", False, routes_graph=five_routes, allowed_modals=[]),
                encoding="utf-8",
            )
            (app_dir / "src" / "pages.js").write_text(
                build_verified_pages_fallback("OrbitOps Suite", routes_graph=five_routes),
                encoding="utf-8",
            )

            handler = functools.partial(_QuietStaticHandler, directory=str(app_dir))
            httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
            port = httpd.server_address[1]
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            requested_urls = []
            page_errors = []
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=True)
                    try:
                        page = browser.new_page(viewport={"width": 1280, "height": 800})
                        page.on("pageerror", lambda e: page_errors.append(str(e)))
                        page.on("request", lambda r: requested_urls.append(r.url))
                        page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle", timeout=15000)
                        page.wait_for_timeout(250)

                        # 5 rotas exatas na navegação
                        nav_ids = page.evaluate("() => Array.from(document.querySelectorAll('[data-nav]')).map(e => e.getAttribute('data-nav'))")
                        self.assertEqual(nav_ids, ["overview", "projects", "analytics", "billing", "settings"])

                        # Sem botões de modais não solicitados (lyrics/profile/settings modal)
                        self.assertEqual(page.locator('[data-action="lyrics"]').count(), 0)
                        self.assertEqual(page.locator('[data-action="profile"]').count(), 0)

                        # H1 original preservado
                        h1_initial = page.locator("main h1").first.inner_text()
                        self.assertIn("OrbitOps Suite", h1_initial)

                        # Navegação funcional nas 5 rotas
                        visited_headings = []
                        for rid in ("overview", "projects", "analytics", "billing", "settings"):
                            page.locator(f'[data-nav="{rid}"]').click()
                            page.wait_for_timeout(120)
                            self.assertEqual(page.evaluate("() => document.body.getAttribute('data-route')"), rid)
                            visited_headings.append(page.locator("main h1").first.inner_text())
                        self.assertEqual(len(set(visited_headings)), 5)

                        # Path desconhecido -> página 404 real
                        page.evaluate("() => { window.location.hash = '#/caminho_que_nao_existe'; }")
                        page.wait_for_timeout(200)
                        self.assertEqual(page.evaluate("() => document.body.getAttribute('data-route')"), "__404__")
                        self.assertEqual(page.locator('[data-page-404="true"]').count(), 1)
                        self.assertIn("404", page.locator("main h1").first.inner_text())

                        # Zero chamadas a Deezer, DummyJSON, TheMealDB ou music/charts
                        joined_reqs = "\n".join(requested_urls).lower()
                        for forbidden_api in ("deezer", "dummyjson", "themealdb", "/api/clone_backend/music"):
                            self.assertNotIn(forbidden_api, joined_reqs)
                    finally:
                        browser.close()
                self.assertEqual(page_errors, [])
            finally:
                httpd.shutdown()
                httpd.server_close()
                t.join(timeout=2.0)

    # =========================================================================
    # 7.3 VALIDAÇÃO DE ROTAS INVÁLIDAS
    # =========================================================================
    def test_3_invalid_routes_graph_rejected_explicitly(self):
        base_ok = [
            {"id": "overview", "label": "Overview", "path": "/overview", "component": "page_overview"},
            {"id": "projects", "label": "Projects", "path": "/projects", "component": "page_projects"},
        ]
        self.assertEqual(len(validate_routes_graph(base_ok)), 2)

        invalid_cases = [
            ("duplicate_id", [
                {"id": "overview", "label": "Overview", "path": "/overview", "component": "c1"},
                {"id": "overview", "label": "Other", "path": "/other", "component": "c2"},
            ]),
            ("duplicate_path", [
                {"id": "a", "label": "A", "path": "/same", "component": "c1"},
                {"id": "b", "label": "B", "path": "/same", "component": "c2"},
            ]),
            ("empty_path", [
                {"id": "a", "label": "A", "path": "", "component": "c1"},
            ]),
            ("malformed_path", [
                {"id": "a", "label": "A", "path": "no-leading-slash", "component": "c1"},
            ]),
            ("dangerous_path", [
                {"id": "a", "label": "A", "path": "/../etc/passwd", "component": "c1"},
            ]),
            ("nav_label_collision", [
                {"id": "a", "label": "Projects", "path": "/a", "component": "c1"},
                {"id": "b", "label": "projects", "path": "/b", "component": "c2"},
            ]),
            ("missing_component", [
                {"id": "a", "label": "A", "path": "/a", "component": ""},
            ]),
        ]
        for case_name, bad_routes in invalid_cases:
            with self.subTest(case=case_name):
                with self.assertRaises(RouteGraphValidationError):
                    validate_routes_graph(bad_routes)

        # Componente não existe em components_inventory
        with self.assertRaises(RouteGraphValidationError):
            validate_routes_graph(base_ok, components_inventory=[{"id": "page_overview"}])

        # Link sem destino ou destino inexistente
        with self.assertRaises(RouteGraphValidationError):
            validate_routes_graph(base_ok, nav_links=[{"label": "Quebrado"}])
        with self.assertRaises(RouteGraphValidationError):
            validate_routes_graph(base_ok, nav_links=[{"route_id": "nao_existe"}])

    # =========================================================================
    # 7.4 & 7.5 CONECTORES NO BACKEND + /api/resolve_stream_ids (REAL HTTP)
    # =========================================================================
    def test_4_backend_connector_protection_and_resolve_stream_ids(self):
        self.assertIs(ModularQualityGate.LINE_LIMIT_ENFORCED, False)

        # Cria staging temporário isolado para provar autorização confiável no backend
        apps_root = PROJECT_ROOT / "vault" / "outputs" / "apps"
        non_music_slug = "_pytest_p0_podcast_app"
        music_slug = "_pytest_p0_music_app"
        non_music_dir = apps_root / non_music_slug
        music_dir = apps_root / music_slug
        non_music_dir.mkdir(parents=True, exist_ok=True)
        music_dir.mkdir(parents=True, exist_ok=True)

        (non_music_dir / "REVERSE_IR.json").write_text(
            json.dumps({
                "schema_version": "1.0.0",
                "target": {"slug": non_music_slug, "domain_category": "podcast_media", "live_connector": "none"},
            }),
            encoding="utf-8",
        )
        (music_dir / "REVERSE_IR.json").write_text(
            json.dumps({
                "schema_version": "1.0.0",
                "target": {"slug": music_slug, "domain_category": "music_streaming", "live_connector": "music_charts"},
            }),
            encoding="utf-8",
        )

        # Sobe instância isolada de server/server.js em porta efêmera 127.0.0.1 para teste determinístico
        port = _find_free_port()
        env = os.environ.copy()
        env["HOST"] = "127.0.0.1"
        env["PORT"] = str(port)
        srv_proc = subprocess.Popen(
            ["node", str(SERVER_DIR / "server.js")],
            cwd=str(PROJECT_ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            deadline = time.time() + 15.0
            while time.time() < deadline:
                try:
                    st_h, _ = _http_request(f"{base}/health", timeout=2.0)
                    if st_h == 200:
                        break
                except Exception:
                    time.sleep(0.25)

            # 1. App não musical tentando ativar conector musical (mesmo falsificando query params!) -> 403
            st_block, body_block = _http_request(
                f"{base}/api/clone_backend/music/charts?app_slug={non_music_slug}&live_connector=music_charts&domain=music_streaming"
            )
            self.assertEqual(st_block, 403)
            self.assertIs(body_block.get("ok"), False)
            self.assertEqual(body_block.get("error_code"), "music_connector_forbidden")

            # Também bloqueia via Referer de app não musical
            st_ref, body_ref = _http_request(
                f"{base}/api/clone_backend/music/search?q=rock",
                headers={"Referer": f"{base}/apps/{non_music_slug}/"},
            )
            self.assertEqual(st_ref, 403)
            self.assertIs(body_ref.get("ok"), False)

            # Também bloqueia sem slug
            st_noslug, _ = _http_request(f"{base}/api/clone_backend/music/charts")
            self.assertEqual(st_noslug, 403)

            # 2. App musical autorizado NÃO recebe 403 (autorizado pelo backend)
            st_music, body_music = _http_request(f"{base}/api/clone_backend/music/charts?app_slug={music_slug}&limit=4")
            self.assertEqual(st_music, 200)
            self.assertIn("source", body_music)

            # 3. /api/clone_backend/catalog/search -> ZERO DummyJSON e ZERO TheMealDB
            for dom in ("general_web", "delivery", "ecommerce"):
                st_cat, body_cat = _http_request(f"{base}/api/clone_backend/catalog/search?domain={dom}&q=burger")
                self.assertEqual(st_cat, 404)
                self.assertIs(body_cat.get("ok"), False)
                self.assertEqual(body_cat.get("source"), "none")
                self.assertEqual(body_cat.get("items"), [])

            # 4. /api/resolve_stream_ids — título inexistente NÃO devolve tt0903747
            st_nf, body_nf = _http_request(f"{base}/api/resolve_stream_ids?title=InexistenteXYZ_99999")
            self.assertEqual(st_nf, 404)
            self.assertEqual(body_nf, {"ok": False, "imdb_id": None, "error": "Title not found"})

            # 5. /api/resolve_stream_ids — título encontrado
            st_ok, body_ok = _http_request(f"{base}/api/resolve_stream_ids?title=Breaking+Bad")
            self.assertEqual(st_ok, 200)
            self.assertIs(body_ok.get("ok"), True)
            self.assertEqual(body_ok.get("imdb_id"), "tt0903747")

            # 6. /api/resolve_stream_ids — entrada inválida (sem parâmetros e imdb malformado)
            st_bad1, body_bad1 = _http_request(f"{base}/api/resolve_stream_ids")
            self.assertEqual(st_bad1, 400)
            self.assertIs(body_bad1.get("ok"), False)
            self.assertIsNone(body_bad1.get("imdb_id"))
            self.assertEqual(body_bad1.get("error_code"), "invalid_input")

            st_bad2, body_bad2 = _http_request(f"{base}/api/resolve_stream_ids?imdb=malformed_id")
            self.assertEqual(st_bad2, 400)
            self.assertEqual(body_bad2.get("error_code"), "invalid_input")
        finally:
            if srv_proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(srv_proc.pid), "/T", "/F"], capture_output=True, timeout=5)
            shutil.rmtree(non_music_dir, ignore_errors=True)
            shutil.rmtree(music_dir, ignore_errors=True)

    def test_5_resolve_stream_ids_external_service_unavailable_503(self):
        """Diferencia falha de serviço externo (503) de título inexistente (404)."""
        class _Fail503Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.send_response(503)
                self.end_headers()
                self.wfile.write(b"upstream unavailable")

            def log_message(self, format: str, *args: Any) -> None:
                return

        mock_upstream = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Fail503Handler)
        up_port = mock_upstream.server_address[1]
        t_up = threading.Thread(target=mock_upstream.serve_forever, daemon=True)
        t_up.start()

        port = _find_free_port()
        env = os.environ.copy()
        env["HOST"] = "127.0.0.1"
        env["PORT"] = str(port)
        env["TVMAZE_API_BASE"] = f"http://127.0.0.1:{up_port}"
        srv_proc = subprocess.Popen(
            ["node", str(SERVER_DIR / "server.js")],
            cwd=str(PROJECT_ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            deadline = time.time() + 15.0
            while time.time() < deadline:
                try:
                    st_h, _ = _http_request(f"{base}/health", timeout=2.0)
                    if st_h == 200:
                        break
                except Exception:
                    time.sleep(0.25)

            st_503, body_503 = _http_request(f"{base}/api/resolve_stream_ids?title=TituloDesconhecidoUpstreamDown")
            self.assertEqual(st_503, 503)
            self.assertIs(body_503.get("ok"), False)
            self.assertIsNone(body_503.get("imdb_id"))
            self.assertEqual(body_503.get("error_code"), "external_service_unavailable")

            # Garante também presença do handler explícito HTTP 500 (internal_error) em server.js sem fallback tt0903747
            srv_src = (SERVER_DIR / "server.js").read_text(encoding="utf-8", errors="ignore")
            self.assertIn("error_code: 'internal_error'", srv_src)
            self.assertNotIn("imdbId || 'tt0903747'", srv_src)
        finally:
            if srv_proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(srv_proc.pid), "/T", "/F"], capture_output=True, timeout=5)
            mock_upstream.shutdown()
            mock_upstream.server_close()
            t_up.join(timeout=2.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
