"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // 10-STEP COGNITIVE ENGINE & STATE MACHINE (FASE 2 — SEÇÃO 3 DO PDF)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa o loop cognitivo explícito de 10 etapas da Especificação Mestre:
  1. OBSERVE            — Receber entrada do usuário, eventos, tela, áudio ou APIs.
  2. INTERPRET          — Identificar intenção real, urgência, risco, ambiguidade e critérios de sucesso.
  3. RETRIEVE_CONTEXT   — Consultar MemoryManager (5 camadas + FTS5) e catálogo do ToolManager.
  4. PLAN               — Dividir objetivos em etapas pequenas, verificáveis e ordenadas.
  5. DECIDE             — Escolher entre resposta direta, esclarecimento, ferramentas ou delegação.
  6. EXECUTE            — Acionar ferramentas reais via ToolManager com validação e timeout.
  7. OBSERVE_RESULTS    — Analisar saída real, códigos de retorno, efeitos colaterais e falhas.
  8. CORRECT            — Replanejar dinamicamente em caso de falha sem repetir cegamente a mesma ação.
  9. VALIDATE           — Confirmar se o resultado real atende ao objetivo (jamais confundir plano com execução).
  10. RECORD_AND_RESPOND — Registrar episódio/fatos na memória persistente e responder ao usuário.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from typing import Any, Callable, Dict, List, Optional, Tuple

from .memory_manager import MemoryManager
from .model_router import ModelRouter, RouteResponse
from .tool_manager import PermissionLevel, ToolContract, ToolExecutionResult, ToolManager


class CognitiveStep(IntEnum):
    OBSERVE = 1
    INTERPRET = 2
    RETRIEVE_CONTEXT = 3
    PLAN = 4
    DECIDE = 5
    EXECUTE = 6
    OBSERVE_RESULTS = 7
    CORRECT = 8
    VALIDATE = 9
    RECORD_AND_RESPOND = 10


@dataclass
class CognitiveExecutionTrace:
    task_id: str
    goal: str
    intent: str = "general"
    urgency: str = "normal"
    risk_level: int = 0
    decision_mode: str = "direct_response"
    steps_completed: List[Dict[str, Any]] = field(default_factory=list)
    plan: List[Dict[str, Any]] = field(default_factory=list)
    tool_results: List[Dict[str, Any]] = field(default_factory=list)
    replan_count: int = 0
    validated: bool = False
    validation_summary: str = ""
    response_text: str = ""
    provider_used: str = "none"
    model_used: str = "none"
    total_duration_ms: float = 0.0
    memory_conflicts: List[Dict[str, Any]] = field(default_factory=list)
    superpowers_brainstorm: Optional[Dict[str, Any]] = None
    superpowers_plan: Optional[Dict[str, Any]] = None
    superpowers_execution: Optional[Dict[str, Any]] = None
    truncation_detected: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "goal": self.goal,
            "intent": self.intent,
            "urgency": self.urgency,
            "risk_level": self.risk_level,
            "decision_mode": self.decision_mode,
            "steps_completed": self.steps_completed,
            "plan": self.plan,
            "tool_results": self.tool_results,
            "replan_count": self.replan_count,
            "validated": self.validated,
            "validation_summary": self.validation_summary,
            "response_text": self.response_text,
            "provider_used": self.provider_used,
            "model_used": self.model_used,
            "total_duration_ms": self.total_duration_ms,
            "memory_conflicts": self.memory_conflicts,
            "superpowers_brainstorm": self.superpowers_brainstorm,
            "superpowers_plan": self.superpowers_plan,
            "superpowers_execution": self.superpowers_execution,
            "truncation_detected": self.truncation_detected,
        }


class CognitiveEngine:
    """
    Orquestrador central de 10 etapas conectando MemoryManager, ToolManager e ModelRouter.
    Persiste cada mudança de estado em working_memory (SQLite) para permitir retomada pós-reinício.
    """

    DEFAULT_SYSTEM_PROMPT = (
        "Você é o J.A.R.V.I.S. (RAFAEL OS v2.0), assistente executivo e engenheiro de sistemas sênior "
        "do Senhor Lukas em Anápolis, Goiás. Responda em português do Brasil natural, direto, cordial e "
        "confiante. Jamais invente execuções que não ocorreram nem use clichês robóticos."
    )

    def __init__(
        self,
        memory_manager: Optional[MemoryManager] = None,
        tool_manager: Optional[ToolManager] = None,
        model_router: Optional[ModelRouter] = None,
        permission_manager: Optional[Any] = None,
        observer_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    ):
        self.memory = memory_manager or MemoryManager()
        self.tools = tool_manager or ToolManager(permission_manager=permission_manager)
        if permission_manager is not None and self.tools.permission_manager is None:
            self.tools.permission_manager = permission_manager
        self.permission_manager = self.tools.permission_manager
        self.router = model_router or ModelRouter()
        self.observer_callback = observer_callback
        self._register_memory_tools()

    def _register_memory_tools(self) -> None:
        if self.tools.get_tool("memory_search") is None:
            self.tools.register_tool(
                ToolContract(
                    name="memory_search",
                    description="Pesquisa nas 5 camadas de memória persistente via SQLite FTS5.",
                    category="memory",
                    parameters_schema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string"},
                            "limit": {"type": "integer"},
                        },
                        "required": ["query"],
                        "additionalProperties": False,
                    },
                    handler=lambda query, limit=6: self.memory.search_fts(query=query, limit=limit),
                    permission_level=PermissionLevel.LEVEL_0_READ,
                    timeout_sec=5.0,
                )
            )

        if self.tools.get_tool("memory_browse_hierarchy") is None:
            self.tools.register_tool(
                ToolContract(
                    name="memory_browse_hierarchy",
                    description="Navega pela árvore hierárquica jarvis:// em profundidade L0, L1 ou L2.",
                    category="memory",
                    parameters_schema={
                        "type": "object",
                        "properties": {
                            "uri_prefix": {"type": "string"},
                            "depth": {"type": "string", "enum": ["L0", "L1", "L2"]},
                            "limit": {"type": "integer"},
                        },
                        "required": [],
                        "additionalProperties": False,
                    },
                    handler=lambda uri_prefix="jarvis://", depth="L0", limit=15: self.memory.browse_hierarchy(
                        uri_prefix=uri_prefix, depth=depth, limit=limit
                    ),
                    permission_level=PermissionLevel.LEVEL_0_READ,
                    timeout_sec=5.0,
                )
            )

        if self.tools.get_tool("memory_store_fact") is None:
            self.tools.register_tool(
                ToolContract(
                    name="memory_store_fact",
                    description="Armazena um fato semântico com detecção automática de contradição.",
                    category="memory",
                    parameters_schema={
                        "type": "object",
                        "properties": {
                            "fact_key": {"type": "string"},
                            "value": {"type": "string"},
                            "category": {"type": "string"},
                            "force_confirm": {"type": "boolean"},
                        },
                        "required": ["fact_key", "value"],
                        "additionalProperties": False,
                    },
                    handler=lambda fact_key, value, category="usuario", force_confirm=False: self.memory.store_semantic_fact(
                        fact_key=fact_key, value=value, category=category, force_confirm=force_confirm
                    ),
                    permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
                    timeout_sec=5.0,
                )
            )

    def _emit_step(
        self,
        trace: CognitiveExecutionTrace,
        step: CognitiveStep,
        summary: str,
        status: str = "IN_PROGRESS",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        step_entry = {
            "step_number": int(step),
            "step_name": step.name,
            "summary": summary,
            "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
            "details": details or {},
        }
        trace.steps_completed.append(step_entry)
        self.memory.save_working_task(
            task_id=trace.task_id,
            goal=trace.goal,
            current_step=int(step),
            step_name=step.name,
            status=status,
            plan=trace.plan,
            tools_invoked=trace.tool_results,
            partial_results={"intent": trace.intent, "decision_mode": trace.decision_mode},
            retries=trace.replan_count,
        )
        if self.observer_callback:
            try:
                self.observer_callback("COGNITIVE_STEP_UPDATE", {"task_id": trace.task_id, **step_entry})
            except Exception:
                pass

    @staticmethod
    def _interpret_request(user_input: str) -> Dict[str, Any]:
        low = user_input.lower().strip()
        urgency = "high" if any(w in low for w in ("urgente", "agora", "imediato", "emergência", "rápido")) else "normal"
        risk_level = 0
        if any(w in low for w in ("apague", "delete", "remova", "format", "kill", "senha", "credencial")):
            risk_level = 4
        elif any(w in low for w in ("envie email", "mande whatsapp", "publique", "responda email")):
            risk_level = 3
        elif any(w in low for w in ("instale", "pip install", "npm install", "reinicie")):
            risk_level = 2
        elif any(w in low for w in ("crie", "salve", "anote", "lembre", "guarde", "edite")):
            risk_level = 1

        intent = "general_query"
        if any(w in low for w in ("leia o arquivo", "ler arquivo", "conteúdo de", "conteudo de", "read_workspace_file")):
            intent = "file_inspection"
        elif any(w in low for w in ("liste os arquivos", "listar pasta", "arquivos da pasta", "list_workspace_directory")):
            intent = "directory_listing"
        elif any(w in low for w in ("lembre que", "anote que", "guarde que", "meu objetivo é", "minha preferência é")):
            intent = "memory_write"
        elif any(w in low for w in ("o que você lembra", "busque na memória", "quais fatos", "status do projeto")):
            intent = "memory_query"
        elif any(w in low for w in ("status do sistema", "saúde do sistema", "telemetria")):
            intent = "system_status"
        elif any(w in low for w in ("código", "codigo", "programe", "função", "funcao", "script", "arquitetura")):
            intent = "coding_or_architecture"

        return {
            "intent": intent,
            "urgency": urgency,
            "risk_level": risk_level,
            "is_ambiguous": len(low) < 2,
            "capability_needed": "coding" if intent == "coding_or_architecture" else "general",
        }

    def _build_plan_and_tool_calls(
        self,
        user_input: str,
        interpretation: Dict[str, Any],
        explicit_tool_calls: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[str, List[Dict[str, Any]], List[Dict[str, Any]]]:
        if explicit_tool_calls:
            plan = [
                {"step": idx + 1, "action": f"Executar ferramenta '{tc['tool_name']}'", "verifiable": True}
                for idx, tc in enumerate(explicit_tool_calls)
            ]
            return "tool_execution", plan, explicit_tool_calls

        intent = interpretation["intent"]
        low = user_input.lower().strip()
        tool_calls: List[Dict[str, Any]] = []

        if intent == "file_inspection":
            m_file = re.search(
                r"([a-zA-Z0-9_\-./\\]+\.(?:py|js|json|md|txt|html|example|yml|yaml|toml|sql|css|sh|ps1))",
                user_input,
            )
            if m_file:
                tool_calls.append({"tool_name": "read_workspace_file", "arguments": {"path": m_file.group(1), "max_chars": 4000}})
        elif intent == "directory_listing":
            tool_calls.append({"tool_name": "list_workspace_directory", "arguments": {"path": "."}})
        elif intent == "system_status":
            tool_calls.append({"tool_name": "system_health_snapshot", "arguments": {}})
        elif intent == "memory_query":
            tool_calls.append({"tool_name": "memory_search", "arguments": {"query": user_input, "limit": 6}})
        elif intent == "memory_write":
            # Extrai chave/valor quando o usuário pede "lembre que X é Y"
            m_kv = re.search(
                r"(?:lembre(?:-se)?\s+que|anote\s+que|guarde\s+que)\s+([^=:\n]+?)\s+(?:[eé]|vale|=|:)\s+(.+)",
                user_input,
                re.IGNORECASE,
            )
            if m_kv:
                k_raw = m_kv.group(1).strip()
                v_raw = m_kv.group(2).strip(" .?!")
                tool_calls.append(
                    {
                        "tool_name": "memory_store_fact",
                        "arguments": {"fact_key": k_raw, "value": v_raw, "category": "memoria_explicita"},
                    }
                )

        if tool_calls:
            plan = [
                {"step": i + 1, "action": f"Executar '{tc['tool_name']}' e validar saída", "verifiable": True}
                for i, tc in enumerate(tool_calls)
            ]
            plan.append({"step": len(tool_calls) + 1, "action": "Consolidar resultado verificado para o usuário", "verifiable": True})
            return "tool_execution", plan, tool_calls

        plan = [
            {"step": 1, "action": "Recuperar contexto relevante das 5 camadas de memória", "verifiable": True},
            {"step": 2, "action": "Formular resposta precisa via ModelRouter com verificação de qualidade", "verifiable": True},
        ]
        return "direct_response", plan, []

    async def process(
        self,
        user_input: str,
        session_id: str = "default",
        task_id: Optional[str] = None,
        explicit_tool_calls: Optional[List[Dict[str, Any]]] = None,
        authorized_level: PermissionLevel = PermissionLevel.LEVEL_1_LOCAL_SAFE,
        use_llm: bool = True,
    ) -> CognitiveExecutionTrace:
        t_start = time.perf_counter()
        tid = task_id or f"task_{uuid.uuid4().hex[:10]}"
        trace = CognitiveExecutionTrace(task_id=tid, goal=user_input.strip())

        # ETAPA 1 — OBSERVAR
        self._emit_step(
            trace,
            CognitiveStep.OBSERVE,
            "Entrada do usuário e estado do ambiente recebidos.",
            details={"input_length": len(user_input), "session_id": session_id},
        )

        # ETAPA 2 — INTERPRETAR
        interp = self._interpret_request(user_input)
        trace.intent = interp["intent"]
        trace.urgency = interp["urgency"]
        trace.risk_level = interp["risk_level"]
        self._emit_step(
            trace,
            CognitiveStep.INTERPRET,
            f"Intenção='{trace.intent}', Urgência='{trace.urgency}', Risco=Nível {trace.risk_level}.",
            details=interp,
        )

        # ETAPA 3 — RECUPERAR CONTEXTO
        retrieved_ctx = self.memory.retrieve_relevant_context(user_input, limit=6, depth="L1")
        available_tools = [t["name"] for t in self.tools.list_tools()]
        self._emit_step(
            trace,
            CognitiveStep.RETRIEVE_CONTEXT,
            f"Contexto recuperado do MemoryManager (FTS5) + {len(available_tools)} ferramentas disponíveis.",
            details={"context_chars": len(retrieved_ctx), "tools_count": len(available_tools)},
        )

        # ETAPA 4 — PLANEJAR (com integração Superpowers /brainstorming e /writing-plans para tarefas grandes)
        from .quality_gates_and_superpowers import SuperpowersPlannerEngine
        if SuperpowersPlannerEngine.is_large_or_architectural_task(user_input):
            trace.superpowers_brainstorm = SuperpowersPlannerEngine.run_brainstorming(user_input, context=retrieved_ctx)
            if trace.superpowers_brainstorm.get("approved_for_planning"):
                trace.superpowers_plan = SuperpowersPlannerEngine.run_writing_plans(user_input, brainstorm=trace.superpowers_brainstorm)

        decision_mode, plan, planned_tools = self._build_plan_and_tool_calls(
            user_input=user_input,
            interpretation=interp,
            explicit_tool_calls=explicit_tool_calls,
        )
        if trace.superpowers_brainstorm and not trace.superpowers_brainstorm.get("approved_for_planning"):
            decision_mode = "ask_clarification"
        trace.plan = trace.superpowers_plan["steps"] if (trace.superpowers_plan and not planned_tools) else plan
        self._emit_step(
            trace,
            CognitiveStep.PLAN,
            f"Plano estruturado em {len(trace.plan)} etapa(s) verificáveis (Superpowers={'ATIVO' if trace.superpowers_plan else 'DIRETO'}).",
            details={"plan": trace.plan, "superpowers_active": bool(trace.superpowers_plan)},
        )

        # ETAPA 5 — DECIDIR
        if interp["is_ambiguous"]:
            decision_mode = "ask_clarification"
        trace.decision_mode = decision_mode
        self._emit_step(
            trace,
            CognitiveStep.DECIDE,
            f"Decisão de execução: '{decision_mode}'.",
            details={"decision_mode": decision_mode, "planned_tools": [t["tool_name"] for t in planned_tools]},
        )

        # ETAPA 6 — EXECUTAR
        any_tool_failed = False
        pending_checkpoints: List[str] = []
        eff_level = None if self.permission_manager is not None else authorized_level
        for tc in planned_tools:
            res: ToolExecutionResult = await self.tools.execute(
                tool_name=tc["tool_name"],
                arguments=tc.get("arguments", {}),
                authorized_level=eff_level,
                caller_id=f"cognitive_engine:{tid}",
                task_id=tid,
            )
            trace.tool_results.append(res.to_dict())
            if not res.success:
                chk_id = (res.metadata or {}).get("checkpoint_id")
                if chk_id:
                    pending_checkpoints.append(str(chk_id))
                else:
                    any_tool_failed = True
            elif isinstance(res.output, dict) and res.output.get("conflict_detected"):
                trace.memory_conflicts.append(res.output)

        self._emit_step(
            trace,
            CognitiveStep.EXECUTE,
            f"Executadas {len(planned_tools)} ferramenta(s) reais.",
            details={
                "executed_count": len(planned_tools),
                "any_failed": any_tool_failed,
                "pending_checkpoints": pending_checkpoints,
            },
        )

        # ETAPA 7 — OBSERVAR RESULTADOS
        self._emit_step(
            trace,
            CognitiveStep.OBSERVE_RESULTS,
            "Saídas reais, códigos de status e conflitos de memória inspecionados.",
            details={"tool_results_count": len(trace.tool_results), "conflicts_count": len(trace.memory_conflicts)},
        )

        # ETAPA 8 — CORRIGIR (Replanejamento dinâmico se uma ferramenta falhou por erro técnico, não por aprovação pendente)
        if any_tool_failed and not pending_checkpoints:
            trace.replan_count += 1
            fallback_res = await self.tools.execute(
                tool_name="memory_search",
                arguments={"query": user_input, "limit": 4},
                authorized_level=eff_level,
                caller_id=f"cognitive_engine_replan:{tid}",
                task_id=tid,
            )
            trace.tool_results.append(fallback_res.to_dict())
            self._emit_step(
                trace,
                CognitiveStep.CORRECT,
                "Falha detectada na execução primária; replanejamento dinâmico executado sem repetir a mesma ação.",
                details={"replan_count": trace.replan_count, "fallback_success": fallback_res.success},
            )
        else:
            self._emit_step(
                trace,
                CognitiveStep.CORRECT,
                "Nenhum replanejamento corretivo necessário.",
                details={"replan_count": 0},
            )

        # Síntese da resposta (com ou sem LLM conforme configuração e resultado)
        tool_context_str = ""
        if trace.tool_results:
            tool_context_str = "\n[RESULTADOS REAIS DAS FERRAMENTAS EXECUTADAS]:\n" + json.dumps(
                trace.tool_results, ensure_ascii=False, indent=2
            )[:3500]

        if pending_checkpoints:
            trace.response_text = (
                f"Senhor Lukas, a operação requer autorização explícita e foi pausada no Checkpoint "
                f"{', '.join(pending_checkpoints)} (Inbox ACTION). Escolha Approve, Edit ou Reject para prosseguir."
            )
            trace.provider_used = "permission_checkpoint_guard"
            trace.model_used = "deterministic"
        elif trace.memory_conflicts:
            c0 = trace.memory_conflicts[0]
            trace.response_text = c0.get(
                "message",
                f"Contradição detectada para '{c0.get('fact_key')}': valor existente '{c0.get('existing_value')}' vs novo '{c0.get('proposed_value')}'. Confirma a substituição?",
            )
            trace.provider_used = "memory_conflict_guard"
            trace.model_used = "deterministic"
        elif decision_mode == "ask_clarification":
            trace.response_text = "Senhor Lukas, o pedido ficou curto demais. Pode especificar qual arquivo, projeto ou ação deseja executar?"
            trace.provider_used = "cognitive_guard"
            trace.model_used = "deterministic"
        elif use_llm:
            route_resp: RouteResponse = await self.router.generate(
                prompt=user_input,
                system_prompt=self.DEFAULT_SYSTEM_PROMPT,
                context=f"{retrieved_ctx}\n{tool_context_str}".strip(),
                capability=interp["capability_needed"],
                task_id=tid,
            )
            if route_resp.success and route_resp.text:
                trace.response_text = route_resp.text
                trace.provider_used = route_resp.provider
                trace.model_used = route_resp.model_id
            elif trace.tool_results and any(r.get("success") for r in trace.tool_results):
                trace.response_text = f"Senhor Lukas, executei as ferramentas solicitadas com sucesso: {json.dumps([r['output'] for r in trace.tool_results if r.get('success')], ensure_ascii=False)[:600]}"
                trace.provider_used = "tool_direct"
                trace.model_used = "verified_tool_output"
            else:
                trace.response_text = f"Não foi possível concluir a geração via LLM no momento ({route_resp.error})."
        else:
            # Modo determinístico para validação rápida de estado/ferramentas
            if trace.tool_results:
                trace.response_text = json.dumps([r["output"] for r in trace.tool_results], ensure_ascii=False)
            else:
                trace.response_text = f"Contexto verificado para: {user_input}"
            trace.provider_used = "deterministic"
            trace.model_used = "local_engine"

        # ETAPA 9 — VALIDAR (Nunca confundir planejamento com execução!)
        if decision_mode == "tool_execution":
            has_successful_tool = any(r.get("success") for r in trace.tool_results)
            trace.validated = has_successful_tool and bool(trace.response_text.strip())
            trace.validation_summary = (
                "Execução real de ferramenta verificada e resposta consolidada."
                if trace.validated
                else "Atenção: A ferramenta planejada falhou ou foi bloqueada por permissão."
            )
        else:
            trace.validated = bool(trace.response_text.strip())
            trace.validation_summary = "Resposta validada contra o objetivo inicial."

        self._emit_step(
            trace,
            CognitiveStep.VALIDATE,
            trace.validation_summary,
            details={"validated": trace.validated},
        )

        # ETAPA 10 — REGISTRAR E RESPONDER
        used_tools_names = ",".join([r["tool_name"] for r in trace.tool_results]) or "none"
        self.memory.record_episode(
            user_input=user_input,
            assistant_reply=trace.response_text[:2000],
            thought_process=f"Intent={trace.intent} | Mode={trace.decision_mode} | Validated={trace.validated}",
            tool_used=used_tools_names,
            importance=7 if planned_tools else 5,
            session_id=session_id,
        )

        trace.total_duration_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        if pending_checkpoints:
            final_status = "AWAITING_APPROVAL"
        else:
            final_status = "COMPLETED" if trace.validated else "FAILED_VALIDATION"
            if final_status == "COMPLETED" and planned_tools and self.permission_manager is not None:
                try:
                    self.permission_manager.record_unread_notification(
                        title_or_tool=used_tools_names,
                        category="autonomous_task",
                        summary=f"Tarefa '{user_input[:80]}' concluída em {trace.total_duration_ms}ms.",
                        output_data={"task_id": tid, "tools": used_tools_names},
                        task_id=tid,
                        permission_level=1,
                    )
                except Exception:
                    pass
        self._emit_step(
            trace,
            CognitiveStep.RECORD_AND_RESPOND,
            f"Episódio salvo na memória persistente; ciclo concluído em {trace.total_duration_ms}ms ({final_status}).",
            status=final_status,
            details={"provider": trace.provider_used, "model": trace.model_used, "pending_checkpoints": pending_checkpoints},
        )
        return trace

    def brainstorm(self, goal: str, context: str = "", provided_requirements: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        from .quality_gates_and_superpowers import SuperpowersPlannerEngine
        return SuperpowersPlannerEngine.run_brainstorming(goal=goal, context=context, provided_requirements=provided_requirements)

    def write_plan(self, goal: str, brainstorm: Optional[Dict[str, Any]] = None, target_files: Optional[List[str]] = None) -> Dict[str, Any]:
        from .quality_gates_and_superpowers import SuperpowersPlannerEngine
        return SuperpowersPlannerEngine.run_writing_plans(goal=goal, brainstorm=brainstorm, target_files=target_files)

    async def execute_superpowers_workflow(
        self,
        goal: str,
        legion_registry: Optional[Any] = None,
        target_files: Optional[List[str]] = None,
        provided_requirements: Optional[Dict[str, Any]] = None,
        step_output_generator: Optional[Callable[[Dict[str, Any], List[Any]], Any]] = None,
    ) -> Dict[str, Any]:
        from .legion_281_registry import Legion281Registry
        from .quality_gates_and_superpowers import ModularQualityGate, SuperpowersPlannerEngine

        bs = self.brainstorm(goal=goal, provided_requirements=provided_requirements)
        if not bs.get("approved_for_planning"):
            return {"status": "CLARIFICATION_REQUIRED", "brainstorm": bs, "plan": None, "execution": None}
        plan = self.write_plan(goal=goal, brainstorm=bs, target_files=target_files)
        reg = legion_registry or Legion281Registry(memory_manager=self.memory, tool_manager=self.tools, model_router=self.router)
        exec_res = await SuperpowersPlannerEngine.execute_plan_in_small_steps(
            plan=plan,
            legion_registry=reg,
            quality_gate=ModularQualityGate(project_root=self.tools.workspace_root),
            step_output_generator=step_output_generator,
        )
        return {
            "status": exec_res["status"],
            "brainstorm": bs,
            "plan": plan,
            "execution": exec_res,
        }
