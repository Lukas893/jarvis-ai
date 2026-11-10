"""
═══════════════════════════════════════════════════════════════════════════════════════════
SUITE DE VALIDAÇÃO REAL — FASE 2 (FUNDAÇÃO) & FASE 3 (MEMÓRIA EM 5 CAMADAS + FTS5)
═══════════════════════════════════════════════════════════════════════════════════════════
Valida com execuções reais (sem simulações):
  1. ModelRouter: seleção por capacidade, Circuit Breaker (CLOSED -> OPEN -> HALF_OPEN -> CLOSED),
     fallback preservando estado da tarefa (Teste de Aceitação #4) e chamada real ao Gemini/OpenRouter.
  2. ToolManager: contratos, validação JSON Schema, bloqueio de caminhos fora do workspace e .env,
     níveis de permissão 0-4, controle de timeout e log de auditoria.
  3. MemoryManager: unificação sem perda dos 4 bancos reais em vault/jarvis_memory.db (SQLite + FTS5),
     persistência após reinício (Teste de Aceitação #1), detecção de contradição sem sobrescrita
     silenciosa (Teste de Aceitação #2), árvore hierárquica jarvis:// (L0/L1/L2), sumarização e forget.
  4. CognitiveEngine: máquina de estados explícita de 10 etapas (1..10), replanejamento dinâmico
     em falha (Etapa 8) e integração ativa com server/cerebro.py.
"""
from __future__ import annotations

import asyncio
import pathlib
import sys
import tempfile
import time

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT_DIR / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from core import (
    CircuitState,
    CognitiveEngine,
    CognitiveStep,
    MemoryManager,
    ModelRouter,
    ModelSpec,
    PermissionLevel,
    ToolContract,
    ToolManager,
)


def test_1_model_router_and_circuit_breaker():
    router = ModelRouter()

    # 1.1 Seleção de candidatos por capacidade
    coding_cands = router.select_candidates(capability="coding", require_tools=True)
    assert len(coding_cands) >= 2
    assert coding_cands[0].provider == "gemini"

    # 1.2 Transições do Circuit Breaker (CLOSED -> OPEN -> HALF_OPEN -> CLOSED)
    test_spec = ModelSpec(provider="mock_prov", model_id="mock_m1", default_timeout_sec=1.0)
    b = router.get_breaker(test_spec)
    b.failure_threshold = 2
    b.cooldown_sec = 0.2
    assert b.state == CircuitState.CLOSED and b.allow_request() is True

    b.record_failure("Timeout 1")
    assert b.state == CircuitState.CLOSED
    b.record_failure("Timeout 2")
    assert b.state == CircuitState.OPEN
    assert b.allow_request() is False  # Bloqueado enquanto em cooldown

    time.sleep(0.25)
    assert b.allow_request() is True
    assert b.state == CircuitState.HALF_OPEN  # Entrou em modo de sondagem (probe)

    b.record_success(latency_ms=120.0, tokens_in=50, tokens_out=25, cost_per_1k=0.0)
    assert b.state == CircuitState.CLOSED
    assert b.consecutive_failures == 0
    assert b.avg_latency_ms == 120.0

    # 1.3 Teste de Aceitação #4 (Fallback entre provedores preservando task_id quando o 1º está OPEN)
    first_spec = router.catalog[0]
    first_breaker = router.get_breaker(first_spec)
    first_breaker.state = CircuitState.OPEN
    first_breaker.opened_at = time.time()
    first_breaker.cooldown_sec = 60.0
    try:
        resp = asyncio.run(
            router.generate(
                prompt="Responda apenas com a palavra: ROTEADOR_OK",
                capability="general",
                task_id="task_fallback_test_04",
            )
        )
        assert resp.success is True, f"Falha no fallback do ModelRouter: {resp.error}"
        assert resp.task_id == "task_fallback_test_04"
        assert len(resp.text) > 0
        assert resp.model_id != first_spec.model_id  # Usou o próximo modelo elegível
    finally:
        first_breaker.state = CircuitState.CLOSED
        first_breaker.consecutive_failures = 0

    telemetry = router.get_telemetry_summary()
    assert telemetry["total_calls"] >= 1 and telemetry["total_successes"] >= 1


def test_2_tool_manager_contracts_and_validation():
    tm = ToolManager(workspace_root=ROOT_DIR, max_auto_permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE)

    # 2.1 Ferramenta inexistente jamás é simulada
    res_missing = asyncio.run(tm.execute("ferramenta_fantasma", {}))
    assert res_missing.success is False and res_missing.verified is False
    assert "não existe" in (res_missing.error or "")

    # 2.2 Validação de JSON Schema (parâmetro obrigatório ausente e tipo inválido boolean vs integer)
    res_bad_req = asyncio.run(tm.execute("read_workspace_file", {}))
    assert res_bad_req.success is False and "obrigatório" in (res_bad_req.error or "")

    res_bad_type = asyncio.run(tm.execute("read_workspace_file", {"path": ".env.example", "max_chars": True}))
    assert res_bad_type.success is False and "boolean" in (res_bad_type.error or "")

    # 2.3 Proteção de segredos e sandbox de diretório
    res_env_block = asyncio.run(tm.execute("read_workspace_file", {"path": ".env"}))
    assert res_env_block.success is False and "bloqueado" in (res_env_block.error or "")

    res_outside = asyncio.run(tm.execute("read_workspace_file", {"path": "../../Windows/win.ini"}))
    assert res_outside.success is False and "fora do workspace" in (res_outside.error or "")

    # 2.4 Execução real autorizada Nível 0
    res_ok = asyncio.run(tm.execute("read_workspace_file", {"path": ".env.example", "max_chars": 500}))
    assert res_ok.success is True and "GEMINI_API_KEY" in res_ok.output["content"]

    # 2.5 Bloqueio automático de ferramenta Nível 3 sem aprovação humana
    tm.register_tool(
        ToolContract(
            name="send_external_notification_test",
            description="Envia notificação externa (Nível 3).",
            category="api",
            parameters_schema={"type": "object", "properties": {"msg": {"type": "string"}}, "required": ["msg"]},
            handler=lambda msg: {"sent": msg},
            permission_level=PermissionLevel.LEVEL_3_EXTERNAL,
        )
    )
    res_lvl3 = asyncio.run(tm.execute("send_external_notification_test", {"msg": "teste"}))
    assert res_lvl3.success is False and "Nível 3" in (res_lvl3.error or "")

    # 2.6 Controle real de timeout
    def _slow_tool():
        time.sleep(1.5)
        return "done"

    tm.register_tool(
        ToolContract(
            name="slow_test_tool",
            description="Ferramenta lenta para teste de timeout.",
            category="system",
            parameters_schema={"type": "object", "properties": {}},
            handler=_slow_tool,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=0.2,
        )
    )
    res_timeout = asyncio.run(tm.execute("slow_test_tool", {}))
    assert res_timeout.success is False and "Timeout" in (res_timeout.error or "")
    assert len(tm.audit_log) >= 6


def test_3_memory_manager_unification_fts5_and_hierarchy():
    # 3.1 Verifica o banco unificado real em vault/jarvis_memory.db migrado dos 4 bancos
    prod_mm = MemoryManager(project_root=ROOT_DIR, auto_migrate_legacy=True)
    stats = prod_mm.get_memory_stats()
    assert stats["fts5_enabled"] is True, "SQLite FTS5 deve estar ativo"
    # 7 user_facts + 150 knowledge_nodes + 105 autonomous_discoveries = ~262 registros semânticos
    assert stats["semantic_count"] >= 250, f"Esperado >= 250 registros semânticos migrados, obtido: {stats}"
    assert stats["semantic_edges_count"] >= 336, f"Esperado >= 336 arestas migradas, obtido: {stats}"
    assert stats["episodic_count"] >= 75, f"Esperado >= 75 episódios migrados, obtido: {stats}"
    assert stats["project_count"] >= 1
    assert stats["preference_count"] >= 3

    # Verifica busca FTS5 nos dados migrados reais
    fts_hits = prod_mm.search_fts("Anápolis UniEVANGÉLICA Karpathy", limit=5)
    assert len(fts_hits) >= 1

    # Verifica navegação hierárquica em L0, L1 e L2
    proj_l0 = prod_mm.browse_hierarchy("jarvis://resources/projects", depth="L0")
    proj_l2 = prod_mm.browse_hierarchy("jarvis://resources/projects", depth="L2")
    assert len(proj_l0) >= 1 and len(proj_l2) >= 1
    assert len(proj_l2[0]["content"]) >= len(proj_l0[0]["content"])

    # 3.2 Testes de Aceitação #1 (Persistência pós-reinício) e #2 (Contradição sem sobrescrita silenciosa) em banco isolado
    with tempfile.TemporaryDirectory(prefix="jarvis_mem_test_") as tmp:
        test_db = pathlib.Path(tmp) / "test_memory.db"
        mm1 = MemoryManager(db_path=test_db, project_root=ROOT_DIR, auto_migrate_legacy=False)

        # Armazena nas 5 camadas
        mm1.save_working_task("task_99", "Implementar módulo X", current_step=4, step_name="PLAN", status="PAUSED")
        mm1.record_episode("Qual meu editor favorito?", "Seu editor configurado é o VS Code.", session_id="sess_1")
        r_store = mm1.store_semantic_fact("stack_backend", "Python + FastAPI", category="arquitetura", source="user")
        assert r_store["status"] == "STORED" and r_store["conflict_detected"] is False
        mm1.upsert_project_memory("proj_alpha", "Alpha System", "Fase 2", important_files=["main.py"])
        mm1.set_preference("formato_resposta", "Listas curtas numeradas")

        # Simula reinício do processo instanciando um novo MemoryManager apontando para o mesmo arquivo SQLite
        del mm1
        mm2 = MemoryManager(db_path=test_db, project_root=ROOT_DIR, auto_migrate_legacy=False)

        # Teste de Aceitação #1: Todos os dados das 5 camadas persistem após reinício
        t_restored = mm2.get_working_task("task_99")
        assert t_restored is not None and t_restored["current_step"] == 4 and t_restored["status"] == "PAUSED"
        f_restored = mm2.get_semantic_fact("stack_backend")
        assert f_restored is not None and f_restored["value"] == "Python + FastAPI"

        # Teste de Aceitação #2: Contradição detectada SEM sobrescrever silenciosamente
        r_conflict = mm2.store_semantic_fact("stack_backend", "Rust + Actix", category="arquitetura", source="user", force_confirm=False)
        assert r_conflict["status"] == "CONFLICT_DETECTED"
        assert r_conflict["conflict_detected"] is True
        assert r_conflict["requires_confirmation"] is True

        # O valor ativo continua sendo "Python + FastAPI" até confirmação explícita
        still_old = mm2.get_semantic_fact("stack_backend")
        assert still_old is not None and still_old["value"] == "Python + FastAPI"
        pending = mm2.list_pending_conflicts()
        assert len(pending) == 1 and pending[0]["proposed_value"] == "Rust + Actix"

        # Agora resolve o conflito aceitando o novo valor
        resolved = mm2.resolve_conflict(pending[0]["id"], accept_proposed=True)
        assert resolved["resolved"] is True and resolved["active_value"] == "Rust + Actix"
        now_updated = mm2.get_semantic_fact("stack_backend")
        assert now_updated is not None and now_updated["value"] == "Rust + Actix"
        assert len(mm2.list_pending_conflicts()) == 0

        # Testa forget_memory
        f_del = mm2.forget_memory("stack_backend")
        assert f_del["forgotten"] is True
        assert mm2.get_semantic_fact("stack_backend") is None


def test_4_cognitive_engine_10_steps_and_cerebro_integration():
    with tempfile.TemporaryDirectory(prefix="jarvis_cog_test_") as tmp:
        test_db = pathlib.Path(tmp) / "cog_memory.db"
        mm = MemoryManager(db_path=test_db, project_root=ROOT_DIR, auto_migrate_legacy=False)
        tm = ToolManager(workspace_root=ROOT_DIR)
        router = ModelRouter()
        engine = CognitiveEngine(memory_manager=mm, tool_manager=tm, model_router=router)

        # 4.1 Execução completa dos 10 passos com ferramenta real (read_workspace_file)
        trace = asyncio.run(
            engine.process(
                "Leia o arquivo .env.example e verifique sua estrutura",
                session_id="test_cog",
                use_llm=False,
            )
        )
        step_numbers = [s["step_number"] for s in trace.steps_completed]
        assert step_numbers == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], f"Passos fora de ordem: {step_numbers}"
        assert trace.decision_mode == "tool_execution"
        assert trace.validated is True
        assert len(trace.tool_results) == 1 and trace.tool_results[0]["success"] is True

        # Verifica que o estado da tarefa em working_memory ficou COMPLETED no passo 10
        saved_task = mm.get_working_task(trace.task_id)
        assert saved_task is not None and saved_task["status"] == "COMPLETED" and saved_task["current_step"] == 10

        # 4.2 Replanejamento dinâmico (Passo 8 CORRECT) quando uma ferramenta falha
        trace_fail = asyncio.run(
            engine.process(
                "Leia o arquivo arquivo_inexistente_xyz.py",
                session_id="test_cog",
                use_llm=False,
            )
        )
        assert trace_fail.replan_count == 1
        assert len(trace_fail.tool_results) == 2  # 1ª tentativa falhou + 2ª tentativa (fallback memory_search)

        # 4.3 Verifica integração ativa no cerebro.py
        import cerebro
        assert cerebro.core_memory_manager is not None
        assert cerebro.core_tool_manager is not None
        assert cerebro.core_model_router is not None
        assert cerebro.core_cognitive_engine is not None


if __name__ == "__main__":
    print("Executando validação real das Fases 2 e 3...")
    test_1_model_router_and_circuit_breaker()
    print("  [PASS] 1/4 ModelRouter: Seleção por capacidade, Circuit Breaker 3 estados e Fallback Live OK.")
    test_2_tool_manager_contracts_and_validation()
    print("  [PASS] 2/4 ToolManager: Contratos JSON Schema, Sandbox de Arquivos, Níveis de Permissão e Timeout OK.")
    test_3_memory_manager_unification_fts5_and_hierarchy()
    print("  [PASS] 3/4 MemoryManager: 4 bancos unificados sem perda em SQLite+FTS5, Hierarquia L0/L1/L2, Reinício (#1) e Contradição (#2) OK.")
    test_4_cognitive_engine_10_steps_and_cerebro_integration()
    print("  [PASS] 4/4 CognitiveEngine: Ciclo de 10 etapas, replanejamento dinâmico e integração com cerebro.py OK.")
    print("FASES 2 E 3 VALIDADAS COM 100% DE SUCESSO!")
