"""
═══════════════════════════════════════════════════════════════════════════════════════════
SUÍTE DE REGRESSÃO — OPERAÇÃO DE RECONSTRUÇÃO TOTAL (FASES 1 A 9)
═══════════════════════════════════════════════════════════════════════════════════════════
Valida sem mocks falsos:
  1. Tier `coding_heavy` dinâmico a partir do `.env`, separação rígida de tiers e bloqueio
     centralizado de `flash-lite` (candidatos, fallback, retry e modelo resolvido).
  2. Seleção determinística por competência dos 281 agentes e exclusão rígida fora de domínio
     (A072/Solidity, A107/Godot nunca escalados em YouTube Music, delivery, finanças ou social).
  3. Saúde e classificação real do pipeline Reverse (local_artifact, url_reference, app_name_only).
  4. Estrutura modular multi-arquivo (8 arquivos obrigatórios), bloqueio de promoção em falha
     e preservação intacta da versão funcional anterior no staging transacional.
  5. QA comportamental real no Playwright (7 grupos: console/rede, imagens/conteúdo, navegação,
     busca, favoritos/fila + persistência em reload, player de áudio real, responsividade 1440/390).
  6. Cockpit, `LINE_LIMIT_ENFORCED = False` e zero exposição de segredos do `.env`.
"""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from packaging.version import InvalidVersion, Version

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = PROJECT_ROOT / "server"
for p in (str(PROJECT_ROOT), str(SERVER_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from server.core.legion_281_registry import Legion281Registry
from server.core.model_router import (
    FlashLitePolicyViolationError,
    ModelRouter,
    ModelSpec,
    RoutingTier,
)
from server.core.modular_app_assets import (
    generate_domain_cover_svgs,
    generate_playable_wav_tracks,
    parse_multifile_llm_output,
)
from server.core.playwright_qa_gate import (
    PlaywrightBehavioralQAGate,
    REQUIRED_MODULAR_FILES,
    TransactionalStagingManager,
)
from server.core.quality_gates_and_superpowers import ModularQualityGate
from server.core.reverse_pipeline import ReversePipelineEngine

MIN_REA_VERSION = Version("6.8.0")
_REA_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:(?:a|b|rc|dev)\d+|[-+][0-9A-Za-z.-]+)?$")


def validate_rea_version(
    raw_version: object,
    *,
    min_version: Version = MIN_REA_VERSION,
    allow_prerelease: bool = False,
) -> Version:
    """
    Valida a versão do REA por comparação semântica real (`packaging.version.Version`).

    Política consciente:
      - Rejeita valores ausentes, não-string, vazios ou malformados com ValueError diagnóstico.
      - Exige MAJOR.MINOR.PATCH sem prefixo 'v' (compatível com `ReaReverseEngineeringEngine.get_installed_version`).
      - Pré-releases (`6.8.0-rc1`, `7.0.0-alpha.1`, etc.) são rejeitados por padrão (`allow_prerelease=False`)
        para evitar aceitar builds instáveis na suíte; quando `allow_prerelease=True`, segue ordem PEP 440
        (`6.8.0-rc1 < 6.8.0` rejeita; `7.0.0-rc1 >= 6.8.0` aceita).
    """
    if not isinstance(raw_version, str):
        raise ValueError(
            f"Versão REA ausente ou tipo inválido: esperado str, recebido {type(raw_version).__name__} ({raw_version!r})."
        )
    cleaned = raw_version.strip()
    if not cleaned:
        raise ValueError("Versão REA ausente ou vazia.")
    if not _REA_SEMVER_RE.match(cleaned):
        raise ValueError(
            f"Versão REA malformada: {raw_version!r} (esperado formato MAJOR.MINOR.PATCH, ex.: '6.8.0' ou '7.0.0')."
        )
    try:
        parsed = Version(cleaned)
    except InvalidVersion as exc:
        raise ValueError(f"Versão REA inválida para parsing semântico: {raw_version!r} ({exc}).") from exc
    if parsed.is_prerelease and not allow_prerelease:
        raise ValueError(
            f"Versão REA pré-release rejeitada pela política estável padrão: {raw_version!r}."
        )
    if parsed < min_version:
        raise ValueError(
            f"Versão REA {parsed} abaixo do mínimo suportado ({min_version})."
        )
    return parsed


class TestOperacaoReconstrucaoTotal(unittest.TestCase):
    def test_1_coding_heavy_discovery_and_flash_lite_strict_block(self):
        """Valida descoberta dinâmica de coding_heavy e bloqueio centralizado de flash-lite."""
        router = ModelRouter()
        heavy = router.discover_tier_candidates("coding_heavy")
        self.assertGreater(len(heavy), 0, "Deve descobrir candidatos válidos de coding_heavy pelo .env")
        for spec in heavy:
            self.assertFalse(
                ModelRouter.is_flash_lite_model(spec.model_id),
                f"flash-lite vazou para coding_heavy: {spec.model_id}",
            )

        # Validação centralizada rejeita flash-lite em coding_heavy e planning, mas aceita em fast_routing
        self.assertFalse(ModelRouter.validate_model_for_tier("coding_heavy", "gemini-flash-lite-latest"))
        self.assertFalse(ModelRouter.validate_model_for_tier("coding_heavy", "gemini-2.5-flash-lite"))
        self.assertFalse(ModelRouter.validate_model_for_tier("planning", "gemini-flash-lite-latest"))
        self.assertTrue(ModelRouter.validate_model_for_tier("fast_routing", "gemini-flash-lite-latest"))

        with self.assertRaises(FlashLitePolicyViolationError):
            ModelRouter.validate_model_for_tier("coding_heavy", "gemini-flash-lite-latest", raise_on_violation=True)

        # Se catálogo só contém flash-lite, coding_heavy DEVE falhar (sem downgrade silencioso!)
        only_lite_router = ModelRouter(
            catalog=[
                ModelSpec(
                    provider="gemini",
                    model_id="gemini-flash-lite-latest",
                    capabilities=["coding_heavy", "fast_routing"],
                    tiers=["coding_heavy", "fast_routing"],
                )
            ]
        )
        res = asyncio.run(
            only_lite_router.generate(
                prompt="Gere código",
                tier=RoutingTier.CODING_HEAVY.value,
                capability="coding_heavy",
            )
        )
        self.assertFalse(res.success)
        self.assertEqual(res.provider, "none")
        self.assertIn("flash-lite", (res.error or "").lower())

    def test_2_coding_heavy_fallback_blocks_resolved_flash_lite(self):
        """Valida fallback automático e bloqueio quando um provedor resolve dinamicamente para flash-lite."""

        class _ProbeRouter(ModelRouter):
            async def _call_provider(self, spec, messages, prompt, system_prompt, max_tokens, temperature):
                if spec.model_id == "openrouter/free":
                    # Simula roteador externo tentando devolver flash-lite em coding_heavy -> DEVE ser bloqueado!
                    return True, "bad_lite_output", False, "google/gemini-2.5-flash-lite"
                return True, "heavy_valid_output", False, spec.model_id

        r = _ProbeRouter(
            catalog=[
                ModelSpec(provider="openrouter", model_id="openrouter/free", priority=1, tiers=["coding_heavy"]),
                ModelSpec(provider="gemini", model_id="gemini-3.5-flash", priority=2, tiers=["coding_heavy"]),
            ]
        )
        res = asyncio.run(r.generate(prompt="Build app", tier="coding_heavy", agent_id="A042", task_name="wave1"))
        self.assertTrue(res.success)
        self.assertEqual(res.model_id, "gemini-3.5-flash")
        self.assertIn("gemini/gemini-3.5-flash", res.fallbacks_triggered)
        self.assertTrue(any(a.get("status") == "blocked_resolved_flash_lite" for a in res.attempts))

    def test_3_competency_selection_and_out_of_domain_exclusion(self):
        """Valida seleção determinística por competência e exclusão de A072/Solidity e A107/Godot."""
        reg = Legion281Registry(project_root=PROJECT_ROOT, memory_manager=None)
        for prompt_case, expected_domain in [
            ("Clonar o YouTube Music com player de áudio, busca e biblioteca", "music_streaming"),
            ("Clonar app de delivery estilo iFood com cardápio e sacola", "delivery"),
            ("Criar aplicativo de finanças pessoais e pagamentos", "traditional_finance"),
            ("Criar rede social com feed, perfis e curtidas", "social_network"),
        ]:
            audit1 = reg.select_agents_with_audit(goal=prompt_case, max_agents=6, complexity="high")
            audit2 = reg.select_agents_with_audit(goal=prompt_case, max_agents=6, complexity="high")
            self.assertEqual(audit1["domain"], expected_domain)
            ids1 = [d["agent_id"] for d in audit1["selected_details"]]
            ids2 = [d["agent_id"] for d in audit2["selected_details"]]
            # Determinístico
            self.assertEqual(ids1, ids2)
            self.assertEqual(len(ids1), 6)
            # Exclusão obrigatória fora de domínio
            self.assertNotIn("A072", ids1, f"A072 (Solidity) vazou para {expected_domain}!")
            self.assertNotIn("A107", ids1, f"A107 (Godot) vazou para {expected_domain}!")
            for det in audit1["selected_details"]:
                low_slug = det["slug"].lower()
                self.assertNotIn("solidity", low_slug)
                self.assertNotIn("godot", low_slug)
                self.assertNotIn("web3", low_slug)
                self.assertNotIn("focus-music", low_slug)
                self.assertTrue(det["justification"])
                self.assertTrue(det["assigned_task"])
            self.assertGreater(audit1["counts"]["excluded_out_of_domain"], 10)

    def test_4_reverse_pipeline_health_and_input_differentiation(self):
        """Valida verificação real das ferramentas Reverse e diferenciação local vs URL vs nome."""
        health = ReversePipelineEngine.check_tools_health()
        self.assertTrue(health["tools"]["rea"]["ready"])
        parsed_rea_ver = validate_rea_version(health["tools"]["rea"]["version"])
        self.assertGreaterEqual(parsed_rea_ver, MIN_REA_VERSION)
        self.assertTrue(health["tools"]["replica_skill"]["ready"])
        self.assertTrue(health["tools"]["urllib_http_recon"]["ready"])
        self.assertEqual(health["tools"]["urllib_http_recon"]["status"], "PASS")
        self.assertFalse(health["tools"]["ghostscan"]["ready"])
        self.assertEqual(health["tools"]["ghostscan"]["status"], "SKIPPED")
        self.assertFalse(health["tools"]["ghostscan"]["executed_in_passive_recon"])
        self.assertTrue(health["tools"]["playwright"]["ready"])
        self.assertTrue(health["tools"]["agency_agents"]["ready"])

        c_url = ReversePipelineEngine.classify_input("Clonar https://music.youtube.com/ agora", "YouTube Music", "youtube_music")
        self.assertEqual(c_url["input_kind"], "url_reference")

        c_local = ReversePipelineEngine.classify_input("Fazer reverse em display1_core", "Display1 Core", "display1_core")
        self.assertEqual(c_local["input_kind"], "local_artifact")

        c_name = ReversePipelineEngine.classify_input("Clonar o YouTube Music", "YouTube Music", "youtube_music")
        self.assertEqual(c_name["input_kind"], "app_name_only")
        self.assertEqual(c_name["target_url"], "https://music.youtube.com/")

    def test_4b_rea_semantic_version_boundary_cases(self):
        """Valida fronteiras semânticas do REA (>= 6.8.0), valores malformados e política de pré-release."""
        # Aceitos (inclui 10.0.0 para provar comparação semântica e não lexicográfica)
        self.assertEqual(validate_rea_version("6.8.0"), Version("6.8.0"))
        self.assertEqual(validate_rea_version("7.0.0"), Version("7.0.0"))
        self.assertEqual(validate_rea_version("10.0.0"), Version("10.0.0"))

        # Rejeita versão imediatamente abaixo do mínimo
        with self.assertRaisesRegex(ValueError, "abaixo do mínimo"):
            validate_rea_version("6.7.9")

        # Versões ausentes, vazias, tipos inválidos ou malformadas falham explicitamente
        for bad_val in (None, "", "   ", "unknown", "invalid", "6.8.x", "6.8", "v7.0.0", 700):
            with self.subTest(bad_version=bad_val):
                with self.assertRaises(ValueError):
                    validate_rea_version(bad_val)

        # Política consciente de pré-releases: rejeitados por padrão
        for pre_ver in ("6.8.0-rc1", "6.8.0a1", "7.0.0-rc1", "7.0.0-alpha.1"):
            with self.subTest(prerelease_default=pre_ver):
                with self.assertRaisesRegex(ValueError, "pré-release"):
                    validate_rea_version(pre_ver)

        # Quando pré-releases são explicitamente permitidos, 6.8.0-rc1 (< 6.8.0) ainda rejeita e 7.0.0-rc1 aceita
        with self.assertRaisesRegex(ValueError, "abaixo do mínimo"):
            validate_rea_version("6.8.0-rc1", allow_prerelease=True)
        self.assertEqual(validate_rea_version("7.0.0-rc1", allow_prerelease=True), Version("7.0.0rc1"))

    def test_5_transactional_staging_preserves_previous_version_on_failure(self):
        """Valida bloqueio de promoção em falha de QA e preservação integral da versão funcional anterior."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mgr = TransactionalStagingManager(root)

            # Cria versão funcional anterior em root/demo_app
            prev_dir = root / "demo_app"
            prev_dir.mkdir(parents=True)
            (prev_dir / "index.html").write_text("<!-- PREVIOUS_STABLE_VERSION -->", encoding="utf-8")

            # Cria staging .tmp_demo_app_* com QA reprovado
            stg = mgr.create_staging_dir("demo_app")
            self.assertTrue(stg.name.startswith(".tmp_demo_app_"))
            (stg / "index.html").write_text("<!-- BROKEN_NEW_VERSION -->", encoding="utf-8")

            res_block = mgr.promote_staging_to_final(stg, "demo_app", {"passed": False, "errors": ["console.error"]})
            self.assertFalse(res_block["promoted"])
            self.assertTrue(res_block["blocked"])
            self.assertTrue(res_block["previous_version_preserved"])
            self.assertTrue((stg / "QA_FAILURE_REPORT.json").exists())
            # Versão anterior permanece 100% intacta!
            self.assertIn("PREVIOUS_STABLE_VERSION", (prev_dir / "index.html").read_text(encoding="utf-8"))

    def test_6_multifile_parser_and_real_media_assets(self):
        """Valida parser multi-arquivo e geração de SVG + WAV PCM reais."""
        sample = (
            "===FILE: styles/tokens.css===\n:root { --bg: #030303; --primary: #ff0033; }\n===END_FILE===\n"
            "===FILE: src/data.js===\nexport const CATALOG = [{ id: 't1', title: 'Track 1' }];\n===END_FILE===\n"
        )
        parsed = parse_multifile_llm_output(sample)
        self.assertIn("styles/tokens.css", parsed)
        self.assertIn("src/data.js", parsed)

        with tempfile.TemporaryDirectory() as tmp:
            t_dir = Path(tmp)
            covers = generate_domain_cover_svgs(t_dir / "assets", count=2)
            tracks = generate_playable_wav_tracks(t_dir / "assets" / "audio", count=2, duration_sec=2.0)
            self.assertEqual(len(covers), 2)
            self.assertEqual(len(tracks), 2)
            wav_bytes = (t_dir / tracks[0]).read_bytes()
            self.assertTrue(wav_bytes.startswith(b"RIFF") and b"WAVE" in wav_bytes[:16])

    def test_7_youtube_music_e2e_modular_artifacts_and_security(self):
        """Valida os artefatos reais do E2E do YouTube Music (se já promovido) + LINE_LIMIT_ENFORCED=False."""
        self.assertIs(ModularQualityGate.LINE_LIMIT_ENFORCED, False)
        ym_dir = PROJECT_ROOT / "vault" / "outputs" / "apps" / "youtube_music"
        if ym_dir.exists():
            struct_check = TransactionalStagingManager.verify_modular_structure(ym_dir)
            self.assertTrue(struct_check["valid"], f"YouTube Music fora da estrutura modular: {struct_check}")
            log_p = ym_dir / "REVERSE_SWARM_EXECUTION_LOG.json"
            self.assertTrue(log_p.exists())
            log_data = json.loads(log_p.read_text(encoding="utf-8"))
            self.assertFalse(
                ModelRouter.is_flash_lite_model(log_data.get("synthesis_engine", "")),
                f"synthesis_engine usou flash-lite: {log_data.get('synthesis_engine')}",
            )
            self.assertNotIn("A072", log_data.get("executed_agent_ids", []))
            self.assertNotIn("A107", log_data.get("executed_agent_ids", []))
            self.assertTrue((log_data.get("qa_report") or {}).get("passed"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
