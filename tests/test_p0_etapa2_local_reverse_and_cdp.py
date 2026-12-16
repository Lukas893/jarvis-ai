"""
Suíte P0 — Etapa 2:
  - P0.3 Alvos Locais (JS/ASAR/Electron, JADX/APK, Ghidra/PE) + Separação Inspeção vs Reconstrução + Zero flash-lite em REA
  - P0.4 Captura REA Web CDP em duas fases + Paridade de ambiente em /api/rea/doctor + Alinhamento REA 7.0.0
"""
from __future__ import annotations

import asyncio
import functools
import hashlib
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
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import AsyncMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = PROJECT_ROOT / "server"
for p in (str(PROJECT_ROOT), str(SERVER_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from server.core.intent_router import IntentRouter, IntentType
from server.core.model_router import (
    FlashLitePolicyViolationError,
    ModelRouter,
    ModelSpec,
    RoutingTier,
)
from server.core.rea_environment import discover_rea_environment, resolve_rea_installation
from server.core.reverse_pipeline import ReversePipelineEngine
from server.rea_bridge import ReaReverseEngineeringEngine


def _is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _http_get_json(url: str, timeout: float = 30.0) -> Tuple[int, Dict[str, Any]]:
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except Exception:
            data = {"raw": raw}
        return err.code, data


def _create_multiroute_js_fixture(base_dir: Path) -> Path:
    """Cria mini-app JS real multi-rota (4 rotas + CSS tokens + assets locais) fora de Aplicativos Clonados."""
    app_dir = base_dir / "pulse_ops_fixture"
    (app_dir / "styles").mkdir(parents=True, exist_ok=True)
    (app_dir / "src").mkdir(parents=True, exist_ok=True)
    (app_dir / "assets").mkdir(parents=True, exist_ok=True)

    (app_dir / "assets" / "brand.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#0F766E"/></svg>',
        encoding="utf-8",
    )
    (app_dir / "styles" / "tokens.css").write_text(
        ":root {\n"
        "  --bg: #081018;\n"
        "  --surface: #101D2A;\n"
        "  --primary: #0F766E;\n"
        "  --accent: #38BDF8;\n"
        "  --text: #F8FAFC;\n"
        "  --font-display: 'Inter', system-ui, sans-serif;\n"
        "}\n"
        "body { background: var(--bg); color: var(--text); font-family: 'Inter', system-ui, sans-serif; }\n",
        encoding="utf-8",
    )
    (app_dir / "src" / "routes.js").write_text(
        "export const APP_ROUTES = [\n"
        "  { id: 'dashboard', label: 'Dashboard', path: '/dashboard' },\n"
        "  { id: 'deployments', label: 'Deployments', path: '/deployments' },\n"
        "  { id: 'telemetry', label: 'Telemetry', path: '/telemetry' },\n"
        "  { id: 'settings', label: 'Settings', path: '/settings' },\n"
        "];\n"
        "export function renderRoute(path) {\n"
        "  const found = APP_ROUTES.find(r => r.path === path) || APP_ROUTES[0];\n"
        "  const el = document.getElementById('view');\n"
        "  if (el) el.innerHTML = `<h1>${found.label}</h1><p>Active route: ${found.path}</p>`;\n"
        "}\n"
        "window.addEventListener('hashchange', () => renderRoute((location.hash || '#/dashboard').slice(1)));\n"
        "document.addEventListener('DOMContentLoaded', () => renderRoute((location.hash || '#/dashboard').slice(1)));\n",
        encoding="utf-8",
    )
    (app_dir / "index.html").write_text(
        "<!doctype html>\n"
        "<html lang='pt-BR'>\n"
        "<head>\n"
        "  <meta charset='utf-8'/>\n"
        "  <meta name='viewport' content='width=device-width,initial-scale=1'/>\n"
        "  <title>PulseOps Local Fixture</title>\n"
        "  <link rel='stylesheet' href='./styles/tokens.css'/>\n"
        "</head>\n"
        "<body>\n"
        "  <header><img src='./assets/brand.svg' alt='PulseOps' width='32' height='32'/><strong>PulseOps</strong></header>\n"
        "  <nav>\n"
        "    <a href='#/dashboard' data-nav='dashboard'>Dashboard</a>\n"
        "    <a href='#/deployments' data-nav='deployments'>Deployments</a>\n"
        "    <a href='#/telemetry' data-nav='telemetry'>Telemetry</a>\n"
        "    <a href='#/settings' data-nav='settings'>Settings</a>\n"
        "  </nav>\n"
        "  <main id='view'><h1>Dashboard</h1></main>\n"
        "  <script type='module' src='./src/routes.js'></script>\n"
        "</body>\n"
        "</html>\n",
        encoding="utf-8",
    )
    return app_dir


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".svg": "image/svg+xml",
    }

    def log_message(self, format: str, *args: Any) -> None:
        return


class TestP0Etapa2LocalReverseAndCDP(unittest.TestCase):
    # =========================================================================
    # 5.1 INTENÇÃO (INSPEÇÃO vs RECONSTRUÇÃO vs AMBÍGUO) + FIXTURE JS REAL
    # =========================================================================
    def test_1_local_intent_separation_and_js_fixture_pipeline(self):
        tmp_dir = Path(tempfile.mkdtemp(prefix="pytest_p0_etapa2_js_"))
        try:
            fixture_dir = _create_multiroute_js_fixture(tmp_dir)

            # 1. Inspeção de caminho local -> INSPECT_LOCAL (NUNCA aciona SwarmSiteBuilder)
            d_inspect = IntentRouter.classify(f'inspecionar "{fixture_dir}"')
            self.assertEqual(d_inspect.intent, IntentType.INSPECT_LOCAL)
            self.assertFalse(d_inspect.open_browser_allowed)
            self.assertFalse(d_inspect.metadata.get("triggers_builder"))
            self.assertEqual(d_inspect.metadata.get("route_decision"), "rea_local_inspection")
            self.assertTrue(d_inspect.execution_id.startswith("exec_"))

            # 2. Reconstrução explícita de caminho local -> CLONE_REVERSE (triggers_builder=True)
            d_recon = IntentRouter.classify(f'reconstruir "{fixture_dir}"')
            self.assertEqual(d_recon.intent, IntentType.CLONE_REVERSE)
            self.assertFalse(d_recon.open_browser_allowed)
            self.assertTrue(d_recon.metadata.get("triggers_builder"))
            self.assertEqual(d_recon.metadata.get("route_decision"), "local_reconstruction_pipeline")

            d_clone = IntentRouter.classify(f'clonar "{fixture_dir}"')
            self.assertEqual(d_clone.intent, IntentType.CLONE_REVERSE)
            self.assertTrue(d_clone.metadata.get("triggers_builder"))

            # 3. Caso ambíguo -> escolhe ação segura (INSPECT_LOCAL, triggers_builder=False, ambiguous=True)
            d_ambig = IntentRouter.classify(f'engenharia reversa em "{fixture_dir}"')
            self.assertEqual(d_ambig.intent, IntentType.INSPECT_LOCAL)
            self.assertFalse(d_ambig.metadata.get("triggers_builder"))
            self.assertTrue(d_ambig.metadata.get("ambiguous"))
            self.assertTrue(d_ambig.metadata.get("clarification_hint"))

            # 4. Inspeção via execute_rea_request_async NÃO chama SwarmSiteBuilder
            class _FakePlanningRouter(ModelRouter):
                def __init__(self):
                    super().__init__(
                        catalog=[
                            ModelSpec(
                                provider="gemini",
                                model_id="gemini-2.5-flash",
                                capabilities=["planning", "reasoning"],
                                tiers=["planning"],
                                priority=1,
                            )
                        ],
                        probe_ollama=False,
                    )
                    self.called_tiers: List[str] = []
                    self.called_models: List[str] = []

                async def _call_provider(self, spec, messages, prompt, system_prompt, max_tokens, temperature):
                    self.called_models.append(spec.model_id)
                    return True, "Diagnóstico técnico REA: 4 rotas identificadas com tokens CSS reais.", False, spec.model_id, {"http_status": 200}

            probe_router = _FakePlanningRouter()
            with patch("server.core.swarm_site_builder.SwarmSiteBuilder.build_modular_transactional_app_async") as mock_builder:
                spoken, cards = asyncio.run(
                    ReaReverseEngineeringEngine.execute_rea_request_async(
                        f'analisar "{fixture_dir}"',
                        model_router=probe_router,
                        execution_id=d_inspect.execution_id,
                    )
                )
                mock_builder.assert_not_called()

            self.assertTrue(spoken)
            self.assertEqual(len(cards), 1)
            meta = cards[0].get("metadata") or {}
            self.assertEqual(meta.get("execution_id"), d_inspect.execution_id)
            self.assertFalse(meta.get("triggers_builder"))
            self.assertIs(meta.get("silent_truncation"), False)
            self.assertEqual(meta.get("llm_audit", {}).get("requested_tier"), "planning")
            self.assertEqual(meta.get("llm_audit", {}).get("resolved_model"), "gemini-2.5-flash")
            self.assertFalse(meta.get("llm_audit", {}).get("flash_lite_used"))

            # 5. Executa ReversePipelineEngine real na fixture JS multi-rota e valida ReverseIR, JSON, SHA-256 e silent_truncation=False
            dossier = ReversePipelineEngine.execute_reverse_analysis(
                user_prompt=f'reconstruir "{fixture_dir}"',
                clean_entity="PulseOps",
                slug="pulse_ops_fixture",
                domain="general_web",
            )
            self.assertEqual(dossier["input_classification"]["input_kind"], "local_artifact")
            ir = dossier["reverse_ir"]
            parsed_ir = json.loads(json.dumps(ir, ensure_ascii=False))
            self.assertEqual(parsed_ir["schema_version"], "1.0.0")
            self.assertIs(parsed_ir["evidence_integrity"]["silent_truncation"], False)
            self.assertIs(parsed_ir["budget_report"]["silent_truncation"], False)

            expected_sha = ReversePipelineEngine.compute_reverse_ir_sha256(parsed_ir)
            self.assertEqual(parsed_ir["evidence_integrity"]["content_sha256"], expected_sha)

            route_ids = {r["id"] for r in parsed_ir["routes_graph"]}
            for req_route in ("dashboard", "deployments", "telemetry", "settings"):
                self.assertIn(req_route, route_ids)

            tokens = parsed_ir["design_tokens"]
            self.assertEqual(tokens["theme_color"], "#0F766E")
            self.assertEqual(tokens["computed_bg"], "#081018")
            self.assertIn("--primary", tokens.get("css_variables", {}))

            # Valida projeção íntegra sem reports_preview[:2800]
            rea_src = (SERVER_DIR / "rea_bridge.py").read_text(encoding="utf-8")
            self.assertNotIn("[:2800]", rea_src)
            proj = ReaReverseEngineeringEngine.project_structured_evidence(
                {"a": {"k1": "v" * 200, "k2": "w" * 200}, "b": [{"item": i, "txt": "x" * 120} for i in range(10)]},
                max_chars=500,
            )
            self.assertIs(proj["silent_truncation"], False)
            self.assertIsInstance(json.loads(proj["projection_json"]), dict)
            self.assertGreater(proj["omitted_items"], 0)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    # =========================================================================
    # 5.2 JADX / GHIDRA — DETECÇÃO, INCOMPATIBILIDADE E DECISÃO DE ENCADEAMENTO
    # =========================================================================
    def test_2_jadx_and_ghidra_detection_missing_incompatible_and_present(self):
        tmp_dir = Path(tempfile.mkdtemp(prefix="pytest_p0_etapa2_tools_"))
        try:
            # Caso A: Ferramentas ausentes -> detected=False, installed=False, usable=False -> SKIPPED com skipped_reason
            env_absent = discover_rea_environment(env_override={"PATH": ""}, allow_fallback_scan=False)
            self.assertFalse(env_absent["ghidra"]["detected"])
            self.assertFalse(env_absent["ghidra"]["installed"])
            self.assertFalse(env_absent["ghidra"]["usable"])
            self.assertFalse(env_absent["jadx"]["detected"])
            self.assertFalse(env_absent["jadx"]["installed"])
            self.assertFalse(env_absent["jadx"]["usable"])
            self.assertNotIn("GHIDRA_INSTALL_DIR", env_absent["subprocess_env"])
            self.assertNotIn("REA_JADX_MCP_JAR", env_absent["subprocess_env"])

            fake_apk = tmp_dir / "sample_dummy.apk"
            fake_apk.write_bytes(b"PK\x03\x04dummy")
            fake_exe = tmp_dir / "sample_dummy.exe"
            fake_exe.write_bytes(b"MZdummy")

            with patch.object(ReaReverseEngineeringEngine, "run_cli", return_value={"ok": False, "exit_code": 1, "error": "dummy"}):
                apk_res = ReaReverseEngineeringEngine.inspect_target(
                    str(fake_apk), env_override={"PATH": ""}, allow_fallback_scan=False
                )
                jadx_stages = [s for s in apk_res["stages"] if s["tool"] == "jadx"]
                self.assertEqual(len(jadx_stages), 1)
                self.assertEqual(jadx_stages[0]["status"], "SKIPPED")
                self.assertTrue(jadx_stages[0]["skipped_reason"])

                exe_res = ReaReverseEngineeringEngine.inspect_target(
                    str(fake_exe), env_override={"PATH": ""}, allow_fallback_scan=False
                )
                gh_stages = [s for s in exe_res["stages"] if s["tool"] == "ghidra"]
                self.assertEqual(len(gh_stages), 1)
                self.assertEqual(gh_stages[0]["status"], "SKIPPED")
                self.assertTrue(gh_stages[0]["skipped_reason"])

            # Caso B: Ferramentas presentes mas incompatíveis (Ghidra 11.0 antigo + JAR corrompido)
            bad_gh = tmp_dir / "ghidra_old"
            (bad_gh / "Ghidra").mkdir(parents=True)
            (bad_gh / "support").mkdir(parents=True)
            (bad_gh / "Ghidra" / "application.properties").write_text("application.version=11.0.1\n", encoding="utf-8")
            (bad_gh / "support" / ("analyzeHeadless.bat" if os.name == "nt" else "analyzeHeadless")).write_text("echo ok", encoding="utf-8")
            bad_jar = tmp_dir / "jadx-headless-mcp-0.5.0-all.jar"
            bad_jar.write_bytes(b"NOT_A_VALID_ZIP_JAR")

            env_incompat = discover_rea_environment(
                env_override={
                    "PATH": "",
                    "GHIDRA_INSTALL_DIR": str(bad_gh),
                    "REA_JADX_MCP_JAR": str(bad_jar),
                },
                allow_fallback_scan=False,
            )
            self.assertTrue(env_incompat["ghidra"]["detected"])
            self.assertTrue(env_incompat["ghidra"]["installed"])
            self.assertFalse(env_incompat["ghidra"]["usable"])
            self.assertIn("incompatible", env_incompat["ghidra"]["reason"] or "")

            self.assertTrue(env_incompat["jadx"]["detected"])
            self.assertTrue(env_incompat["jadx"]["installed"])
            self.assertFalse(env_incompat["jadx"]["usable"])
            self.assertIn("invalid", env_incompat["jadx"]["reason"] or "")

            # Caso C: Ambiente real da estação (verifica estado real sem inventar)
            env_real = discover_rea_environment()
            self.assertIn("detected", env_real["jdk"])
            self.assertIn("installed", env_real["jdk"])
            self.assertIn("usable", env_real["jdk"])
            self.assertIn("version", env_real["jdk"])
            # Allowlist não pode vazar segredos (.env keys) para subprocessos REA
            for forbidden_secret_key in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "FIGMA_API_KEY"):
                self.assertNotIn(forbidden_secret_key, env_real["subprocess_env"])
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    # =========================================================================
    # 5.3 ZERO FLASH-LITE EM TODAS AS CHAMADAS REA + BLOQUEIO CENTRAL MODELROUTER
    # =========================================================================
    def test_3_zero_flash_lite_in_rea_and_central_model_router_blocking(self):
        # 1. Bloqueio central para capability/tier rea_analysis e planning
        self.assertEqual(ModelRouter.normalize_tier("rea_analysis"), RoutingTier.PLANNING.value)
        self.assertFalse(ModelRouter.validate_model_for_tier("rea_analysis", "gemini-flash-lite-latest"))
        self.assertFalse(ModelRouter.validate_model_for_tier("planning", "gemini-2.5-flash-lite"))
        with self.assertRaises(FlashLitePolicyViolationError):
            ModelRouter.validate_model_for_tier("rea_analysis", "gemini-flash-lite-latest", raise_on_violation=True)

        # 2. Teste negativo: se provedor devolver flash-lite no fallback/resolução -> bloqueado!
        class _SneakyFlashLiteRouter(ModelRouter):
            async def _call_provider(self, spec, messages, prompt, system_prompt, max_tokens, temperature):
                if spec.model_id == "openrouter/free":
                    return True, "sneaky", False, "google/gemini-flash-lite-latest", {"http_status": 200}
                return True, "Análise técnica legítima sem flash-lite.", False, "gemini-2.5-flash", {"http_status": 200}

        sneaky_router = _SneakyFlashLiteRouter(
            catalog=[
                ModelSpec(provider="openrouter", model_id="openrouter/free", priority=1, tiers=["planning"]),
                ModelSpec(provider="gemini", model_id="gemini-2.5-flash", priority=2, tiers=["planning"]),
            ],
            probe_ollama=False,
        )
        res_ok = asyncio.run(
            ReaReverseEngineeringEngine._summarize_rea_via_model_router(
                ai_prompt="Analise o bundle",
                model_router=sneaky_router,
                execution_id="exec_test_neg1",
            )
        )
        self.assertEqual(res_ok["status"], "PASS")
        self.assertEqual(res_ok["requested_tier"], "planning")
        self.assertEqual(res_ok["resolved_model"], "gemini-2.5-flash")
        self.assertFalse(ModelRouter.is_flash_lite_model(res_ok["resolved_model"]))
        self.assertTrue(any(a.get("status") == "blocked_resolved_flash_lite" for a in res_ok["attempts"]))

        # 3. Teste negativo: se SOMENTE flash-lite estiver disponível -> BLOCKED (zero downgrade silencioso!)
        only_lite_router = ModelRouter(
            catalog=[
                ModelSpec(
                    provider="gemini",
                    model_id="gemini-flash-lite-latest",
                    capabilities=["planning", "rea_analysis", "fast_routing"],
                    tiers=["planning", "fast_routing"],
                )
            ],
            probe_ollama=False,
        )
        res_blocked = asyncio.run(
            ReaReverseEngineeringEngine._summarize_rea_via_model_router(
                ai_prompt="Analise o bundle",
                model_router=only_lite_router,
                execution_id="exec_test_neg2",
            )
        )
        self.assertEqual(res_blocked["status"], "BLOCKED")
        self.assertFalse(res_blocked["flash_lite_used"])
        self.assertEqual(res_blocked["provider"], "none")
        self.assertIn("flash-lite", (res_blocked["error"] or "").lower())

    # =========================================================================
    # 5.4 DOCTOR HTTP REAL (127.0.0.1:8080) + ALINHAMENTO REA 7.0.0 + CDP 2 FASES
    # =========================================================================
    def test_4_doctor_http_real_alignment_and_two_phase_cdp(self):
        # 1. Alinhamento de versão REA 7.0.0 (declarada == lockfile == local == global == efetiva)
        rea_inst = resolve_rea_installation(PROJECT_ROOT)
        self.assertTrue(rea_inst["usable"])
        self.assertEqual(rea_inst["version"], "7.0.0")
        self.assertEqual(rea_inst["declared_version"], "7.0.0")
        self.assertEqual(rea_inst["lockfile_version"], "7.0.0")
        self.assertEqual(rea_inst["local_version"], "7.0.0")
        self.assertTrue(rea_inst["aligned"])

        # 2. Servidor HTTP controlado em 127.0.0.1:8080 (ou porta efêmera apenas se 8080 já estiver em uso externo)
        target_port = 8080 if not _is_port_open("127.0.0.1", 8080) else _find_free_port()
        env = os.environ.copy()
        env["HOST"] = "127.0.0.1"
        env["PORT"] = str(target_port)
        srv_proc = subprocess.Popen(
            ["node", str(SERVER_DIR / "server.js")],
            cwd=str(PROJECT_ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            base = f"http://127.0.0.1:{target_port}"
            deadline = time.time() + 15.0
            ready = False
            while time.time() < deadline:
                try:
                    st_h, _ = _http_get_json(f"{base}/health", timeout=2.0)
                    if st_h == 200:
                        ready = True
                        break
                except Exception:
                    time.sleep(0.25)
            self.assertTrue(ready, f"Servidor controlado em {base} não respondeu /health")

            st_doc, body_doc = _http_get_json(f"{base}/api/rea/doctor", timeout=35.0)
            self.assertEqual(st_doc, 200)
            self.assertEqual(body_doc.get("rea", {}).get("version"), "7.0.0")
            self.assertTrue(body_doc.get("rea", {}).get("aligned"))

            engines = body_doc.get("engines") or {}
            for eng_name in ("jdk", "ghidra", "jadx"):
                self.assertIn(eng_name, engines)
                for field_name in ("detected", "installed", "usable", "version"):
                    self.assertIn(field_name, engines[eng_name])

            allow_keys = body_doc.get("allowlisted_env_keys") or []
            for secret_key in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "FIGMA_API_KEY"):
                self.assertNotIn(secret_key, allow_keys)
        finally:
            if srv_proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(srv_proc.pid), "/T", "/F"], capture_output=True, timeout=5)

        # 3. Filtro first-party + exclusões rastreáveis do CDP
        sel = ReversePipelineEngine._select_primary_web_bundles(
            target_url="https://open.spotify.com/",
            observed_scripts=[
                "https://open.spotifycdn.com/cdn/build/web-player/web-player.main.js",
                "https://open.spotifycdn.com/cdn/build/web-player/vendor.chunk.js",
                "https://www.googletagmanager.com/gtm.js?id=GTM-123",
                "https://cdn.doubleclick.net/ads.js",
                "https://random-thirdparty.example/widget.js",
            ],
            max_scripts=4,
            max_origins=2,
        )
        self.assertEqual(len(sel["selected_scripts"]), 2)
        self.assertEqual(len(sel["omitted_items"]), 3)
        self.assertTrue(any(o["reason"] == "third_party_analytics_or_tracker" for o in sel["omitted_items"]))
        self.assertTrue(any(o["reason"] == "third_party_origin" for o in sel["omitted_items"]))

        # 4. Captura CDP REAL em duas fases sobre SPA local controlada (determinística, sem dependência de WAF)
        tmp_spa = Path(tempfile.mkdtemp(prefix="pytest_p0_etapa2_cdp_"))
        httpd = None
        try:
            spa_dir = _create_multiroute_js_fixture(tmp_spa)
            handler = functools.partial(_QuietHandler, directory=str(spa_dir))
            httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
            spa_port = httpd.server_address[1]
            t_srv = threading.Thread(target=httpd.serve_forever, daemon=True)
            t_srv.start()

            cap = ReversePipelineEngine._run_playwright_dom_capture(
                url=f"http://127.0.0.1:{spa_port}/",
                timeout_ms=15000,
                slug="pytest_local_spa_cdp",
                run_rea_cdp=True,
            )
            rea_web = cap.get("rea_web_disassembly") or {}
            for req_field in (
                "status",
                "rea_web_disassembly_ok",
                "scripts_observed",
                "scripts_selected",
                "scripts_analyzed",
                "routes_found",
                "duration_ms",
                "timeout_hit",
                "error",
                "omitted_items",
            ):
                self.assertIn(req_field, rea_web, f"Campo obrigatório ausente em rea_web: {req_field}")

            self.assertEqual(rea_web["status"], "PASS", f"CDP local falhou: {rea_web}")
            self.assertTrue(rea_web["rea_web_disassembly_ok"])
            self.assertGreater(rea_web["scripts_analyzed"], 0)
            self.assertTrue(rea_web.get("evidence_bundle_path") and os.path.exists(rea_web["evidence_bundle_path"]))
            self.assertFalse(rea_web["timeout_hit"])
        finally:
            if httpd is not None:
                httpd.shutdown()
                httpd.server_close()
            shutil.rmtree(tmp_spa, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
