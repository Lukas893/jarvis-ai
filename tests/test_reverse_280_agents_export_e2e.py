"""
Suíte E2E Real (Sem Mocks) — Auditoria e Correção do Reverse + 281 Agentes + Exportação Multiplataforma (PC & Celular).
Valida as 4 Frentes Obrigatórias da Seção 3 do PDF `JARVIS_Correcao_Reverse_280Agentes_Exportacao_Gemini_CLI.pdf`.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import struct
import sys
import urllib.request
from pathlib import Path

try:
    import pytest
except ImportError:
    pytest = None

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = PROJECT_ROOT / "server"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from server.core.cloned_app_exporter import ClonedAppExporter
from server.core.legion_281_registry import Legion281Registry
from server.core.quality_gates_and_superpowers import ModularQualityGate
from server.the_agency_orchestrator import DIVISIONS_280_MATRIX, TheAgencyOrchestrator


def _http_json(url: str, method: str = "GET", payload: dict | None = None, timeout: float = 30.0) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_1_rea_doctor_and_mcp_v700_aligned():
    """Frente 1: Confirmar GET /api/rea/doctor retornando HTTP 200, healthy: true, exitCode: 0 e 6/6 clientes MCP aligned na v7.0.0+."""
    status, body = _http_json("http://localhost:8080/api/rea/doctor")
    assert status == 200
    assert body.get("ok") is True
    assert body.get("healthy") is True
    assert body.get("exitCode") == 0
    doc = body.get("doctor", {})
    assert doc.get("healthy") is True
    identity = doc.get("identity", {})
    ver_str = str(identity.get("cli_package_version") or "")
    assert tuple(int(x) for x in ver_str.split(".")[:3]) >= (7, 0, 0), f"Versão REA inesperada: {ver_str}"
    assert (identity.get("skill") or {}).get("state") == "aligned"

    regs = {r.get("client"): r.get("state") for r in identity.get("registrations", [])}
    expected_clients = {"antigravity", "claude_code", "claude_desktop", "copilot_cli", "gemini_cli", "vscode"}
    assert expected_clients.issubset(set(regs.keys()))
    for client in expected_clients:
        assert regs[client] == "aligned", f"Cliente MCP {client} não está aligned: {regs[client]}"


def test_2_legion_281_catalog_clean_and_matrix_synced():
    """Valida limpeza das 433 duplicatas na raiz de server/agency_agents/ e sincronização 100% de DIVISIONS_280_MATRIX."""
    ag_dir = SERVER_DIR / "agency_agents"
    root_mds = list(ag_dir.glob("*.md"))
    assert len(root_mds) == 0, f"Ainda existem arquivos .md duplicados na raiz de server/agency_agents/: {len(root_mds)}"

    reg = Legion281Registry(project_root=PROJECT_ROOT, memory_manager=None)
    summary = reg.get_audit_summary()
    assert summary["total_registered"] == 281
    assert summary["total_available"] == 281

    total_matrix_roles = sum(len(roles) for roles in DIVISIONS_280_MATRIX.values())
    assert total_matrix_roles == 281
    for div, roles in DIVISIONS_280_MATRIX.items():
        for slug in roles:
            md_file = ag_dir / div / f"{slug}.md"
            assert md_file.exists(), f"Caminho da matriz não existe em disco: {md_file}"


def test_3_real_clone_e2e_with_281_agents_staging_and_multiplatform_export():
    """
    Frentes 2 e 3:
      - Executa um clone real de ponta a ponta com a Legião 281 via LLM real (use_llm=True)
      - Comprova IDs dos agentes (A001-A281), bytes (> 0) de manifestos .md injetados e zero padding artificial
      - Comprova isolamento em Staging antes da aprovação
      - Testa POST /api/clones/<slug>/approve-export (HTTP 200) e valida em disco todos os artefatos PWA, PC e Mobile + QR Code
    """
    test_prompt = "Clonar aplicativo de Gestão Financeira e Cripto chamado NexusVault Pro"
    meta = TheAgencyOrchestrator.extract_clean_target_and_intent(test_prompt)
    slug = meta["slug"]

    staging_dir = PROJECT_ROOT / "vault" / "outputs" / "apps" / slug
    export_base_dir = ClonedAppExporter.get_export_base_dir()
    exported_dir = export_base_dir / slug

    # Limpa artefato anterior do mesmo slug de teste para garantir prova limpa de Staging vs Export
    if exported_dir.exists():
        shutil.rmtree(exported_dir)
    if staging_dir.exists():
        shutil.rmtree(staging_dir)

    spoken, cards = asyncio.run(
        TheAgencyOrchestrator.build_autonomous_site_game_or_clone(test_prompt)
    )
    assert spoken and len(cards) >= 2

    # 1. Verifica arquivos gerados em Staging e isolamento (NÃO pode existir em CLONED_APPS_EXPORT_DIR antes da aprovação!)
    assert (staging_dir / "index.html").exists()
    assert (staging_dir / "REVERSE_SWARM_EXECUTION_LOG.json").exists()
    assert (staging_dir / "STAGING_STATUS.json").exists()
    assert not exported_dir.exists(), "VIOLAÇÃO DE BLOQUEIO: O clone foi gravado em CLONED_APPS_EXPORT_DIR antes da aprovação explícita!"

    exec_log = json.loads((staging_dir / "REVERSE_SWARM_EXECUTION_LOG.json").read_text(encoding="utf-8"))
    assert exec_log["use_llm"] is True
    assert exec_log["static_template_used"] is False
    assert exec_log["fake_padding_used"] is False
    assert len(exec_log["executed_agent_ids"]) >= 4
    assert exec_log["total_manifest_bytes_injected"] > 5000
    assert exec_log["specialist_prompt_bytes_injected"] > 5000

    for ag_res in exec_log["agent_results"]:
        assert ag_res["agent_id"].startswith("A")
        assert ag_res["manifest_bytes_injected"] > 500
        assert ag_res["use_llm"] is True
        assert ag_res["llm_provider"] not in ("none", "deterministic", "")
        assert len(ag_res.get("artifact") or "") > 30

    html_content = (staging_dir / "index.html").read_text(encoding="utf-8", errors="ignore")
    assert "JarvisExtendedCatalog" not in html_content
    assert 'rel="manifest"' in html_content
    assert "apple-mobile-web-app-capable" in html_content
    assert "serviceWorker.register" in html_content

    # 2. Aprova e exporta via POST /api/clones/<slug>/approve-export
    http_code, exp_resp = _http_json(f"http://localhost:8080/api/clones/{slug}/approve-export", method="POST", payload={})
    assert http_code == 200
    assert exp_resp.get("ok") is True
    assert exp_resp.get("approved") is True
    assert Path(exp_resp["exported_dir"]) == exported_dir
    assert exported_dir.exists()

    # 3. Confirma todos os artefatos obrigatórios em <CLONED_APPS_EXPORT_DIR>\<slug>\
    expected_files = [
        exported_dir / "index.html",
        exported_dir / "manifest.webmanifest",
        exported_dir / "sw.js",
        exported_dir / "icons" / "icon-192.png",
        exported_dir / "icons" / "icon-512.png",
        exported_dir / "icons" / "app.ico",
        exported_dir / "pc" / "Instalar_no_PC.bat",
        exported_dir / "pc" / "electron" / "package.json",
        exported_dir / "pc" / "electron" / "main.js",
        exported_dir / "pc" / "electron" / "build-exe.bat",
        exported_dir / "mobile" / "capacitor.config.json",
        exported_dir / "mobile" / "package.json",
        exported_dir / "mobile" / "build-apk.bat",
    ]
    for ef in expected_files:
        assert ef.exists(), f"Artefato obrigatório ausente na exportação: {ef}"

    # 4. Valida cabeçalho binário PNG real e dimensões exatas (192x192 e 512x512) no chunk IHDR
    for dim, icon_p in [(192, exported_dir / "icons" / "icon-192.png"), (512, exported_dir / "icons" / "icon-512.png")]:
        raw_png = icon_p.read_bytes()
        assert raw_png[:8] == b"\x89PNG\r\n\x1a\n", f"Assinatura PNG inválida em {icon_p}"
        assert raw_png[12:16] == b"IHDR"
        w, h = struct.unpack(">II", raw_png[16:24])
        assert (w, h) == (dim, dim), f"Dimensões PNG incorretas em {icon_p}: {(w, h)} != {(dim, dim)}"
        assert b"IDAT" in raw_png and raw_png.endswith(b"IEND\xaeB`\x82")

    # 5. Valida QR Code e status aprovado em GET /api/clones_and_functions e no Cockpit /display1
    st_clones, clones_data = _http_json("http://localhost:8080/api/clones_and_functions")
    assert st_clones == 200
    matched = [it for it in clones_data.get("items", []) if it.get("slug") == slug]
    assert len(matched) == 1
    item = matched[0]
    assert item["approved"] is True
    assert f":8080/apps/{slug}/" in item["mobile_lan_url"]
    assert "create-qr-code" in item["qr_code_url"]


def test_4_security_no_secret_leak_and_line_limit_false():
    """Frente 4: Confirmar LINE_LIMIT_ENFORCED = False e zero vazamento de segredos do .env."""
    assert ModularQualityGate.LINE_LIMIT_ENFORCED is False

    # Carrega valores reais de segredos do server/.env (apenas em memória para garantir que NUNCA apareçam nas respostas HTTP)
    secret_values = []
    for env_file in (SERVER_DIR / ".env", PROJECT_ROOT / ".env"):
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    v = v.strip().strip('"').strip("'")
                    if any(s in k.upper() for s in ("KEY", "TOKEN", "PASS", "SECRET")) and len(v) > 8:
                        secret_values.append(v)

    for endpoint in ("http://localhost:8080/health", "http://localhost:8080/api/rea/doctor", "http://localhost:8080/api/clones_and_functions", "http://localhost:8080/display1"):
        with urllib.request.urlopen(endpoint, timeout=15) as r:
            body_txt = r.read().decode("utf-8", errors="ignore")
            for sv in secret_values:
                assert sv not in body_txt, f"Vazamento de segredo detectado em {endpoint}!"


if __name__ == "__main__":
    for fn in (
        test_1_rea_doctor_and_mcp_v700_aligned,
        test_2_legion_281_catalog_clean_and_matrix_synced,
        test_3_real_clone_e2e_with_281_agents_staging_and_multiplatform_export,
        test_4_security_no_secret_leak_and_line_limit_false,
    ):
        print(f"RUNNING {fn.__name__}...")
        fn()
        print(f"PASSED  {fn.__name__}!")
    print("\nALL 4 E2E VALIDATION FRONTS PASSED 100%!")
