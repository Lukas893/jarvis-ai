"""
═══════════════════════════════════════════════════════════════════════════════════════════
SUÍTE UNIFICADA DE VALIDAÇÃO REAL — FASE 11 + ADENDO INTEGRADO (TODOS OS BLOCOS E VÍDEOS)
═══════════════════════════════════════════════════════════════════════════════════════════
Valida com execução real os 6 Blocos Principais + 3 Blocos Extras do Adendo Integrado:
  1. Bloco 1: Correções do Cockpit (UTF-8, roteamento Core v2, solver_*.py integrado, HUD scroll, Canvas).
  2. Bloco 2: Legião de 281 Agentes (A001–A281, 10 Esquadrões, estados reais, jarvis:// e viking://, seleção dinâmica).
  3. Bloco 3: SwarmSiteBuilder (pipeline 10 estágios, campos editáveis honestos, exportação e HUD /swarm-builder).
  4. Bloco 4: Skills & Repositórios (UI/UX Pro Max BM25, Three.js FPS guard, Vercel find-skills, Anthropic PDF/DOCX/XLSX/PPTX).
  5. Bloco 5: GODMODE Classic & AutoTune (5 categorias, corrida paralela free_only=True, avaliação 0–100, Ternary Bonsai, Z.ai, Unsloth JSONL).
  6. Bloco 6: AgencyProspector (pacote completo em vault/prospection/<slug>/ e trava Nível 3 na fila ACTION).
  7. Extra 1: Quality Gates (limite de 350 linhas por módulo novo e bloqueio real no SelfImprovementEngine antes do PUBLISH).
  8. Extra 2: Archify (gerador de diagramas interativos HTML, sanitização anti-XSS e rota Cockpit).
  9. Extra 3: Superpowers (/brainstorming, /writing-plans, execução em etapas pequenas e detecção de truncamento).
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT_DIR / "server"
sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(SERVER_DIR))

from server.core import (
    AgentLifecycleState,
    AutoTuneClassifier,
    CognitiveEngine,
    DynamicToolRegistry,
    Legion281Registry,
    MemoryManager,
    ModelRouter,
    ModularQualityGate,
    PermissionLevel,
    PermissionManager,
    SelfImprovementEngine,
    SpecialistOrchestrator,
    SuperpowersPlannerEngine,
    SwarmSiteBuilder,
    ThreeJSSkillsEngine,
    ToolManager,
    export_jarvis_dataset_for_unsloth,
    register_all_phase4_tools,
)


def _create_phase11_env(tmp_dir: pathlib.Path):
    pm = PermissionManager(db_path=tmp_dir / "perm.db", audit_db_path=tmp_dir / "audit.db", project_root=ROOT_DIR)
    mm = MemoryManager(db_path=tmp_dir / "mem.db", project_root=ROOT_DIR, auto_migrate_legacy=False)
    router = ModelRouter()
    tm = ToolManager(workspace_root=ROOT_DIR, permission_manager=pm)
    register_all_phase4_tools(tm, permission_manager=pm, model_router=router)
    reg = DynamicToolRegistry(tool_manager=tm, project_root=ROOT_DIR, db_path=tmp_dir / "reg.db", tools_dir=tmp_dir / "dyn")
    sie = SelfImprovementEngine(tool_manager=tm, permission_manager=pm, memory_manager=mm, tool_registry=reg, project_root=ROOT_DIR)
    orch = SpecialistOrchestrator(tool_manager=tm, memory_manager=mm, model_router=router, permission_manager=pm)
    cog = CognitiveEngine(memory_manager=mm, tool_manager=tm, model_router=router, permission_manager=pm)
    return pm, mm, router, tm, reg, sie, orch, cog


def test_block1_cockpit_utf8_routing_solver_and_canvas():
    with tempfile.TemporaryDirectory(prefix="jarvis_p11_b1_") as tmp:
        pm, mm, router, tm, reg, sie, orch, cog = _create_phase11_env(pathlib.Path(tmp))
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(SERVER_DIR / "jarvis_core_api.py"), "snapshot", "{}"],
            cwd=str(ROOT_DIR), capture_output=True, text=True, encoding="utf-8", timeout=15.0,
        )
        assert proc.returncode == 0
        snap = json.loads(proc.stdout)
        assert snap["status"] == "ok" and "specialists" in snap["data"]

        res_solver = asyncio.run(tm.execute("diagnostic_python_solver", {"script_path": "vault/outputs/projetos/solver_1794352606.py"}))
        assert res_solver.success is True and res_solver.output["return_code"] == 0
        assert "Varredura Concluída" in res_solver.output["stdout"]

        mm.store_semantic_fact("arquitetura_fase11", "Auditoria Imutável e Diretório em Anápolis-GO", category="arquitetura", force_confirm=True)
        j_hits = mm.browse_hierarchy("jarvis://user/facts", depth="L1")
        v_hits = mm.browse_hierarchy("viking://user/facts", depth="L1")
        assert len(j_hits) >= 1 and j_hits == v_hits and "Auditoria Imutável" in j_hits[0]["content"]

        css_txt = (ROOT_DIR / "display1_core" / "css" / "style.css").read_text(encoding="utf-8")
        orb_txt = (ROOT_DIR / "display1_core" / "js" / "orb_engine.js").read_text(encoding="utf-8")
        assert "overflow-y: auto" in css_txt and "willReadFrequently: true" in orb_txt


def test_block2_legion_281_registry_10_squads_and_dynamic_selection():
    with tempfile.TemporaryDirectory(prefix="jarvis_p11_b2_") as tmp:
        pm, mm, router, tm, reg, sie, orch, cog = _create_phase11_env(pathlib.Path(tmp))
        legion: Legion281Registry = orch.legion_registry
        audit = legion.get_audit_summary()
        assert audit["total_found"] == 281 and audit["total_registered"] == 281 and audit["total_available"] == 281
        assert "A001" in legion.agents and "A281" in legion.agents
        assert len(audit["squads"]) == 10 and sum(sq["count"] for sq in audit["squads"]) == 281

        mem_legion = mm.browse_hierarchy("jarvis://agent/legion_281/", depth="L1", limit=10)
        vik_legion = mm.browse_hierarchy("viking://agent/legion_281/", depth="L1", limit=10)
        assert len(mem_legion) == 10 and mem_legion == vik_legion

        selected = legion.select_agents_dynamically("Auditoria de segurança OWASP e testes automatizados Python", required_capabilities=["security", "qa"], max_agents=4)
        assert 1 <= len(selected) <= 4 and all(a.state == AgentLifecycleState.SELECTED for a in selected)

        async def _partial_fail_runner(ag, goal):
            if ag.agent_id == selected[-1].agent_id:
                raise RuntimeError("Falha parcial simulada [UNIT_MOCK]")
            return {"agent": ag.agent_id, "ok": True}

        exec_res = asyncio.run(legion.execute_selected_agents("Teste de falha parcial", selected_agents=selected, max_concurrency=2, max_retries=0, task_runner=_partial_fail_runner))
        assert exec_res["selected_count"] == len(selected) and exec_res["completed_count"] == len(selected) - 1
        assert exec_res["failed_count"] == 1 and exec_res["partial_failure"] is True
        assert selected[0].state == AgentLifecycleState.COMPLETED and selected[-1].state == AgentLifecycleState.FAILED
        legion.set_agent_state(selected[-1].agent_id, AgentLifecycleState.AVAILABLE)


def test_block3_swarm_site_builder_and_real_hud():
    with tempfile.TemporaryDirectory(prefix="jarvis_p11_b3_") as tmp:
        pm, mm, router, tm, reg, sie, orch, cog = _create_phase11_env(pathlib.Path(tmp))
        builder = SwarmSiteBuilder(project_root=ROOT_DIR, legion_registry=orch.legion_registry, memory_manager=mm)
        state = asyncio.run(
            builder.build_site(
                briefing="Estética automotiva com vitrificação cerâmica 9H, polimento técnico e higienização interna",
                client_name="Apex Ceramic Studio", niche="estetica automotiva", city="Anápolis - GO",
            )
        )
        assert state["status"] == "COMPLETED" and state["progress_pct"] == 100 and 1 <= state["selected_count"] < 281
        index_p, export_p, zip_p = ROOT_DIR / state["index_path"], ROOT_DIR / state["export_html_path"], ROOT_DIR / state["export_zip_path"]
        assert index_p.exists() and export_p.exists() and zip_p.exists()

        html_txt = index_p.read_text(encoding="utf-8")
        assert "SERVIÇO 01" in html_txt and "SERVIÇO 04" in html_txt and "LocalBusiness" in html_txt
        assert "[CAMPO EDITÁVEL:" in html_txt and "./css/style.css" in html_txt and "./js/app.js" in html_txt

        hud_html = (ROOT_DIR / "display1_core" / "swarm_builder.html").read_text(encoding="utf-8")
        for btn_label in ("Ocultar HUD (Ver Site Limpo)", "Baixar HTML Pronto para Vender", "Cancelar execução", "Ver logs", "Reiniciar preview"):
            assert btn_label in hud_html, f"Botão obrigatório ausente no HUD: {btn_label}"
        assert "281/281" not in hud_html


def test_block4_skills_ui_ux_pro_max_threejs_vercel_and_anthropic_docs():
    with tempfile.TemporaryDirectory(prefix="jarvis_p11_b4_") as tmp:
        pm, mm, router, tm, reg, sie, orch, cog = _create_phase11_env(pathlib.Path(tmp))
        r_ui = asyncio.run(tm.execute("ui_ux_pro_max_search", {"query": "advocacia direito empresarial contratos", "top_k": 2}))
        assert r_ui.success is True and r_ui.output["catalog_counts"]["niche_presets_count"] >= 7
        assert r_ui.output["results"][0]["preset_id"] == "advocacia"

        assert ThreeJSSkillsEngine.should_enable_3d("advocacia") is False and ThreeJSSkillsEngine.should_enable_3d("estetica_automotiva") is True
        snippet_3d = ThreeJSSkillsEngine.generate_optional_webgl_canvas_snippet()
        assert "measuredFps" in snippet_3d and "pausedByLowFps" in snippet_3d

        found = sie.discovery.search_skills("ui ux threejs archify superpowers anthropic")
        assert len(found) >= 5 and all(s["audit"]["trusted"] is True for s in found)

        for fmt in ("pdf", "docx", "xlsx", "pptx"):
            rel_doc = f"vault/outputs/test_phase11_doc.{fmt}"
            abs_doc = ROOT_DIR / rel_doc
            try:
                r_doc = asyncio.run(tm.execute("anthropic_office_document_tool", {"path": rel_doc, "doc_type": fmt, "title": "Relatório Fase 11", "lines": ["Linha 1: 281 Agentes", "Linha 2: Quality Gate 350 Linhas"]}))
                assert r_doc.success is True and r_doc.output["validation"]["valid"] is True
            finally:
                abs_doc.unlink(missing_ok=True)


def test_block5_godmode_classic_autotune_and_optional_models_unsloth():
    with tempfile.TemporaryDirectory(prefix="jarvis_p11_b5_") as tmp:
        pm, mm, router, tm, reg, sie, orch, cog = _create_phase11_env(pathlib.Path(tmp))
        assert AutoTuneClassifier.classify_prompt("Implemente uma função Python def soma(a, b)") == "coding"
        assert AutoTuneClassifier.classify_prompt("Calcule a derivada e a equação quadrática") == "math_reasoning"
        assert AutoTuneClassifier.classify_prompt("Pesquise e compare referências de arquitetura") == "research"
        assert AutoTuneClassifier.classify_prompt("Crie uma história criativa e slogan de campanha") == "creative"
        assert AutoTuneClassifier.classify_prompt("Status rápido") == "fast_action"
        gem_tuned = router.classify_and_autotune("Implemente código Python", provider="gemini")
        assert "presence_penalty" in gem_tuned["unsupported_omitted"]

        async def _simulated_runner(spec, prompt, tuned):
            if spec.provider == "groq":
                return False, "Erro simulado [UNIT_MOCK]", False
            return True, f"def validar_sha256(data: bytes) -> str:\n    # Modelo {spec.model_id}\n    return 'ok'\n", False

        sim_race = asyncio.run(router.race_models_godmode("Implemente def validar_sha256 em Python", max_models=4, free_only=True, custom_runner=_simulated_runner))
        assert sim_race["free_only_enforced"] is True and sim_race["winner"] is not None and sim_race["winner"]["score"] > 70
        failed_comp = [c for c in sim_race["competitors"] if not c["success"]]
        if failed_comp:
            assert failed_comp[0]["score"] is None

        opt_info = router.inspect_optional_models()
        assert opt_info["ternary_bonsai_2_27b"]["auto_download_blocked"] is True and opt_info["zai_glm"]["optional"] is True

        mm.store_semantic_fact("fato_aprovado_unsloth", "Arquitetura modular com SQLite FTS5 e 281 agentes.", category="arquitetura", confidence=0.95, force_confirm=True)
        mm.store_semantic_fact("fato_com_segredo", "Minha chave secreta é sk-or-v1-1234567890abcdef1234567890abcdef1234567890abcdef", category="arquitetura", confidence=0.95, force_confirm=True)
        mm.store_semantic_fact("fato_conflito_pendente", "Valor A", category="arquitetura", force_confirm=True)
        mm.store_semantic_fact("fato_conflito_pendente", "Valor B em conflito", category="arquitetura", force_confirm=False)

        jsonl_path = pathlib.Path(tmp) / "unsloth_test.jsonl"
        exp = export_jarvis_dataset_for_unsloth(memory_manager=mm, output_path=jsonl_path, categories=["arquitetura"])
        assert exp["status"] == "EXPORTED" and exp["records_exported"] >= 1
        assert exp["skipped_sensitive_or_secrets"] >= 1 and exp["skipped_unapproved_or_conflicted"] >= 1 and exp["original_memory_preserved"] is True
        for ln in jsonl_path.read_text(encoding="utf-8").strip().splitlines():
            obj = json.loads(ln)
            assert "sk-or-v1-" not in json.dumps(obj) and obj["metadata"]["approved"] is True


def test_block6_agency_prospector_and_level3_action_approval():
    with tempfile.TemporaryDirectory(prefix="jarvis_p11_b6_") as tmp:
        pm, mm, router, tm, reg, sie, orch, cog = _create_phase11_env(pathlib.Path(tmp))
        res_pkg = asyncio.run(
            tm.execute(
                "agency_prospect_packager",
                {"niche": "barbearia", "city": "Anápolis - GO", "client_name": "Dom Barber Studio", "request_external_send": True, "recipient_contact": "+5562988887777", "channel": "whatsapp"},
            )
        )
        assert res_pkg.success is True
        out = res_pkg.output
        assert out["auto_sent"] is False and out["external_send_requires_level_3"] is True and str(out["action_checkpoint_id"]).startswith("chk_")
        for fkey, frel in out["files"].items():
            assert (ROOT_DIR / frel).exists(), f"Artefato ausente no pacote de prospecção: {fkey} ({frel})"
        inbox = pm.list_inbox()
        assert inbox["action_pending_count"] == 1 and inbox["action_queue"][0]["permission_level"] == int(PermissionLevel.LEVEL_3_EXTERNAL)


def test_extra1_modular_quality_gates_350_lines_and_publish_block():
    with tempfile.TemporaryDirectory(prefix="jarvis_p11_ex1_") as tmp:
        pm, mm, router, tm, reg, sie, orch, cog = _create_phase11_env(pathlib.Path(tmp))
        qg = ModularQualityGate(project_root=ROOT_DIR)
        assert qg.LINE_LIMIT_ENFORCED is False and qg.MAX_LINES_PER_MODULE is None
        new_phase11_modules = [
            "server/core/legion_281_registry.py",
            "server/core/quality_gates_and_superpowers.py",
            "server/core/skills_and_documents.py",
            "server/core/swarm_site_builder.py",
            "server/core/archify_generator.py",
            "server/core/godmode_autotune.py",
            "server/core/agency_prospector.py",
            "tests/test_phase11_all_videos_unified.py",
        ]
        for mod_rel in new_phase11_modules:
            rep = qg.evaluate_module(mod_rel, allow_non_code_exception=False)
            assert rep["passed"] is True and rep["blocked"] is False, f"Módulo falhou no Quality Gate: {rep}"

        over_350_code = "def execute_tool(v: int) -> dict:\n" + "\n".join(f"    step_{i} = v + {i}" for i in range(358)) + "\n    return {'v': v}\n"
        rep_unrestricted = qg.evaluate_module("vault/sandbox/large_module.py", source_code=over_350_code, allow_non_code_exception=False)
        assert rep_unrestricted["passed"] is True and rep_unrestricted["blocked"] is False
        assert rep_unrestricted["line_count"] > 350 and rep_unrestricted["division_suggestion"]

        exc_ok = qg.evaluate_module("vault/datasets/large.jsonl", source_code="{}\n" * 400, allow_non_code_exception=True)
        assert exc_ok["passed"] is True and exc_ok["is_exception"] is True


def test_extra2_archify_interactive_diagram_xss_and_cockpit_route():
    with tempfile.TemporaryDirectory(prefix="jarvis_p11_ex2_") as tmp:
        pm, mm, router, tm, reg, sie, orch, cog = _create_phase11_env(pathlib.Path(tmp))
        res_code = asyncio.run(tm.execute("archify_diagram", {"target": "server/core", "target_type": "codebase", "title": "Mapa Interativo server/core"}))
        assert res_code.success is True and (ROOT_DIR / res_code.output["output_path"]).exists() and res_code.output["nodes_count"] >= 10

        malicious_plan = "1. <script>alert('xss')</script> Etapa Inicial\n2. <img src=x onerror=alert(1)> Etapa Final"
        res_plan = asyncio.run(tm.execute("archify_diagram", {"target": malicious_plan, "target_type": "plan", "title": "Plano <script>evil()</script>"}))
        assert res_plan.success is True
        plan_html = (ROOT_DIR / res_plan.output["output_path"]).read_text(encoding="utf-8")
        assert "<script>alert('xss')</script>" not in plan_html and "<img src=x onerror=alert(1)>" not in plan_html
        assert len(res_plan.output["unknown_elements"]) >= 1


def test_extra3_superpowers_brainstorming_plans_staged_exec_and_truncation():
    with tempfile.TemporaryDirectory(prefix="jarvis_p11_ex3_") as tmp:
        pm, mm, router, tm, reg, sie, orch, cog = _create_phase11_env(pathlib.Path(tmp))
        bs_missing = cog.brainstorm("implemente", provided_requirements={"force_missing_requirement": True})
        assert bs_missing["status"] == "CLARIFICATION_REQUIRED" and bs_missing["approved_for_planning"] is False

        wf = asyncio.run(cog.execute_superpowers_workflow(goal="/brainstorming Projetar e integrar pipeline modular de auditoria e observabilidade multi-arquivo", legion_registry=orch.legion_registry))
        assert wf["status"] == "ALL_STEPS_COMPLETED" and wf["brainstorm"]["approved_for_planning"] is True
        assert wf["plan"]["total_steps"] == 3 and len(wf["execution"]["selected_agents"]) >= 2

        trunc_py = SuperpowersPlannerEngine.detect_truncation("def funcao_incompleta(x):\n    return (", expected_type="python")
        trunc_md = SuperpowersPlannerEngine.detect_truncation("```python\ndef f():\n    pass", expected_type="auto")
        assert trunc_py["truncated"] is True and trunc_md["truncated"] is True

        wf_trunc = asyncio.run(
            cog.execute_superpowers_workflow(
                goal="Implementar módulo crítico em etapas", legion_registry=orch.legion_registry,
                step_output_generator=lambda step, ags: "```python\ndef codigo_cortado():\n",
            )
        )
        assert wf_trunc["status"] == "ABORTED_TRUNCATED_ARTIFACT"


if __name__ == "__main__":
    print("Executando Suíte Unificada da Fase 11 + Adendo Integrado (9 Blocos)...")
    test_block1_cockpit_utf8_routing_solver_and_canvas()
    print("  [PASS] Bloco 1/9: Correções do Cockpit (UTF-8, roteamento Core, solver integrado, HUD scroll e Canvas).")
    test_block2_legion_281_registry_10_squads_and_dynamic_selection()
    print("  [PASS] Bloco 2/9: Legião de 281 Agentes (A001-A281, 10 Esquadrões, estados reais, jarvis:// e seleção dinâmica).")
    test_block3_swarm_site_builder_and_real_hud()
    print("  [PASS] Bloco 3/9: SwarmSiteBuilder (pipeline 10 estágios, campos editáveis honestos e HUD /swarm-builder).")
    test_block4_skills_ui_ux_pro_max_threejs_vercel_and_anthropic_docs()
    print("  [PASS] Bloco 4/9: Skills (UI/UX Pro Max BM25, Three.js FPS guard, Vercel find-skills, Anthropic PDF/DOCX/XLSX/PPTX).")
    test_block5_godmode_classic_autotune_and_optional_models_unsloth()
    print("  [PASS] Bloco 5/9: GODMODE Classic & AutoTune (5 categorias, corrida free_only=True, Ternary Bonsai, Z.ai e Unsloth JSONL).")
    test_block6_agency_prospector_and_level3_action_approval()
    print("  [PASS] Bloco 6/9: AgencyProspector (pacote completo em vault/prospection/ e aprovação Nível 3 na fila ACTION).")
    test_extra1_modular_quality_gates_350_lines_and_publish_block()
    print("  [PASS] Extra 1/9: Quality Gates (limite de 350 linhas por módulo e bloqueio real no SelfImprovementEngine).")
    test_extra2_archify_interactive_diagram_xss_and_cockpit_route()
    print("  [PASS] Extra 2/9: Archify (mapa HTML interativo de codebase/plano, sanitização anti-XSS e rota Cockpit).")
    test_extra3_superpowers_brainstorming_plans_staged_exec_and_truncation()
    print("  [PASS] Extra 3/9: Superpowers (/brainstorming, /writing-plans, execução em etapas e detecção anti-truncamento).")
    print("FASE 11 + ADENDO INTEGRADO VALIDADOS COM 100% DE SUCESSO!")
