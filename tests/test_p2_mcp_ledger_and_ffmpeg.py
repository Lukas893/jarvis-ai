"""
Suíte P2.8 — Validação Real de FFmpeg/FFprobe, Cliente MCP Persistente (ReaMcpClient stdio),
Obligation Ledger, Coverage Gate com Bloqueio de Promoção e Tools Electron/Android (REA 7.0.0).
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from typing import Dict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "server") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "server"))

from server.core.media_tools import detect_media_tools
from server.core.playwright_qa_gate import TransactionalStagingManager
from server.core.swarm_site_builder import SwarmSiteBuilder
from server.rea_bridge import ReaMcpClient, ReaReverseEngineeringEngine, resolve_reconstruction_min_coverage


def _find_free_port(preferred: int = 8080) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            s.bind(("127.0.0.1", 0))
            return int(s.getsockname()[1])


def _pid_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        proc = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return f'"{pid}"' in (proc.stdout or "")
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _populate_staging_modules(staging_dir: Path, routes: list[dict], *, omit_files: tuple[str, ...] = ()) -> None:
    (staging_dir / "styles").mkdir(parents=True, exist_ok=True)
    (staging_dir / "src").mkdir(parents=True, exist_ok=True)
    route_ids_js = ", ".join(f"{{ id: '{r['id']}', label: '{r['label']}', path: '{r['path']}' }}" for r in routes)
    pages_branches = " ".join(f"if (r === '{r['id']}') return '<h1>{r['label']}</h1>';" for r in routes)
    files: Dict[str, str] = {
        "index.html": "<!doctype html><html><head><link rel='stylesheet' href='./styles/tokens.css'/><link rel='stylesheet' href='./styles/app.css'/></head><body><div id='app'></div><script type='module' src='./src/main.js'></script></body></html>",
        "styles/tokens.css": ":root { --bg: #0b1120; --surface: #131c31; --text: #f8fafc; --accent: #38bdf8; }",
        "styles/app.css": "body { margin: 0; background: var(--bg); color: var(--text); font-family: sans-serif; }",
        "src/data.js": f"export const ROUTES = [{route_ids_js}];\nexport const CATALOG = [];\n",
        "src/store.js": "export const getState = () => ({ route: 'overview' });\n",
        "src/components.js": "export const renderNav = () => '<nav>Nav</nav>';\n",
        "src/pages.js": f"export function renderPage(st) {{ const r = st.route; {pages_branches} return '<section>404</section>'; }}\n",
        "src/main.js": "import { ROUTES } from './data.js'; console.log('boot', ROUTES.length);\n",
    }
    for rel, content in files.items():
        if rel in omit_files:
            continue
        p = staging_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


class TestP2McpLedgerAndFfmpeg(unittest.TestCase):
    """Testes reais de FFmpeg instalado, ReaMcpClient persistente, Ledger e Gate de Cobertura."""

    def test_1_ffmpeg_and_ffprobe_real_detection_and_http_media_status(self):
        """Valida detecção real de ffmpeg/ffprobe via media_tools.py e endpoint HTTP /api/media/status."""
        info = detect_media_tools()
        bridge_info = ReaReverseEngineeringEngine.check_media_tools()
        self.assertEqual(info["ffmpeg_available"], bridge_info["ffmpeg_available"])
        self.assertTrue(info["ffmpeg_available"], f"ffmpeg deveria estar disponível: {info}")
        self.assertTrue(info["remux_supported"])
        self.assertFalse(info["progressive_fallback_mode"])
        self.assertTrue(info["ffmpeg"]["usable"])
        self.assertTrue(info["ffprobe"]["usable"])
        self.assertTrue(bool(info["ffmpeg"]["version"]))
        self.assertTrue(bool(info["ffprobe"]["version"]))

        # Valida HTTP real em server/server.js (/api/media/status)
        port = _find_free_port(8080)
        env = os.environ.copy()
        env.update({"HOST": "127.0.0.1", "PORT": str(port)})
        proc = subprocess.Popen(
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
            url = f"http://127.0.0.1:{port}/api/media/status?refresh=1"
            payload = None
            for _ in range(40):
                try:
                    with urllib.request.urlopen(url, timeout=4) as resp:
                        if resp.status == 200:
                            payload = json.loads(resp.read().decode("utf-8"))
                            break
                except Exception:
                    time.sleep(0.2)
            self.assertIsNotNone(payload, "GET /api/media/status não respondeu HTTP 200.")
            self.assertTrue(payload["ok"])
            self.assertTrue(payload["ffmpeg_available"])
            self.assertTrue(payload["remux_supported"])
            self.assertTrue(payload["ffmpeg"]["usable"])
            self.assertTrue(payload["ffprobe"]["usable"])
        finally:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()

    def test_2_rea_mcp_client_lifecycle_pid_reuse_and_clean_close(self):
        """Valida initialize + tools/list + 2+ tools/call reutilizando o MESMO PID + encerramento limpo sem órfãos."""
        target_tools = {
            "build_reconstruction_obligation_ledger",
            "evaluate_reconstruction_coverage",
            "verify_reconstruction",
            "inspect_electron_fuses",
            "project_android_application_graph",
        }
        client = ReaMcpClient(default_timeout=30.0)
        captured_pid = None
        try:
            tl = client.list_tools()
            self.assertTrue(tl["ok"], f"tools/list falhou: {tl.get('error')}")
            self.assertGreaterEqual(tl["tools_count"], 200)
            captured_pid = tl["pid"]
            self.assertIsNotNone(captured_pid)
            self.assertTrue(_pid_is_alive(captured_pid))

            names = {t.get("name") for t in tl["tools"] if isinstance(t, dict)}
            self.assertTrue(target_tools.issubset(names), f"Tools ausentes: {target_tools - names}")

            # 2 chamadas tools/call consecutivas na mesma sessão devem reutilizar o MESMO PID
            with tempfile.TemporaryDirectory() as td:
                snap = Path(td) / "snap"
                snap.mkdir()
                (snap / "sample.json").write_text('{"ok": true}', encoding="utf-8")

                c1 = client.call_tool("inspect_artifact", {"path": str(snap)})
                self.assertTrue(c1["ok"], f"1a chamada falhou: {c1.get('error')}")
                self.assertEqual(c1["pid"], captured_pid)
                self.assertTrue(c1["reused_session"])

                c2 = client.call_tool("get_evidence_bundle", {"detail": "complete"})
                self.assertTrue(c2["ok"], f"2a chamada falhou: {c2.get('error')}")
                self.assertEqual(c2["pid"], captured_pid)
                self.assertTrue(c2["reused_session"])

                # Tools especializadas Electron/Android retornam SKIPPED honesto em alvos incompatíveis
                skip_el = client.inspect_electron_fuses(snap / "sample.json")
                self.assertEqual(skip_el["status"], "SKIPPED")
                skip_apk = client.project_android_application_graph(snap / "sample.json")
                self.assertEqual(skip_apk["status"], "SKIPPED")
        finally:
            client.close()

        self.assertFalse(client.is_running)
        time.sleep(0.25)
        self.assertFalse(_pid_is_alive(captured_pid), f"Processo MCP órfão ainda ativo: PID={captured_pid}")

    def test_3_real_obligation_ledger_coverage_and_verify_in_single_session(self):
        """Valida execução real de Ledger + Coverage + Verify sobre evidência real na mesma sessão MCP."""
        routes = [
            {"id": "overview", "label": "Overview", "path": "/overview", "source": "dom"},
            {"id": "clusters", "label": "Clusters", "path": "/clusters", "source": "dom"},
            {"id": "alerts", "label": "Alerts", "path": "/alerts", "source": "dom"},
        ]
        ir = {
            "schema_version": "1.0.0",
            "target": {"slug": "p2_ledger_ok", "app_name": "P2 Ledger Ok", "domain_category": "general_web"},
            "routes_graph": routes,
        }
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            ir_p = td_p / "REVERSE_IR.json"
            ir_p.write_text(json.dumps(ir, indent=2), encoding="utf-8")
            _populate_staging_modules(td_p, routes)

            with ReaMcpClient(default_timeout=35.0) as client:
                pid0 = client.pid
                ledger = client.build_obligation_ledger_for_reverse_ir(
                    ir_p, ir, out_ledger_path=td_p / "RECONSTRUCTION_LEDGER.json"
                )
                self.assertTrue(ledger["ok"], f"Ledger falhou: {ledger.get('error')}")
                self.assertTrue(str(ledger.get("ledger_id", "")).startswith("rol_"))
                self.assertTrue((td_p / "RECONSTRUCTION_LEDGER.json").is_file())
                ledger_json = json.loads((td_p / "RECONSTRUCTION_LEDGER.json").read_text(encoding="utf-8"))
                self.assertEqual(ledger_json["rea_ledger"]["schema"], "ReconstructionObligationLedger")
                self.assertEqual(ledger_json["rea_ledger"]["summary"]["total"], len(routes) + 8)

                cov = client.evaluate_staging_coverage_and_verify(
                    slug="p2_ledger_ok",
                    reference_ir_path=ir_p,
                    staging_ir_path=ir_p,
                    reverse_ir=ir,
                    staging_dir=td_p,
                    qa_report={"passed": True, "groups": {"navigation": {"visited": [{"route": r["id"], "content_len": 50} for r in routes]}}},
                    min_coverage=0.85,
                    out_coverage_path=td_p / "RECONSTRUCTION_COVERAGE.json",
                )
                self.assertTrue(cov["passed"], f"Coverage deveria passar: {cov.get('gate_reason')}")
                self.assertEqual(cov["coverage_score"], 1.0)
                self.assertEqual(cov["missing_obligations"], [])
                self.assertEqual(cov["mcp_session"]["pid"], pid0)
                self.assertTrue(cov["mcp_session"]["reused_session"])
                self.assertTrue((td_p / "RECONSTRUCTION_COVERAGE.json").is_file())
                cov_json = json.loads((td_p / "RECONSTRUCTION_COVERAGE.json").read_text(encoding="utf-8"))
                self.assertEqual(cov_json["verification_result"]["claims"]["items"][0]["observed_status"], "unchanged")

    def test_4_negative_coverage_gate_blocks_promotion_and_preserves_previous_version(self):
        """[Teste Negativo Obrigatório] Cobertura abaixo de RECONSTRUCTION_MIN_COVERAGE bloqueia promoção e preserva versão anterior."""
        routes = [
            {"id": "overview", "label": "Overview", "path": "/overview", "source": "dom"},
            {"id": "clusters", "label": "Clusters", "path": "/clusters", "source": "dom"},
            {"id": "incidents", "label": "Incidents", "path": "/incidents", "source": "dom"},
            {"id": "reports", "label": "Reports", "path": "/reports", "source": "dom"},
        ]
        ir = {
            "schema_version": "1.0.0",
            "target": {"slug": "gated_app", "app_name": "Gated App", "domain_category": "general_web"},
            "routes_graph": routes,
        }
        self.assertAlmostEqual(resolve_reconstruction_min_coverage(None), 0.85, places=2)

        with tempfile.TemporaryDirectory() as td:
            apps_root = Path(td) / "apps"
            mgr = TransactionalStagingManager(apps_root)

            # Cria versão funcional anterior no destino final que NÃO pode ser sobrescrita
            prev_final = apps_root / "gated_app"
            _populate_staging_modules(prev_final, routes)
            sentinel = prev_final / "PREVIOUS_VERSION_INTACT.txt"
            sentinel.write_text("KEEP_ME_INTACT_P2_GATE", encoding="utf-8")

            # Cria staging novo incompleto (sem src/pages.js e sem src/components.js -> 6 de 12 obrigações faltando = 0.50 < 0.85)
            staging_dir = mgr.create_staging_dir("gated_app")
            ir_p = staging_dir / "REVERSE_IR.json"
            ir_p.write_text(json.dumps(ir, indent=2), encoding="utf-8")
            _populate_staging_modules(staging_dir, routes, omit_files=("src/pages.js", "src/components.js"))

            cov_report, promo = SwarmSiteBuilder.apply_coverage_gate_and_promote(
                staging_mgr=mgr,
                staging_dir=staging_dir,
                slug="gated_app",
                reverse_ir=ir,
                reference_ir_path=ir_p,
                qa_report={"passed": True, "groups": {}},
                min_coverage=0.85,
            )

            self.assertFalse(cov_report["passed"])
            self.assertEqual(cov_report["status"], "FAIL")
            self.assertLess(cov_report["coverage_score"], 0.85)
            self.assertGreaterEqual(len(cov_report["missing_obligations"]), 4)
            self.assertEqual(cov_report["rea_coverage_status"], "failed")

            self.assertFalse(promo["promoted"])
            self.assertTrue(promo["blocked"])
            self.assertFalse(promo["coverage_gate_passed"])
            self.assertTrue(promo["previous_version_preserved"])

            # Confirma versão anterior intacta e artefato RECONSTRUCTION_COVERAGE.json gravado no staging
            self.assertTrue(sentinel.is_file())
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "KEEP_ME_INTACT_P2_GATE")
            self.assertTrue((staging_dir / "RECONSTRUCTION_COVERAGE.json").is_file())
            self.assertTrue((staging_dir / "QA_FAILURE_REPORT.json").is_file())

    def test_5_spotify_staging_regression_missing_collections_noise_routes_and_mcp_limit(self):
        """[Regressão Spotify Forense] Evita retorno de export COLLECTIONS ausente, 39 rotas ruidosas e estouro max_input_elements=1024."""
        from server.core.modular_app_assets import extract_js_exports, reconcile_local_es_imports
        from server.core.reverse_pipeline import ReversePipelineEngine

        # 1. Reparo determinístico de `src/data.js` sem export `COLLECTIONS` (causa-raiz literal do crash de boot)
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            (td_p / "src").mkdir()
            (td_p / "src" / "data.js").write_text(
                """export const APP_CONFIG = { name: "Spotify", slug: "spotify", domain: "music_streaming", requiresMedia: true };
export const ROUTES = [{ id: "home", label: "Início", path: "/home" }];
export const CATEGORIES = ["Todos", "Pop", "Rock"];
export const CATALOG = [
  { id: "item_01", title: "Faixa 1", category: "Pop" },
  { id: "item_02", title: "Faixa 2", category: "Rock" }
];
""",
                encoding="utf-8",
            )
            notes = reconcile_local_es_imports(td_p)
            self.assertTrue(any("COLLECTIONS" in n for n in notes))
            repaired_txt = (td_p / "src" / "data.js").read_text(encoding="utf-8")
            self.assertIn("COLLECTIONS", extract_js_exports(repaired_txt))
            chk = subprocess.run(["node", "--check", str(td_p / "src" / "data.js")], capture_output=True, text=True, timeout=5)
            self.assertEqual(chk.returncode, 0, f"data.js reparado com erro de sintaxe: {chk.stderr}")

        # 2. Filtragem de rotas ruidosas do DOM do Spotify (footer legal, controles de player e hashes Base62)
        noisy_captured = {
            "playwright_dom": {
                "ok": True,
                "captured_fields": {
                    "nav_items": [
                        "Criar", "Criar playlist", "Explore podcasts",
                        "Legal", "Segurança e Centro de privacidade", "Política de privacidade",
                        "Cookies", "Sobre anúncios", "Acessibilidade", "Português do Brasil",
                        "Inscreva-se grátis", "Ativar a ordem aleatória", "Voltar", "Pausar", "Avançar", "Não repetir",
                    ],
                    "dom_routes": [
                        "/intl-pt/", "/index", "/download", "/intl-pt/genre/podcasts-web",
                        "/section/0JQ5DB5E8N831KzFzsBBQ2",
                        "/intl-pt/album/6joSz2OTpTdK8hUxiLwaVP",
                        "/intl-pt/artist/7gIeuq2qBfYhO1budb6TSQ",
                        "/intl-pt/artist/7me0S5Z40qVWj3gzyK8aC3",
                    ],
                },
            }
        }
        ir = ReversePipelineEngine.build_reverse_ir(
            slug="spotify",
            app_name="Spotify",
            input_classification={"input_kind": "app_name_only", "target_url": "https://open.spotify.com/"},
            domain_category="music_streaming",
            captured_evidence=noisy_captured,
        )
        route_ids = [r["id"] for r in ir["routes_graph"]]
        self.assertLessEqual(len(route_ids), 8)
        self.assertGreaterEqual(len(route_ids), 3)
        for bad in ("legal", "cookies", "pausar", "avan_ar", "voltar", "download", "route_7gieuq2qbfyho1budb6tsq"):
            self.assertNotIn(bad, route_ids, f"Rota ruidosa não foi filtrada: {bad}")

        # 3. REA MCP com REA_MCP_MAX_INPUT_ELEMENTS=8192 aceita cobertura de app com 14 rotas sem resource_constraint
        big_routes = [{"id": f"view_{i:02d}", "label": f"View {i:02d}", "path": f"/view_{i:02d}", "source": "dom"} for i in range(1, 15)]
        big_ir = {
            "schema_version": "1.0.0",
            "target": {"slug": "spotify_big_mcp", "app_name": "Spotify Big", "domain_category": "music_streaming"},
            "routes_graph": big_routes,
        }
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            ir_p = td_p / "REVERSE_IR.json"
            ir_p.write_text(json.dumps(big_ir, indent=2), encoding="utf-8")
            _populate_staging_modules(td_p, big_routes)
            with ReaMcpClient(default_timeout=35.0) as client:
                cov = client.evaluate_staging_coverage_and_verify(
                    slug="spotify_big_mcp",
                    reference_ir_path=ir_p,
                    staging_ir_path=ir_p,
                    reverse_ir=big_ir,
                    staging_dir=td_p,
                    qa_report={"passed": True, "groups": {"navigation": {"visited": [{"route": r["id"], "content_len": 40} for r in big_routes]}}},
                    min_coverage=0.85,
                )
            self.assertTrue(cov["passed"], f"Coverage falhou com limite elevado: {cov.get('gate_reason')}")
            self.assertEqual(cov["coverage_score"], 1.0)


if __name__ == "__main__":
    unittest.main()
