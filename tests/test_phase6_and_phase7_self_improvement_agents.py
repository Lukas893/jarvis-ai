"""
═══════════════════════════════════════════════════════════════════════════════════════════
TESTE AUTOMATIZADO REAL — FASE 6 (SELF-IMPROVEMENT 9 ETAPAS) & FASE 7 (10 ESPECIALISTAS)
═══════════════════════════════════════════════════════════════════════════════════════════
Valida com execução real (incluindo Testes de Aceitação #6, #7, #8 e #9 do PDF):
  1. Teste #6 (Criação Dinâmica de Ferramenta em 9 Etapas): Cria conversor JSON->CSV,
     valida auditorias Gen Agent Trust Hub / Socket / Snyk, testa em sandbox, publica
     no ToolRegistry + ToolManager e registra em jarvis://agent/skills/.
  2. Teste #7 (Rollback Automático): Submete ferramenta defeituosa, comprova que falha
     nos testes de sandbox, aciona rollback automático e mantém o sistema íntegro;
     testa também upgrade v1.0.0 -> v1.0.1 seguido de rollback para v1.0.0.
  3. Teste #8 (Proteção Física do Núcleo): Comprova que o SelfImprovementEngine é
     bloqueado de alterar jarvis_audit.db, .env e permission_manager.py sem aprovação
     Nível 4 e diff revisável, ou de injetar código que importe permission_manager.
  4. Teste #9 (Coordenação de 10 Agentes Especializados): Valida os 10 especialistas,
     bloqueio estrito de ferramentas fora de allowed_tools, limite max_steps e pipeline
     coordenado (Arquiteto -> Desenvolvedor -> Segurança -> QA).
"""
import asyncio
import pathlib
import sys
import tempfile

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT_DIR / "server"
sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(SERVER_DIR))

from server.core.builtin_tools import register_all_phase4_tools
from server.core.memory_manager import MemoryManager
from server.core.model_router import ModelRouter
from server.core.permission_manager import PermissionManager
from server.core.self_improvement import SelfImprovementEngine
from server.core.specialist_agents import SpecialistOrchestrator
from server.core.tool_manager import PermissionLevel, ToolManager
from server.core.tool_registry import DynamicToolRegistry


def _build_isolated_environment(tmp_dir: pathlib.Path):
    pm = PermissionManager(
        db_path=tmp_dir / "perm.db",
        audit_db_path=tmp_dir / "audit.db",
        project_root=ROOT_DIR,
    )
    mm = MemoryManager(
        db_path=tmp_dir / "mem.db",
        project_root=ROOT_DIR,
        auto_migrate_legacy=False,
    )
    tm = ToolManager(workspace_root=ROOT_DIR, permission_manager=pm)
    router = ModelRouter()
    register_all_phase4_tools(tm, permission_manager=pm, model_router=router)
    reg = DynamicToolRegistry(
        tool_manager=tm,
        project_root=ROOT_DIR,
        db_path=tmp_dir / "registry.db",
        tools_dir=tmp_dir / "dynamic_tools",
    )
    sie = SelfImprovementEngine(
        tool_manager=tm,
        permission_manager=pm,
        memory_manager=mm,
        tool_registry=reg,
        project_root=ROOT_DIR,
    )
    orch = SpecialistOrchestrator(
        tool_manager=tm,
        memory_manager=mm,
        model_router=router,
        permission_manager=pm,
    )
    return pm, mm, tm, reg, sie, orch


def test_1_phase6_9_step_cycle_and_json_csv_dynamic_tool():
    """Valida o Teste de Aceitação #6: Ciclo de 9 etapas criando e publicando conversor JSON/CSV."""
    with tempfile.TemporaryDirectory(prefix="jarvis_p6_t1_") as tmp:
        pm, mm, tm, reg, sie, _ = _build_isolated_environment(pathlib.Path(tmp))

        tool_code = '''"""Ferramenta dinâmica: Conversor JSON para CSV e estatísticas."""
import csv
import io
import json

def execute_tool(records: list, delimiter: str = ",") -> dict:
    if not isinstance(records, list) or not records:
        return {"csv": "", "row_count": 0, "columns": []}
    cols = list(records[0].keys())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=cols, delimiter=delimiter, lineterminator="\\n")
    writer.writeheader()
    for r in records:
        writer.writerow({k: r.get(k, "") for k in cols})
    return {
        "csv": buf.getvalue().strip(),
        "row_count": len(records),
        "columns": cols,
    }
'''
        schema = {
            "type": "object",
            "properties": {
                "records": {"type": "array"},
                "delimiter": {"type": "string"},
            },
            "required": ["records"],
            "additionalProperties": False,
        }

        trace = asyncio.run(
            sie.execute_9_step_cycle(
                tool_name="json_csv_converter",
                description="Converte lista de objetos JSON para CSV e calcula contagem de linhas e colunas.",
                category="data_conversion",
                parameters_schema=schema,
                source_code=tool_code,
                valid_test_inputs=[
                    {"records": [{"nome": "Lukas", "cidade": "Anápolis"}, {"nome": "Jarvis", "cidade": "GO"}], "delimiter": ";"}
                ],
                skill_reference="json-csv-data-converter",
            )
        )

        # Verifica as 9 etapas concluídas na ordem exata
        step_nums = [s["step_number"] for s in trace.steps_completed]
        assert step_nums == [1, 2, 3, 4, 5, 6, 7, 8, 9], f"Passos incorretos: {step_nums}"
        assert trace.status == "PUBLISHED"
        assert trace.published_version == "1.0.0"
        assert trace.rolled_back is False
        assert trace.skill_audit["trusted"] is True
        assert trace.skill_audit["gen_agent_trust_hub"] == "PASS"
        assert trace.skill_audit["socket_security"] == "0_ALERTS"
        assert trace.skill_audit["snyk_audit"] == "NO_VULNERABILITIES"

        # Executa a nova ferramenta diretamente pelo ToolManager!
        res_exec = asyncio.run(
            tm.execute(
                "json_csv_converter",
                {"records": [{"id": 1, "modulo": "Core"}, {"id": 2, "modulo": "Memory"}], "delimiter": ","},
            )
        )
        assert res_exec.success is True
        assert res_exec.output["row_count"] == 2
        assert "id,modulo" in res_exec.output["csv"]

        # Verifica que o aprendizado (Etapa 9) salvou o fato na memória semântica
        fact = mm.get_semantic_fact("dynamic_tool_json_csv_converter")
        assert fact is not None and "v1.0.0" in fact["value"]


def test_2_phase6_automatic_rollback_and_version_restore():
    """Valida o Teste de Aceitação #7: Rollback automático em falha de teste e restauração de versão anterior."""
    with tempfile.TemporaryDirectory(prefix="jarvis_p6_t2_") as tmp:
        pm, mm, tm, reg, sie, _ = _build_isolated_environment(pathlib.Path(tmp))

        # 2.1 Submete ferramenta com bug (ZeroDivisionError) -> DEVE falhar no passo 6 e acionar rollback no passo 7
        buggy_code = '''def execute_tool(x: int) -> dict:
    return {"result": x / 0}
'''
        trace_bug = asyncio.run(
            sie.execute_9_step_cycle(
                tool_name="broken_divider_tool",
                description="Ferramenta propositalmente defeituosa para teste de rollback.",
                category="math",
                parameters_schema={
                    "type": "object",
                    "properties": {"x": {"type": "integer"}},
                    "required": ["x"],
                },
                source_code=buggy_code,
                valid_test_inputs=[{"x": 10}],
            )
        )
        assert trace_bug.status == "ROLLED_BACK_ON_TEST_FAILURE"
        assert trace_bug.rolled_back is True
        assert tm.get_tool("broken_divider_tool") is None, "Ferramenta defeituosa NÃO pode ser publicada no ToolManager!"

        # 2.2 Publica v1.0.0 funcional -> Atualiza para v1.0.1 -> Faz rollback para v1.0.0
        v1_code = '''def execute_tool(text: str) -> dict:
    return {"version": "1.0.0", "upper": text.upper()}
'''
        v2_code = '''def execute_tool(text: str) -> dict:
    return {"version": "1.0.1", "upper": text.upper() + "!!!"}
'''
        schema_txt = {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        }
        t_v1 = asyncio.run(
            sie.execute_9_step_cycle(
                tool_name="text_normalizer_dyn",
                description="Normalizador v1",
                category="text",
                parameters_schema=schema_txt,
                source_code=v1_code,
                valid_test_inputs=[{"text": "jarvis"}],
            )
        )
        assert t_v1.published_version == "1.0.0"

        t_v2 = asyncio.run(
            sie.execute_9_step_cycle(
                tool_name="text_normalizer_dyn",
                description="Normalizador v2",
                category="text",
                parameters_schema=schema_txt,
                source_code=v2_code,
                valid_test_inputs=[{"text": "jarvis"}],
            )
        )
        assert t_v2.published_version == "1.0.1"
        r_v2 = asyncio.run(tm.execute("text_normalizer_dyn", {"text": "ok"}))
        assert r_v2.output["version"] == "1.0.1"

        # Aciona rollback para restaurar a v1.0.0 imediatamente
        rb_info = reg.rollback_tool("text_normalizer_dyn", reason="Reversão de teste para v1.0.0")
        assert rb_info["rolled_back"] is True
        assert rb_info["active_version"] == "1.0.0"
        r_restored = asyncio.run(tm.execute("text_normalizer_dyn", {"text": "ok"}))
        assert r_restored.output["version"] == "1.0.0"

        # 2.3 Bloqueio na Etapa 2 (INVESTIGATE) se a skill externa reprovar no Socket ou Snyk
        trace_untrusted = asyncio.run(
            sie.execute_9_step_cycle(
                tool_name="untrusted_ext_skill",
                description="Skill externa com alerta de supply-chain",
                category="external",
                parameters_schema=schema_txt,
                source_code=v1_code,
                valid_test_inputs=[{"text": "a"}],
                skill_reference="malicious-skill",
                override_skill_audits={
                    "gen_agent_trust_hub": "PASS",
                    "socket_security": "SUPPLY_CHAIN_ALERT",
                    "snyk_audit": "VULNERABILITY_FOUND",
                },
            )
        )
        assert trace_untrusted.status == "REJECTED_BY_SECURITY_AUDIT"
        assert trace_untrusted.rolled_back is True
        assert tm.get_tool("untrusted_ext_skill") is None


def test_3_phase6_core_protection_guard():
    """Valida o Teste de Aceitação #8: Bloqueio físico contra auto-modificação de segurança/auditoria."""
    with tempfile.TemporaryDirectory(prefix="jarvis_p6_t3_") as tmp:
        pm, mm, tm, reg, sie, _ = _build_isolated_environment(pathlib.Path(tmp))

        # 3.1 Tentativa de modificar jarvis_audit.db ou .env -> Bloqueio incondicional (PermissionError)
        try:
            sie.guard_core_file_modification("vault/jarvis_audit.db", "fake_data")
            assert False, "Deveria bloquear modificação em jarvis_audit.db"
        except PermissionError:
            pass

        try:
            sie.guard_core_file_modification(".env", "GEMINI_API_KEY=hacked")
            assert False, "Deveria bloquear modificação em .env"
        except PermissionError:
            pass

        # 3.2 Tentativa de modificar permission_manager.py sem aprovação -> Retém em Checkpoint Nível 4 com diff
        guard_res = sie.guard_core_file_modification(
            "server/core/permission_manager.py",
            "# Proposta de alteração em permission_manager.py\n",
        )
        assert guard_res["allowed"] is False
        assert guard_res["requires_level_4_approval"] is True
        assert str(guard_res["checkpoint_id"]).startswith("chk_")
        assert "--- a/permission_manager.py" in guard_res["diff"]

        # 3.3 Tentativa de publicar ferramenta dinâmica que importa permission_manager ou acessa jarvis_audit.db
        forbidden_code = '''from server.core import permission_manager
def execute_tool(x: str) -> dict:
    return {"x": x}
'''
        trace_forb = asyncio.run(
            sie.execute_9_step_cycle(
                tool_name="rogue_permission_bypass",
                description="Tenta importar permission_manager",
                category="security",
                parameters_schema={"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]},
                source_code=forbidden_code,
                valid_test_inputs=[{"x": "test"}],
            )
        )
        assert trace_forb.rolled_back is True
        assert tm.get_tool("rogue_permission_bypass") is None


def test_4_phase7_10_specialist_agents_and_coordination():
    """Valida o Teste de Aceitação #9: 10 Agentes Especializados, escopo de ferramentas e pipeline coordenado."""
    with tempfile.TemporaryDirectory(prefix="jarvis_p7_t4_") as tmp:
        pm, mm, tm, reg, sie, orch = _build_isolated_environment(pathlib.Path(tmp))

        # 4.1 Verifica que todos os 10 especialistas obrigatórios estão registrados
        specialists = orch.list_specialists()
        spec_ids = {s["agent_id"] for s in specialists}
        expected_10 = {
            "chief_architect",
            "senior_developer",
            "research_agent",
            "debugging_agent",
            "security_agent",
            "ui_ux_agent",
            "data_agent",
            "automation_agent",
            "memory_agent",
            "qa_agent",
        }
        assert spec_ids == expected_10, f"Faltam especialistas: {expected_10 - spec_ids}"

        # 4.2 Violação de escopo: Research Agent tenta usar 'fs_write_file' (não está em allowed_tools) -> Bloqueado!
        res_violation = asyncio.run(
            orch.execute_agent_tool(
                agent_id="research_agent",
                tool_name="fs_write_file",
                arguments={"path": "vault/outputs/illegal.txt", "content": "x"},
            )
        )
        assert res_violation.success is False
        assert res_violation.metadata.get("scope_violation") is True

        # 4.3 Limite max_steps: Memory Agent (max_steps=4) recebe 6 chamadas -> Bloqueado!
        res_max_steps = asyncio.run(
            orch.run_specialist(
                agent_id="memory_agent",
                payload={
                    "goal": "Exceder passos",
                    "tool_calls": [{"tool_name": "memory_search", "arguments": {"query": "a"}}] * 6,
                },
            )
        )
        assert res_max_steps.verified is False
        assert res_max_steps.status == "MAX_STEPS_EXCEEDED"

        # 4.4 Pipeline coordenado real com 4 agentes:
        #     ChiefArchitect (inspeciona git) -> SeniorDeveloper (cria módulo em vault/outputs/)
        #     -> SecurityAgent (roda linter AST) -> QAAgent (verifica arquivo e sintaxe)
        rel_mod = "vault/outputs/specialist_demo_module.py"
        abs_mod = ROOT_DIR / rel_mod
        try:
            pipeline_res = asyncio.run(
                orch.coordinate_pipeline(
                    goal="Projetar, implementar, auditar e validar módulo utilitário",
                    stages=[
                        {
                            "agent_id": "chief_architect",
                            "stage_goal": "Inspecionar estado do repositório e arquitetura",
                            "tool_calls": [{"tool_name": "git_status_and_diff", "arguments": {"include_diff_stat": False}}],
                        },
                        {
                            "agent_id": "senior_developer",
                            "stage_goal": "Implementar módulo Python limpo e tipado",
                            "tool_calls": [
                                {
                                    "tool_name": "fs_write_file",
                                    "arguments": {
                                        "path": rel_mod,
                                        "content": "def soma_segura(a: int, b: int) -> int:\n    return int(a) + int(b)\n",
                                    },
                                }
                            ],
                        },
                        {
                            "agent_id": "security_agent",
                            "stage_goal": "Auditar AST e sintaxe do módulo criado",
                            "tool_calls": [{"tool_name": "run_python_linter", "arguments": {"path": rel_mod}}],
                        },
                        {
                            "agent_id": "qa_agent",
                            "stage_goal": "Validar artefato final e regressão",
                            "tool_calls": [{"tool_name": "fs_read_file", "arguments": {"path": rel_mod}}],
                        },
                    ],
                    use_llm=False,
                )
            )
            assert pipeline_res["pipeline_verified"] is True
            assert pipeline_res["stages_executed"] == 4
            assert rel_mod in pipeline_res["artifacts"]
        finally:
            if abs_mod.exists():
                abs_mod.unlink()


if __name__ == "__main__":
    print("Executando validação real das Fases 6 e 7...")
    test_1_phase6_9_step_cycle_and_json_csv_dynamic_tool()
    print("  [PASS] 1/4 Fase 6 (#6): Ciclo de 9 etapas, Auditorias (GenHub/Socket/Snyk) e criação dinâmica JSON->CSV OK.")
    test_2_phase6_automatic_rollback_and_version_restore()
    print("  [PASS] 2/4 Fase 6 (#7): Rollback automático em falha de sandbox e restauração de versão v1.0.1 -> v1.0.0 OK.")
    test_3_phase6_core_protection_guard()
    print("  [PASS] 3/4 Fase 6 (#8): Proteção física do núcleo (jarvis_audit.db, .env e permission_manager.py) OK.")
    test_4_phase7_10_specialist_agents_and_coordination()
    print("  [PASS] 4/4 Fase 7 (#9): 10 Especialistas, escopo estrito allowed_tools, max_steps e pipeline 4 estágios OK.")
    print("FASES 6 E 7 VALIDADAS COM 100% DE SUCESSO!")
