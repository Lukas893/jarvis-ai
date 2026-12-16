from __future__ import annotations

import asyncio
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from server.core.model_router import ModelRouter, ModelSpec
from server.core.orphan_modules_bridge import OrphanModulesBridge
from server.core.playwright_qa_gate import PlaywrightBehavioralQAGate
from server.core.quality_gates_and_superpowers import ModularQualityGate
from server.core.swarm_site_builder import SwarmSiteBuilder


class TestSkillsDiscoveryAndIdempotency(unittest.TestCase):
    def test_cli_skills_discovered_without_duplicates(self) -> None:
        bridge = OrphanModulesBridge(workspace_root=PROJECT_ROOT)
        disc = bridge.discover_cli_skills()

        self.assertFalse(disc["has_duplicates"], f"Duplicatas encontradas: {disc['duplicates']}")
        self.assertFalse((PROJECT_ROOT / ".agents" / "skills").exists(), "Diretório duplicado .agents/skills não deve existir")

        required_skills = {
            "superpowers",
            "karpathy-guidelines",
            "i-have-adhd",
            "emil-design-eng",
            "impeccable",
            "design-taste-frontend",
        }
        discovered_set = set(disc["discoverable_names"])
        missing = required_skills - discovered_set
        self.assertEqual(missing, set(), f"Skills obrigatórias não descobertas: {missing}")

        # Garante que i-have-adhd não contém disable-model-invocation: true que bloquearia descoberta CLI
        adhd_text = (PROJECT_ROOT / ".agent" / "skills" / "i-have-adhd" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("disable-model-invocation: true", adhd_text)

    def test_instruction_files_have_idempotent_markers_and_preserve_invariants(self) -> None:
        self.assertFalse(ModularQualityGate.LINE_LIMIT_ENFORCED)

        for fname in ("GEMINI.md", "CLAUDE.md"):
            content = (PROJECT_ROOT / fname).read_text(encoding="utf-8")
            self.assertEqual(content.count("<!-- BEGIN:KARPATHY_SKILLS_V2 -->"), 1, f"Marcador duplicado/ausente em {fname}")
            self.assertEqual(content.count("<!-- END:KARPATHY_SKILLS_V2 -->"), 1, f"Marcador duplicado/ausente em {fname}")
            self.assertEqual(content.count("<!-- BEGIN:I_HAVE_ADHD_V2 -->"), 1, f"Marcador duplicado/ausente em {fname}")
            self.assertEqual(content.count("<!-- END:I_HAVE_ADHD_V2 -->"), 1, f"Marcador duplicado/ausente em {fname}")
            self.assertIn("ModularQualityGate.LINE_LIMIT_ENFORCED = False", content)

    def test_claude_octopus_native_consensus_review_and_default_off(self) -> None:
        catalog = [
            ModelSpec(provider="groq", model_id="qwen/qwen3.8-27b", tiers=["coding_heavy", "planning"], priority=1),
            ModelSpec(provider="gemini", model_id="gemini-2.5-flash", tiers=["coding_heavy", "planning"], priority=2),
            ModelSpec(provider="ollama", model_id="qwen2.5-coder:7b", tiers=["coding_heavy", "planning"], priority=3),
        ]
        router = ModelRouter(catalog=catalog, probe_ollama=False)

        # Desligado por padrão para preservar cotas
        res_default = asyncio.run(router.consensus_review("Revisar arquitetura"))
        self.assertFalse(res_default["enabled"])
        self.assertEqual(res_default["status"], "DISABLED_BY_DEFAULT")
        self.assertEqual(res_default["votes"], [])
        self.assertIn("INTEGRADO_NATIVO_ROUTER", res_default["claude_octopus_status"])

        # Ligado explicitamente com custom_runner determinístico nos 3 provedores
        async def _fake_runner(spec: ModelSpec, prompt: str, system_prompt: str) -> dict:
            return {"success": True, "text": f"Aprovado por {spec.provider}/{spec.model_id}"}

        res_on = asyncio.run(
            router.consensus_review(
                "Revisar plano",
                enabled=True,
                providers=("groq", "gemini", "ollama"),
                custom_runner=_fake_runner,
            )
        )
        self.assertTrue(res_on["enabled"])
        self.assertTrue(res_on["consensus_reached"])
        self.assertEqual(res_on["status"], "CONSENSUS_OK")
        self.assertEqual(set(res_on["providers_evaluated"]), {"groq", "gemini", "ollama"})
        self.assertEqual(res_on["successful_count"], 3)

    def test_emil_cheatsheets_and_swarm_site_builder_real_non_truncated_load(self) -> None:
        emil_dir = PROJECT_ROOT / "server" / "design_skills" / "emilkowalski-skills"
        self.assertTrue((emil_dir / "ui-cheatsheet.md").exists(), "ui-cheatsheet.md deve existir")
        self.assertTrue((emil_dir / "performance-cheatsheet.md").exists(), "performance-cheatsheet.md deve existir")

        builder = SwarmSiteBuilder(project_root=PROJECT_ROOT)
        bundle = builder.load_design_skills_directives()
        self.assertTrue(bundle["all_three_loaded"])
        self.assertEqual(set(bundle["providers_loaded"]), {"emilkowalski", "impeccable", "taste-skill"})
        self.assertFalse(bundle["truncated"])
        self.assertEqual(bundle["missing_files"], [])
        self.assertGreater(bundle["total_chars"], 50000)

        for entry in bundle["files_loaded"]:
            disk_text = (PROJECT_ROOT / entry["path"]).read_text(encoding="utf-8", errors="replace").strip()
            self.assertEqual(entry["chars"], len(disk_text), f"Truncamento detectado em {entry['path']}")
            self.assertFalse(entry["truncated"])

    def test_impeccable_real_cli_rules_and_detect_execution(self) -> None:
        rules_info = PlaywrightBehavioralQAGate.list_impeccable_rules()
        self.assertTrue(rules_info["available"])
        self.assertEqual(rules_info["exit_code"], 0)
        self.assertGreaterEqual(rules_info["rules_count"], 50)

        with tempfile.TemporaryDirectory() as td:
            sample = Path(td) / "index.html"
            sample.write_text(
                "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'><title>Audit</title>"
                "<style>body{font-family:Inter,sans-serif;transition:all 200ms;}</style></head>"
                "<body><main><h1>Audit Target</h1></main></body></html>",
                encoding="utf-8",
            )
            scan = PlaywrightBehavioralQAGate.run_impeccable_detect(sample)
            self.assertTrue(scan["executed"])
            self.assertIn(scan["exit_code"], (0, 2))
            self.assertIsInstance(scan["findings"], list)
            self.assertGreaterEqual(scan["findings_count"], 1)

    def test_swarm_site_builder_end_to_end_logs_design_skills_and_impeccable(self) -> None:
        import shutil
        from unittest.mock import AsyncMock, patch

        tmp_sites = PROJECT_ROOT / "vault" / "generated_sites" / "_pytest_audit_tmp"
        tmp_sites.mkdir(parents=True, exist_ok=True)
        try:
            builder = SwarmSiteBuilder(project_root=PROJECT_ROOT)
            builder.sites_root = tmp_sites
            fake_exec = {
                "completed_count": 6,
                "failed_count": 0,
                "throughput_agents_per_sec": 6.0,
                "use_llm": False,
                "executed_agent_ids": ["A001"],
                "total_manifest_bytes_injected": 1024,
                "results": [{"agent_id": "A001", "success": True, "artifact": "OK", "manifest_bytes_injected": 1024}],
            }
            with patch.object(builder.legion, "execute_selected_agents", new=AsyncMock(return_value=fake_exec)):
                state = asyncio.run(
                    builder.build_site(
                        briefing="Site institucional para estetica automotiva premium",
                        client_name="Audit Studio QA",
                        niche="estetica_automotiva",
                    )
                )

            self.assertEqual(state["status"], "COMPLETED")
            self.assertTrue(state["design_skills"]["all_three_loaded"])
            self.assertFalse(state["design_skills"]["truncated"])
            self.assertGreater(state["design_skills"]["total_chars"], 50000)
            logs_joined = "\n".join(state["logs"])
            self.assertIn("ui-cheatsheet.md", logs_joined)
            self.assertIn("performance-cheatsheet.md", logs_joined)
            self.assertIn("impeccable/SKILL.md", logs_joined)
            self.assertIn("taste-skill/SKILL.md", logs_joined)
            self.assertIn("Impeccable detect=", logs_joined)
            imp_res = state["validation"]["impeccable_detect"]
            self.assertTrue(imp_res["executed"])
            self.assertIn(imp_res["exit_code"], (0, 2))
        finally:
            shutil.rmtree(tmp_sites, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
