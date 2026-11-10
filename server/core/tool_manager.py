"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // CENTRALIZED TOOL MANAGER (FASE 2 — SEÇÃO 7 DO PDF)
═══════════════════════════════════════════════════════════════════════════════════════════
Gerenciador centralizado de ferramentas com:
  - Contratos explícitos (nome, descrição, categoria, JSON Schema de parâmetros, nível 0-4, timeout).
  - Validação rigorosa de entradas contra o JSON Schema antes da execução.
  - Controle de timeout assíncrono/síncrono e tratamento estruturado de erros.
  - Níveis de Permissão 0 a 4 integráveis ao PermissionManager (Fase 5).
  - Trilha de auditoria completa de cada execução (nunca simula ferramentas inexistentes).
"""
from __future__ import annotations

import asyncio
import inspect
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


class PermissionLevel(IntEnum):
    LEVEL_0_READ = 0          # Leitura de arquivos autorizados, logs, documentação e status
    LEVEL_1_LOCAL_SAFE = 1    # Criação/edição dentro do workspace, execução de testes e relatórios
    LEVEL_2_ENVIRONMENT = 2   # Instalação de pacotes, alteração de config, início de serviços
    LEVEL_3_EXTERNAL = 3      # Envio de mensagens/e-mails, publicação externa, contato com terceiros
    LEVEL_4_CRITICAL = 4      # Pagamentos, exclusão irreversível, credenciais, privilégios admin


@dataclass
class ToolContract:
    name: str
    description: str
    category: str
    parameters_schema: Dict[str, Any]
    handler: Callable[..., Any]
    permission_level: PermissionLevel = PermissionLevel.LEVEL_0_READ
    timeout_sec: float = 15.0
    reversible: bool = True
    enabled: bool = True
    version: str = "1.0.0"
    dynamic_level_evaluator: Optional[Callable[[Dict[str, Any]], PermissionLevel]] = None


@dataclass
class ToolExecutionResult:
    tool_name: str
    success: bool
    output: Any
    error: Optional[str] = None
    duration_ms: float = 0.0
    permission_level: int = 0
    timestamp: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    verified: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "success": self.success,
            "output": self.output,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "permission_level": self.permission_level,
            "timestamp": self.timestamp,
            "verified": self.verified,
            "metadata": self.metadata,
        }


class ToolManager:
    """
    Registro e executor central de ferramentas do J.A.R.V.I.S.
    Garante que toda chamada passe por validação de schema, verificação de permissão,
    timeout estrito e log de auditoria.
    """

    JSON_TYPE_MAP = {
        "string": str,
        "integer": int,
        "number": (int, float),
        "boolean": bool,
        "array": list,
        "object": dict,
    }

    def __init__(
        self,
        workspace_root: Optional[Path] = None,
        max_auto_permission_level: PermissionLevel = PermissionLevel.LEVEL_1_LOCAL_SAFE,
        permission_checker: Optional[Callable[[ToolContract, Dict[str, Any]], Tuple[bool, str]]] = None,
        permission_manager: Optional[Any] = None,
    ):
        self.workspace_root = (workspace_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.max_auto_permission_level = max_auto_permission_level
        self.permission_checker = permission_checker
        self.permission_manager = permission_manager
        self._tools: Dict[str, ToolContract] = {}
        self.audit_log: List[Dict[str, Any]] = []
        self._register_foundational_tools()

    def register_tool(self, contract: ToolContract) -> None:
        if not contract.name or not callable(contract.handler):
            raise ValueError("ToolContract requer 'name' válido e 'handler' executável.")
        self._tools[contract.name] = contract

    def unregister_tool(self, name: str) -> bool:
        return self._tools.pop(name, None) is not None

    def set_tool_enabled(self, name: str, enabled: bool) -> bool:
        if name not in self._tools:
            return False
        self._tools[name].enabled = enabled
        return True

    def get_tool(self, name: str) -> Optional[ToolContract]:
        return self._tools.get(name)

    def list_tools(self, only_enabled: bool = True) -> List[Dict[str, Any]]:
        result = []
        for t in self._tools.values():
            if only_enabled and not t.enabled:
                continue
            result.append(
                {
                    "name": t.name,
                    "description": t.description,
                    "category": t.category,
                    "parameters_schema": t.parameters_schema,
                    "permission_level": int(t.permission_level),
                    "timeout_sec": t.timeout_sec,
                    "reversible": t.reversible,
                    "enabled": t.enabled,
                    "version": t.version,
                }
            )
        return result

    def validate_arguments(self, schema: Dict[str, Any], arguments: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        if not isinstance(arguments, dict):
            return False, "Os argumentos da ferramenta devem ser um objeto JSON (dict)."

        required_fields = schema.get("required", [])
        properties = schema.get("properties", {})

        for req in required_fields:
            if req not in arguments or arguments[req] is None:
                return False, f"Parâmetro obrigatório ausente: '{req}'."

        for key, val in arguments.items():
            if key not in properties:
                if schema.get("additionalProperties", True) is False:
                    return False, f"Parâmetro não permitido pelo schema: '{key}'."
                continue

            prop_spec = properties[key]
            expected_type_name = prop_spec.get("type")
            if expected_type_name in self.JSON_TYPE_MAP and val is not None:
                py_type = self.JSON_TYPE_MAP[expected_type_name]
                # Em Python bool é subclasse de int; evitar aceitar True como integer
                if expected_type_name in ("integer", "number") and isinstance(val, bool):
                    return False, f"Parâmetro '{key}' esperava tipo '{expected_type_name}', recebeu boolean."
                if not isinstance(val, py_type):
                    return False, (
                        f"Parâmetro '{key}' esperava tipo '{expected_type_name}', "
                        f"recebeu '{type(val).__name__}'."
                    )

            if "enum" in prop_spec and val not in prop_spec["enum"]:
                return False, f"Parâmetro '{key}' deve ser um de {prop_spec['enum']}, recebeu '{val}'."

        return True, None

    async def execute(
        self,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        authorized_level: Optional[PermissionLevel] = None,
        caller_id: str = "cognitive_engine",
        task_id: str = "",
        checkpoint_id: Optional[str] = None,
    ) -> ToolExecutionResult:
        args = arguments or {}
        t0 = time.perf_counter()

        contract = self._tools.get(tool_name)
        if contract is None:
            res = ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Ferramenta '{tool_name}' não existe no ToolManager (execução simulada proibida).",
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                verified=False,
            )
            self._record_audit(res, args, caller_id, "NOT_FOUND")
            return res

        req_perm_level = contract.permission_level
        if callable(contract.dynamic_level_evaluator):
            try:
                req_perm_level = contract.dynamic_level_evaluator(args)
            except Exception:
                req_perm_level = contract.permission_level

        if not contract.enabled:
            res = ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Ferramenta '{tool_name}' está desativada.",
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                permission_level=int(req_perm_level),
                verified=False,
            )
            self._record_audit(res, args, caller_id, "DISABLED")
            return res

        # 1. Validação de JSON Schema
        valid, schema_err = self.validate_arguments(contract.parameters_schema, args)
        if not valid:
            res = ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Erro de validação de parâmetros: {schema_err}",
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                permission_level=int(req_perm_level),
                verified=False,
            )
            self._record_audit(res, args, caller_id, "INVALID_SCHEMA")
            return res

        # 2. Verificação de Permissão (Níveis 0 a 4 + PermissionManager com Checkpoint)
        effective_max = authorized_level if authorized_level is not None else self.max_auto_permission_level
        if self.permission_checker is not None:
            allowed, reason = self.permission_checker(contract, args)
            if not allowed:
                res = ToolExecutionResult(
                    tool_name=tool_name,
                    success=False,
                    output=None,
                    error=f"Permissão negada (Nível {int(req_perm_level)}): {reason}",
                    duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    permission_level=int(req_perm_level),
                    verified=False,
                )
                self._record_audit(res, args, caller_id, "PERMISSION_DENIED")
                return res
        elif self.permission_manager is not None and authorized_level is None:
            allowed, reason, chk_id = self.permission_manager.check_tool_permission(
                contract=contract,
                arguments=args,
                effective_level=req_perm_level,
                caller_id=caller_id,
                task_id=task_id,
                checkpoint_id=checkpoint_id,
            )
            if not allowed:
                res = ToolExecutionResult(
                    tool_name=tool_name,
                    success=False,
                    output=None,
                    error=reason,
                    duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    permission_level=int(req_perm_level),
                    verified=False,
                    metadata={"checkpoint_id": chk_id, "requires_approval": chk_id is not None},
                )
                self._record_audit(res, args, caller_id, "REQUIRES_APPROVAL" if chk_id else "PERMISSION_DENIED")
                return res
        elif req_perm_level > effective_max:
            res = ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=(
                    f"A ferramenta '{tool_name}' requer Permissão Nível {int(req_perm_level)}, "
                    f"mas o limite automático atual é Nível {int(effective_max)}. Aprovação humana necessária."
                ),
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                permission_level=int(req_perm_level),
                verified=False,
            )
            self._record_audit(res, args, caller_id, "REQUIRES_APPROVAL")
            return res

        # 3. Execução real com controle de timeout
        try:
            if inspect.iscoroutinefunction(contract.handler):
                raw_out = await asyncio.wait_for(contract.handler(**args), timeout=contract.timeout_sec)
            else:
                raw_out = await asyncio.wait_for(
                    asyncio.to_thread(contract.handler, **args),
                    timeout=contract.timeout_sec,
                )
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            res = ToolExecutionResult(
                tool_name=tool_name,
                success=True,
                output=raw_out,
                error=None,
                duration_ms=duration_ms,
                permission_level=int(req_perm_level),
                verified=True,
            )
            self._record_audit(res, args, caller_id, "EXECUTED_OK")
            return res
        except asyncio.TimeoutError:
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            res = ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Timeout excedido ({contract.timeout_sec}s) ao executar '{tool_name}'.",
                duration_ms=duration_ms,
                permission_level=int(req_perm_level),
                verified=False,
            )
            self._record_audit(res, args, caller_id, "TIMEOUT")
            return res
        except Exception as exc:
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            res = ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Exceção na execução de '{tool_name}': {exc}",
                duration_ms=duration_ms,
                permission_level=int(req_perm_level),
                verified=False,
            )
            self._record_audit(res, args, caller_id, "EXECUTION_ERROR")
            return res

    def _record_audit(
        self,
        result: ToolExecutionResult,
        arguments: Dict[str, Any],
        caller_id: str,
        status_code: str,
    ) -> None:
        safe_args = {}
        for k, v in arguments.items():
            if any(sec in k.lower() for sec in ("pass", "secret", "token", "key", "pin")):
                safe_args[k] = "[REDACTED]"
            else:
                safe_args[k] = str(v)[:200] if isinstance(v, str) else v

        entry = {
            "timestamp": result.timestamp,
            "caller_id": caller_id,
            "tool_name": result.tool_name,
            "status_code": status_code,
            "success": result.success,
            "permission_level": result.permission_level,
            "duration_ms": result.duration_ms,
            "arguments": safe_args,
            "error": result.error,
        }
        self.audit_log.append(entry)
        if len(self.audit_log) > 500:
            self.audit_log = self.audit_log[-500:]
        if self.permission_manager is not None and hasattr(self.permission_manager, "audit"):
            try:
                contract = self._tools.get(result.tool_name)
                cat = contract.category if contract else "unknown"
                self.permission_manager.audit.record_entry(
                    actor=caller_id,
                    tool_name=result.tool_name,
                    category=cat,
                    permission_level=result.permission_level,
                    decision="EXECUTED" if result.success else "FAILED",
                    status_code=status_code,
                    arguments=safe_args,
                    result_summary=str(result.error or "OK")[:300],
                )
            except Exception:
                pass

    def _resolve_safe_workspace_path(self, relative_or_abs: str) -> Path:
        candidate = Path(relative_or_abs)
        if not candidate.is_absolute():
            candidate = (self.workspace_root / candidate).resolve()
        else:
            candidate = candidate.resolve()
        # Garante que está dentro do workspace e não lê arquivos sensíveis ou de auditoria
        if self.workspace_root not in candidate.parents and candidate != self.workspace_root:
            raise PermissionError(f"Caminho fora do workspace autorizado: {candidate}")
        if candidate.name in (
            ".env",
            "phone_config.json",
            ".mcp.json",
            "jarvis_audit.db",
            "jarvis_audit.db-wal",
            "jarvis_audit.db-shm",
            "jarvis_permissions.db",
        ):
            raise PermissionError(f"Acesso direto ao arquivo sensível '{candidate.name}' bloqueado.")
        return candidate

    def _register_foundational_tools(self) -> None:
        def _read_workspace_file(path: str, max_chars: int = 8000) -> Dict[str, Any]:
            target = self._resolve_safe_workspace_path(path)
            if not target.exists() or not target.is_file():
                raise FileNotFoundError(f"Arquivo não encontrado: {path}")
            content = target.read_text(encoding="utf-8-sig", errors="replace")
            return {
                "path": str(target.relative_to(self.workspace_root)),
                "size_bytes": target.stat().st_size,
                "content": content[:max_chars],
                "truncated": len(content) > max_chars,
            }

        def _list_workspace_dir(path: str = ".") -> Dict[str, Any]:
            target = self._resolve_safe_workspace_path(path)
            if not target.exists() or not target.is_dir():
                raise NotADirectoryError(f"Diretório inválido: {path}")
            items = []
            for p in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))[:100]:
                if p.name in (".env", ".git", "node_modules", "__pycache__"):
                    continue
                items.append(
                    {
                        "name": p.name,
                        "type": "dir" if p.is_dir() else "file",
                        "size_bytes": p.stat().st_size if p.is_file() else 0,
                    }
                )
            return {"directory": str(target.relative_to(self.workspace_root)), "entries": items}

        def _system_health_snapshot() -> Dict[str, Any]:
            import platform
            return {
                "os": platform.system(),
                "release": platform.release(),
                "python_version": platform.python_version(),
                "workspace_root": str(self.workspace_root),
                "registered_tools_count": len(self._tools),
            }

        self.register_tool(
            ToolContract(
                name="read_workspace_file",
                description="Lê o conteúdo de um arquivo autorizado dentro do workspace (bloqueia .env e segredos).",
                category="files",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "max_chars": {"type": "integer"},
                    },
                    "required": ["path"],
                    "additionalProperties": False,
                },
                handler=_read_workspace_file,
                permission_level=PermissionLevel.LEVEL_0_READ,
                timeout_sec=5.0,
            )
        )

        self.register_tool(
            ToolContract(
                name="list_workspace_directory",
                description="Lista arquivos e pastas de um diretório dentro do workspace autorizado.",
                category="files",
                parameters_schema={
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                    "required": [],
                    "additionalProperties": False,
                },
                handler=_list_workspace_dir,
                permission_level=PermissionLevel.LEVEL_0_READ,
                timeout_sec=5.0,
            )
        )

        self.register_tool(
            ToolContract(
                name="system_health_snapshot",
                description="Retorna telemetria básica do ambiente Python, sistema operacional e ferramentas ativas.",
                category="system",
                parameters_schema={
                    "type": "object",
                    "properties": {},
                    "required": [],
                    "additionalProperties": False,
                },
                handler=_system_health_snapshot,
                permission_level=PermissionLevel.LEVEL_0_READ,
                timeout_sec=3.0,
            )
        )
