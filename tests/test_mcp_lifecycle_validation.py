from __future__ import annotations

import json
import subprocess
import sys
import time
import unittest
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from server.core.mcp_lifecycle_validator import (
    FIGMA_REMOTE_MCP_URL,
    FigmaRestBridge,
    detect_exposed_secrets_in_text,
    sync_mcp_configs_idempotent,
    validate_figma_a_remote_mcp,
    validate_playwright_mcp_5_stages,
)


def _is_8080_up() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=1.5) as resp:
            return resp.status == 200
    except Exception:
        return False


class TestMcpLifecycleValidation(unittest.TestCase):
    def test_mcp_configs_idempotent_strict_figma_separation_and_zero_secrets(self) -> None:
        sync_mcp_configs_idempotent(PROJECT_ROOT)
        snap_before = (PROJECT_ROOT / "mcp.json").read_text(encoding="utf-8")
        sync_mcp_configs_idempotent(PROJECT_ROOT)
        snap_after = (PROJECT_ROOT / "mcp.json").read_text(encoding="utf-8")
        self.assertEqual(snap_before, snap_after, "Configuração MCP não foi idempotente")

        cfg = json.loads(snap_after)
        servers = cfg.get("mcpServers", {})
        self.assertIn("playwright", servers)
        self.assertIn("figma-remote", servers)
        self.assertEqual(servers["figma-remote"].get("url"), FIGMA_REMOTE_MCP_URL)
        self.assertNotIn("env", servers["figma-remote"], "Figma A remoto não pode misturar FIGMA_API_KEY")
        if sys.platform == "win32":
            self.assertNotIn("octopus", servers, "claude-octopus quebrado não deve estar ativo em mcp.json no Windows")

        # Zero exposição de credenciais/chaves em arquivos de configuração MCP
        for cfg_path in (
            PROJECT_ROOT / "mcp.json",
            PROJECT_ROOT / ".mcp.json",
            Path.home() / ".gemini" / "settings.json",
            Path.home() / ".gemini" / "config" / "mcp_config.json",
        ):
            if cfg_path.exists():
                raw = cfg_path.read_text(encoding="utf-8-sig")
                hits = detect_exposed_secrets_in_text(raw)
                self.assertEqual(hits, [], f"Segredo literal exposto em {cfg_path}: {hits}")

        # Confirma que .env e server/.env permanecem fora do Git
        tracked = subprocess.check_output(
            ["git", "ls-files", ".env", "server/.env"],
            cwd=str(PROJECT_ROOT),
            text=True,
        ).strip()
        self.assertEqual(tracked, "")

    def test_playwright_mcp_all_5_stages_real_navigation(self) -> None:
        server_proc = None
        if not _is_8080_up():
            server_proc = subprocess.Popen(
                ["node", "server/server.js"],
                cwd=str(PROJECT_ROOT),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            for _ in range(30):
                if _is_8080_up():
                    break
                time.sleep(0.25)

        try:
            self.assertTrue(_is_8080_up(), "Servidor local http://localhost:8080/health não subiu")
            res = validate_playwright_mcp_5_stages(
                project_root=PROJECT_ROOT,
                target_url="http://localhost:8080/health",
            )
            self.assertEqual(res["overall_status"], "PASS", f"Falha Playwright MCP: {res}")
            for stage_name in (
                "config_written",
                "server_started",
                "auth_status",
                "tools_discovered",
                "real_call_executed",
            ):
                self.assertTrue(
                    res["stages"][stage_name]["passed"],
                    f"Estágio {stage_name} falhou: {res['stages'][stage_name]}",
                )
            self.assertGreaterEqual(res["stages"]["tools_discovered"]["tools_count"], 10)
            self.assertIn("localhost:8080/health", res["stages"]["real_call_executed"]["output_preview"])
        finally:
            if server_proc is not None:
                server_proc.terminate()
                try:
                    server_proc.wait(timeout=3.0)
                except Exception:
                    server_proc.kill()

    def test_figma_a_remote_mcp_honest_oauth_status(self) -> None:
        res = validate_figma_a_remote_mcp(project_root=PROJECT_ROOT)
        self.assertTrue(res["stages"]["config_written"]["passed"])
        self.assertTrue(res["stages"]["config_written"]["decoupled_from_api_key"])
        self.assertIn(res["overall_status"], ("REQUER_OAUTH", "PASS", "BLOQUEADO_EXTERNO"))
        # Regra de ouro: se auth_status for REQUER_OAUTH, overall_status JAMAIS pode ser PASS/OK
        if res["stages"]["auth_status"]["status"] == "REQUER_OAUTH":
            self.assertEqual(res["overall_status"], "REQUER_OAUTH")
            self.assertNotEqual(res["overall_status"], "PASS")
            self.assertNotEqual(res["overall_status"], "OK")

    def test_figma_b_rest_local_decoupled_and_no_key_leak(self) -> None:
        bridge = FigmaRestBridge(project_root=PROJECT_ROOT)
        res = bridge.validate_read_only_me()
        self.assertEqual(res["env_source"], "server/.env")
        self.assertIn(res["status"], ("OK", "HTTP_401", "HTTP_403", "AUSENTE", "BLOQUEADO_EXTERNO"))
        # Garante zero vazamento de chave no relatório serializado
        serialized = json.dumps(res, ensure_ascii=False)
        self.assertEqual(detect_exposed_secrets_in_text(serialized), [])


if __name__ == "__main__":
    unittest.main()
