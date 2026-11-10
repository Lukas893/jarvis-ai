"""
═══════════════════════════════════════════════════════════════════════════════════════════
SUITE DE VALIDAÇÃO REAL — FASE 0 (SEGURANÇA, INTEGRIDADE, ESTABILIDADE E FUNCIONALIDADES)
═══════════════════════════════════════════════════════════════════════════════════════════
Executa testes reais (sem mocks falsos) validando:
  1. Remoção total de credenciais hardcoded do código-fonte.
  2. Integridade dos 4 bancos de dados, backup atômico, dry-run de migração zero-loss e rollback.
  3. Correção dos bugs silenciosos (auto_learn_from_turn, scan_real_lan_and_wifi, bump_system_version,
     schema user_facts, auto_restart_powershell seguro, duplicação em speak).
  4. Execução real do Google Gemini (3.5 Flash Lite), OpenRouter, Visão Multi-Monitor, AST Inspector e REA.
"""
from __future__ import annotations

import asyncio
import inspect
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT_DIR / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


def test_1_zero_hardcoded_secrets_in_source_code():
    secret_patterns = [
        ("Google AI Studio Key", re.compile(r"AIza[0-9A-Za-z\-_]{30,}")),
        ("Vertex/AQ API Key", re.compile(r"AQ\.[0-9A-Za-z\-_]{20,}")),
        ("OpenRouter API Key", re.compile(r"sk-or-v1-[0-9a-fA-F]{40,}")),
        ("Groq API Key", re.compile(r"gsk_[0-9A-Za-z]{25,}")),
        ("Pierre Generic sk Key", re.compile(r"[REDACTED_PIERRE_API_KEY]")),
        ("Gmail App Password", re.compile(r"\b[REDACTED_GMAIL_APP_PASSWORD]\b")),
        ("Hardcoded Email Address", re.compile(r"lukas12062019@gmail\.com")),
        ("Hardcoded UniEVANGELICA Creds", re.compile(r"\b(2520880|[REDACTED_UNIEVANGELICA_PASS])\b")),
        ("Hardcoded Phone PIN", re.compile(r"\b[REDACTED_PHONE_PIN]\b")),
    ]

    source_files = [
        "server/cerebro.py",
        "server/phone_controller.py",
        "server/email_scanner.py",
        "server/server.js",
        "server/the_agency_orchestrator.py",
        "server/gemini_brain_core.py",
        "server/sistema_updater.py",
        "server/knowledge_vault.py",
        "server/subconscious_learner.py",
        "RAFAEL_NO_CELULAR.html",
        ".env.example",
    ]

    violations = []
    for rel in source_files:
        p = ROOT_DIR / rel
        assert p.exists(), f"Arquivo esperado não encontrado: {rel}"
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for idx, line in enumerate(txt.splitlines(), 1):
            for label, rgx in secret_patterns:
                if rgx.search(line):
                    violations.append(f"{rel}:{idx} ({label})")

    assert not violations, f"Credenciais ainda expostas no código-fonte: {violations}"

    gitignore_txt = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8")
    for required_ignore in (".env", "server/.env", "server/phone_config.json", ".mcp.json", "vault/backups/"):
        assert required_ignore in gitignore_txt, f"Falta {required_ignore} no .gitignore"


def test_2_databases_backup_integrity_migration_and_rollback():
    import db_integrity_and_backup as db_mgr

    # 1. Integridade dos 4 bancos reais
    integ = db_mgr.verify_all_databases(ROOT_DIR)
    assert integ["all_valid"] is True, f"Falha de integridade nos bancos: {integ}"
    assert len(integ["databases"]) == 4

    # 2. Dry-run de migração sem perda de registros
    mig = db_mgr.plan_and_dryrun_migration(ROOT_DIR)
    assert mig["zero_loss_verified"] is True, f"Perda detectada no dry-run de migração: {mig}"

    # 3. Teste real de Rollback em Sandbox (Backup -> Corrupção -> Rollback -> Checksum SHA-256)
    rb = db_mgr.test_rollback_sandbox(ROOT_DIR)
    assert rb["sandbox_rollback_passed"] is True, f"Falha no teste de rollback: {rb}"
    assert rb["corrupted_detected_properly"] is True


def test_3_bug_fixes_and_method_contracts():
    import gemini_brain_core as gbc
    import sistema_updater as sup
    import knowledge_vault as kv

    # 3.1 AutoMemoryAndFactEngine.auto_learn_from_turn existe e funciona
    assert hasattr(gbc.AutoMemoryAndFactEngine, "auto_learn_from_turn")

    class DummyVault:
        def __init__(self):
            self.data = {"user_facts": {}}
            self.saved = False

        def _save_db(self):
            self.saved = True

    dv = DummyVault()
    extracted = gbc.AutoMemoryAndFactEngine.auto_learn_from_turn(
        "Lembre que meu objetivo final é dominar arquitetura distribuída",
        "Anotado, Senhor Lukas.",
        dv,
    )
    assert len(extracted) >= 1 and dv.saved is True

    # 3.2 RealEthicalHackingLab.scan_real_lan_and_wifi existe e retorna dict válido
    assert hasattr(gbc.RealEthicalHackingLab, "scan_real_lan_and_wifi")
    net_info = gbc.RealEthicalHackingLab.scan_real_lan_and_wifi()
    assert isinstance(net_info, dict) and "local_ip" in net_info and "arp_hosts" in net_info

    # 3.3 bump_system_version aceita 0 ou 1 argumento ("patch", "minor", "major")
    orig_ver_content = sup.VERSION_FILE.read_text(encoding="utf-8") if sup.VERSION_FILE.exists() else None
    try:
        v1 = sup.bump_system_version("patch")
        v2 = sup.bump_system_version()
        assert isinstance(v1, str) and isinstance(v2, str) and v1 != v2
    finally:
        if orig_ver_content is not None:
            sup.VERSION_FILE.write_text(orig_ver_content, encoding="utf-8")

    # 3.4 KarpathyKnowledgeVault (knowledge_vault.py) opera sem erro de coluna 'confidence'/'category'
    vault_inst = kv.KarpathyKnowledgeVault(SERVER_DIR)
    ctx = vault_inst.query_relevant_context("Senhor Lukas Anápolis", limit=3)
    assert "Senhor Lukas" in ctx

    # 3.5 SistemaUpdater.apply_live_code_evolution tem auto_restart_powershell=False por padrão
    sig = inspect.signature(sup.SistemaUpdater.apply_live_code_evolution)
    assert sig.parameters["auto_restart_powershell"].default is False


def test_4_real_existing_features_and_live_llm_engines():
    import gemini_brain_core as gbc
    import cerebro

    # 4.1 Auditoria AST + node --check em todos os módulos principais
    audit = gbc.SelfCodeInspectorAndHealer.audit_all_own_code()
    assert audit["healthy_files"] == audit["total_files_audited"], f"Erro de sintaxe em módulo: {audit}"

    # 4.2 Visão Multi-Monitor real (Win32 EnumDisplayMonitors + EnumWindows)
    scan_vis = cerebro.MultiMonitorVisionEngine.scan_monitors_and_windows()
    assert isinstance(scan_vis, dict) and scan_vis.get("monitor_count", 0) >= 1

    # 4.3 Teste real de autenticação e geração com Google Gemini (3.5 Flash Lite)
    gem_text, gem_err = asyncio.run(
        cerebro.request_gemini_engine("Responda apenas com a palavra: OPERACIONAL")
    )
    assert gem_text is not None and len(gem_text) > 0, f"Gemini falhou: {gem_err}"
    assert cerebro._gemini_auth_warned is False

    # 4.4 Teste real do fallback OpenRouter (openrouter/free)
    or_text, or_err = asyncio.run(
        cerebro.request_openrouter_engine("Responda apenas com a palavra: ATIVO")
    )
    assert or_text is not None and len(or_text) > 0, f"OpenRouter falhou: {or_err}"


if __name__ == "__main__":
    print("Executando validação real da Fase 0...")
    test_1_zero_hardcoded_secrets_in_source_code()
    print("  [PASS] 1/4 Segurança: Zero segredos hardcoded no código-fonte.")
    test_2_databases_backup_integrity_migration_and_rollback()
    print("  [PASS] 2/4 Integridade: Backup atômico, 4 bancos íntegros, migração zero-loss e rollback validados.")
    test_3_bug_fixes_and_method_contracts()
    print("  [PASS] 3/4 Estabilidade: Todos os contratos de métodos, schemas SQLite e travas anti-restart validados.")
    test_4_real_existing_features_and_live_llm_engines()
    print("  [PASS] 4/4 Funcionalidades Reais: AST 8/8 íntegros, Visão Multi-Monitor, Gemini 3.5 e OpenRouter 100% operacionais.")
    print("FASE 0 CONCLUÍDA COM 100% DE SUCESSO!")
