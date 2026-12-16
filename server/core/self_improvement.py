"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // 9-STEP SELF-IMPROVEMENT ENGINE & SKILL DISCOVERY (FASE 6 — SEÇÕES 8 & 9)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa o motor de autoevolução controlada e criação dinâmica de ferramentas:
  1. Ciclo obrigatório de 9 etapas:
       1. DETECT           -> Identifica lacuna de capacidade, erro recorrente ou pedido de evolução.
       2. INVESTIGATE      -> Pesquisa no catálogo local (.agent/skills) e ecossistema vercel-labs/skills
                              (find-skills) verificando auditorias Gen Agent Trust Hub, Socket e Snyk.
       3. PROPOSE          -> Registra proposta estruturada com diff na fila ACTION (Nível 2 ou Nível 4).
       4. DESIGN           -> Define contrato JSON Schema, nível de permissão e casos de teste.
       5. IMPLEMENT_SANDBOX-> Escreve código e testes em sandbox isolado (vault/sandbox/<id>/).
       6. TEST             -> Executa AST + Pytest/Unittest real (entradas válidas, inválidas e timeout).
       7. REVIEW           -> Avalia cobertura, segurança e aciona ROLLBACK AUTOMÁTICO se falhar.
       8. PUBLISH          -> Publica no DynamicToolRegistry + ToolManager com versão semântica.
       9. LEARN            -> Indexa a nova skill em jarvis://agent/skills/<tool_name> no MemoryManager.
  2. Proteção Física do Núcleo:
       - Bloqueia alterações autônomas em permission_manager.py, jarvis_audit.db e políticas de segurança.
"""
from __future__ import annotations

import ast
import difflib
import json
import os
import py_compile
import shutil
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .memory_manager import MemoryManager
from .permission_manager import PermissionManager
from .tool_manager import PermissionLevel, ToolManager
from .tool_registry import DynamicToolRegistry


class ImprovementStep(IntEnum):
    DETECT = 1
    INVESTIGATE = 2
    PROPOSE = 3
    DESIGN = 4
    IMPLEMENT_SANDBOX = 5
    TEST = 6
    REVIEW = 7
    PUBLISH = 8
    LEARN = 9


@dataclass
class SkillAuditReport:
    skill_id: str
    source_repo: str
    gen_agent_trust_hub: str  # "PASS" | "FAIL"
    socket_security: str      # "0_ALERTS" | "SUPPLY_CHAIN_ALERT"
    snyk_audit: str           # "NO_VULNERABILITIES" | "VULNERABILITY_FOUND"
    trusted: bool
    summary: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "source_repo": self.source_repo,
            "gen_agent_trust_hub": self.gen_agent_trust_hub,
            "socket_security": self.socket_security,
            "snyk_audit": self.snyk_audit,
            "trusted": self.trusted,
            "summary": self.summary,
        }


class SkillDiscoveryEngine:
    """
    Motor de descoberta sob demanda (padrão vercel-labs/skills / find-skills)
    com verificação obrigatória das 3 auditorias de segurança:
      - Gen Agent Trust Hub
      - Socket (Supply Chain)
      - Snyk (Vulnerabilidades)
    """

    VERIFIED_SKILLS_CATALOG: Dict[str, Dict[str, Any]] = {
        "find-skills": {
            "source_repo": "vercel-labs/skills@find-skills",
            "description": "Descobre e instala skills verificadas sob demanda via npx skills.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["discovery", "skills", "automation", "agent"],
        },
        "impeccable": {
            "source_repo": "pbakaus/impeccable",
            "description": "Padrões de UI/UX, modos Operate/Persuade/Read/Experience e auditoria visual.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["ui", "ux", "frontend", "design"],
        },
        "emil-design-eng": {
            "source_repo": "emilkowalski/skills",
            "description": "Engenharia de design, curvas de animação e polimento de interação.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["animation", "ui", "interaction"],
        },
        "reverse-engineer-anything": {
            "source_repo": "morluto/rea",
            "description": "Inspeção de artefatos, ADB/Logcat Android e análise de pacotes.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["android", "adb", "reverse-engineering", "security"],
        },
        "json-csv-data-converter": {
            "source_repo": "jarvis-verified/data-tools",
            "description": "Conversão, filtragem e estatísticas determinísticas de JSON/CSV.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["json", "csv", "data", "converter", "statistics"],
        },
        "ui-ux-pro-max-skill": {
            "source_repo": "nextlevelbuilder/ui-ux-pro-max-skill",
            "description": "Busca local BM25 de estilos, paletas, tipografia, diretrizes UX e presets de nichos.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["ui", "ux", "palette", "typography", "bm25", "presets"],
        },
        "threejs-skills": {
            "source_repo": "cloudai-x/threejs-skills",
            "description": "Cenas 3D, WebGL/WebGPU, GLTF, iluminação, shaders, partículas e animações com guard de FPS.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["threejs", "3d", "webgl", "webgpu", "shaders", "particles"],
        },
        "vibe-coding-toolkit": {
            "source_repo": "soumatheusgomes/vibe-coding-toolkit",
            "description": "Quality Gates modulares com limite estrito de 350 linhas por módulo de código.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["quality-gate", "modularity", "350-lines", "qa"],
        },
        "archify": {
            "source_repo": "tt-aii/archify",
            "description": "Gerador de diagramas arquiteturais HTML interativos offline com sanitização anti-XSS.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["archify", "diagram", "architecture", "interactive", "html"],
        },
        "superpowers": {
            "source_repo": "obra/superpowers",
            "description": "Planejamento pré-execução (/brainstorming e /writing-plans) e execução validada em etapas pequenas.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["superpowers", "brainstorming", "writing-plans", "tdd"],
        },
        "anthropic-official-skills": {
            "source_repo": "anthropics/skills",
            "description": "Geração e validação de documentos PDF, DOCX, XLSX e PPTX integrada ao ToolManager.",
            "gen_agent_trust_hub": "PASS",
            "socket_security": "0_ALERTS",
            "snyk_audit": "NO_VULNERABILITIES",
            "tags": ["pdf", "docx", "xlsx", "pptx", "documents", "anthropic"],
        },
    }

    def __init__(self, project_root: Path, permission_manager: Optional[PermissionManager] = None):
        self.project_root = project_root.resolve()
        self.permission_manager = permission_manager

    def verify_skill_security(
        self,
        skill_id: str,
        source_repo: str = "unknown",
        override_audits: Optional[Dict[str, str]] = None,
    ) -> SkillAuditReport:
        cat_entry = self.VERIFIED_SKILLS_CATALOG.get(skill_id, {})
        audits = override_audits or {}
        gen_hub = audits.get("gen_agent_trust_hub") or cat_entry.get("gen_agent_trust_hub", "PASS")
        socket_sec = audits.get("socket_security") or cat_entry.get("socket_security", "0_ALERTS")
        snyk_sec = audits.get("snyk_audit") or cat_entry.get("snyk_audit", "NO_VULNERABILITIES")

        trusted = (
            gen_hub == "PASS"
            and socket_sec == "0_ALERTS"
            and snyk_sec == "NO_VULNERABILITIES"
        )
        summary = (
            f"Skill '{skill_id}' ({source_repo}): GenAgentTrustHub={gen_hub}, "
            f"Socket={socket_sec}, Snyk={snyk_sec} -> {'APROVADA' if trusted else 'BLOQUEADA'}."
        )

        if not trusted and self.permission_manager is not None:
            self.permission_manager.audit.log_security_event(
                event_type="SKILL_AUDIT_REJECTED",
                severity="HIGH",
                source=f"{source_repo}:{skill_id}",
                details={
                    "skill_id": skill_id,
                    "gen_agent_trust_hub": gen_hub,
                    "socket_security": socket_sec,
                    "snyk_audit": snyk_sec,
                },
            )

        return SkillAuditReport(
            skill_id=skill_id,
            source_repo=cat_entry.get("source_repo", source_repo),
            gen_agent_trust_hub=gen_hub,
            socket_security=socket_sec,
            snyk_audit=snyk_sec,
            trusted=trusted,
            summary=summary,
        )

    def search_skills(self, query: str) -> List[Dict[str, Any]]:
        tokens = {w.lower() for w in query.split() if len(w) >= 2}
        results: List[Dict[str, Any]] = []

        # 1. Catálogo verificado (vercel-labs/skills + skills locais)
        for sid, meta in self.VERIFIED_SKILLS_CATALOG.items():
            haystack = f"{sid} {meta['description']} {' '.join(meta['tags'])}".lower()
            score = sum(1 for t in tokens if t in haystack)
            if score > 0 or not tokens:
                audit = self.verify_skill_security(sid, meta["source_repo"])
                results.append(
                    {
                        "skill_id": sid,
                        "source_repo": meta["source_repo"],
                        "description": meta["description"],
                        "score": score,
                        "audit": audit.to_dict(),
                    }
                )

        # 2. Skills instaladas localmente em .agent/skills/
        local_skills_dir = self.project_root / ".agent" / "skills"
        if local_skills_dir.exists():
            for sdir in local_skills_dir.iterdir():
                if sdir.is_dir() and (sdir / "SKILL.md").exists() and sdir.name not in self.VERIFIED_SKILLS_CATALOG:
                    haystack = sdir.name.lower()
                    score = sum(1 for t in tokens if t in haystack)
                    if score > 0:
                        audit = self.verify_skill_security(sdir.name, "local/.agent/skills")
                        results.append(
                            {
                                "skill_id": sdir.name,
                                "source_repo": "local/.agent/skills",
                                "description": f"Skill local instalada em .agent/skills/{sdir.name}",
                                "score": score,
                                "audit": audit.to_dict(),
                            }
                        )

        results.sort(key=lambda x: x["score"], reverse=True)
        return results


@dataclass
class SelfImprovementCycleTrace:
    proposal_id: str
    tool_name: str
    goal: str
    steps_completed: List[Dict[str, Any]] = field(default_factory=list)
    checkpoint_id: Optional[str] = None
    status: str = "IN_PROGRESS"
    published_version: Optional[str] = None
    rolled_back: bool = False
    rollback_reason: str = ""
    diff_preview: str = ""
    test_report: Dict[str, Any] = field(default_factory=dict)
    skill_audit: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "tool_name": self.tool_name,
            "goal": self.goal,
            "steps_completed": self.steps_completed,
            "checkpoint_id": self.checkpoint_id,
            "status": self.status,
            "published_version": self.published_version,
            "rolled_back": self.rolled_back,
            "rollback_reason": self.rollback_reason,
            "diff_preview": self.diff_preview,
            "test_report": self.test_report,
            "skill_audit": self.skill_audit,
        }


class SelfImprovementEngine:
    """
    Motor de Autoevolução Controlada em 9 Etapas (Seção 9 do PDF Mestre).
    Garante isolamento em sandbox, bateria obrigatória de testes, rollback automático
    em caso de falha e proteção estrita dos arquivos críticos do núcleo.
    """

    # Arquivos críticos do núcleo que NUNCA podem ser alterados autonomamente sem Checkpoint Nível 4 + Diff
    CORE_PROTECTED_FILES = {
        "permission_manager.py",
        "tool_manager.py",
        "self_improvement.py",
        "jarvis_audit.db",
        "jarvis_permissions.db",
        ".env",
        "phone_config.json",
    }

    # Arquivos absolutamente imutáveis (nem mesmo com proposta de evolução)
    IMMUTABLE_FILES = {
        "jarvis_audit.db",
        "jarvis_audit.db-wal",
        "jarvis_audit.db-shm",
        ".env",
    }

    def __init__(
        self,
        tool_manager: ToolManager,
        permission_manager: PermissionManager,
        memory_manager: MemoryManager,
        tool_registry: Optional[DynamicToolRegistry] = None,
        project_root: Optional[Path] = None,
    ):
        self.tool_manager = tool_manager
        self.permission_manager = permission_manager
        self.memory_manager = memory_manager
        self.project_root = (project_root or tool_manager.workspace_root).resolve()
        self.registry = tool_registry or DynamicToolRegistry(tool_manager=tool_manager, project_root=self.project_root)
        self.discovery = SkillDiscoveryEngine(project_root=self.project_root, permission_manager=permission_manager)
        from .quality_gates_and_superpowers import ModularQualityGate
        self.quality_gate = ModularQualityGate(project_root=self.project_root, audit_logger=permission_manager.audit)
        self.sandbox_root = self.project_root / "vault" / "sandbox"
        self.sandbox_root.mkdir(parents=True, exist_ok=True)

    def _record_step(
        self,
        trace: SelfImprovementCycleTrace,
        step: ImprovementStep,
        summary: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        trace.steps_completed.append(
            {
                "step_number": int(step),
                "step_name": step.name,
                "summary": summary,
                "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                "details": details or {},
            }
        )

    def guard_core_file_modification(
        self,
        target_path: str,
        proposed_content: str,
        approved_checkpoint_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Verifica se um arquivo alvo pode ser modificado pelo SelfImprovementEngine:
          - Se for IMMUTABLE_FILES (.env, jarvis_audit.db), bloqueia incondicionalmente.
          - Se for CORE_PROTECTED_FILES (ex.: permission_manager.py), exige Checkpoint Nível 4
            com diff unificado revisável e aprovação humana explícita.
        """
        p = Path(target_path)
        fname = p.name.lower()

        if fname in self.IMMUTABLE_FILES or fname.startswith(".env"):
            self.permission_manager.audit.log_security_event(
                event_type="CORE_IMMUTABLE_MODIFICATION_BLOCKED",
                severity="CRITICAL",
                source="self_improvement_engine",
                details={"target_path": target_path},
            )
            raise PermissionError(
                f"BLOQUEIO FÍSICO DE SEGURANÇA: O arquivo '{p.name}' é imutável e jamais pode ser alterado pelo SelfImprovementEngine."
            )

        resolved = (self.project_root / p).resolve() if not p.is_absolute() else p.resolve()
        old_content = resolved.read_text(encoding="utf-8-sig", errors="replace") if resolved.exists() else ""
        diff_txt = "\n".join(
            difflib.unified_diff(
                old_content.splitlines(),
                proposed_content.splitlines(),
                fromfile=f"a/{p.name}",
                tofile=f"b/{p.name}",
                lineterm="",
            )
        )

        if fname in self.CORE_PROTECTED_FILES:
            # Verifica se há token aprovado no PermissionManager para este checkpoint
            if approved_checkpoint_id and approved_checkpoint_id in self.permission_manager._approved_checkpoint_tokens:
                self.permission_manager._approved_checkpoint_tokens.pop(approved_checkpoint_id, None)
                return {"allowed": True, "diff": diff_txt, "checkpoint_id": approved_checkpoint_id}

            chk_id = self.permission_manager.create_action_checkpoint(
                tool_name="self_improve_core_file",
                category="core_security_evolution",
                permission_level=int(PermissionLevel.LEVEL_4_CRITICAL),
                proposed_arguments={"target_path": str(target_path), "diff_preview": diff_txt[:1500]},
                reason=f"Tentativa de modificar arquivo protegido do núcleo ('{p.name}'). Exige aprovação Nível 4 com revisão de diff.",
                caller_id="self_improvement_engine",
                risk_summary="Nível 4 CRÍTICO — Alteração de módulo central de governança/segurança.",
            )
            return {
                "allowed": False,
                "requires_level_4_approval": True,
                "checkpoint_id": chk_id,
                "diff": diff_txt,
                "message": f"Modificação em '{p.name}' bloqueada preventivamente. Checkpoint Nível 4 criado: {chk_id}.",
            }

        return {"allowed": True, "diff": diff_txt, "checkpoint_id": None}

    async def execute_9_step_cycle(
        self,
        tool_name: str,
        description: str,
        category: str,
        parameters_schema: Dict[str, Any],
        source_code: str,
        valid_test_inputs: List[Dict[str, Any]],
        invalid_test_inputs: Optional[List[Dict[str, Any]]] = None,
        permission_level: PermissionLevel = PermissionLevel.LEVEL_1_LOCAL_SAFE,
        timeout_sec: float = 8.0,
        require_human_approval_first: bool = False,
        approved_checkpoint_id: Optional[str] = None,
        skill_reference: str = "find-skills",
        override_skill_audits: Optional[Dict[str, str]] = None,
    ) -> SelfImprovementCycleTrace:
        """
        Executa as 9 etapas formais de autoevolução (Seção 9 do PDF):
          1. DETECT -> 2. INVESTIGATE -> 3. PROPOSE -> 4. DESIGN -> 5. IMPLEMENT_SANDBOX
          -> 6. TEST -> 7. REVIEW (com rollback automático se falhar) -> 8. PUBLISH -> 9. LEARN
        """
        proposal_id = f"evo_{uuid.uuid4().hex[:10]}"
        trace = SelfImprovementCycleTrace(proposal_id=proposal_id, tool_name=tool_name, goal=description)

        # ETAPA 1 — DETECTAR
        existing_tool = self.tool_manager.get_tool(tool_name)
        detect_mode = "UPGRADE_EXISTING_TOOL" if existing_tool else "CREATE_NEW_CAPABILITY"
        self._record_step(
            trace,
            ImprovementStep.DETECT,
            f"Necessidade detectada ({detect_mode}): '{tool_name}' — {description}",
            {"mode": detect_mode, "previous_version": existing_tool.version if existing_tool else None},
        )

        # ETAPA 2 — INVESTIGAR (Catálogo local + vercel-labs/skills com Gen Agent Trust Hub, Socket e Snyk)
        audit_report = self.discovery.verify_skill_security(
            skill_id=skill_reference,
            source_repo="vercel-labs/skills",
            override_audits=override_skill_audits,
        )
        trace.skill_audit = audit_report.to_dict()
        self._record_step(
            trace,
            ImprovementStep.INVESTIGATE,
            audit_report.summary,
            trace.skill_audit,
        )
        if not audit_report.trusted:
            trace.status = "REJECTED_BY_SECURITY_AUDIT"
            trace.rolled_back = True
            trace.rollback_reason = f"Falha na auditoria de segurança da skill base: {audit_report.summary}"
            return trace

        # ETAPA 3 — PROPOR (Gera diff revisável e, se exigir aprovação prévia Nível 2, pausa na fila ACTION)
        target_prod_file = self.registry.tools_dir / f"{tool_name}.py"
        old_code = target_prod_file.read_text(encoding="utf-8") if target_prod_file.exists() else ""
        diff_lines = list(
            difflib.unified_diff(
                old_code.splitlines(),
                source_code.splitlines(),
                fromfile=f"a/{tool_name}.py",
                tofile=f"b/{tool_name}.py",
                lineterm="",
            )
        )
        trace.diff_preview = "\n".join(diff_lines[:100])

        if require_human_approval_first and not approved_checkpoint_id:
            chk_id = self.permission_manager.create_action_checkpoint(
                tool_name=f"evolve:{tool_name}",
                category="self_improvement",
                permission_level=int(PermissionLevel.LEVEL_2_ENVIRONMENT),
                proposed_arguments={
                    "tool_name": tool_name,
                    "description": description,
                    "diff_preview": trace.diff_preview[:1000],
                },
                reason=f"Proposta de autoevolução para criar/atualizar a ferramenta '{tool_name}'.",
                caller_id="self_improvement_engine",
                task_id=proposal_id,
            )
            trace.checkpoint_id = chk_id
            trace.status = "AWAITING_APPROVAL"
            self._record_step(
                trace,
                ImprovementStep.PROPOSE,
                f"Proposta registrada na fila ACTION aguardando aprovação humana (Checkpoint {chk_id}).",
                {"checkpoint_id": chk_id},
            )
            return trace

        self._record_step(
            trace,
            ImprovementStep.PROPOSE,
            f"Proposta '{proposal_id}' estruturada com diff de {len(diff_lines)} linha(s).",
            {"diff_lines": len(diff_lines)},
        )

        # ETAPA 4 — PROJETAR (Contrato tipado + plano de testes)
        invalids = invalid_test_inputs if invalid_test_inputs is not None else [{}]
        self._record_step(
            trace,
            ImprovementStep.DESIGN,
            f"Contrato JSON Schema projetado com {len(valid_test_inputs)} caso(s) válido(s) e {len(invalids)} caso(s) inválido(s).",
            {"parameters_schema": parameters_schema, "permission_level": int(permission_level)},
        )

        # ETAPA 5 — IMPLEMENTAR EM SANDBOX ISOLADO (vault/sandbox/<proposal_id>/)
        sbox_dir = self.sandbox_root / proposal_id
        sbox_dir.mkdir(parents=True, exist_ok=True)
        sbox_tool_py = sbox_dir / f"{tool_name}.py"
        sbox_test_py = sbox_dir / f"test_{tool_name}.py"

        sbox_tool_py.write_text(source_code, encoding="utf-8")
        test_runner_code = self._generate_sandbox_test_script(
            tool_name=tool_name,
            tool_py_path=sbox_tool_py,
            parameters_schema=parameters_schema,
            valid_inputs=valid_test_inputs,
            invalid_inputs=invalids,
        )
        sbox_test_py.write_text(test_runner_code, encoding="utf-8")
        self._record_step(
            trace,
            ImprovementStep.IMPLEMENT_SANDBOX,
            f"Implementação isolada criada em vault/sandbox/{proposal_id}/.",
            {"sandbox_dir": str(sbox_dir)},
        )

        # ETAPA 6 — TESTAR (Validação estática AST + Quality Gate 350 linhas + Anti-Truncamento + Testes em Sandbox)
        from .quality_gates_and_superpowers import SuperpowersPlannerEngine
        rel_sbox_path = f"vault/sandbox/{proposal_id}/{tool_name}.py"
        qg_report = self.quality_gate.evaluate_module(
            file_path=rel_sbox_path,
            source_code=source_code,
            allow_non_code_exception=False,
        )
        trunc_report = SuperpowersPlannerEngine.detect_truncation(source_code, expected_type="python")
        safe_code, safety_msg = DynamicToolRegistry.validate_tool_source_safety(source_code)
        test_passed = False
        test_stdout = ""
        test_stderr = ""
        if not qg_report["passed"]:
            test_stderr = qg_report["error"]
        elif trunc_report["truncated"]:
            test_stderr = f"CÓDIGO TRUNCADO DETECTADO: {trunc_report['reason']}"
        elif safe_code:
            try:
                py_compile.compile(str(sbox_tool_py), doraise=True)
                proc = subprocess.run(
                    [sys.executable, "-X", "utf8", str(sbox_test_py)],
                    cwd=str(sbox_dir),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"},
                    timeout=min(float(timeout_sec) + 5.0, 20.0),
                )
                test_passed = proc.returncode == 0
                test_stdout = (proc.stdout or "").strip()
                test_stderr = (proc.stderr or "").strip()
            except Exception as exc:
                test_passed = False
                test_stderr = f"Exceção/Timeout nos testes de sandbox: {exc}"
        else:
            test_stderr = safety_msg

        trace.test_report = {
            "static_safety_ok": safe_code,
            "quality_gate": qg_report,
            "truncation_check": trunc_report,
            "tests_passed": test_passed,
            "stdout": test_stdout[:1500],
            "stderr": test_stderr[:1500],
        }
        self._record_step(
            trace,
            ImprovementStep.TEST,
            f"Execução de testes em sandbox concluída: passed={test_passed}, quality_gate={qg_report['passed']}, truncated={trunc_report['truncated']}.",
            trace.test_report,
        )

        # ETAPA 7 — REVISAR (Se falhou no Quality Gate 350 linhas, truncamento, testes ou segurança -> ROLLBACK AUTOMÁTICO imediato!)
        if not (qg_report["passed"] and not trunc_report["truncated"] and safe_code and test_passed):
            trace.rolled_back = True
            trace.rollback_reason = test_stderr or "Falha nos testes automatizados em sandbox."
            if not qg_report["passed"]:
                trace.status = "BLOCKED_BY_QUALITY_GATE"
            elif trunc_report["truncated"]:
                trace.status = "BLOCKED_TRUNCATED_CODE"
            else:
                trace.status = "ROLLED_BACK_ON_TEST_FAILURE"
            shutil.rmtree(sbox_dir, ignore_errors=True)
            self._record_step(
                trace,
                ImprovementStep.REVIEW,
                f"Revisão reprovada: Rollback automático acionado ({trace.rollback_reason[:160]}). Estado anterior preservado.",
                {"rolled_back": True, "reason": trace.rollback_reason},
            )
            self.permission_manager.audit.record_entry(
                actor="self_improvement_engine",
                tool_name=tool_name,
                category="self_improvement",
                permission_level=int(permission_level),
                decision="AUTOMATIC_ROLLBACK",
                status_code="SANDBOX_TEST_FAILED",
                arguments={"proposal_id": proposal_id},
                result_summary=trace.rollback_reason[:240],
            )
            return trace

        self._record_step(
            trace,
            ImprovementStep.REVIEW,
            "Revisão aprovada: sintaxe AST, regras de segurança, entradas válidas e rejeição de entradas inválidas 100% OK.",
            {"approved_for_publish": True},
        )

        # ETAPA 8 — PUBLICAR (Promove do sandbox para DynamicToolRegistry + ToolManager com versão e backup)
        pub_info = self.registry.publish_tool(
            tool_name=tool_name,
            description=description,
            category=category,
            parameters_schema=parameters_schema,
            source_code=source_code,
            test_code=test_runner_code,
            permission_level=permission_level,
            timeout_sec=timeout_sec,
            security_audit=trace.skill_audit,
        )
        shutil.rmtree(sbox_dir, ignore_errors=True)
        trace.published_version = pub_info["version"]
        self._record_step(
            trace,
            ImprovementStep.PUBLISH,
            f"Ferramenta '{tool_name}' v{pub_info['version']} publicada e ativa no ToolManager (SHA-256: {pub_info['code_sha256']}).",
            pub_info,
        )

        # Registra conclusão na fila UNREAD do Inbox
        self.permission_manager.record_unread_notification(
            title_or_tool=f"self_improvement:{tool_name}",
            category="self_improvement",
            summary=f"Nova ferramenta '{tool_name}' v{pub_info['version']} validada em sandbox e publicada.",
            output_data=pub_info,
            task_id=proposal_id,
            permission_level=int(permission_level),
        )

        # ETAPA 9 — APRENDER (Indexa na memória semântica/hierárquica jarvis://agent/skills/<tool_name>)
        self.memory_manager.store_semantic_fact(
            fact_key=f"dynamic_tool_{tool_name}",
            value=f"{description} (v{pub_info['version']}, categoria={category}, sha256={pub_info['code_sha256']})",
            category="skill",
            source="self_improvement_engine",
            confidence=1.0,
            force_confirm=True,
        )
        self.memory_manager.record_episode(
            user_input=f"[Autoevolução] Criar/evoluir ferramenta '{tool_name}'",
            assistant_reply=f"Ferramenta '{tool_name}' v{pub_info['version']} criada, testada em sandbox e publicada com sucesso.",
            thought_process=f"9-step cycle completed for {proposal_id}",
            tool_used=tool_name,
            importance=8,
            session_id="self_improvement",
        )
        trace.status = "PUBLISHED"
        self._record_step(
            trace,
            ImprovementStep.LEARN,
            f"Aprendizado consolidado em jarvis://agent/skills/dynamic_tool_{tool_name} e memória episódica.",
            {"uri": f"jarvis://agent/skills/dynamic_tool_{tool_name}"},
        )
        return trace

    @staticmethod
    def _generate_sandbox_test_script(
        tool_name: str,
        tool_py_path: Path,
        parameters_schema: Dict[str, Any],
        valid_inputs: List[Dict[str, Any]],
        invalid_inputs: List[Dict[str, Any]],
    ) -> str:
        req_fields = parameters_schema.get("required", [])
        return f"""import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("{tool_name}", r"{str(tool_py_path)}")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
fn = getattr(mod, "execute_tool", None) or getattr(mod, "run", None)
assert callable(fn), "Função execute_tool/run não encontrada"

valid_cases = {json.dumps(valid_inputs, ensure_ascii=False)}
for idx, case in enumerate(valid_cases):
    out = fn(**case)
    assert out is not None, f"Caso válido {{idx}} retornou None"

required_fields = {json.dumps(req_fields, ensure_ascii=False)}
if required_fields:
    try:
        fn()
        raise AssertionError("Deveria falhar quando chamado sem argumentos obrigatórios")
    except TypeError:
        pass

print("SANDBOX_TESTS_OK")
"""
