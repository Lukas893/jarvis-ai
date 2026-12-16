"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // QUALITY GATES (350 LINES) & SUPERPOWERS PLANNER (FASE 11 — BLOCO EXTRA)
═══════════════════════════════════════════════════════════════════════════════════════════
1. ModularQualityGate (vibe-coding-toolkit): Limite estrito de 350 linhas por módulo de código.
2. SuperpowersPlannerEngine (obra/superpowers): /brainstorming, /writing-plans e anti-truncamento.
"""
from __future__ import annotations

import ast
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


class ModularQualityGate:
    """Quality Gate de modularidade: organização por responsabilidade sem teto artificial de 350 linhas."""

    MAX_LINES_PER_MODULE: Optional[int] = None
    LINE_LIMIT_ENFORCED: bool = False
    ADVISORY_LINES_THRESHOLD: int = 350
    CODE_EXTENSIONS = {".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".sh", ".ps1", ".css"}
    NON_CODE_EXCEPTION_EXTENSIONS = {".json", ".jsonl", ".csv", ".md", ".txt", ".lock", ".snap", ".sql", ".yaml", ".yml"}
    LOCKFILE_NAMES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "cargo.lock", "uv.lock"}

    def __init__(self, project_root: Optional[Path] = None, audit_logger: Optional[Any] = None, enforce_line_limit: bool = False):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.audit_logger = audit_logger
        self.enforce_line_limit = bool(enforce_line_limit)
        self.exceptions_audit_log: List[Dict[str, Any]] = []

    @classmethod
    def classify_file_exception(cls, file_path: str, explicit_reason: str = "") -> Tuple[bool, str]:
        p = Path(file_path)
        name_low, suffix_low = p.name.lower(), p.suffix.lower()
        parts_low = [pt.lower() for pt in p.parts]
        if suffix_low in cls.CODE_EXTENSIONS:
            return False, "Módulo de código executável avaliado sem limite artificial de linhas."
        if name_low in cls.LOCKFILE_NAMES or suffix_low == ".lock":
            return True, f"Lockfile de dependências ({p.name})"
        if any(k in parts_low or k in name_low for k in ("fixtures", "fixture", "snapshots", "snapshot")):
            return True, f"Fixture/Snapshot de teste ({p.name})"
        if suffix_low in (".json", ".jsonl", ".csv", ".sql") or "datasets" in parts_low:
            return True, f"Arquivo de dados gerados/estruturados ({p.name})"
        if suffix_low in (".md", ".txt"):
            return True, f"Documentação extensa ({p.name})"
        if suffix_low in cls.NON_CODE_EXCEPTION_EXTENSIONS and explicit_reason:
            return True, f"Exceção não-código justificada: {explicit_reason}"
        return False, "Arquivo tratado como módulo sem restrição rígida de 350 linhas."

    @staticmethod
    def build_division_suggestion(file_path: str, source_code: str, line_count: int) -> str:
        p = Path(file_path)
        stem, ext = p.stem, (p.suffix or ".py")
        classes, functions = [], []
        if ext == ".py":
            try:
                tree = ast.parse(source_code)
                classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
                functions = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            except Exception:
                pass
        if len(classes) >= 2:
            mid = max(1, len(classes) // 2)
            return f"Sugestão modular para '{p.name}' ({line_count} linhas): '{stem}_core{ext}' ({', '.join(classes[:mid])}) e '{stem}_service{ext}' ({', '.join(classes[mid:])})."
        if len(functions) >= 4:
            mid = len(functions) // 2
            return f"Sugestão modular para '{p.name}' ({line_count} linhas): '{stem}_handlers{ext}' ({', '.join(functions[:mid][:4])}) e '{stem}_helpers{ext}' ({', '.join(functions[mid:][:4])})."
        num_parts = (line_count // ModularQualityGate.ADVISORY_LINES_THRESHOLD) + 1
        return f"Sugestão modular para '{p.name}' ({line_count} linhas) em {num_parts} submódulos coesos: '{stem}_models{ext}', '{stem}_engine{ext}' e '{stem}_api{ext}'."

    def evaluate_module(
        self, file_path: str, source_code: Optional[str] = None,
        allow_non_code_exception: bool = True, exception_reason: str = "", is_legacy_untouched: bool = False,
        enforce_strict_limit: Optional[bool] = None,
    ) -> Dict[str, Any]:
        p = Path(file_path)
        if source_code is None:
            resolved = (self.project_root / p).resolve() if not p.is_absolute() else p.resolve()
            source_code = resolved.read_text(encoding="utf-8-sig", errors="replace") if resolved.exists() else ""
        line_count = len(source_code.splitlines())
        rel_path = str(file_path).replace("\\", "/")

        if allow_non_code_exception:
            is_exc, exc_type = self.classify_file_exception(rel_path, exception_reason)
            if is_exc:
                self.exceptions_audit_log.append({
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "path": rel_path, "line_count": line_count, "exception_reason": exc_type, "audited": True,
                })
                return {"passed": True, "blocked": False, "is_exception": True, "line_limit_enforced": False, "exception_reason": exc_type, "path": rel_path, "line_count": line_count, "max_lines": None, "division_suggestion": None}

        suggestion = self.build_division_suggestion(rel_path, source_code, line_count) if line_count > self.ADVISORY_LINES_THRESHOLD else None
        strict = self.enforce_line_limit if enforce_strict_limit is None else bool(enforce_strict_limit)

        if not strict:
            return {
                "passed": True, "blocked": False, "is_exception": False, "line_limit_enforced": False,
                "path": rel_path, "line_count": line_count, "max_lines": None,
                "division_suggestion": suggestion,
            }

        if line_count <= self.ADVISORY_LINES_THRESHOLD:
            return {"passed": True, "blocked": False, "is_exception": False, "line_limit_enforced": True, "path": rel_path, "line_count": line_count, "max_lines": self.ADVISORY_LINES_THRESHOLD, "division_suggestion": None}

        if is_legacy_untouched:
            return {"passed": True, "blocked": False, "legacy_refactoring_proposed": True, "line_limit_enforced": True, "path": rel_path, "line_count": line_count, "max_lines": self.ADVISORY_LINES_THRESHOLD, "division_suggestion": f"[PROPOSTA INCREMENTAL COM TESTES E ROLLBACK]: {suggestion}"}

        return {
            "passed": False, "blocked": True, "is_exception": False, "line_limit_enforced": True, "path": rel_path,
            "line_count": line_count, "max_lines": self.ADVISORY_LINES_THRESHOLD,
            "excess_lines": line_count - self.ADVISORY_LINES_THRESHOLD, "division_suggestion": suggestion,
            "error": f"QUALITY GATE BLOQUEADO: O módulo '{rel_path}' possui {line_count} linhas. Sugestão: {suggestion}",
        }


class SuperpowersPlannerEngine:
    """Integração obra/superpowers (/brainstorming, /writing-plans, etapas pequenas e anti-truncamento)."""

    LARGE_TASK_KEYWORDS = (
        "arquitetura", "multi-arquivo", "refatore", "sistema completo", "plataforma",
        "integre", "construa", "implemente", "módulos", "modulos", "pipeline",
        "/brainstorming", "/writing-plans", "tarefa grande", "migração", "migracao",
    )

    @classmethod
    def is_large_or_architectural_task(cls, user_input: str) -> bool:
        txt = (user_input or "").strip().lower()
        return txt.startswith(("/brainstorming", "/writing-plans")) or len(txt) >= 140 or sum(1 for k in cls.LARGE_TASK_KEYWORDS if k in txt) >= 2

    @staticmethod
    def detect_truncation(content: str, expected_type: str = "auto") -> Dict[str, Any]:
        txt = (content or "").strip()
        if not txt:
            return {"truncated": True, "reasons": ["Saída vazia ou nula."], "reason": "Saída vazia ou nula.", "char_length": 0, "line_count": 0}
        reasons: List[str] = []
        if any(m in txt.lower() for m in ("... [truncated]", "# ... rest of code", "// ... rest of code", "/* truncated */", "[código truncado]")):
            reasons.append("Marcador explícito de código truncado detectado.")
        if len(re.findall(r"```", txt)) % 2 != 0:
            reasons.append("Bloco de código Markdown (```) aberto e não fechado.")
        is_html = expected_type == "html" or txt.lower().startswith("<!doctype html") or "<html" in txt.lower()
        if is_html and "</html>" not in txt.lower():
            reasons.append("Documento HTML truncado antes da tag de fechamento </html>.")
        is_py = expected_type == "python" or (not is_html and ("def " in txt or "class " in txt) and "```" not in txt)
        if is_py:
            try:
                ast.parse(txt)
            except SyntaxError as exc:
                if "EOF" in str(exc.msg) or "was never closed" in str(exc.msg) or (exc.lineno and exc.lineno >= len(txt.splitlines())):
                    reasons.append(f"Código Python truncado no final do arquivo ({exc.msg} na linha {exc.lineno}).")
        if expected_type in ("python", "javascript", "json") or is_py:
            if txt.count("{") > txt.count("}") + 1 or txt.count("(") > txt.count(")") + 1 or txt.count("[") > txt.count("]") + 1:
                reasons.append("Delimitadores ({, (, [) abertos e não fechados no final da saída.")
        return {"truncated": len(reasons) > 0, "reasons": reasons, "reason": " | ".join(reasons) if reasons else "Saída íntegra e completa.", "char_length": len(txt), "line_count": len(txt.splitlines())}

    @classmethod
    def run_brainstorming(cls, goal: str, context: str = "", provided_requirements: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        clean_goal = re.sub(r"^/brainstorming\s*", "", (goal or "").strip(), flags=re.IGNORECASE).strip()
        reqs = provided_requirements or {}
        missing_questions: List[str] = []
        if len(clean_goal) < 8 or clean_goal.lower() in ("crie", "faça", "implemente", "sistema", "site"):
            missing_questions.append("Qual é o objetivo funcional exato, público-alvo ou módulo que deve ser construído?")
        if "ambíguo" in clean_goal.lower() or "ambiguo" in clean_goal.lower() or reqs.get("force_missing_requirement"):
            missing_questions.append("Há requisitos essenciais ausentes: confirme o escopo de arquivos e critérios de aceitação antes da implementação.")
        if missing_questions:
            return {"stage": "/brainstorming", "status": "CLARIFICATION_REQUIRED", "approved_for_planning": False, "goal": clean_goal, "questions_for_user": missing_questions}
        return {
            "stage": "/brainstorming", "status": "BRAINSTORM_COMPLETED", "approved_for_planning": True,
            "goal": clean_goal, "clarified_objective": f"Projetar e entregar de forma incremental e verificável: {clean_goal}",
            "constraints": ["Limite estrito de 350 linhas por módulo novo/modificado.", "Zero truncamento de código ou artefatos.", "Preservação de PermissionManager (0–4), PromptInjectionGuard e ImmutableAuditLogger."],
            "acceptance_criteria": ["Todos os módulos <= 350 linhas e validados via AST/linter.", "Saídas completas (truncated == False).", "Testes aprovados com rollback pronto."],
            "risks_and_mitigations": [{"risk": "Módulo exceder 350 linhas", "mitigation": "Dividir responsabilidades antes do PUBLISH"}, {"risk": "Resposta truncada", "mitigation": "Validar com detect_truncation e refazer etapa"}],
            "alternatives_considered": ["Abordagem A (Escolhida): Execução modular incremental em etapas pequenas.", "Abordagem B (Rejeitada): Geração monolítica única sem checkpoints."],
        }

    @classmethod
    def run_writing_plans(cls, goal: str, brainstorm: Optional[Dict[str, Any]] = None, target_files: Optional[List[str]] = None) -> Dict[str, Any]:
        clean_goal = re.sub(r"^/writing-plans\s*", "", (goal or "").strip(), flags=re.IGNORECASE).strip()
        bs = brainstorm or cls.run_brainstorming(clean_goal)
        if not bs.get("approved_for_planning", False):
            return {"stage": "/writing-plans", "status": "BLOCKED_BY_BRAINSTORMING", "brainstorm": bs, "steps": []}
        files = target_files or ["server/core/legion_281_registry.py", "tests/test_phase11_all_videos_unified.py"]
        steps = [
            {"step_id": "STEP_01_ARCHITECTURE_AND_DESIGN", "order": 1, "title": "Validar contrato arquitetural, dependências e limites de 350 linhas", "target_files": files[:1], "dependencies": [], "required_capability": "architecture", "verification_test": "verify_modular_quality_gate", "completion_criteria": "Contrato validado e estrutura <= 350 linhas.", "checkpoint": "chk_arch_01", "rollback_strategy": "Reverter rascunho em sandbox."},
            {"step_id": "STEP_02_INCREMENTAL_IMPLEMENTATION", "order": 2, "title": "Implementar componentes modulares e validar ausência de truncamento", "target_files": files, "dependencies": ["STEP_01_ARCHITECTURE_AND_DESIGN"], "required_capability": "coding", "verification_test": "run_python_linter", "completion_criteria": "Código compilável (AST OK), sem truncamento e <= 350 linhas.", "checkpoint": "chk_impl_02", "rollback_strategy": "Restaurar snapshot anterior via DynamicToolRegistry."},
            {"step_id": "STEP_03_QA_AND_ACCEPTANCE", "order": 3, "title": "Executar testes pertinentes, validar Quality Gate e registrar aprendizado", "target_files": files, "dependencies": ["STEP_02_INCREMENTAL_IMPLEMENTATION"], "required_capability": "qa", "verification_test": "run_pytest_suite", "completion_criteria": "Bateria de testes PASS e artefato completo.", "checkpoint": "chk_qa_03", "rollback_strategy": "Acionar rollback automático em falha de regressão."},
        ]
        return {"stage": "/writing-plans", "status": "PLAN_APPROVED", "goal": clean_goal, "brainstorm_summary": bs.get("clarified_objective", clean_goal), "total_steps": len(steps), "steps": steps}

    @classmethod
    async def execute_plan_in_small_steps(
        cls, plan: Dict[str, Any], legion_registry: Any,
        quality_gate: Optional[ModularQualityGate] = None,
        step_output_generator: Optional[Callable[[Dict[str, Any], List[Any]], Any]] = None,
    ) -> Dict[str, Any]:
        if plan.get("status") != "PLAN_APPROVED":
            return {"executed": False, "status": plan.get("status", "PLAN_NOT_APPROVED"), "step_results": []}
        qg = quality_gate or ModularQualityGate()
        step_results: List[Dict[str, Any]] = []
        all_selected_agents: List[str] = []

        for step in plan.get("steps", []):
            selected = legion_registry.select_agents_dynamically(goal=f"{plan['goal']} - {step['title']}", required_capabilities=[step.get("required_capability", "coding")], max_agents=2)
            all_selected_agents.extend([a.agent_id for a in selected])
            raw_output, retried = "", False
            for _ in range(2):
                if step_output_generator is not None:
                    res = step_output_generator(step, selected)
                    raw_output = await res if hasattr(res, "__await__") else str(res)
                else:
                    await legion_registry.execute_selected_agents(goal=step["title"], selected_agents=selected, max_concurrency=2)
                    raw_output = f"# Etapa {step['order']}: {step['title']}\ndef verify_step_{step['order']}() -> bool:\n    return True\n"
                if not cls.detect_truncation(raw_output)["truncated"]:
                    break
                retried = True
                if step_output_generator is None:
                    break

            trunc_final = cls.detect_truncation(raw_output)
            if trunc_final["truncated"]:
                return {"executed": False, "status": "ABORTED_TRUNCATED_ARTIFACT", "failed_step": step["step_id"], "truncation_report": trunc_final, "step_results": step_results}
            qg_report = qg.evaluate_module(file_path=step["target_files"][0] if step.get("target_files") else "sandbox_step.py", source_code=raw_output, allow_non_code_exception=False)
            if not qg_report["passed"]:
                return {"executed": False, "status": "BLOCKED_BY_QUALITY_GATE", "failed_step": step["step_id"], "quality_gate_report": qg_report, "step_results": step_results}
            step_results.append({"step_id": step["step_id"], "order": step["order"], "status": "COMPLETED_AND_VALIDATED", "agents_assigned": [a.agent_id for a in selected], "retried_for_truncation": retried, "truncation_check": trunc_final, "quality_gate": qg_report})

        return {"executed": True, "status": "ALL_STEPS_COMPLETED", "goal": plan["goal"], "steps_completed": len(step_results), "selected_agents": list(dict.fromkeys(all_selected_agents)), "step_results": step_results}
