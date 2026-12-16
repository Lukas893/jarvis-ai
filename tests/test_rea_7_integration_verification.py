"""
Suíte de Verificação Obrigatória — Integração REA 7.0.0 no Rafael OS (JARVIS).
Executa validações reais (sem mocks nas integrações externas) e registra duração e evidências:
  1. Inicialização e identificação da versão do REA (7.0.0)
  2. Captura de página Web real via Playwright + REA 7.0.0 CDP com evidências verificáveis
  3. Reverse Pipeline (saúde, classificação, artefato local, formatos nativos não suportados sem simulação)
  4. Chat/Voz assíncrono sem erro de event loop (`await execute_rea_request_async` e `execute_rea_request` em loop ativo)
  5. Inicialização e comunicação real com servidor MCP REA 7.0.0 via stdio JSON-RPC (catálogo + chamadas reais)
  6. Compatibilidade com ModelRouter, sanitização de segredos e `LINE_LIMIT_ENFORCED = False`
  7. Estados coerentes do HUD (`OFF`, `INITIALIZING`, `READY`, `DEGRADED`, `ERROR`) via servidor real + Playwright
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = PROJECT_ROOT / "server"
for p in (str(PROJECT_ROOT), str(SERVER_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from server.core.model_router import ModelRouter, sanitize_secrets
from server.core.quality_gates_and_superpowers import ModularQualityGate
from server.core.reverse_pipeline import ReversePipelineEngine
from server.rea_bridge import ReaReverseEngineeringEngine


def _http_json(url: str, method: str = "GET", payload: dict | None = None, timeout: float = 40.0) -> Tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_1_rea_init_and_version_700():
    """1. Inicialização e identificação da versão efetivamente instalada do REA (7.0.0)."""
    info = ReaReverseEngineeringEngine.get_installation_info()
    ver = ReaReverseEngineeringEngine.get_installed_version()
    assert info["installed"] is True, f"REA não instalado: {info}"
    assert ver == "7.0.0", f"Esperado REA 7.0.0, encontrado: {ver}"
    assert info["origin"] in ("global_npm", "local_server_rea", "local_node_modules")

    cli_ver = ReaReverseEngineeringEngine.run_cli(["--version"], timeout=15)
    assert cli_ver["ok"] is True
    assert "7.0.0" in cli_ver["raw_stdout"]

    doc = ReaReverseEngineeringEngine.run_doctor()
    assert doc["ok"] is True
    identity = (doc.get("data") or {}).get("identity") or {}
    assert identity.get("cli_package_version") == "7.0.0"
    assert (identity.get("skill") or {}).get("state") == "aligned"
    return {
        "version": ver,
        "origin": info["origin"],
        "script_path": info["script_path"],
        "cli_commands": ((identity.get("catalog") or {}).get("counts") or {}).get("cli_commands"),
        "mcp_tools": ((identity.get("catalog") or {}).get("counts") or {}).get("mcp_tools"),
    }


def test_2_real_web_capture_with_rea_cdp():
    """2. Captura de uma página Web real (com JS/rotas/API) com evidências reais em vault/outputs/rea_evidence/."""
    # Usa página Web pública real com JS + rotas + APIs observáveis (ou GitHub/Wikipedia/Spotify)
    target_url = "https://en.wikipedia.org/wiki/Reverse_engineering"
    dossier = ReversePipelineEngine.execute_reverse_analysis(
        user_prompt=f"Analisar {target_url}",
        clean_entity="Wikipedia Reverse Engineering",
        slug="test_rea7_web_real",
        domain="general_web",
    )
    cap = dossier.get("captured_from_reference") or {}
    assert cap.get("live_capture_succeeded") is True, f"Captura Web falhou: {dossier.get('limitations')}"
    assert cap.get("captured_title"), "Título DOM não capturado"
    assert cap.get("captured_routes_count", 0) > 0, "Nenhuma rota DOM/REA capturada"
    assert cap.get("rea_web_disassembly_ok") is True, f"REA Web CDP disassembly falhou: {dossier.get('raw_evidence', {}).get('rea_web')}"
    assert cap.get("rea_web_scripts_analyzed", 0) > 0, (
        f"REA analyze-web-bundle analisou 0 scripts! Métricas: {dossier.get('raw_evidence', {}).get('rea_web', {}).get('bundle_metrics')}"
    )

    ev_path = cap.get("rea_evidence_bundle_path")
    shot_path = cap.get("reference_screenshot")
    dossier_path = dossier.get("saved_dossier_path")
    assert ev_path and Path(ev_path).exists() and Path(ev_path).stat().st_size > 200
    assert shot_path and Path(shot_path).exists() and Path(shot_path).stat().st_size > 1000
    assert dossier_path and Path(dossier_path).exists()

    return {
        "url": target_url,
        "title": cap["captured_title"],
        "rea_scripts_observed": cap["rea_web_scripts_observed"],
        "rea_scripts_analyzed": cap["rea_web_scripts_analyzed"],
        "rea_routes_count": cap["rea_web_routes_count"],
        "rea_endpoints_count": cap["rea_web_endpoints_count"],
        "dom_routes_count": cap["captured_routes_count"],
        "js_bundles_count": cap["captured_js_bundles_count"],
        "evidence_bundle": ev_path,
        "screenshot": shot_path,
        "dossier": dossier_path,
        "what_captured": cap.get("what_captured"),
        "what_not_captured": cap.get("what_not_captured"),
    }


def test_3_reverse_pipeline_and_native_formats():
    """3. Reverse Pipeline: saúde com REA 7.0.0 + MCP, inspeção local real e sinalização honesta de formatos nativos ausentes."""
    health = ReversePipelineEngine.check_tools_health(include_mcp=True)
    assert health["status"] == "READY", f"Esperado READY, obtido {health['status']}: {health.get('diagnostics')}"
    assert health["tools"]["rea"]["ready"] is True
    assert health["tools"]["rea"]["version"] == "7.0.0"
    assert health["tools"]["rea_mcp"]["ready"] is True
    assert health["tools"]["rea_mcp"]["tools_observed"] >= 270
    assert health["tools"]["playwright"]["ready"] is True

    # Inspeção local real de aplicação JS do próprio projeto
    local_res = ReaReverseEngineeringEngine.inspect_target(str(PROJECT_ROOT / "display1_core"))
    assert local_res["ok"] is True
    assert "analyze-javascript-application" in local_res["workflows_executed"]
    assert local_res.get("saved_evidence_path") and Path(local_res["saved_evidence_path"]).exists()

    # Valida motores nativos (Ghidra 12.2 + JADX 0.8.0): verifica se prontos ou sinalização honesta sem simulação
    ghidra_ready = bool(health["tools"]["native_ghidra"]["ready"])
    jadx_ready = bool(health["tools"]["native_jadx"]["ready"])
    if not jadx_ready:
        with tempfile.NamedTemporaryFile(suffix=".apk", delete=False) as tf:
            tf.write(b"PK\x03\x04dummy-apk-header")
            dummy_apk = tf.name
        try:
            apk_res = ReaReverseEngineeringEngine.inspect_target(dummy_apk)
            assert apk_res.get("native_decompilation_supported") is False
            assert apk_res.get("native_engine_required") == "jadx"
            assert any("JADX" in lim and "simulada" in lim for lim in (apk_res.get("limitations") or []))
        finally:
            try:
                os.unlink(dummy_apk)
            except OSError:
                pass
    else:
        doc_native = ReaReverseEngineeringEngine.run_cli(
            ["doctor", "--provider", "ghidra", "--provider", "jadx", "--json"], timeout=30
        )
        assert doc_native["ok"] is True
        assert (doc_native.get("data") or {}).get("healthy") is True

    return {
        "health_status": health["status"],
        "diagnostics": health["diagnostics"],
        "local_evidence": local_res.get("saved_evidence_path"),
        "ghidra_ready": ghidra_ready,
        "jadx_ready": jadx_ready,
    }


def test_4_async_chat_voice_no_event_loop_error():
    """4. Chat/Voz dentro de um event loop asyncio ativo sem RuntimeError de asyncio.run()."""

    async def _run_inside_active_loop():
        # A. Chamada nativa async (caminho usado pelo cerebro.py atualizado)
        spoken_doc, cards_doc = await ReaReverseEngineeringEngine.execute_rea_request_async("rea doctor")
        assert "7.0.0" in spoken_doc
        assert cards_doc and "REA" in cards_doc[0]["badge"]

        # B. Chamada síncrona legada dentro de um loop ativo (prova que _run_coro_safe não quebra)
        spoken_sync, cards_sync = ReaReverseEngineeringEngine.execute_rea_request("rea doctor")
        assert "7.0.0" in spoken_sync
        assert cards_sync and len(cards_sync) >= 1

        # C. Chamada async com alvo local + llm_caller assíncrono (como call_best_llm do cerebro.py)
        async def _fake_async_llm(prompt: str):
            return ("Resumo técnico assíncrono validado sem erro de event loop.", "unit_test")

        spoken_local, cards_local = await ReaReverseEngineeringEngine.execute_rea_request_async(
            "rea inspecionar display2_entity", llm_caller=_fake_async_llm
        )
        assert "Resumo técnico assíncrono" in spoken_local
        assert cards_local and cards_local[0]["badge"] == "🔬 REA // EVIDENCE BUNDLE"
        return {
            "async_doctor_ok": True,
            "sync_inside_running_loop_ok": True,
            "async_local_with_coro_llm_ok": True,
        }

    return asyncio.run(_run_inside_active_loop())


def test_5_mcp_stdio_real_initialization_and_calls():
    """5. Inicialização e comunicação JSON-RPC real com o servidor MCP `rea@7.0.0` via stdio."""
    cmd = ReaReverseEngineeringEngine.get_rea_command() + ["mcp"]
    proc = subprocess.Popen(
        cmd,
        cwd=str(PROJECT_ROOT),
        env=ReaReverseEngineeringEngine._build_rea_env(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    def _rpc(msg_id: int | None, method: str, params: Dict[str, Any] | None = None) -> Dict[str, Any] | None:
        payload: Dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if msg_id is not None:
            payload["id"] = msg_id
        if params is not None:
            payload["params"] = params
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(json.dumps(payload) + "\n")
        proc.stdin.flush()
        if msg_id is None:
            return None
        deadline = time.time() + 30.0
        while time.time() < deadline:
            line = proc.stdout.readline()
            if not line:
                break
            line = line.strip()
            if not line.startswith("{"):
                continue
            obj = json.loads(line)
            if obj.get("id") == msg_id:
                return obj
        raise TimeoutError(f"Timeout aguardando resposta MCP para {method} (id={msg_id})")

    try:
        # 1. Initialize handshake
        init_resp = _rpc(
            1,
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "jarvis-rea7-verifier", "version": "1.0.0"},
            },
        )
        assert init_resp and "result" in init_resp, f"Initialize falhou: {init_resp}"
        srv_info = init_resp["result"].get("serverInfo") or {}
        assert srv_info.get("name") == "rea"
        assert srv_info.get("version") == "7.0.0"

        _rpc(None, "notifications/initialized", {})

        # 2. tools/list — catálogo anunciado
        tools_resp = _rpc(2, "tools/list", {})
        assert tools_resp and "result" in tools_resp
        tools_list = tools_resp["result"].get("tools") or []
        announced_count = len(tools_list)
        assert announced_count >= 270, f"Esperado >= 270 tools anunciadas na v7.0.0, obtido {announced_count}"

        # 3. Chamada real #1: binary_session (e auditoria exata de tools executáveis vs bloqueadas)
        bs_resp = _rpc(3, "tools/call", {"name": "binary_session", "arguments": {}})
        assert bs_resp and "result" in bs_resp and not bs_resp["result"].get("isError")
        bs_text = (bs_resp["result"].get("content") or [{}])[0].get("text") or "{}"
        bs_json = json.loads(bs_text)
        bs_inner = bs_json.get("result") or bs_json
        assert (bs_inner.get("server_identity") or {}).get("package", {}).get("version") == "7.0.0"

        groups = ((bs_inner.get("tool_availability") or {}).get("groups") or [])
        breakdown = {"available": 0, "target_required": 0, "unsupported_host": 0, "provider_missing_or_unavailable": 0}
        for g in groups:
            cnt = len(g.get("names") or [])
            if g.get("available"):
                breakdown["available"] += cnt
            else:
                r = str(g.get("reason") or "")
                if r == "target_required":
                    breakdown["target_required"] += cnt
                elif r == "unsupported_host":
                    breakdown["unsupported_host"] += cnt
                else:
                    breakdown["provider_missing_or_unavailable"] += cnt

        # 4. Chamada real #2: inspect_analysis_settings
        set_resp = _rpc(4, "tools/call", {"name": "inspect_analysis_settings", "arguments": {}})
        assert set_resp and "result" in set_resp and not set_resp["result"].get("isError")

        # 5. Chamada real #3: analyze_javascript_application em display2_entity (pequeno, rápido e real)
        js_resp = _rpc(
            5,
            "tools/call",
            {
                "name": "analyze_javascript_application",
                "arguments": {
                    "input_path": str(PROJECT_ROOT / "display2_entity"),
                    "detail": "summary",
                },
            },
        )
        assert js_resp and "result" in js_resp and not js_resp["result"].get("isError")

        return {
            "server_version": srv_info.get("version"),
            "protocol_version": init_resp["result"].get("protocolVersion"),
            "announced_tools": announced_count,
            "availability_breakdown": breakdown,
            "representative_calls_passed": [
                "binary_session",
                "inspect_analysis_settings",
                "analyze_javascript_application(display2_entity)",
            ],
        }
    finally:
        try:
            if proc.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=3)
                proc.terminate()
                proc.wait(timeout=3)
        except Exception:
            pass


def test_6_model_router_and_constraints():
    """6. Compatibilidade com ModelRouter, sanitização de segredos e preservação de LINE_LIMIT_ENFORCED = False."""
    assert ModularQualityGate.LINE_LIMIT_ENFORCED is False
    router = ModelRouter()
    assert router is not None
    # Valida sanitização de chaves
    redacted = sanitize_secrets("token=gsk_1234567890abcdef key=AIzaSyTestKey123456789012345")
    assert "gsk_1234567890abcdef" not in redacted
    assert "AIzaSyTestKey123456789012345" not in redacted
    return {
        "line_limit_enforced": ModularQualityGate.LINE_LIMIT_ENFORCED,
        "model_router_initialized": True,
        "secret_redaction_verified": True,
    }


def test_7_hud_states_and_server_endpoints():
    """7. Estados reais do HUD (`OFF`, `INITIALIZING`, `READY`, `DEGRADED`, `ERROR`) via servidor real + Playwright."""
    # Verifica se :8080 já está ativo; caso contrário sobe server/server.js isolado apenas para o teste
    started_local = False
    srv_proc = None
    try:
        try:
            _http_json("http://localhost:8080/health", timeout=3.0)
        except Exception:
            srv_proc = subprocess.Popen(
                ["node", str(SERVER_DIR / "server.js")],
                cwd=str(PROJECT_ROOT),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            started_local = True
            deadline = time.time() + 15.0
            while time.time() < deadline:
                try:
                    _http_json("http://localhost:8080/health", timeout=2.0)
                    break
                except Exception:
                    time.sleep(0.4)

        # Estado inicial deve ser OFF (ou após stop)
        st_stop, body_stop = _http_json("http://localhost:8080/api/modules/reverse/stop", method="POST", payload={})
        assert st_stop == 200 and body_stop.get("status") == "OFF"

        st_mod0, mod0 = _http_json("http://localhost:8080/api/modules/status")
        assert st_mod0 == 200 and mod0["modules"]["reverse"]["status"] == "OFF"
        assert mod0["modules"]["reverse"]["ready"] is False

        # Start -> valida REA 7.0.0 + MCP + Playwright -> READY
        st_start, body_start = _http_json("http://localhost:8080/api/modules/reverse/start", method="POST", payload={}, timeout=45.0)
        assert st_start == 200
        assert body_start["status"] == "READY", f"Esperado READY após start: {body_start}"
        assert body_start["reverse"]["ready"] is True
        assert body_start["reverse"]["mcp_healthy"] is True
        assert body_start["reverse"]["rea_version"] == "7.0.0"

        # GET /api/rea/doctor -> 7.0.0 aligned
        st_doc, body_doc = _http_json("http://localhost:8080/api/rea/doctor", timeout=30.0)
        assert st_doc == 200 and body_doc["ok"] is True and body_doc["healthy"] is True
        assert body_doc["doctor"]["identity"]["cli_package_version"] == "7.0.0"

        # Garante zero vazamento de credenciais do .env nas respostas
        for payload_txt in (json.dumps(body_start), json.dumps(body_doc)):
            assert "figd_" not in payload_txt
            assert "gsk_" not in payload_txt
            assert "AIza" not in payload_txt

        # Validação real no navegador com Playwright: testa todos os 5 estados visuais no HUD!
        from playwright.sync_api import sync_playwright

        hud_states_rendered: Dict[str, str] = {}
        console_errors = []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1440, "height": 900})
                page.on("pageerror", lambda e: console_errors.append(str(e)))
                page.goto("http://localhost:8080/display1", wait_until="domcontentloaded", timeout=15000)
                page.wait_for_timeout(1200)

                for state_name in ("OFF", "INITIALIZING", "READY", "DEGRADED", "ERROR"):
                    rendered = page.evaluate(
                        """(st) => {
                            window.applyModulesStatusPayload({
                                modules: {
                                    reverse: {
                                        status: st,
                                        ready: st === 'READY',
                                        active: false,
                                        diagnostics: 'Teste visual estado ' + st
                                    }
                                }
                            });
                            return document.getElementById('modBadgeReverse')?.textContent || '';
                        }""",
                        state_name,
                    )
                    assert rendered == state_name, f"HUD renderizou '{rendered}' para estado '{state_name}'"
                    hud_states_rendered[state_name] = rendered
            finally:
                browser.close()

        assert len(console_errors) == 0, f"Erros JS no HUD: {console_errors}"

        # Restaura estado OFF limpo ao final
        _http_json("http://localhost:8080/api/modules/reverse/stop", method="POST", payload={})

        return {
            "start_status": body_start["status"],
            "rea_version": body_start["reverse"]["rea_version"],
            "mcp_healthy": body_start["reverse"]["mcp_healthy"],
            "hud_states_verified": hud_states_rendered,
            "console_errors": len(console_errors),
        }
    finally:
        if started_local and srv_proc is not None and srv_proc.poll() is None:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(srv_proc.pid), "/T", "/F"], capture_output=True, timeout=5)
                srv_proc.terminate()
            except Exception:
                pass


if __name__ == "__main__":
    suite = [
        ("1_rea_init_and_version_700", test_1_rea_init_and_version_700),
        ("2_real_web_capture_with_rea_cdp", test_2_real_web_capture_with_rea_cdp),
        ("3_reverse_pipeline_and_native_formats", test_3_reverse_pipeline_and_native_formats),
        ("4_async_chat_voice_no_event_loop_error", test_4_async_chat_voice_no_event_loop_error),
        ("5_mcp_stdio_real_initialization_and_calls", test_5_mcp_stdio_real_initialization_and_calls),
        ("6_model_router_and_constraints", test_6_model_router_and_constraints),
        ("7_hud_states_and_server_endpoints", test_7_hud_states_and_server_endpoints),
    ]
    report = []
    failed = 0
    for name, fn in suite:
        t0 = time.perf_counter()
        try:
            res = fn()
            dur = round(time.perf_counter() - t0, 2)
            report.append({"test": name, "status": "PASS", "duration_s": dur, "evidence": res})
            print(f"[PASS] {name} ({dur}s)")
        except Exception as exc:
            dur = round(time.perf_counter() - t0, 2)
            failed += 1
            report.append({"test": name, "status": "FAIL", "duration_s": dur, "error": str(exc)})
            print(f"[FAIL] {name} ({dur}s): {exc}")
    print("\n---JSON-REPORT---")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(1 if failed else 0)
