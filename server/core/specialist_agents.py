"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // 10 SPECIALIST AGENTS & COORDINATOR (FASE 7 — SEÇÃO 6 DO PDF)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa os 10 Agentes Especializados coordenados pelo núcleo do J.A.R.V.I.S.:
  1. chief_architect   (Chief Architect)
  2. senior_developer  (Senior Developer)
  3. research_agent    (Research Agent)
  4. debugging_agent   (Debugging Agent)
  5. security_agent    (Security Agent)
  6. ui_ux_agent       (UI/UX Agent)
  7. data_agent        (Data Agent)
  8. automation_agent  (Automation Agent)
  9. memory_agent      (Memory Agent)
  10. qa_agent         (QA Agent)

Regras de Coordenação (Seção 6):
  - Cada agente possui contrato explícito de entrada/saída, lista estrita de ferramentas
    permitidas (allowed_tools), limite máximo de passos (max_steps) e timeout.
  - Nenhum agente pode invocar ferramentas fora de sua lista allowed_tools.
  - O orquestrador consolida as saídas dos agentes em uma resposta executiva única.
"""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from .memory_manager import MemoryManager
from .model_router import ModelRouter
from .permission_manager import PermissionManager
from .tool_manager import PermissionLevel, ToolExecutionResult, ToolManager


@dataclass
class SpecialistContract:
    agent_id: str
    role_title: str
    responsibility: str
    allowed_tools: List[str]
    preferred_capability: str = "reasoning"
    max_steps: int = 5
    timeout_sec: float = 20.0
    input_schema: Dict[str, Any] = field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "goal": {"type": "string"},
                "context": {"type": "string"},
                "tool_calls": {"type": "array"},
            },
            "required": ["goal"],
        }
    )
    output_schema: Dict[str, Any] = field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string"},
                "status": {"type": "string"},
                "summary": {"type": "string"},
                "artifacts": {"type": "array"},
                "verified": {"type": "boolean"},
            },
            "required": ["agent_id", "status", "summary", "verified"],
        }
    )


@dataclass
class SpecialistExecutionResult:
    agent_id: str
    role_title: str
    status: str
    summary: str
    tool_outputs: List[Dict[str, Any]] = field(default_factory=list)
    artifacts: List[str] = field(default_factory=list)
    steps_used: int = 0
    duration_ms: float = 0.0
    verified: bool = True
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role_title": self.role_title,
            "status": self.status,
            "summary": self.summary,
            "tool_outputs": self.tool_outputs,
            "artifacts": self.artifacts,
            "steps_used": self.steps_used,
            "duration_ms": self.duration_ms,
            "verified": self.verified,
            "error": self.error,
        }


class SpecialistOrchestrator:
    """
    Coordenador central dos 10 Agentes Especializados do J.A.R.V.I.S.
    Garante isolamento de escopo de ferramentas por agente, validação de contratos,
    limites de execução e consolidação limpa de resultados.
    """

    def __init__(
        self,
        tool_manager: ToolManager,
        memory_manager: MemoryManager,
        model_router: Optional[ModelRouter] = None,
        permission_manager: Optional[PermissionManager] = None,
    ):
        self.tool_manager = tool_manager
        self.memory_manager = memory_manager
        self.model_router = model_router or ModelRouter()
        self.permission_manager = permission_manager or getattr(tool_manager, "permission_manager", None)
        self.contracts: Dict[str, SpecialistContract] = {}
        self._legion_registry: Optional[Any] = None
        self._register_10_mandatory_specialists()

    @property
    def legion_registry(self) -> Any:
        if self._legion_registry is None:
            from .legion_281_registry import Legion281Registry
            self._legion_registry = Legion281Registry(
                project_root=getattr(self.tool_manager, "workspace_root", None),
                memory_manager=self.memory_manager,
                specialist_orchestrator=self,
                tool_manager=self.tool_manager,
                model_router=self.model_router,
            )
        return self._legion_registry

    def _register_10_mandatory_specialists(self) -> None:
        specs = [
            SpecialistContract(
                agent_id="chief_architect",
                role_title="Chief Architect",
                responsibility="Arquitetura de software, decomposição de problemas complexos, decisões técnicas e coerência entre módulos.",
                allowed_tools=[
                    "read_workspace_file",
                    "list_workspace_directory",
                    "fs_read_file",
                    "fs_search_files",
                    "git_status_and_diff",
                    "memory_search",
                    "memory_browse_hierarchy",
                    "archify_diagram",
                ],
                preferred_capability="reasoning",
                max_steps=6,
                timeout_sec=20.0,
            ),
            SpecialistContract(
                agent_id="senior_developer",
                role_title="Senior Developer",
                responsibility="Implementação limpa, refatoração cirúrgica, tipagem, testes unitários e correção de bugs.",
                allowed_tools=[
                    "read_workspace_file",
                    "fs_read_file",
                    "fs_write_file",
                    "fs_edit_file",
                    "fs_search_files",
                    "run_python_linter",
                    "run_pytest_suite",
                    "git_status_and_diff",
                ],
                preferred_capability="coding",
                max_steps=8,
                timeout_sec=25.0,
            ),
            SpecialistContract(
                agent_id="research_agent",
                role_title="Research Agent",
                responsibility="Pesquisa técnica, leitura de documentação, comparação de bibliotecas e descoberta de skills verificadas.",
                allowed_tools=[
                    "browser_fetch_and_extract",
                    "read_workspace_file",
                    "fs_read_file",
                    "fs_search_files",
                    "memory_search",
                    "academic_solve_multiple_choice",
                ],
                preferred_capability="long_context",
                max_steps=5,
                timeout_sec=20.0,
            ),
            SpecialistContract(
                agent_id="debugging_agent",
                role_title="Debugging Agent",
                responsibility="Análise de logs e stack traces, reprodução mínima, isolamento de causa raiz e diagnóstico cirúrgico.",
                allowed_tools=[
                    "read_workspace_file",
                    "fs_read_file",
                    "fs_search_files",
                    "run_python_linter",
                    "run_pytest_suite",
                    "git_status_and_diff",
                    "android_artemis_logcat",
                ],
                preferred_capability="reasoning",
                max_steps=6,
                timeout_sec=20.0,
            ),
            SpecialistContract(
                agent_id="security_agent",
                role_title="Security Agent",
                responsibility="Auditoria de segurança, proteção de segredos, validação de permissões, anti-Prompt Injection e revisão de risco.",
                allowed_tools=[
                    "read_workspace_file",
                    "fs_read_file",
                    "fs_search_files",
                    "run_python_linter",
                    "git_status_and_diff",
                ],
                preferred_capability="reasoning",
                max_steps=5,
                timeout_sec=15.0,
            ),
            SpecialistContract(
                agent_id="ui_ux_agent",
                role_title="UI/UX Agent",
                responsibility="Interfaces responsivas, hierarquia visual, estados de carregamento/erro, acessibilidade e modos Operate/Experience.",
                allowed_tools=[
                    "read_workspace_file",
                    "fs_read_file",
                    "fs_write_file",
                    "fs_edit_file",
                    "fs_search_files",
                    "browser_fetch_and_extract",
                    "windows_capture_screen",
                ],
                preferred_capability="coding",
                max_steps=6,
                timeout_sec=20.0,
            ),
            SpecialistContract(
                agent_id="data_agent",
                role_title="Data Agent",
                responsibility="Modelagem SQLite, indexação FTS5, migrações sem perda, integridade referencial e consultas analíticas.",
                allowed_tools=[
                    "read_workspace_file",
                    "fs_read_file",
                    "fs_search_files",
                    "memory_search",
                    "memory_browse_hierarchy",
                    "memory_store_fact",
                ],
                preferred_capability="coding",
                max_steps=5,
                timeout_sec=15.0,
            ),
            SpecialistContract(
                agent_id="automation_agent",
                role_title="Automation Agent",
                responsibility="Fluxos automatizados, rotinas locais, controle Windows multi-monitor e conector Android Google ARTEMIS.",
                allowed_tools=[
                    "terminal_execute",
                    "windows_capture_screen",
                    "windows_gui_action",
                    "android_artemis_status",
                    "android_artemis_logcat",
                    "android_artemis_action",
                    "system_health_snapshot",
                ],
                preferred_capability="fast",
                max_steps=5,
                timeout_sec=20.0,
            ),
            SpecialistContract(
                agent_id="memory_agent",
                role_title="Memory Agent",
                responsibility="Curadoria das 5 camadas de memória, extração de fatos, deduplicação, árvore jarvis:// e detecção de contradições.",
                allowed_tools=[
                    "memory_search",
                    "memory_browse_hierarchy",
                    "memory_store_fact",
                ],
                preferred_capability="fast",
                max_steps=4,
                timeout_sec=12.0,
            ),
            SpecialistContract(
                agent_id="qa_agent",
                role_title="QA Agent",
                responsibility="Execução de baterias de testes, validação de casos de borda, prevenção de regressão e critérios de aceite.",
                allowed_tools=[
                    "run_pytest_suite",
                    "run_python_linter",
                    "read_workspace_file",
                    "fs_read_file",
                    "fs_search_files",
                    "git_status_and_diff",
                    "verify_modular_quality_gate",
                ],
                preferred_capability="coding",
                max_steps=6,
                timeout_sec=30.0,
            ),
        ]
        for s in specs:
            self.contracts[s.agent_id] = s

    def list_specialists(self) -> List[Dict[str, Any]]:
        return [
            {
                "agent_id": c.agent_id,
                "role_title": c.role_title,
                "responsibility": c.responsibility,
                "allowed_tools": c.allowed_tools,
                "preferred_capability": c.preferred_capability,
                "max_steps": c.max_steps,
                "timeout_sec": c.timeout_sec,
            }
            for c in self.contracts.values()
        ]

    def select_specialists_for_goal(self, goal: str) -> List[str]:
        low = (goal or "").lower()
        selected: List[str] = []

        if any(k in low for k in ("arquitetura", "planeje", "decomponha", "módulo", "estrutura")):
            selected.append("chief_architect")
        if any(k in low for k in ("implemente", "código", "codigo", "refatore", "função", "classe")):
            selected.append("senior_developer")
        if any(k in low for k in ("pesquise", "documentação", "biblioteca", "artigo", "aps", "questão")):
            selected.append("research_agent")
        if any(k in low for k in ("bug", "erro", "exception", "traceback", "corrija", "falha")):
            selected.append("debugging_agent")
        if any(k in low for k in ("segurança", "credencial", "permissão", "auditoria", "vulnerabilidade", "injection")):
            selected.append("security_agent")
        if any(k in low for k in ("interface", "ui", "ux", "layout", "css", "html", "cockpit", "hud")):
            selected.append("ui_ux_agent")
        if any(k in low for k in ("banco", "sqlite", "fts5", "migração", "schema", "dados")):
            selected.append("data_agent")
        if any(k in low for k in ("automação", "terminal", "android", "adb", "janela", "monitor")):
            selected.append("automation_agent")
        if any(k in low for k in ("memória", "lembre", "fato", "preferência", "conflito")):
            selected.append("memory_agent")
        if any(k in low for k in ("teste", "pytest", "valide", "qa", "regressão")):
            selected.append("qa_agent")

        if not selected:
            selected = ["chief_architect", "senior_developer", "qa_agent"]
        return selected

    async def execute_agent_tool(
        self,
        agent_id: str,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> ToolExecutionResult:
        """
        Executa uma ferramenta em nome de um Agente Especialista garantindo que
        ele possua permissão explícita na sua lista `allowed_tools`.
        """
        contract = self.contracts.get(agent_id)
        if contract is None:
            raise ValueError(f"Agente especialista desconhecido: '{agent_id}'")

        if tool_name not in contract.allowed_tools:
            err_msg = (
                f"VIOLAÇÃO DE ESCOPO DO AGENTE: O especialista '{contract.role_title}' ({agent_id}) "
                f"tentou invocar '{tool_name}', que não pertence à sua lista allowed_tools ({contract.allowed_tools})."
            )
            if self.permission_manager is not None:
                self.permission_manager.audit.log_security_event(
                    event_type="AGENT_TOOL_SCOPE_VIOLATION",
                    severity="MEDIUM",
                    source=f"agent:{agent_id}",
                    details={"agent_id": agent_id, "attempted_tool": tool_name, "allowed_tools": contract.allowed_tools},
                )
            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=err_msg,
                verified=False,
                metadata={"scope_violation": True, "agent_id": agent_id},
            )

        return await self.tool_manager.execute(
            tool_name=tool_name,
            arguments=arguments,
            caller_id=f"specialist:{agent_id}",
        )

    async def run_specialist(
        self,
        agent_id: str,
        payload: Dict[str, Any],
        use_llm: bool = False,
    ) -> SpecialistExecutionResult:
        t0 = time.perf_counter()
        contract = self.contracts.get(agent_id)
        if contract is None:
            return SpecialistExecutionResult(
                agent_id=agent_id,
                role_title="Unknown",
                status="FAILED",
                summary=f"Agente '{agent_id}' não registrado.",
                verified=False,
                error="AGENT_NOT_FOUND",
            )

        # Valida contrato de entrada
        if not isinstance(payload, dict) or not payload.get("goal"):
            return SpecialistExecutionResult(
                agent_id=agent_id,
                role_title=contract.role_title,
                status="INVALID_INPUT",
                summary="Contrato de entrada violado: campo obrigatório 'goal' ausente.",
                verified=False,
                error="MISSING_GOAL",
            )

        goal = str(payload["goal"]).strip()
        tool_calls: List[Dict[str, Any]] = list(payload.get("tool_calls") or [])

        # Verifica limite de passos (max_steps)
        if len(tool_calls) > contract.max_steps:
            return SpecialistExecutionResult(
                agent_id=agent_id,
                role_title=contract.role_title,
                status="MAX_STEPS_EXCEEDED",
                summary=(
                    f"O plano excedeu o limite de passos do agente '{contract.role_title}' "
                    f"({len(tool_calls)} > max_steps={contract.max_steps})."
                ),
                steps_used=0,
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                verified=False,
                error="MAX_STEPS_EXCEEDED",
            )

        outputs: List[Dict[str, Any]] = []
        artifacts: List[str] = []
        all_ok = True

        try:
            async def _run_steps() -> None:
                nonlocal all_ok
                for tc in tool_calls:
                    t_name = str(tc.get("tool_name", ""))
                    t_args = dict(tc.get("arguments") or {})
                    res = await self.execute_agent_tool(agent_id, t_name, t_args)
                    outputs.append(res.to_dict())
                    if not res.success:
                        all_ok = False
                    elif isinstance(res.output, dict) and "path" in res.output:
                        artifacts.append(str(res.output["path"]))

            await asyncio.wait_for(_run_steps(), timeout=contract.timeout_sec)
        except asyncio.TimeoutError:
            return SpecialistExecutionResult(
                agent_id=agent_id,
                role_title=contract.role_title,
                status="TIMEOUT",
                summary=f"Timeout ({contract.timeout_sec}s) atingido pelo especialista '{contract.role_title}'.",
                tool_outputs=outputs,
                steps_used=len(outputs),
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                verified=False,
                error="AGENT_TIMEOUT",
            )

        summary_txt = f"[{contract.role_title}] Objetivo '{goal[:90]}' processado com {len(outputs)} ferramenta(s) (sucesso={all_ok})."
        if use_llm and all_ok:
            r_llm = await self.model_router.generate(
                prompt=f"Atue como {contract.role_title} ({contract.responsibility}). Resuma em 2 frases técnicas o resultado para: {goal}",
                context=json.dumps(outputs, ensure_ascii=False)[:2000],
                capability=contract.preferred_capability,
            )
            if r_llm.success and r_llm.text:
                summary_txt = r_llm.text.strip()

        dur = round((time.perf_counter() - t0) * 1000.0, 2)
        return SpecialistExecutionResult(
            agent_id=agent_id,
            role_title=contract.role_title,
            status="COMPLETED" if all_ok else "PARTIAL_OR_BLOCKED",
            summary=summary_txt,
            tool_outputs=outputs,
            artifacts=artifacts,
            steps_used=len(outputs),
            duration_ms=dur,
            verified=all_ok,
            error=None if all_ok else "Uma ou mais ferramentas falharam ou foram bloqueadas por escopo/permissão.",
        )

    async def coordinate_pipeline(
        self,
        goal: str,
        stages: List[Dict[str, Any]],
        use_llm: bool = False,
    ) -> Dict[str, Any]:
        """
        Executa uma cadeia coordenada de especialistas (ex.: ChiefArchitect -> SeniorDeveloper -> SecurityAgent -> QAAgent)
        e consolida tudo em uma resposta executiva única e limpa.
        """
        t0 = time.perf_counter()
        stage_results: List[Dict[str, Any]] = []
        all_artifacts: List[str] = []
        pipeline_ok = True

        for st in stages:
            ag_id = str(st["agent_id"])
            ag_payload = {
                "goal": st.get("stage_goal") or goal,
                "context": st.get("context", ""),
                "tool_calls": st.get("tool_calls", []),
            }
            res = await self.run_specialist(ag_id, ag_payload, use_llm=use_llm)
            stage_results.append(res.to_dict())
            all_artifacts.extend(res.artifacts)
            if not res.verified:
                pipeline_ok = False
                if st.get("stop_on_failure", True):
                    break

        consolidated_summary = " | ".join([f"{r['role_title']}: {r['status']}" for r in stage_results])
        return {
            "goal": goal,
            "pipeline_verified": pipeline_ok,
            "stages_executed": len(stage_results),
            "consolidated_summary": consolidated_summary,
            "artifacts": list(dict.fromkeys(all_artifacts)),
            "stage_results": stage_results,
            "total_duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def select_legion_agents(self, goal: str, max_agents: int = 6, complexity: str = "medium") -> List[Dict[str, Any]]:
        selected = self.legion_registry.select_agents_dynamically(goal=goal, max_agents=max_agents, complexity=complexity)
        return [a.to_dict() for a in selected]

    async def execute_legion_squad(self, goal: str, max_agents: int = 4, max_concurrency: int = 3) -> Dict[str, Any]:
        selected = self.legion_registry.select_agents_dynamically(goal=goal, max_agents=max_agents)
        return await self.legion_registry.execute_selected_agents(
            goal=goal,
            selected_agents=selected,
            max_concurrency=max_concurrency,
        )
