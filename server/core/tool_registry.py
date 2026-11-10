"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // DYNAMIC TOOL REGISTRY WITH VERSIONING & ROLLBACK (FASE 6 — SEÇÃO 8)
═══════════════════════════════════════════════════════════════════════════════════════════
Gerencia o ciclo de vida das ferramentas criadas ou evoluídas dinamicamente pelo J.A.R.V.I.S.:
  - Armazenamento persistente de metadados, versão semântica, hash SHA-256 e snapshots de rollback
    em SQLite (vault/jarvis_tools_registry.db) e módulos em server/evolutions/dynamic_tools/.
  - Validação estática AST + bloqueio de imports/chamadas proibidas antes do carregamento.
  - Ativação, desativação, atualização com backup e rollback imediato para a versão anterior
    (ou remoção limpa caso a versão 1.0.0 falhe).
"""
from __future__ import annotations

import ast
import contextlib
import hashlib
import importlib.util
import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from .tool_manager import PermissionLevel, ToolContract, ToolManager


class DynamicToolRegistry:
    """
    Registro persistente de ferramentas criadas/evoluídas pelo próprio J.A.R.V.I.S.
    com versionamento semântico e rollback instantâneo.
    """

    FORBIDDEN_CODE_TOKENS = (
        "jarvis_audit.db",
        "prevent_audit_trail_update",
        "prevent_audit_trail_delete",
        "--dangerously-skip-permissions",
        "FORBIDDEN_AGENT_PATHS",
        "os._exit",
    )

    def __init__(
        self,
        tool_manager: ToolManager,
        project_root: Optional[Path] = None,
        db_path: Optional[Path] = None,
        tools_dir: Optional[Path] = None,
    ):
        self.tool_manager = tool_manager
        self.project_root = (project_root or tool_manager.workspace_root).resolve()
        self.vault_dir = self.project_root / "vault"
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = (db_path or (self.vault_dir / "jarvis_tools_registry.db")).resolve()
        self.tools_dir = (tools_dir or (self.project_root / "server" / "evolutions" / "dynamic_tools")).resolve()
        self.backups_dir = self.tools_dir / "_backups"
        self.tools_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS dynamic_tools (
                    tool_name TEXT PRIMARY KEY,
                    version TEXT NOT NULL,
                    description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    permission_level INTEGER NOT NULL,
                    timeout_sec REAL NOT NULL,
                    parameters_schema_json TEXT NOT NULL,
                    code_path TEXT NOT NULL,
                    test_path TEXT DEFAULT '',
                    code_sha256 TEXT NOT NULL,
                    backup_code_path TEXT DEFAULT '',
                    previous_version TEXT DEFAULT '',
                    enabled INTEGER DEFAULT 1,
                    security_audit_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS dynamic_tool_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tool_name TEXT NOT NULL,
                    version TEXT NOT NULL,
                    action TEXT NOT NULL,
                    code_sha256 TEXT NOT NULL,
                    details TEXT DEFAULT '',
                    timestamp TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def bump_semver(version: str) -> str:
        parts = [int(x) for x in version.strip().split(".") if x.isdigit()]
        while len(parts) < 3:
            parts.append(0)
        parts[2] += 1
        return f"{parts[0]}.{parts[1]}.{parts[2]}"

    @classmethod
    def validate_tool_source_safety(cls, source_code: str) -> Tuple[bool, str]:
        """
        Verifica via AST e inspeção léxica que a ferramenta dinâmica:
          1. Possui sintaxe Python válida.
          2. Define uma função `execute_tool(**kwargs)` ou `run(**kwargs)`.
          3. Não contém tokens proibidos que tentem burlar o PermissionManager ou a auditoria.
        """
        for tok in cls.FORBIDDEN_CODE_TOKENS:
            if tok in source_code:
                return False, f"Código rejeitado: contém token proibido de segurança ('{tok}')."

        try:
            tree = ast.parse(source_code)
        except SyntaxError as syn:
            return False, f"Erro de sintaxe na linha {syn.lineno}: {syn.msg}"

        func_names = {
            node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        if not ("execute_tool" in func_names or "run" in func_names):
            return False, "O código da ferramenta deve definir uma função 'execute_tool' ou 'run'."

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in ("ctypes", "winreg"):
                        return False, f"Importação direta de módulo de baixo nível '{alias.name}' não permitida sem revisão Nível 4."
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if "permission_manager" in mod:
                    return False, "Ferramentas dinâmicas são proibidas de importar ou alterar 'permission_manager'."

        return True, "OK"

    @staticmethod
    def _load_handler_from_file(py_path: Path, tool_name: str) -> Callable[..., Any]:
        spec = importlib.util.spec_from_file_location(f"jarvis_dyn_{tool_name}_{int(datetime.now().timestamp()*1000)}", str(py_path))
        if spec is None or spec.loader is None:
            raise ImportError(f"Não foi possível criar spec para {py_path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        handler = getattr(mod, "execute_tool", None) or getattr(mod, "run", None)
        if not callable(handler):
            raise AttributeError(f"Módulo {py_path.name} não possui função 'execute_tool' ou 'run' chamável.")
        return handler

    def publish_tool(
        self,
        tool_name: str,
        description: str,
        category: str,
        parameters_schema: Dict[str, Any],
        source_code: str,
        test_code: str = "",
        permission_level: PermissionLevel = PermissionLevel.LEVEL_1_LOCAL_SAFE,
        timeout_sec: float = 10.0,
        security_audit: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        safe, reason = self.validate_tool_source_safety(source_code)
        if not safe:
            raise ValueError(reason)

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        code_sha = hashlib.sha256(source_code.encode("utf-8")).hexdigest()[:16]
        target_py = self.tools_dir / f"{tool_name}.py"
        target_test = self.tools_dir / f"test_{tool_name}.py"

        with self._connect() as conn:
            existing = conn.execute("SELECT * FROM dynamic_tools WHERE tool_name = ?;", (tool_name,)).fetchone()
            prev_ver = ""
            backup_path_str = ""
            if existing:
                prev_ver = str(existing["version"])
                new_ver = self.bump_semver(prev_ver)
                if target_py.exists():
                    bkp_file = self.backups_dir / f"{tool_name}_v{prev_ver.replace('.', '_')}.py"
                    shutil.copy2(target_py, bkp_file)
                    backup_path_str = str(bkp_file)
            else:
                new_ver = "1.0.0"

            target_py.write_text(source_code, encoding="utf-8")
            if test_code:
                target_test.write_text(test_code, encoding="utf-8")

            handler = self._load_handler_from_file(target_py, tool_name)
            contract = ToolContract(
                name=tool_name,
                description=description,
                category=category,
                parameters_schema=parameters_schema,
                handler=handler,
                permission_level=permission_level,
                timeout_sec=timeout_sec,
                version=new_ver,
            )
            self.tool_manager.register_tool(contract)

            conn.execute(
                """
                INSERT OR REPLACE INTO dynamic_tools
                (tool_name, version, description, category, permission_level, timeout_sec, parameters_schema_json,
                 code_path, test_path, code_sha256, backup_code_path, previous_version, enabled, security_audit_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, COALESCE((SELECT created_at FROM dynamic_tools WHERE tool_name = ?), ?), ?);
                """,
                (
                    tool_name,
                    new_ver,
                    description,
                    category,
                    int(permission_level),
                    float(timeout_sec),
                    json.dumps(parameters_schema, ensure_ascii=False),
                    str(target_py),
                    str(target_test) if test_code else "",
                    code_sha,
                    backup_path_str,
                    prev_ver,
                    json.dumps(security_audit or {}, ensure_ascii=False),
                    tool_name,
                    now_str,
                    now_str,
                ),
            )
            conn.execute(
                "INSERT INTO dynamic_tool_history (tool_name, version, action, code_sha256, details, timestamp) VALUES (?, ?, 'PUBLISHED', ?, ?, ?);",
                (tool_name, new_ver, code_sha, f"Publicada em {target_py.name}", now_str),
            )

        return {
            "tool_name": tool_name,
            "version": new_ver,
            "previous_version": prev_ver,
            "code_sha256": code_sha,
            "code_path": str(target_py),
            "backup_code_path": backup_path_str,
        }

    def rollback_tool(self, tool_name: str, reason: str = "Falha pós-atualização") -> Dict[str, Any]:
        """
        Restaura imediatamente a versão anterior funcional da ferramenta (se existir backup)
        ou desativa e remove a ferramenta recém-criada caso não haja versão anterior.
        """
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM dynamic_tools WHERE tool_name = ?;", (tool_name,)).fetchone()
            if not row:
                return {"rolled_back": False, "error": f"Ferramenta '{tool_name}' não encontrada no registro dinâmico."}

            bkp_str = str(row["backup_code_path"] or "")
            prev_ver = str(row["previous_version"] or "")
            code_path = Path(str(row["code_path"]))

            if bkp_str and Path(bkp_str).exists() and prev_ver:
                bkp_path = Path(bkp_str)
                shutil.copy2(bkp_path, code_path)
                restored_code = code_path.read_text(encoding="utf-8")
                restored_sha = hashlib.sha256(restored_code.encode("utf-8")).hexdigest()[:16]
                handler = self._load_handler_from_file(code_path, tool_name)
                schema = json.loads(row["parameters_schema_json"] or "{}")
                contract = ToolContract(
                    name=tool_name,
                    description=str(row["description"]),
                    category=str(row["category"]),
                    parameters_schema=schema,
                    handler=handler,
                    permission_level=PermissionLevel(int(row["permission_level"])),
                    timeout_sec=float(row["timeout_sec"]),
                    version=prev_ver,
                )
                self.tool_manager.register_tool(contract)
                conn.execute(
                    "UPDATE dynamic_tools SET version = ?, code_sha256 = ?, updated_at = ? WHERE tool_name = ?;",
                    (prev_ver, restored_sha, now_str, tool_name),
                )
                conn.execute(
                    "INSERT INTO dynamic_tool_history (tool_name, version, action, code_sha256, details, timestamp) VALUES (?, ?, 'ROLLED_BACK_TO_PREV', ?, ?, ?);",
                    (tool_name, prev_ver, restored_sha, reason, now_str),
                )
                return {
                    "rolled_back": True,
                    "mode": "RESTORED_PREVIOUS_VERSION",
                    "tool_name": tool_name,
                    "active_version": prev_ver,
                    "code_sha256": restored_sha,
                }

            # Se era v1.0.0 sem versão anterior, remove do ToolManager e marca desativada
            self.tool_manager.unregister_tool(tool_name)
            if code_path.exists():
                code_path.unlink()
            conn.execute("UPDATE dynamic_tools SET enabled = 0, updated_at = ? WHERE tool_name = ?;", (now_str, tool_name))
            conn.execute(
                "INSERT INTO dynamic_tool_history (tool_name, version, action, code_sha256, details, timestamp) VALUES (?, ?, 'ROLLED_BACK_UNREGISTERED', ?, ?, ?);",
                (tool_name, str(row["version"]), str(row["code_sha256"]), reason, now_str),
            )
            return {
                "rolled_back": True,
                "mode": "UNREGISTERED_CLEANLY",
                "tool_name": tool_name,
                "active_version": None,
            }

    def list_dynamic_tools(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM dynamic_tools ORDER BY updated_at DESC;").fetchall()
            return [dict(r) for r in rows]
