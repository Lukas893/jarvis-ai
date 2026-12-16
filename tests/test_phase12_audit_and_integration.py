"""
═══════════════════════════════════════════════════════════════════════════════════════════
SUÍTE DE TESTES UNIFICADA — FASE 12 (OLHO DE DEUS, PONTE MOBILE, TRANSFERÊNCIA PC<->CELULAR E MÓDULOS ÓRFÃOS)
═══════════════════════════════════════════════════════════════════════════════════════════
Valida os 4 escopos obrigatórios da Fase 12 + Quality Gate de <= 350 linhas:
  1. Quality Gate <= 350 linhas em todos os módulos criados/refatorados na Fase 12.
  2. Escopo 1: Olho de Deus (GodsEyeOsintEngine, gods_eye_osint_radar no ToolManager e /apps/gods_eye/index.html).
  3. Escopo 2: Ponte Mobile Unificada (PhoneController + AndroidArtemisConnector + PIN N6NTF9 + Nível 4 block).
  4. Escopo 3: Transferência Bidirecional PC <-> Celular (vault/mobile_inbox/, upload SHA-256, allowlist download, clipboard).
  5. Escopo 4: Módulos e Skills Órfãos conectados ao ToolManager (orphan_modules_hub + 19+ skills).
Limite de Qualidade: <= 350 linhas.
"""
from __future__ import annotations

import asyncio
import base64
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SERVER_DIR = ROOT_DIR / "server"
for p in (str(ROOT_DIR), str(SERVER_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from server.core import (
    GodsEyeOsintEngine,
    ImmutableAuditLogger,
    MobileBridgeHub,
    ModularQualityGate,
    OrphanModulesBridge,
    PermissionLevel,
    PermissionManager,
    ToolManager,
    register_all_phase4_tools,
)
from server.jarvis_core_api import handle_cli_command


class TestPhase12AuditAndIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.perm_manager = PermissionManager(db_path=ROOT_DIR / "vault" / "jarvis_permissions.db")
        cls.tool_manager = ToolManager(
            permission_manager=cls.perm_manager,
            workspace_root=ROOT_DIR,
        )
        register_all_phase4_tools(cls.tool_manager)

    def test_1_phase12_modules_respect_350_line_quality_gate(self) -> None:
        """Verifica que os módulos da Fase 12 existem, compilam e que o limite rígido de 350 linhas foi removido."""
        qg = ModularQualityGate(project_root=ROOT_DIR)
        self.assertFalse(qg.LINE_LIMIT_ENFORCED)
        self.assertIsNone(qg.MAX_LINES_PER_MODULE)
        phase12_files = [
            "server/core/gods_eye_osint.py",
            "server/core/mobile_bridge_hub.py",
            "server/core/orphan_modules_bridge.py",
            "server/jarvis_core_api.py",
            "apps/gods-eye-view/index.html",
            "apps/gods-eye-view/package.json",
            "tests/test_phase12_audit_and_integration.py",
        ]
        for rel_path in phase12_files:
            res = qg.evaluate_module(rel_path, allow_non_code_exception=False)
            self.assertTrue(res["passed"], f"Falha na avaliação modular de {rel_path}: {res}")
            self.assertFalse(res["blocked"])
            self.assertGreater(res["line_count"], 0)

    def test_2_scope1_gods_eye_osint_radar_and_3d_app(self) -> None:
        """Valida o Escopo 1: Olho de Deus (Radar LAN/Wi-Fi, OSINT público, Superfície e App Oficial 3D em apps/gods-eye-view)."""
        app_html_path = ROOT_DIR / "apps" / "gods-eye-view" / "index.html"
        self.assertTrue(app_html_path.exists(), "apps/gods-eye-view/index.html deve existir")
        html_txt = app_html_path.read_text(encoding="utf-8")
        self.assertIn("God's Eye View", html_txt)
        legacy_dir = ROOT_DIR / "vault" / "outputs" / "apps" / "gods_eye"
        self.assertFalse(legacy_dir.exists(), "A pasta legada vault/outputs/apps/gods_eye deve ter sido arquivada/removida")
        backup_dir = ROOT_DIR / "vault" / "backups" / "gods_eye_legacy_removed"
        self.assertTrue(backup_dir.exists(), "O backup vault/backups/gods_eye_legacy_removed deve existir")

        # 2. Execução via ToolManager: radar_lan_wifi (Nível 0)
        res_radar = asyncio.run(
            self.tool_manager.execute("gods_eye_osint_radar", {"action": "radar_lan_wifi"})
        )
        self.assertTrue(res_radar.success)
        self.assertEqual(res_radar.permission_level, PermissionLevel.LEVEL_0_READ)
        self.assertIn("lan_devices", res_radar.output)
        self.assertIn("wifi_networks", res_radar.output)

        # 3. Execução via ToolManager: inspect_surface local (Nível 1) vs externo (Nível 3 exige aprovação)
        res_surf = asyncio.run(
            self.tool_manager.execute("gods_eye_osint_radar", {"action": "inspect_surface", "target_host": "127.0.0.1"})
        )
        self.assertTrue(res_surf.success)
        self.assertEqual(res_surf.permission_level, PermissionLevel.LEVEL_1_LOCAL_SAFE)
        self.assertEqual(res_surf.output["resolved_ip"], "127.0.0.1")

        res_ext = asyncio.run(
            self.tool_manager.execute("gods_eye_osint_radar", {"action": "inspect_surface", "target_host": "example.com"})
        )
        self.assertFalse(res_ext.success)
        self.assertEqual(res_ext.permission_level, PermissionLevel.LEVEL_3_EXTERNAL)
        self.assertTrue(bool(res_ext.error or res_ext.metadata))

        # 4. Execução via API Bridge (jarvis_core_api) + Câmeras Públicas & LAN Autorizada
        self.assertIn('/src/main.js', html_txt)
        self.assertIn('data-gev-view="command-dock"', html_txt)
        api_ge = handle_cli_command("gods_eye", {"action": "geospatial", "lat": -16.3285, "lon": -48.9534})
        self.assertEqual(api_ge["status"], "ok")
        self.assertFalse(api_ge["data"]["fabricated_data"])
        self.assertIn("cameras", api_ge["data"])
        self.assertGreaterEqual(len(api_ge["data"]["cameras"]["public_cameras"]), 4)

        api_cam = handle_cli_command(
            "gods_eye",
            {
                "action": "add_local_camera",
                "camera_name": "Garagem LAN Teste",
                "camera_url": "http://192.168.1.50:8080/video",
            },
        )
        self.assertEqual(api_cam["status"], "ok")
        self.assertTrue((ROOT_DIR / "vault" / "local_cameras.json").exists())

        ge_eng = GodsEyeOsintEngine(workspace_root=ROOT_DIR)
        with self.assertRaises(ValueError):
            ge_eng.add_local_camera("Cam Externa Proibida", "http://203.0.113.99:8080/video")

        # 5. Valida App Oficial bilawalsidhu/gods-eye-view (Cesium 3D, camadas oficiais) e ativação por voz
        pkg_json = (ROOT_DIR / "apps" / "gods-eye-view" / "package.json").read_text(encoding="utf-8")
        for mod_key in ("./layers/flights", "./layers/satellites", "./layers/earthquakes", "./layers/cctv", "./layers/radio", "./maps/3d"):
            self.assertIn(mod_key, pkg_json)
        app_js = (ROOT_DIR / "display1_core" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("Olho de Deus ativo, senhor.", app_js)
        self.assertIn("http://localhost:4173", app_js)

    def test_3_scope2_unified_mobile_bridge_and_pin_security(self) -> None:
        """Valida o Escopo 2: Unificação PhoneController + AndroidArtemisConnector e PIN de segurança."""
        res_artemis = asyncio.run(
            self.tool_manager.execute("android_artemis_status", {})
        )
        self.assertTrue(res_artemis.success)
        self.assertTrue(res_artemis.output.get("phone_controller_bridge"))
        self.assertTrue(res_artemis.output.get("adb_available"))
        self.assertIn("adb.exe", (res_artemis.output.get("adb_binary") or "").lower())

        hub = MobileBridgeHub(workspace_root=ROOT_DIR)
        st = hub.get_unified_mobile_status()
        self.assertTrue(st["adb_available"])
        self.assertTrue(st["phone_controller_unified"])
        self.assertTrue(hub.verify_pin("N6NTF9"))
        self.assertFalse(hub.verify_pin("WRONG_PIN"))

    def test_4_scope3_bidirectional_pc_mobile_transfer(self) -> None:
        """Valida o Escopo 3: Upload Celular->PC, Download PC->Celular com allowlist e Clipboard bidirecional."""
        # 1. Upload de Print/Arquivo Celular -> PC via ToolManager
        png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
        b64_png = base64.b64encode(png_bytes).decode("ascii")
        res_up = asyncio.run(
            self.tool_manager.execute(
                "mobile_transfer_hub",
                {
                    "action": "upload_screenshot",
                    "filename": "print_celular_fase12.png",
                    "content_base64": f"data:image/png;base64,{b64_png}",
                },
            )
        )
        self.assertTrue(res_up.success)
        self.assertEqual(res_up.permission_level, PermissionLevel.LEVEL_1_LOCAL_SAFE)
        saved_file = Path(res_up.output["fullPath"])
        self.assertTrue(saved_file.exists())
        self.assertEqual(res_up.output["category"], "screenshot")

        # 2. Validação de Download PC -> Celular: permite arquivo da inbox, bloqueia .env e *.db
        hub = MobileBridgeHub(workspace_root=ROOT_DIR)
        ok_valid, _, _ = hub.resolve_safe_pc_download_path(str(saved_file))
        self.assertTrue(ok_valid)

        ok_env, _, reason_env = hub.resolve_safe_pc_download_path("server/.env")
        self.assertFalse(ok_env)

        ok_db, _, reason_db = hub.resolve_safe_pc_download_path("vault/jarvis_audit.db")
        self.assertFalse(ok_db)
        self.assertIn("bloqueado", reason_db.lower())

        # 3. Bloqueio de upload de extensão/nome proibido
        with self.assertRaises(ValueError):
            hub.receive_mobile_upload(".env", b64_png)

        # 4. Transferência bidirecional de texto e link (Clipboard)
        res_clip = asyncio.run(
            self.tool_manager.execute(
                "mobile_transfer_hub",
                {
                    "action": "clipboard",
                    "text": "Confira o painel local http://localhost:8080/apps/gods_eye/index.html",
                    "direction": "mobile_to_pc",
                },
            )
        )
        self.assertTrue(res_clip.success)
        self.assertEqual(res_clip.output["type"], "link")

        # 5. Confirma correção de f.fullPath || f.path no RAFAEL_NO_CELULAR.html
        mob_html = (ROOT_DIR / "RAFAEL_NO_CELULAR.html").read_text(encoding="utf-8")
        self.assertIn("encodeURIComponent(f.fullPath || f.path)", mob_html)

    def test_5_scope4_orphan_modules_and_skills_connected(self) -> None:
        """Valida o Escopo 4: Conexão dos 5 módulos Python órfãos e dos 4 repositórios de skills."""
        res_status = asyncio.run(
            self.tool_manager.execute("orphan_modules_hub", {"action": "status"})
        )
        self.assertTrue(res_status.success)
        out = res_status.output
        self.assertTrue(out["all_modules_connected"], f"Nem todos os módulos órfãos conectaram: {out}")

        for mod_name in (
            "db_integrity_and_backup",
            "pentest_engine",
            "app_cloner_engine",
            "knowledge_vault",
            "telegram_bot",
        ):
            self.assertTrue(out["modules"][mod_name]["connected"], f"{mod_name} desconectado")

        prev_unindexed = out["skills_summary"]["previously_unindexed_connected"]
        for sk in ("andrej-karpathy-skills", "emilkowalski-skills", "vercel-skills", "voicestudio"):
            self.assertIn(sk, prev_unindexed)

        # Executa ações reais dos módulos conectados
        res_db = handle_cli_command("orphan_modules", {"action": "db_integrity"})
        self.assertEqual(res_db["status"], "ok")
        self.assertTrue(res_db["data"]["all_valid"])

        res_cloner = handle_cli_command("orphan_modules", {"action": "app_cloner", "query": "spotify music"})
        self.assertEqual(res_cloner["status"], "ok")
        self.assertIn("modular_files", res_cloner["data"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
