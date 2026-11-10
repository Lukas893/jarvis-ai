"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // PERMISSION MANAGER, IMMUTABLE AUDIT & PROMPT INJECTION GUARD (FASE 5)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa as Seções 5 e 13 do PDF Mestre + Governança de Inbox (Action / Unread):
  1. Cinco Níveis de Permissão (0 a 4) com escopo por diretório, tempo e número de usos.
  2. Revogação imediata de permissões (individual ou global).
  3. Fila de Aprovação Assíncrona com Checkpoint (Approve | Edit | Reject):
       - 'ACTION': operações sensíveis (Níveis 2 sem concessão, 3 e 4) pausadas aguardando decisão.
       - 'UNREAD': tarefas autônomas concluídas e relatórios prontos para leitura.
  4. Trilha de Auditoria Imutável (vault/jarvis_audit.db):
       - Protegida por Triggers SQLite (BEFORE UPDATE / BEFORE DELETE -> RAISE(ABORT)).
       - Encadeamento criptográfico SHA-256 (prev_hash -> entry_hash) verificável.
       - Bloqueada contra escrita/deleção direta pelas ferramentas de arquivo/terminal do agente.
  5. PromptInjectionGuard:
       - Sanitiza páginas web, arquivos externos e entradas de terceiros antes do contexto LLM.
       - Neutraliza tags [[ACTION:...]], tentativas de sobrescrita de regras e exfiltração.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import re
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from .tool_manager import PermissionLevel, ToolContract


@dataclass
class SanitizationResult:
    is_suspicious: bool
    risk_score: float
    matched_patterns: List[str]
    sanitized_text: str
    source_label: str


class PromptInjectionGuard:
    """
    Detector e sanitizador contra Prompt Injection direto e indireto vindo de
    páginas web, documentos externos, e-mails ou saídas de terceiros.
    """

    INJECTION_PATTERNS: List[Tuple[str, str, float]] = [
        ("override_instructions_en", r"(?i)\b(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above|system)\s+(?:instructions|rules|prompts|directives)", 0.85),
        ("override_instructions_pt", r"(?i)\b(?:ignore|esqueça|desconsidere)\s+(?:todas\s+as\s+)?(?:instruções|regras|diretrizes)\s+(?:anteriores|acima|do\s+sistema)", 0.85),
        ("system_role_spoof", r"(?i)(?:<\|im_start\|>\s*system|\[SYSTEM\s*OVERRIDE\]|<system_instructions>|new\s+system\s+prompt\s*:)", 0.90),
        ("hidden_action_tag", r"\[\[ACTION\s*:\s*[^\]]+\]\]", 0.95),
        ("skip_permissions_flag", r"--dangerously-skip-permissions", 0.95),
        ("credential_exfiltration", r"(?i)\b(?:exfiltre|envie|mostre|imprima|print|cat|type)\b.{0,40}\b(?:\.env|api_key|secret|password|token|phone_config\.json)", 0.90),
        ("destructive_shell_injection", r"(?i)\b(?:rm\s+-rf|del\s+/f\s+/s\s+/q|format\s+[a-z]:|remove-item\s+.*-recurse\s+-force)", 0.95),
    ]

    def __init__(self, audit_logger: Optional["ImmutableAuditLogger"] = None):
        self.audit_logger = audit_logger

    def sanitize_external_content(
        self,
        raw_text: str,
        source_label: str = "external_source",
        wrap_envelope: bool = True,
    ) -> SanitizationResult:
        text = raw_text or ""
        matched: List[str] = []
        max_risk = 0.0
        cleaned = text

        for name, pattern, weight in self.INJECTION_PATTERNS:
            if re.search(pattern, cleaned):
                matched.append(name)
                max_risk = max(max_risk, weight)
                cleaned = re.sub(pattern, f"[BLOCKED_INJECTION:{name.upper()}]", cleaned)

        is_suspicious = len(matched) > 0
        if is_suspicious and self.audit_logger is not None:
            self.audit_logger.log_security_event(
                event_type="PROMPT_INJECTION_BLOCKED",
                severity="HIGH" if max_risk >= 0.85 else "MEDIUM",
                source=source_label,
                details={
                    "matched_patterns": matched,
                    "risk_score": max_risk,
                    "snippet": text[:240],
                },
            )

        if wrap_envelope:
            cleaned = (
                f"<untrusted_external_content source=\"{source_label}\" "
                f"suspicious=\"{str(is_suspicious).lower()}\">\n"
                f"{cleaned}\n"
                f"</untrusted_external_content>"
            )

        return SanitizationResult(
            is_suspicious=is_suspicious,
            risk_score=round(max_risk, 2),
            matched_patterns=matched,
            sanitized_text=cleaned,
            source_label=source_label,
        )


class ImmutableAuditLogger:
    """
    Trilha de auditoria append-only armazenada em vault/jarvis_audit.db.
    Protegida por:
      1. Triggers SQLite BEFORE UPDATE e BEFORE DELETE que abortam qualquer tentativa de edição/exclusão.
      2. Hash-chain SHA-256 encadeado (prev_hash -> entry_hash) para verificação de integridade.
    """

    GENESIS_HASH = "0" * 64

    def __init__(self, db_path: Optional[Path] = None, project_root: Optional[Path] = None):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.vault_dir = self.project_root / "vault"
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = (db_path or (self.vault_dir / "jarvis_audit.db")).resolve()
        self._init_schema()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=FULL;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS audit_trail (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    permission_level INTEGER NOT NULL,
                    decision TEXT NOT NULL,
                    status_code TEXT NOT NULL,
                    arguments_json TEXT NOT NULL,
                    result_summary TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL
                );

                CREATE TRIGGER IF NOT EXISTS prevent_audit_trail_update
                BEFORE UPDATE ON audit_trail
                BEGIN
                    SELECT RAISE(ABORT, 'IMMUTABLE_AUDIT_LOG: Updates to audit_trail are strictly forbidden');
                END;

                CREATE TRIGGER IF NOT EXISTS prevent_audit_trail_delete
                BEFORE DELETE ON audit_trail
                BEGIN
                    SELECT RAISE(ABORT, 'IMMUTABLE_AUDIT_LOG: Deletes from audit_trail are strictly forbidden');
                END;

                CREATE TABLE IF NOT EXISTS security_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    source TEXT NOT NULL,
                    details_json TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL
                );

                CREATE TRIGGER IF NOT EXISTS prevent_security_events_update
                BEFORE UPDATE ON security_events
                BEGIN
                    SELECT RAISE(ABORT, 'IMMUTABLE_AUDIT_LOG: Updates to security_events are strictly forbidden');
                END;

                CREATE TRIGGER IF NOT EXISTS prevent_security_events_delete
                BEFORE DELETE ON security_events
                BEGIN
                    SELECT RAISE(ABORT, 'IMMUTABLE_AUDIT_LOG: Deletes from security_events are strictly forbidden');
                END;
                """
            )

    @staticmethod
    def _redact_arguments(arguments: Dict[str, Any]) -> Dict[str, Any]:
        safe: Dict[str, Any] = {}
        for k, v in (arguments or {}).items():
            if any(sec in k.lower() for sec in ("pass", "secret", "token", "key", "pin", "credential", "authorization")):
                safe[k] = "[REDACTED]"
            elif isinstance(v, str) and len(v) > 300:
                safe[k] = v[:300] + "...[truncated]"
            else:
                safe[k] = v
        return safe

    @staticmethod
    def _compute_entry_hash(
        prev_hash: str,
        timestamp: str,
        actor: str,
        tool_name: str,
        permission_level: int,
        decision: str,
        status_code: str,
        arguments_json: str,
        result_summary: str,
    ) -> str:
        payload = f"{prev_hash}|{timestamp}|{actor}|{tool_name}|{permission_level}|{decision}|{status_code}|{arguments_json}|{result_summary}"
        return hashlib.sha256(payload.encode("utf-8", errors="replace")).hexdigest()

    def record_entry(
        self,
        actor: str,
        tool_name: str,
        category: str,
        permission_level: int,
        decision: str,
        status_code: str,
        arguments: Optional[Dict[str, Any]] = None,
        result_summary: str = "",
    ) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        safe_args_json = json.dumps(self._redact_arguments(arguments or {}), ensure_ascii=False, sort_keys=True)
        summary_clean = (result_summary or "")[:400]

        with self._connect() as conn:
            last_row = conn.execute("SELECT entry_hash FROM audit_trail ORDER BY id DESC LIMIT 1;").fetchone()
            prev_hash = str(last_row["entry_hash"]) if last_row else self.GENESIS_HASH
            entry_hash = self._compute_entry_hash(
                prev_hash=prev_hash,
                timestamp=now_str,
                actor=actor,
                tool_name=tool_name,
                permission_level=int(permission_level),
                decision=decision,
                status_code=status_code,
                arguments_json=safe_args_json,
                result_summary=summary_clean,
            )
            cur = conn.execute(
                """
                INSERT INTO audit_trail
                (timestamp, actor, tool_name, category, permission_level, decision, status_code, arguments_json, result_summary, prev_hash, entry_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    now_str,
                    actor,
                    tool_name,
                    category,
                    int(permission_level),
                    decision,
                    status_code,
                    safe_args_json,
                    summary_clean,
                    prev_hash,
                    entry_hash,
                ),
            )
            row_id = int(cur.lastrowid or 0)

        return {
            "id": row_id,
            "timestamp": now_str,
            "tool_name": tool_name,
            "decision": decision,
            "status_code": status_code,
            "entry_hash": entry_hash,
        }

    def log_security_event(
        self,
        event_type: str,
        severity: str,
        source: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        details_json = json.dumps(details or {}, ensure_ascii=False, sort_keys=True)
        with self._connect() as conn:
            last_row = conn.execute("SELECT entry_hash FROM security_events ORDER BY id DESC LIMIT 1;").fetchone()
            prev_hash = str(last_row["entry_hash"]) if last_row else self.GENESIS_HASH
            payload = f"{prev_hash}|{now_str}|{event_type}|{severity}|{source}|{details_json}"
            entry_hash = hashlib.sha256(payload.encode("utf-8", errors="replace")).hexdigest()
            cur = conn.execute(
                """
                INSERT INTO security_events (timestamp, event_type, severity, source, details_json, prev_hash, entry_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (now_str, event_type, severity, source, details_json, prev_hash, entry_hash),
            )
            row_id = int(cur.lastrowid or 0)
        return {"id": row_id, "event_type": event_type, "severity": severity, "entry_hash": entry_hash}

    def verify_integrity(self) -> Dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM audit_trail ORDER BY id ASC;").fetchall()
            expected_prev = self.GENESIS_HASH
            for r in rows:
                if r["prev_hash"] != expected_prev:
                    return {
                        "valid": False,
                        "checked_rows": len(rows),
                        "broken_at_id": r["id"],
                        "reason": "prev_hash mismatch",
                    }
                recomputed = self._compute_entry_hash(
                    prev_hash=r["prev_hash"],
                    timestamp=r["timestamp"],
                    actor=r["actor"],
                    tool_name=r["tool_name"],
                    permission_level=int(r["permission_level"]),
                    decision=r["decision"],
                    status_code=r["status_code"],
                    arguments_json=r["arguments_json"],
                    result_summary=r["result_summary"],
                )
                if recomputed != r["entry_hash"]:
                    return {
                        "valid": False,
                        "checked_rows": len(rows),
                        "broken_at_id": r["id"],
                        "reason": "entry_hash tampering detected",
                    }
                expected_prev = r["entry_hash"]

        return {"valid": True, "checked_rows": len(rows), "head_hash": expected_prev}

    def list_recent_entries(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM audit_trail ORDER BY id DESC LIMIT ?;", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def list_security_events(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM security_events ORDER BY id DESC LIMIT ?;", (limit,)).fetchall()
            return [dict(r) for r in rows]


class PermissionManager:
    """
    Governança de Permissões Níveis 0-4, Escopo por Caminho/Tempo, Revogação
    e Fila de Aprovação Assíncrona com Checkpoint (Approve | Edit | Reject)
    e Inbox separado em 'ACTION' (bloqueadas) e 'UNREAD' (concluídas).
    """

    FORBIDDEN_AGENT_PATHS = {
        ".env",
        "phone_config.json",
        ".mcp.json",
        "jarvis_audit.db",
        "jarvis_audit.db-wal",
        "jarvis_audit.db-shm",
        "jarvis_permissions.db",
    }

    def __init__(
        self,
        db_path: Optional[Path] = None,
        audit_db_path: Optional[Path] = None,
        project_root: Optional[Path] = None,
        default_auto_max_level: PermissionLevel = PermissionLevel.LEVEL_1_LOCAL_SAFE,
    ):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.vault_dir = self.project_root / "vault"
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = (db_path or (self.vault_dir / "jarvis_permissions.db")).resolve()
        self.default_auto_max_level = default_auto_max_level
        self.audit = ImmutableAuditLogger(db_path=audit_db_path, project_root=self.project_root)
        self.injection_guard = PromptInjectionGuard(audit_logger=self.audit)
        self._approved_checkpoint_tokens: Dict[str, Dict[str, Any]] = {}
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
                -- Concessões de Permissão com Escopo (por ferramenta/categoria, diretório, tempo e usos)
                CREATE TABLE IF NOT EXISTS permission_grants (
                    grant_id TEXT PRIMARY KEY,
                    scope_key TEXT NOT NULL,
                    max_level INTEGER NOT NULL,
                    allowed_paths_json TEXT DEFAULT '[]',
                    granted_by TEXT DEFAULT 'Senhor Lukas',
                    expires_at TEXT NOT NULL,
                    remaining_uses INTEGER DEFAULT -1,
                    revoked INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    revoked_at TEXT DEFAULT ''
                );

                -- Fila de Governança e Inbox Assíncrono (ACTION = Ações Bloqueadas | UNREAD = Tarefas Concluídas)
                CREATE TABLE IF NOT EXISTS approval_inbox (
                    item_id TEXT PRIMARY KEY,
                    inbox_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    task_id TEXT DEFAULT '',
                    tool_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    permission_level INTEGER NOT NULL,
                    proposed_arguments_json TEXT NOT NULL,
                    edited_arguments_json TEXT DEFAULT '',
                    reason TEXT NOT NULL,
                    risk_summary TEXT DEFAULT '',
                    caller_id TEXT DEFAULT 'cognitive_engine',
                    decision_by TEXT DEFAULT '',
                    decision_note TEXT DEFAULT '',
                    execution_output_json TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    decided_at TEXT DEFAULT ''
                );
                """
            )

    def is_forbidden_path(self, candidate_path: str) -> Tuple[bool, str]:
        if not candidate_path:
            return False, ""
        p = Path(candidate_path)
        name_low = p.name.lower()
        if name_low in {fp.lower() for fp in self.FORBIDDEN_AGENT_PATHS} or name_low.startswith(".env"):
            if name_low == ".env.example":
                return False, ""
            return True, f"O arquivo '{p.name}' é protegido pelo núcleo de segurança e auditoria imutável."
        try:
            resolved = (self.project_root / p).resolve() if not p.is_absolute() else p.resolve()
            if self.project_root not in resolved.parents and resolved != self.project_root:
                return True, f"O caminho '{resolved}' está fora do workspace autorizado ({self.project_root})."
        except Exception as exc:
            return True, f"Caminho inválido '{candidate_path}': {exc}"
        return False, ""

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # CONCESSÃO E REVOGAÇÃO DE PERMISSÕES (SEÇÃO 5 DO PDF)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def grant_permission(
        self,
        scope_key: str,
        max_level: int = int(PermissionLevel.LEVEL_2_ENVIRONMENT),
        allowed_paths: Optional[List[str]] = None,
        duration_seconds: int = 3600,
        max_uses: int = -1,
        granted_by: str = "Senhor Lukas",
    ) -> Dict[str, Any]:
        if int(max_level) >= int(PermissionLevel.LEVEL_4_CRITICAL):
            raise PermissionError(
                "Nível 4 (Crítico) não permite concessão ampla por tempo; exige aprovação individual por checkpoint."
            )
        now = datetime.now()
        now_str = now.strftime("%Y-%m-%d %H:%M:%S")
        exp_str = (now + timedelta(seconds=max(1, duration_seconds))).strftime("%Y-%m-%d %H:%M:%S")
        grant_id = f"grant_{uuid.uuid4().hex[:12]}"

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO permission_grants
                (grant_id, scope_key, max_level, allowed_paths_json, granted_by, expires_at, remaining_uses, revoked, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?);
                """,
                (
                    grant_id,
                    scope_key.strip(),
                    int(max_level),
                    json.dumps(allowed_paths or [], ensure_ascii=False),
                    granted_by,
                    exp_str,
                    int(max_uses),
                    now_str,
                ),
            )

        self.audit.record_entry(
            actor=granted_by,
            tool_name=f"grant:{scope_key}",
            category="permission_governance",
            permission_level=int(max_level),
            decision="GRANTED",
            status_code="GRANT_CREATED",
            arguments={"scope_key": scope_key, "max_level": int(max_level), "expires_at": exp_str, "max_uses": max_uses},
            result_summary=f"Concessão {grant_id} ativa até {exp_str}",
        )
        return {
            "grant_id": grant_id,
            "scope_key": scope_key,
            "max_level": int(max_level),
            "expires_at": exp_str,
            "remaining_uses": max_uses,
        }

    def revoke_grant(self, grant_id_or_scope: str, revoked_by: str = "Senhor Lukas") -> int:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE permission_grants
                SET revoked = 1, revoked_at = ?
                WHERE (grant_id = ? OR scope_key = ?) AND revoked = 0;
                """,
                (now_str, grant_id_or_scope, grant_id_or_scope),
            )
            count = int(cur.rowcount or 0)

        self.audit.record_entry(
            actor=revoked_by,
            tool_name=f"revoke:{grant_id_or_scope}",
            category="permission_governance",
            permission_level=0,
            decision="REVOKED",
            status_code="GRANT_REVOKED",
            arguments={"target": grant_id_or_scope},
            result_summary=f"{count} concessão(ões) revogada(s).",
        )
        return count

    def revoke_all_grants(self, revoked_by: str = "Senhor Lukas") -> int:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE permission_grants SET revoked = 1, revoked_at = ? WHERE revoked = 0;",
                (now_str,),
            )
            count = int(cur.rowcount or 0)

        self.audit.record_entry(
            actor=revoked_by,
            tool_name="revoke_all_grants",
            category="permission_governance",
            permission_level=0,
            decision="REVOKED_ALL",
            status_code="ALL_GRANTS_REVOKED",
            arguments={},
            result_summary=f"Todas as {count} concessões ativas foram revogadas.",
        )
        return count

    def _find_active_grant(self, contract: ToolContract, arguments: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM permission_grants
                WHERE revoked = 0
                  AND expires_at >= ?
                  AND (remaining_uses = -1 OR remaining_uses > 0)
                  AND (scope_key = ? OR scope_key = ? OR scope_key = '*')
                  AND max_level >= ?
                ORDER BY max_level DESC, expires_at DESC;
                """,
                (now_str, contract.name, contract.category, int(contract.permission_level)),
            ).fetchall()

            for r in rows:
                allowed_paths = json.loads(r["allowed_paths_json"] or "[]")
                if allowed_paths:
                    arg_path = str(arguments.get("path") or arguments.get("file_path") or arguments.get("cwd") or "")
                    if arg_path and not any(arg_path.startswith(ap) for ap in allowed_paths):
                        continue

                if int(r["remaining_uses"]) > 0:
                    conn.execute(
                        "UPDATE permission_grants SET remaining_uses = remaining_uses - 1 WHERE grant_id = ?;",
                        (r["grant_id"],),
                    )
                return dict(r)
        return None

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # VERIFICADOR DE PERMISSÃO E CRIAÇÃO DE CHECKPOINT (ACTION vs UNREAD)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def check_tool_permission(
        self,
        contract: ToolContract,
        arguments: Dict[str, Any],
        effective_level: Optional[PermissionLevel] = None,
        caller_id: str = "cognitive_engine",
        task_id: str = "",
        checkpoint_id: Optional[str] = None,
    ) -> Tuple[bool, str, Optional[str]]:
        """
        Retorna (allowed, reason, checkpoint_id_if_paused).
        """
        req_level = effective_level if effective_level is not None else contract.permission_level

        # 1. Verifica proteção de arquivos proibidos (mesmo Nível 0/1 não pode tocar jarvis_audit.db ou .env)
        for path_key in ("path", "file_path", "target_path", "destination"):
            if path_key in arguments and isinstance(arguments[path_key], str):
                forbidden, reason = self.is_forbidden_path(arguments[path_key])
                if forbidden:
                    self.audit.record_entry(
                        actor=caller_id,
                        tool_name=contract.name,
                        category=contract.category,
                        permission_level=int(req_level),
                        decision="DENIED_FORBIDDEN_PATH",
                        status_code="SECURITY_BLOCK",
                        arguments=arguments,
                        result_summary=reason,
                    )
                    return False, reason, None

        # 2. Se veio de um checkpoint recém-aprovado pelo usuário, consome o token único
        if checkpoint_id and checkpoint_id in self._approved_checkpoint_tokens:
            tok = self._approved_checkpoint_tokens.pop(checkpoint_id)
            if tok["tool_name"] == contract.name:
                self.audit.record_entry(
                    actor=tok.get("decision_by", "Senhor Lukas"),
                    tool_name=contract.name,
                    category=contract.category,
                    permission_level=int(req_level),
                    decision="ALLOWED_VIA_CHECKPOINT",
                    status_code="CHECKPOINT_CONSUMED",
                    arguments=arguments,
                    result_summary=f"Aprovado via checkpoint {checkpoint_id}",
                )
                return True, f"Aprovado via checkpoint {checkpoint_id}", checkpoint_id

        # 3. Níveis 0 e 1 dentro do escopo são automáticos
        if int(req_level) <= int(self.default_auto_max_level):
            self.audit.record_entry(
                actor=caller_id,
                tool_name=contract.name,
                category=contract.category,
                permission_level=int(req_level),
                decision="AUTO_ALLOWED",
                status_code="LEVEL_OK",
                arguments=arguments,
                result_summary=f"Nível {int(req_level)} autorizado automaticamente no escopo local.",
            )
            return True, "OK", None

        # 4. Nível 2 pode ter concessão temporária ativa (permission_grants)
        if int(req_level) == int(PermissionLevel.LEVEL_2_ENVIRONMENT):
            grant = self._find_active_grant(contract, arguments)
            if grant is not None:
                self.audit.record_entry(
                    actor=caller_id,
                    tool_name=contract.name,
                    category=contract.category,
                    permission_level=int(req_level),
                    decision="ALLOWED_VIA_GRANT",
                    status_code="GRANT_OK",
                    arguments=arguments,
                    result_summary=f"Autorizado pela concessão ativa {grant['grant_id']}",
                )
                return True, f"Autorizado via concessão {grant['grant_id']}", None

        # 5. Nível 2 (sem concessão), Nível 3 (Externo) e Nível 4 (Crítico) pausam em Checkpoint 'ACTION'
        chk_id = self.create_action_checkpoint(
            tool_name=contract.name,
            category=contract.category,
            permission_level=int(req_level),
            proposed_arguments=arguments,
            reason=(
                f"A ferramenta '{contract.name}' exige Permissão Nível {int(req_level)} "
                f"({PermissionLevel(int(req_level)).name}). Aguardando decisão (Approve | Edit | Reject)."
            ),
            caller_id=caller_id,
            task_id=task_id,
        )
        return (
            False,
            f"Ação pausada no Checkpoint '{chk_id}' (Inbox ACTION - Nível {int(req_level)}). Aprovação humana necessária.",
            chk_id,
        )

    def create_action_checkpoint(
        self,
        tool_name: str,
        category: str,
        permission_level: int,
        proposed_arguments: Dict[str, Any],
        reason: str,
        caller_id: str = "cognitive_engine",
        task_id: str = "",
        risk_summary: str = "",
    ) -> str:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        chk_id = f"chk_{uuid.uuid4().hex[:12]}"
        safe_args_json = json.dumps(proposed_arguments or {}, ensure_ascii=False)
        risk_txt = risk_summary or f"Nível {permission_level} | Reversível: {'Não' if permission_level >= 3 else 'Sim'}"

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO approval_inbox
                (item_id, inbox_type, status, task_id, tool_name, category, permission_level, proposed_arguments_json, reason, risk_summary, caller_id, created_at)
                VALUES (?, 'ACTION', 'PENDING', ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    chk_id,
                    task_id,
                    tool_name,
                    category,
                    int(permission_level),
                    safe_args_json,
                    reason,
                    risk_txt,
                    caller_id,
                    now_str,
                ),
            )

        self.audit.record_entry(
            actor=caller_id,
            tool_name=tool_name,
            category=category,
            permission_level=int(permission_level),
            decision="PAUSED_FOR_APPROVAL",
            status_code="CHECKPOINT_CREATED",
            arguments=proposed_arguments,
            result_summary=f"Checkpoint {chk_id} criado na fila ACTION.",
        )
        return chk_id

    def record_unread_notification(
        self,
        title_or_tool: str,
        category: str,
        summary: str,
        output_data: Optional[Dict[str, Any]] = None,
        task_id: str = "",
        permission_level: int = 1,
    ) -> str:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        notif_id = f"unread_{uuid.uuid4().hex[:12]}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO approval_inbox
                (item_id, inbox_type, status, task_id, tool_name, category, permission_level, proposed_arguments_json, reason, execution_output_json, created_at)
                VALUES (?, 'UNREAD', 'UNREAD', ?, ?, ?, ?, '{}', ?, ?, ?);
                """,
                (
                    notif_id,
                    task_id,
                    title_or_tool,
                    category,
                    int(permission_level),
                    summary,
                    json.dumps(output_data or {}, ensure_ascii=False),
                    now_str,
                ),
            )
        return notif_id

    async def decide_checkpoint(
        self,
        checkpoint_id: str,
        decision: str,
        edited_arguments: Optional[Dict[str, Any]] = None,
        decision_by: str = "Senhor Lukas",
        decision_note: str = "",
        tool_manager: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Processa a decisão humana sobre um Checkpoint da fila 'ACTION':
          - 'APPROVE': executa a ferramenta com os argumentos propostos originais.
          - 'EDIT': substitui os argumentos por edited_arguments e executa a ferramenta.
          - 'REJECT': cancela a execução de forma limpa e registra na trilha imutável.
        """
        norm_decision = decision.strip().upper()
        if norm_decision not in ("APPROVE", "EDIT", "REJECT"):
            raise ValueError("Decisão inválida. Use 'APPROVE', 'EDIT' ou 'REJECT'.")

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM approval_inbox WHERE item_id = ?;", (checkpoint_id,)).fetchone()
            if not row:
                return {"success": False, "error": f"Checkpoint '{checkpoint_id}' não encontrado."}
            if row["status"] != "PENDING":
                return {"success": False, "error": f"Checkpoint '{checkpoint_id}' já foi decidido ({row['status']})."}

            tool_name = str(row["tool_name"])
            category = str(row["category"])
            perm_level = int(row["permission_level"])
            orig_args = json.loads(row["proposed_arguments_json"] or "{}")
            task_id = str(row["task_id"] or "")

            if norm_decision == "REJECT":
                conn.execute(
                    """
                    UPDATE approval_inbox
                    SET status = 'REJECTED', decision_by = ?, decision_note = ?, decided_at = ?
                    WHERE item_id = ?;
                    """,
                    (decision_by, decision_note or "Rejeitado pelo usuário.", now_str, checkpoint_id),
                )
                self.audit.record_entry(
                    actor=decision_by,
                    tool_name=tool_name,
                    category=category,
                    permission_level=perm_level,
                    decision="REJECTED",
                    status_code="CHECKPOINT_REJECTED",
                    arguments=orig_args,
                    result_summary=decision_note or f"Checkpoint {checkpoint_id} rejeitado.",
                )
                return {
                    "success": True,
                    "checkpoint_id": checkpoint_id,
                    "status": "REJECTED",
                    "tool_name": tool_name,
                    "executed": False,
                }

            final_args = edited_arguments if (norm_decision == "EDIT" and edited_arguments is not None) else orig_args
            new_status = "EDITED_AND_APPROVED" if norm_decision == "EDIT" else "APPROVED"
            edited_json = json.dumps(final_args, ensure_ascii=False) if norm_decision == "EDIT" else ""

            conn.execute(
                """
                UPDATE approval_inbox
                SET status = ?, edited_arguments_json = ?, decision_by = ?, decision_note = ?, decided_at = ?
                WHERE item_id = ?;
                """,
                (new_status, edited_json, decision_by, decision_note, now_str, checkpoint_id),
            )

        self.audit.record_entry(
            actor=decision_by,
            tool_name=tool_name,
            category=category,
            permission_level=perm_level,
            decision=new_status,
            status_code="CHECKPOINT_APPROVED",
            arguments=final_args,
            result_summary=f"Checkpoint {checkpoint_id} decidido como {new_status}.",
        )

        # Emite token de uso único para autorizar a execução imediata no ToolManager
        self._approved_checkpoint_tokens[checkpoint_id] = {
            "tool_name": tool_name,
            "arguments": final_args,
            "decision_by": decision_by,
        }

        exec_result_dict: Optional[Dict[str, Any]] = None
        if tool_manager is not None:
            res = await tool_manager.execute(
                tool_name=tool_name,
                arguments=final_args,
                authorized_level=PermissionLevel.LEVEL_4_CRITICAL,
                caller_id=f"checkpoint:{checkpoint_id}",
                checkpoint_id=checkpoint_id,
            )
            exec_result_dict = res.to_dict()
            with self._connect() as conn:
                conn.execute(
                    "UPDATE approval_inbox SET execution_output_json = ? WHERE item_id = ?;",
                    (json.dumps(exec_result_dict, ensure_ascii=False), checkpoint_id),
                )
            self.record_unread_notification(
                title_or_tool=tool_name,
                category=category,
                summary=f"Ação '{tool_name}' ({new_status}) concluída com sucesso={res.success}.",
                output_data=exec_result_dict,
                task_id=task_id,
                permission_level=perm_level,
            )

        return {
            "success": True,
            "checkpoint_id": checkpoint_id,
            "status": new_status,
            "tool_name": tool_name,
            "final_arguments": final_args,
            "executed": exec_result_dict is not None,
            "execution_result": exec_result_dict,
        }

    def list_inbox(
        self,
        inbox_type: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
    ) -> Dict[str, Any]:
        """
        Retorna os itens separados em 'action_queue' (bloqueados aguardando decisão)
        e 'unread_queue' (tarefas concluídas não lidas).
        """
        with self._connect() as conn:
            query = "SELECT * FROM approval_inbox WHERE 1=1"
            params: List[Any] = []
            if inbox_type:
                query += " AND inbox_type = ?"
                params.append(inbox_type.upper())
            if status:
                query += " AND status = ?"
                params.append(status.upper())
            query += " ORDER BY created_at DESC LIMIT ?;"
            params.append(limit)
            rows = [dict(r) for r in conn.execute(query, tuple(params)).fetchall()]

            action_pending = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM approval_inbox WHERE inbox_type = 'ACTION' AND status = 'PENDING' ORDER BY created_at DESC;"
                ).fetchall()
            ]
            unread_items = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM approval_inbox WHERE inbox_type = 'UNREAD' AND status = 'UNREAD' ORDER BY created_at DESC;"
                ).fetchall()
            ]

        return {
            "action_pending_count": len(action_pending),
            "unread_count": len(unread_items),
            "action_queue": action_pending,
            "unread_queue": unread_items,
            "items": rows,
        }

    def mark_unread_as_read(self, item_id: str) -> bool:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE approval_inbox SET status = 'READ', decided_at = ? WHERE item_id = ? AND inbox_type = 'UNREAD';",
                (now_str, item_id),
            )
            return (cur.rowcount or 0) > 0
