"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // BUILT-IN REAL TOOLS & ANDROID ARTEMIS CONNECTOR (FASE 4)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa e registra no ToolManager as ferramentas reais operacionais:
  1. Filesystem Seguro com Allowlist e Diff (fs_read_file, fs_write_file, fs_edit_file, fs_search_files)
  2. Terminal com Classificação Automática de Risco (Níveis 0..4) e Timeout (terminal_execute)
  3. Git, Testes e Linters Reais (git_status_and_diff, run_python_linter, run_pytest_suite)
  4. Browser / Extração Web com Sanitização Anti-Prompt Injection (browser_fetch_and_extract)
  5. Automação Windows e Visão Multi-Monitor (windows_capture_screen, windows_gui_action)
  6. AcademicSolver Estruturado (academic_solve_multiple_choice)
  7. Conector Android Padrão Google ARTEMIS via ADB/Logcat + Ponte MCP REA
     (android_artemis_status, android_artemis_logcat, android_artemis_action)
"""
from __future__ import annotations

import ast
import difflib
import html
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from academic_solver import AcademicSolver
except ImportError:
    from server.academic_solver import AcademicSolver

from .permission_manager import PermissionManager, PromptInjectionGuard
from .tool_manager import PermissionLevel, ToolContract, ToolManager


class TerminalRiskClassifier:
    """
    Classificador determinístico de risco para comandos de terminal (Níveis 0 a 4).
    """

    LEVEL_4_PATTERNS = [
        r"(?i)\b(?:rm\s+-rf|del\s+/f|rmdir\s+/s|remove-item\b.*-recurse)",
        r"(?i)\b(?:format\s+[a-z]:|diskpart|bcdedit|reg\s+delete|cipher\s+/w)",
        r"(?i)\b(?:shutdown|restart-computer|stop-computer|taskkill\s+/f|stop-process\b.*-force)",
        r"(?i)\b(?:git\s+push\b.*--force|git\s+reset\s+--hard|git\s+clean\s+-fd)",
        r"(?i)--dangerously-skip-permissions",
        r"(?i)\b(?:\.env\b|jarvis_audit\.db|jarvis_permissions\.db|phone_config\.json)",
        r"(?i)\b(?:net\s+user|runas\b|icacls\b|takeown\b)",
    ]

    LEVEL_3_PATTERNS = [
        r"(?i)\b(?:git\s+push|npm\s+publish|twine\s+upload)",
        r"(?i)\b(?:curl\b.*(?:-X\s*(?:POST|PUT|DELETE)|--data|-d\b)|invoke-restmethod\b.*-method\s+(?:post|put|delete))",
        r"(?i)\b(?:ssh\s+|scp\s+|sftp\s+|nc\s+|ncat\s+)",
    ]

    LEVEL_2_PATTERNS = [
        r"(?i)\b(?:pip\s+install|pip\s+uninstall|npm\s+install|npm\s+ci|winget\s+install)",
        r"(?i)\b(?:git\s+commit|git\s+checkout|git\s+merge|git\s+rebase|git\s+stash)",
        r"(?i)\b(?:mkdir|new-item|move-item|copy-item|ren\b|rename-item)",
    ]

    LEVEL_0_PREFIXES = (
        "git status",
        "git diff",
        "git log",
        "git branch",
        "git show",
        "python --version",
        "python -v",
        "node --version",
        "npm --version",
        "whoami",
        "hostname",
        "dir",
        "ls",
        "get-childitem",
        "get-location",
        "pwd",
        "echo ",
        "ipconfig",
        "arp -a",
    )

    @classmethod
    def classify(cls, command: str) -> Tuple[PermissionLevel, str]:
        cmd = (command or "").strip()
        if not cmd:
            return PermissionLevel.LEVEL_0_READ, "Comando vazio (leitura)."

        for pat in cls.LEVEL_4_PATTERNS:
            if re.search(pat, cmd):
                return (
                    PermissionLevel.LEVEL_4_CRITICAL,
                    f"Comando crítico/destrutivo ou que acessa segredos/auditoria detectado ({pat}).",
                )

        for pat in cls.LEVEL_3_PATTERNS:
            if re.search(pat, cmd):
                return (
                    PermissionLevel.LEVEL_3_EXTERNAL,
                    f"Comando com comunicação/publicação externa detectado ({pat}).",
                )

        for pat in cls.LEVEL_2_PATTERNS:
            if re.search(pat, cmd):
                return (
                    PermissionLevel.LEVEL_2_ENVIRONMENT,
                    f"Comando de modificação de ambiente/repositório detectado ({pat}).",
                )

        low = cmd.lower()
        if any(low.startswith(pref) for pref in cls.LEVEL_0_PREFIXES):
            return PermissionLevel.LEVEL_0_READ, "Comando de inspeção somente-leitura."

        if low.startswith(("pytest", "python -m unittest", "python -m py_compile", "python tests/")):
            return PermissionLevel.LEVEL_1_LOCAL_SAFE, "Execução local segura de teste/verificação."

        # Qualquer outro comando shell não listado em leitura/teste sobe para Nível 2 por precaução
        return PermissionLevel.LEVEL_2_ENVIRONMENT, "Comando de terminal geral classificado como Nível 2."


class AndroidArtemisConnector:
    """
    Conector opcional para diagnóstico e controle Android inspirado na arquitetura
    Google ARTEMIS (Observe ADB/Logcat + UI Hierarchy -> Classify Risk -> Act -> Verify),
    compatível com ADB nativo e com o servidor MCP 'rea' (list_adb_devices, read_adb_logcat, etc.).
    """

    def __init__(self, workspace_root: Path, injection_guard: Optional[PromptInjectionGuard] = None):
        self.workspace_root = workspace_root
        self.injection_guard = injection_guard or PromptInjectionGuard()

    @staticmethod
    def find_adb_binary() -> Optional[str]:
        workspace_root = Path(__file__).resolve().parents[2]
        common_paths = [
            workspace_root / "server" / "platform-tools" / "adb.exe",
            workspace_root / "platform-tools" / "adb.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk" / "platform-tools" / "adb.exe",
            Path("C:/Android/platform-tools/adb.exe"),
        ]
        for cp in common_paths:
            if cp.exists():
                return str(cp.resolve())
        adb_in_path = shutil.which("adb")
        if adb_in_path:
            return adb_in_path
        return None

    @staticmethod
    def classify_android_action(args: Dict[str, Any]) -> PermissionLevel:
        act = str(args.get("action", "list_devices")).lower().strip()
        if act in ("list_devices", "battery", "window_info", "dump_ui_hierarchy"):
            return PermissionLevel.LEVEL_0_READ
        if act in ("screenshot",):
            return PermissionLevel.LEVEL_1_LOCAL_SAFE
        if act in ("tap", "swipe", "input_text", "keyevent"):
            return PermissionLevel.LEVEL_2_ENVIRONMENT
        if act in ("open_url", "start_activity", "send_broadcast"):
            return PermissionLevel.LEVEL_3_EXTERNAL
        return PermissionLevel.LEVEL_4_CRITICAL

    def get_status(self) -> Dict[str, Any]:
        adb_bin = self.find_adb_binary()
        devices: List[Dict[str, str]] = []
        adb_ready = False
        raw_out = ""

        if adb_bin:
            try:
                proc = subprocess.run(
                    [adb_bin, "devices", "-l"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    timeout=5.0,
                )
                raw_out = (proc.stdout or "").strip()
                adb_ready = proc.returncode == 0
                for line in raw_out.splitlines()[1:]:
                    line_s = line.strip()
                    if line_s and not line_s.startswith("*"):
                        parts = line_s.split()
                        if len(parts) >= 2:
                            devices.append({"serial": parts[0], "state": parts[1], "details": " ".join(parts[2:])})
            except Exception as exc:
                raw_out = f"Erro ao consultar ADB: {exc}"

        phone_ctrl_serial = ""
        try:
            try:
                from phone_controller import PhoneController
            except ImportError:
                from server.phone_controller import PhoneController
            phone_ctrl_serial = PhoneController.get_active_serial() or ""
            for s_dev in PhoneController.list_connected_devices():
                if not any(d.get("serial") == s_dev for d in devices):
                    devices.append({"serial": s_dev, "state": "device", "details": "PhoneController TCP 5037"})
        except Exception:
            pass

        return {
            "pattern": "Google ARTEMIS + PhoneController Unified Bridge (ADB + Logcat + UI Hierarchy + MCP REA)",
            "adb_binary": adb_bin,
            "adb_available": adb_bin is not None,
            "adb_server_ready": adb_ready,
            "phone_controller_bridge": True,
            "active_serial": phone_ctrl_serial or (devices[0]["serial"] if devices else ""),
            "connected_devices": devices,
            "device_count": len(devices),
            "rea_mcp_tools": [
                "list_adb_devices",
                "inspect_adb_device",
                "read_adb_logcat",
                "capture_adb_screen",
                "inspect_adb_window",
                "start_adb_activity",
            ],
        }

    def read_logcat_triage(self, lines: int = 80, filter_spec: str = "*:W") -> Dict[str, Any]:
        adb_bin = self.find_adb_binary()
        lines_clamped = max(10, min(int(lines), 500))
        if not adb_bin:
            return {
                "adb_available": False,
                "connected": False,
                "message": "Binário 'adb' não detectado no PATH local; conector pronto para uso via servidor MCP 'rea' (read_adb_logcat) ou ADB local.",
                "anomalies": [],
                "sanitized_log": "",
            }

        try:
            proc = subprocess.run(
                [adb_bin, "logcat", "-d", "-t", str(lines_clamped), filter_spec],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8.0,
            )
            raw_log = (proc.stdout or proc.stderr or "").strip()
            san = self.injection_guard.sanitize_external_content(raw_log, source_label="android_logcat", wrap_envelope=True)
            anomalies = []
            for ln in raw_log.splitlines():
                if any(k in ln for k in ("FATAL EXCEPTION", "ANR in", "AndroidRuntime", "SecurityException", "OutOfMemoryError")):
                    anomalies.append(ln[:200])
            return {
                "adb_available": True,
                "connected": proc.returncode == 0,
                "lines_requested": lines_clamped,
                "anomalies_count": len(anomalies),
                "anomalies": anomalies[:15],
                "suspicious_injection": san.is_suspicious,
                "sanitized_log": san.sanitized_text[:4000],
            }
        except Exception as exc:
            return {"adb_available": True, "connected": False, "error": str(exc), "anomalies": []}

    def execute_action(
        self,
        action: str,
        parameters: Optional[Dict[str, Any]] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        params = parameters or {}
        act = action.lower().strip()
        req_level = self.classify_android_action({"action": act})
        adb_bin = self.find_adb_binary()

        cmd_preview: List[str] = ["adb"]
        if act == "list_devices":
            cmd_preview = ["adb", "devices", "-l"]
        elif act == "battery":
            cmd_preview = ["adb", "shell", "dumpsys", "battery"]
        elif act == "dump_ui_hierarchy":
            cmd_preview = ["adb", "exec-out", "uiautomator", "dump", "/dev/tty"]
        elif act == "tap":
            x, y = int(params.get("x", 500)), int(params.get("y", 500))
            cmd_preview = ["adb", "shell", "input", "tap", str(x), str(y)]
        elif act == "swipe":
            x1, y1 = int(params.get("x1", 500)), int(params.get("y1", 1200))
            x2, y2 = int(params.get("x2", 500)), int(params.get("y2", 400))
            dur = int(params.get("duration_ms", 300))
            cmd_preview = ["adb", "shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(dur)]
        elif act == "input_text":
            safe_txt = re.sub(r"[^a-zA-Z0-9_.\-@]", "%s", str(params.get("text", "")))
            cmd_preview = ["adb", "shell", "input", "text", safe_txt]
        elif act == "keyevent":
            keycode = str(params.get("keycode", "KEYCODE_HOME"))
            cmd_preview = ["adb", "shell", "input", "keyevent", keycode]
        elif act == "open_url":
            url = str(params.get("url", "https://example.com"))
            cmd_preview = ["adb", "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url]
        elif act == "install_apk":
            apk = str(params.get("apk_path", ""))
            cmd_preview = ["adb", "install", "-r", apk]
        elif act == "uninstall_pkg":
            pkg = str(params.get("package", ""))
            cmd_preview = ["adb", "uninstall", pkg]
        else:
            raise ValueError(f"Ação Android ARTEMIS desconhecida: '{action}'")

        if dry_run or not adb_bin:
            return {
                "executed": False,
                "dry_run": dry_run or (adb_bin is None),
                "action": act,
                "permission_level": int(req_level),
                "command_preview": " ".join(cmd_preview),
                "adb_available": adb_bin is not None,
            }

        cmd_real = [adb_bin] + cmd_preview[1:]
        proc = subprocess.run(
            cmd_real,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10.0,
        )
        return {
            "executed": proc.returncode == 0,
            "return_code": proc.returncode,
            "action": act,
            "permission_level": int(req_level),
            "stdout": (proc.stdout or "").strip()[:2000],
            "stderr": (proc.stderr or "").strip()[:1000],
        }


def register_all_phase4_tools(
    tool_manager: ToolManager,
    permission_manager: Optional[PermissionManager] = None,
    model_router: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Registra todas as ferramentas reais da Fase 4 no ToolManager,
    vinculadas aos Níveis de Permissão 0 a 4 e ao PromptInjectionGuard.
    """
    if permission_manager is not None and tool_manager.permission_manager is None:
        tool_manager.permission_manager = permission_manager

    workspace_root = tool_manager.workspace_root
    inj_guard = (
        permission_manager.injection_guard
        if permission_manager is not None
        else PromptInjectionGuard()
    )
    artemis = AndroidArtemisConnector(workspace_root=workspace_root, injection_guard=inj_guard)

    # Diretórios do workspace onde escrita Nível 1 é automática
    LEVEL_1_WRITE_PREFIXES = (
        "vault/outputs",
        "vault/generated_sites",
        "vault/generated_diagrams",
        "vault/prospection",
        "vault/datasets",
        "vault/sandbox",
        "vault/raw",
        "vault/wiki",
        "server/evolutions",
        "tests",
        "scripts",
        "apps",
    )

    def _classify_write_path(args: Dict[str, Any]) -> PermissionLevel:
        raw_p = str(args.get("path", "")).replace("\\", "/").lstrip("./")
        low_name = Path(raw_p).name.lower()
        if low_name in PermissionManager.FORBIDDEN_AGENT_PATHS or (low_name.startswith(".env") and low_name != ".env.example"):
            return PermissionLevel.LEVEL_4_CRITICAL
        if any(raw_p.startswith(pref) for pref in LEVEL_1_WRITE_PREFIXES):
            return PermissionLevel.LEVEL_1_LOCAL_SAFE
        # Modificar código-fonte fora das pastas de saída/testes sobe para Nível 2
        return PermissionLevel.LEVEL_2_ENVIRONMENT

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 1. FILESYSTEM SEGURO COM ALLOWLIST E DIFF
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def _fs_read_file(path: str, max_chars: int = 10000, sanitize_untrusted: bool = True) -> Dict[str, Any]:
        target = tool_manager._resolve_safe_workspace_path(path)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {path}")
        raw_text = target.read_text(encoding="utf-8-sig", errors="replace")[:max_chars]
        rel = str(target.relative_to(workspace_root)).replace("\\", "/")
        if sanitize_untrusted:
            san = inj_guard.sanitize_external_content(raw_text, source_label=f"file:{rel}", wrap_envelope=False)
            return {
                "path": rel,
                "size_bytes": target.stat().st_size,
                "content": san.sanitized_text,
                "prompt_injection_detected": san.is_suspicious,
                "matched_patterns": san.matched_patterns,
            }
        return {"path": rel, "size_bytes": target.stat().st_size, "content": raw_text, "prompt_injection_detected": False}

    def _fs_write_file(path: str, content: str, create_dirs: bool = True) -> Dict[str, Any]:
        target = tool_manager._resolve_safe_workspace_path(path)
        rel_norm = str(target.relative_to(workspace_root)).replace("\\", "/")
        if rel_norm.startswith("vault/sandbox/"):
            from .quality_gates_and_superpowers import ModularQualityGate
            qg = ModularQualityGate(project_root=workspace_root).evaluate_module(file_path=rel_norm, source_code=content)
            if not qg["passed"]:
                raise ValueError(qg["error"])
        if create_dirs:
            target.parent.mkdir(parents=True, exist_ok=True)
        existed = target.exists()
        old_content = target.read_text(encoding="utf-8-sig", errors="replace") if existed else ""
        target.write_text(content, encoding="utf-8")
        diff_lines = list(
            difflib.unified_diff(
                old_content.splitlines(),
                content.splitlines(),
                fromfile=f"a/{target.name}",
                tofile=f"b/{target.name}",
                lineterm="",
            )
        )
        return {
            "path": str(target.relative_to(workspace_root)).replace("\\", "/"),
            "existed": existed,
            "bytes_written": len(content.encode("utf-8")),
            "diff_preview": "\n".join(diff_lines[:60]),
        }

    def _fs_edit_file(path: str, target_text: str, replacement_text: str) -> Dict[str, Any]:
        target = tool_manager._resolve_safe_workspace_path(path)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado para edição: {path}")
        old_content = target.read_text(encoding="utf-8-sig", errors="replace")
        if target_text not in old_content:
            raise ValueError(f"Trecho alvo não encontrado em '{path}'.")
        new_content = old_content.replace(target_text, replacement_text, 1)
        target.write_text(new_content, encoding="utf-8")
        diff_lines = list(
            difflib.unified_diff(
                old_content.splitlines(),
                new_content.splitlines(),
                fromfile=f"a/{target.name}",
                tofile=f"b/{target.name}",
                lineterm="",
            )
        )
        return {
            "path": str(target.relative_to(workspace_root)).replace("\\", "/"),
            "edited": True,
            "diff": "\n".join(diff_lines[:80]),
        }

    def _fs_search_files(directory: str = ".", pattern: str = "*.py", max_results: int = 40) -> Dict[str, Any]:
        base = tool_manager._resolve_safe_workspace_path(directory)
        matches: List[str] = []
        for p in base.rglob(pattern):
            if any(part in (".git", "node_modules", "__pycache__", ".venv") for part in p.parts):
                continue
            if p.name in PermissionManager.FORBIDDEN_AGENT_PATHS:
                continue
            matches.append(str(p.relative_to(workspace_root)).replace("\\", "/"))
            if len(matches) >= max_results:
                break
        return {"directory": directory, "pattern": pattern, "count": len(matches), "matches": matches}

    tool_manager.register_tool(
        ToolContract(
            name="fs_read_file",
            description="Lê um arquivo do workspace com proteção contra acesso a segredos e sanitização anti-Prompt Injection.",
            category="filesystem",
            parameters_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "max_chars": {"type": "integer"},
                    "sanitize_untrusted": {"type": "boolean"},
                },
                "required": ["path"],
                "additionalProperties": False,
            },
            handler=_fs_read_file,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=8.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="fs_write_file",
            description="Cria ou sobrescreve arquivo em diretórios autorizados do workspace gerando diff unificado.",
            category="filesystem",
            parameters_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                    "create_dirs": {"type": "boolean"},
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
            handler=_fs_write_file,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            dynamic_level_evaluator=_classify_write_path,
            timeout_sec=10.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="fs_edit_file",
            description="Edita cirurgicamente um trecho de arquivo do workspace e retorna o diff unificado.",
            category="filesystem",
            parameters_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "target_text": {"type": "string"},
                    "replacement_text": {"type": "string"},
                },
                "required": ["path", "target_text", "replacement_text"],
                "additionalProperties": False,
            },
            handler=_fs_edit_file,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            dynamic_level_evaluator=_classify_write_path,
            timeout_sec=10.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="fs_search_files",
            description="Busca arquivos por padrão glob dentro do workspace.",
            category="filesystem",
            parameters_schema={
                "type": "object",
                "properties": {
                    "directory": {"type": "string"},
                    "pattern": {"type": "string"},
                    "max_results": {"type": "integer"},
                },
                "required": [],
                "additionalProperties": False,
            },
            handler=_fs_search_files,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=8.0,
        )
    )

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 2. TERMINAL COM CLASSIFICAÇÃO DE RISCO E TIMEOUT
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def _terminal_execute(command: str, timeout_sec: float = 12.0) -> Dict[str, Any]:
        level, reason = TerminalRiskClassifier.classify(command)
        t0 = time.perf_counter()
        proc = subprocess.run(
            command,
            shell=True,
            cwd=str(workspace_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=min(float(timeout_sec), 30.0),
        )
        dur = round((time.perf_counter() - t0) * 1000.0, 2)
        stdout_clean = re.sub(r"(sk-or-v1-[A-Za-z0-9]{20,}|gsk_[A-Za-z0-9]{20,}|figd_[A-Za-z0-9_\-]{20,}|AQ\.[A-Za-z0-9_\-]{20,})", "[REDACTED_SECRET]", proc.stdout or "")
        stderr_clean = re.sub(r"(sk-or-v1-[A-Za-z0-9]{20,}|gsk_[A-Za-z0-9]{20,}|figd_[A-Za-z0-9_\-]{20,}|AQ\.[A-Za-z0-9_\-]{20,})", "[REDACTED_SECRET]", proc.stderr or "")
        return {
            "command": command,
            "return_code": proc.returncode,
            "risk_level": int(level),
            "risk_reason": reason,
            "duration_ms": dur,
            "stdout": stdout_clean[:4000],
            "stderr": stderr_clean[:2000],
        }

    tool_manager.register_tool(
        ToolContract(
            name="terminal_execute",
            description="Executa comando no terminal com classificação automática de risco (Níveis 0 a 4), timeout e redação de segredos.",
            category="terminal",
            parameters_schema={
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "timeout_sec": {"type": "number"},
                },
                "required": ["command"],
                "additionalProperties": False,
            },
            handler=_terminal_execute,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            dynamic_level_evaluator=lambda args: TerminalRiskClassifier.classify(str(args.get("command", "")))[0],
            timeout_sec=20.0,
            reversible=False,
        )
    )

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 3. GIT, TESTES E LINTERS REAIS
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def _git_status_and_diff(include_diff_stat: bool = True) -> Dict[str, Any]:
        p_status = subprocess.run(
            ["git", "status", "--short", "-b"],
            cwd=str(workspace_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8.0,
        )
        diff_stat = ""
        if include_diff_stat:
            p_diff = subprocess.run(
                ["git", "diff", "--stat"],
                cwd=str(workspace_root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8.0,
            )
            diff_stat = (p_diff.stdout or "").strip()
        return {
            "return_code": p_status.returncode,
            "status_short": (p_status.stdout or "").strip()[:3000],
            "diff_stat": diff_stat[:2000],
        }

    def _run_python_linter(path: str) -> Dict[str, Any]:
        target = tool_manager._resolve_safe_workspace_path(path)
        if not target.exists() or target.suffix.lower() != ".py":
            raise ValueError(f"Alvo inválido para linter Python: {path}")
        source = target.read_text(encoding="utf-8-sig", errors="replace")
        try:
            tree = ast.parse(source, filename=str(target))
            py_compile.compile(str(target), doraise=True)
            funcs = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            classes = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
            return {
                "path": str(target.relative_to(workspace_root)).replace("\\", "/"),
                "valid_syntax": True,
                "line_count": len(source.splitlines()),
                "classes": classes[:30],
                "functions": funcs[:50],
                "errors": [],
            }
        except SyntaxError as syn:
            return {
                "path": str(target.relative_to(workspace_root)).replace("\\", "/"),
                "valid_syntax": False,
                "errors": [
                    {
                        "line": syn.lineno,
                        "offset": syn.offset,
                        "message": syn.msg,
                        "text": (syn.text or "").strip(),
                    }
                ],
            }

    def _run_pytest_suite(test_path: str = "tests/test_phase0_security_and_stability.py", timeout_sec: float = 25.0) -> Dict[str, Any]:
        target = tool_manager._resolve_safe_workspace_path(test_path)
        if not target.exists():
            raise FileNotFoundError(f"Arquivo de teste não encontrado: {test_path}")
        t0 = time.perf_counter()
        proc = subprocess.run(
            [sys.executable, str(target)],
            cwd=str(workspace_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=min(float(timeout_sec), 60.0),
        )
        dur = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "test_path": str(target.relative_to(workspace_root)).replace("\\", "/"),
            "passed": proc.returncode == 0,
            "return_code": proc.returncode,
            "duration_ms": dur,
            "stdout": (proc.stdout or "").strip()[:4000],
            "stderr": (proc.stderr or "").strip()[:2000],
        }

    tool_manager.register_tool(
        ToolContract(
            name="git_status_and_diff",
            description="Consulta o estado real do repositório Git local (git status --short -b e git diff --stat).",
            category="development",
            parameters_schema={
                "type": "object",
                "properties": {"include_diff_stat": {"type": "boolean"}},
                "required": [],
                "additionalProperties": False,
            },
            handler=_git_status_and_diff,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=10.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="run_python_linter",
            description="Executa verificação estática real (AST + py_compile) em um arquivo Python do projeto.",
            category="development",
            parameters_schema={
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
            handler=_run_python_linter,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=10.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="run_pytest_suite",
            description="Executa uma suíte de testes automatizados Python do projeto e retorna resultado estruturado.",
            category="development",
            parameters_schema={
                "type": "object",
                "properties": {
                    "test_path": {"type": "string"},
                    "timeout_sec": {"type": "number"},
                },
                "required": [],
                "additionalProperties": False,
            },
            handler=_run_pytest_suite,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            timeout_sec=35.0,
        )
    )

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 4. BROWSER / EXTRAÇÃO WEB COM PROTEÇÃO ANTI-PROMPT INJECTION
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def _browser_fetch_and_extract(url_or_path: str, max_chars: int = 4000) -> Dict[str, Any]:
        raw_html = ""
        source_lbl = url_or_path.strip()

        if source_lbl.startswith(("http://", "https://")):
            req = urllib.request.Request(
                source_lbl,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) JARVIS-Core/2.0"},
            )
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                raw_html = resp.read().decode("utf-8", errors="replace")
        else:
            local_f = tool_manager._resolve_safe_workspace_path(source_lbl)
            raw_html = local_f.read_text(encoding="utf-8-sig", errors="replace")

        m_title = re.search(r"<title[^>]*>(.*?)</title>", raw_html, flags=re.IGNORECASE | re.DOTALL)
        title = html.unescape(m_title.group(1).strip()) if m_title else source_lbl
        links = re.findall(r'href=["\'](https?://[^"\'\s>]+)["\']', raw_html, flags=re.IGNORECASE)[:20]

        # Remove scripts/styles e tags HTML antes de passar pelo PromptInjectionGuard
        no_scripts = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.IGNORECASE | re.DOTALL)
        text_only = re.sub(r"<[^>]+>", " ", no_scripts)
        text_only = re.sub(r"\s+", " ", html.unescape(text_only)).strip()[:max_chars]

        san = inj_guard.sanitize_external_content(text_only, source_label=f"web:{source_lbl}", wrap_envelope=True)
        return {
            "source": source_lbl,
            "title": title[:200],
            "links_count": len(links),
            "links": links,
            "prompt_injection_detected": san.is_suspicious,
            "risk_score": san.risk_score,
            "matched_patterns": san.matched_patterns,
            "sanitized_content": san.sanitized_text,
        }

    tool_manager.register_tool(
        ToolContract(
            name="browser_fetch_and_extract",
            description="Carrega página web ou HTML local, extrai texto/links e filtra tentativas de Prompt Injection.",
            category="browser",
            parameters_schema={
                "type": "object",
                "properties": {
                    "url_or_path": {"type": "string"},
                    "max_chars": {"type": "integer"},
                },
                "required": ["url_or_path"],
                "additionalProperties": False,
            },
            handler=_browser_fetch_and_extract,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            timeout_sec=12.0,
        )
    )

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 5. AUTOMAÇÃO WINDOWS E VISÃO MULTI-MONITOR
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def _windows_capture_screen(save_image: bool = False) -> Dict[str, Any]:
        saved_path = None
        width, height = 1920, 1080
        focused_title = "Desktop"
        monitor_count = 1

        if sys.platform == "win32":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                try:
                    user32.SetProcessDPIAware()
                except Exception:
                    pass
                # SM_CXVIRTUALSCREEN = 78, SM_CYVIRTUALSCREEN = 79, SM_CMONITORS = 80
                vw = int(user32.GetSystemMetrics(78))
                vh = int(user32.GetSystemMetrics(79))
                mc = int(user32.GetSystemMetrics(80))
                if vw > 0 and vh > 0:
                    width, height = vw, vh
                if mc > 0:
                    monitor_count = mc
                hwnd = user32.GetForegroundWindow()
                if hwnd:
                    length = user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buf = ctypes.create_unicode_buffer(length + 1)
                        user32.GetWindowTextW(hwnd, buf, length + 1)
                        focused_title = buf.value
            except Exception:
                pass

        if save_image:
            try:
                from PIL import ImageGrab
                img = ImageGrab.grab(all_screens=True)
                width, height = img.size
                shots_dir = workspace_root / "vault" / "outputs" / "screenshots"
                shots_dir.mkdir(parents=True, exist_ok=True)
                fname = f"screen_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                out_p = shots_dir / fname
                img.save(str(out_p))
                saved_path = str(out_p.relative_to(workspace_root)).replace("\\", "/")
            except Exception:
                saved_path = None

        return {
            "captured": True,
            "resolution": f"{width}x{height}",
            "width": width,
            "height": height,
            "monitor_count": monitor_count,
            "focused_window": focused_title,
            "saved_path": saved_path,
        }

    def _windows_gui_action(action: str, x: int = 0, y: int = 0, text: str = "", dry_run: bool = True) -> Dict[str, Any]:
        act = action.lower().strip()
        if act not in ("move", "click", "write", "hotkey"):
            raise ValueError(f"Ação GUI inválida: {action}")
        if dry_run:
            return {"executed": False, "dry_run": True, "action": act, "x": x, "y": y, "text": text[:40]}
        import pyautogui
        pyautogui.FAILSAFE = True
        if act == "move":
            pyautogui.moveTo(x, y, duration=0.15)
        elif act == "click":
            pyautogui.click(x, y)
        elif act == "write":
            pyautogui.write(text, interval=0.02)
        elif act == "hotkey":
            keys = [k.strip() for k in text.split("+") if k.strip()]
            pyautogui.hotkey(*keys)
        return {"executed": True, "dry_run": False, "action": act, "x": x, "y": y}

    tool_manager.register_tool(
        ToolContract(
            name="windows_capture_screen",
            description="Captura dimensões e imagem real multi-monitor da área de trabalho do Windows.",
            category="windows_vision",
            parameters_schema={
                "type": "object",
                "properties": {"save_image": {"type": "boolean"}},
                "required": [],
                "additionalProperties": False,
            },
            handler=_windows_capture_screen,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=8.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="windows_gui_action",
            description="Executa ação controlada de mouse/teclado no Windows (exige Permissão Nível 2).",
            category="windows_vision",
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["move", "click", "write", "hotkey"]},
                    "x": {"type": "integer"},
                    "y": {"type": "integer"},
                    "text": {"type": "string"},
                    "dry_run": {"type": "boolean"},
                },
                "required": ["action"],
                "additionalProperties": False,
            },
            handler=_windows_gui_action,
            permission_level=PermissionLevel.LEVEL_2_ENVIRONMENT,
            timeout_sec=8.0,
        )
    )

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 6. ACADEMIC SOLVER ESTRUTURADO
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def _academic_solve_mc(question_text: str, use_llm: bool = False) -> Dict[str, Any]:
        return AcademicSolver.solve_structured(
            question_text=question_text,
            use_llm=use_llm,
            model_router=model_router,
        )

    tool_manager.register_tool(
        ToolContract(
            name="academic_solve_multiple_choice",
            description="Analisa questão acadêmica de múltipla escolha (A..E), pontua alternativas e retorna gabarito fundamentado.",
            category="academic",
            parameters_schema={
                "type": "object",
                "properties": {
                    "question_text": {"type": "string"},
                    "use_llm": {"type": "boolean"},
                },
                "required": ["question_text"],
                "additionalProperties": False,
            },
            handler=_academic_solve_mc,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=15.0,
        )
    )

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 7. CONECTOR ANDROID PADRÃO GOOGLE ARTEMIS (ADB / LOGCAT / MCP REA BRIDGE)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    tool_manager.register_tool(
        ToolContract(
            name="android_artemis_status",
            description="Verifica dispositivos Android conectados via ADB e status da ponte MCP REA (padrão Google ARTEMIS).",
            category="android_artemis",
            parameters_schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
            handler=artemis.get_status,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=8.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="android_artemis_logcat",
            description="Coleta e analisa telemetria Logcat do Android com triagem de crashes/ANRs e filtro anti-Prompt Injection.",
            category="android_artemis",
            parameters_schema={
                "type": "object",
                "properties": {
                    "lines": {"type": "integer"},
                    "filter_spec": {"type": "string"},
                },
                "required": [],
                "additionalProperties": False,
            },
            handler=artemis.read_logcat_triage,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=10.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="android_artemis_action",
            description="Executa ação de diagnóstico ou controle Android via ADB seguindo governança de permissão Níveis 0..4.",
            category="android_artemis",
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "list_devices",
                            "battery",
                            "dump_ui_hierarchy",
                            "tap",
                            "swipe",
                            "input_text",
                            "keyevent",
                            "open_url",
                            "install_apk",
                            "uninstall_pkg",
                        ],
                    },
                    "parameters": {"type": "object"},
                    "dry_run": {"type": "boolean"},
                },
                "required": ["action"],
                "additionalProperties": False,
            },
            handler=artemis.execute_action,
            permission_level=PermissionLevel.LEVEL_2_ENVIRONMENT,
            dynamic_level_evaluator=AndroidArtemisConnector.classify_android_action,
            timeout_sec=12.0,
        )
    )

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 8. FERRAMENTAS DA FASE 11 (QUALITY GATE 350 LINHAS, ARCHIFY, PROSPECTOR, SWARM, SKILLS)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    from .agency_prospector import AgencyProspector
    from .archify_generator import ArchifyDiagramGenerator
    from .memory_manager import export_jarvis_dataset_for_unsloth
    from .quality_gates_and_superpowers import ModularQualityGate
    from .skills_and_documents import AnthropicDocumentSkillsEngine, UIUXProMaxEngine
    from .swarm_site_builder import SwarmSiteBuilder

    q_gate = ModularQualityGate(project_root=workspace_root)
    archify_gen = ArchifyDiagramGenerator(project_root=workspace_root)
    swarm_builder = SwarmSiteBuilder(project_root=workspace_root)
    prospector = AgencyProspector(project_root=workspace_root, permission_manager=permission_manager, site_builder=swarm_builder)

    def _verify_quality_gate(
        path: str,
        source_code: Optional[str] = None,
        allow_non_code_exception: bool = True,
        exception_reason: str = "",
        is_legacy_untouched: bool = False,
    ) -> Dict[str, Any]:
        return q_gate.evaluate_module(
            file_path=path,
            source_code=source_code,
            allow_non_code_exception=allow_non_code_exception,
            exception_reason=exception_reason,
            is_legacy_untouched=is_legacy_untouched,
        )

    def _archify_diagram_tool(
        target: str = "server/core",
        target_type: str = "auto",
        title: str = "",
        plan_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return archify_gen.generate_diagram(target=target, target_type=target_type, title=title, plan_data=plan_data)

    async def _agency_prospect_packager_tool(
        niche: str,
        city: str,
        client_name: str = "",
        public_url: str = "",
        provided_facts: Optional[Dict[str, Any]] = None,
        request_external_send: bool = False,
        recipient_contact: str = "",
        channel: str = "whatsapp",
    ) -> Dict[str, Any]:
        return await prospector.build_prospection_package(
            niche=niche,
            city=city,
            client_name=client_name,
            public_url=public_url,
            provided_facts=provided_facts,
            request_external_send=request_external_send,
            recipient_contact=recipient_contact,
            channel=channel,
        )

    async def _swarm_site_builder_tool(
        briefing: str,
        client_name: str = "",
        niche: str = "",
        city: str = "",
        whatsapp: str = "",
        address: str = "",
        prices_info: str = "",
    ) -> Dict[str, Any]:
        return await swarm_builder.build_site(
            briefing=briefing,
            client_name=client_name,
            niche=niche,
            city=city,
            whatsapp=whatsapp,
            address=address,
            prices_info=prices_info,
        )

    def _ui_ux_pro_max_search_tool(query: str, top_k: int = 3) -> Dict[str, Any]:
        return {
            "catalog_counts": UIUXProMaxEngine.get_catalog_counts(),
            "results": UIUXProMaxEngine.search_bm25(query=query, top_k=top_k),
        }

    def _anthropic_office_doc_tool(path: str, doc_type: str, title: str, lines: Optional[List[str]] = None) -> Dict[str, Any]:
        target = tool_manager._resolve_safe_workspace_path(path)
        return AnthropicDocumentSkillsEngine.generate_document(output_path=target, doc_type=doc_type, title=title, lines=lines or [title])

    def _unsloth_export_tool(
        output_path: Optional[str] = None,
        categories: Optional[List[str]] = None,
        limit: int = 500,
    ) -> Dict[str, Any]:
        out_p = tool_manager._resolve_safe_workspace_path(output_path) if output_path else None
        return export_jarvis_dataset_for_unsloth(output_path=out_p, categories=categories, limit=limit)

    def _diagnostic_python_solver(script_path: str = "vault/outputs/projetos/solver_1794352606.py") -> Dict[str, Any]:
        target = tool_manager._resolve_safe_workspace_path(script_path)
        if not target.exists():
            raise FileNotFoundError(f"Script solver não encontrado: {script_path}")
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(target)],
            cwd=str(workspace_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"},
            timeout=10.0,
        )
        return {
            "script": str(target.relative_to(workspace_root)).replace("\\", "/"),
            "return_code": proc.returncode,
            "stdout": (proc.stdout or "").strip(),
            "stderr": (proc.stderr or "").strip(),
        }

    tool_manager.register_tool(
        ToolContract(
            name="verify_modular_quality_gate",
            description="Valida o Quality Gate de limite máximo de 350 linhas por módulo de código e registra exceções auditáveis.",
            category="quality_gate",
            parameters_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "source_code": {"type": "string"},
                    "allow_non_code_exception": {"type": "boolean"},
                    "exception_reason": {"type": "string"},
                    "is_legacy_untouched": {"type": "boolean"},
                },
                "required": ["path"],
                "additionalProperties": False,
            },
            handler=_verify_quality_gate,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=8.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="archify_diagram",
            description="Analisa estaticamente codebase ou plano autorizado e gera diagrama HTML interativo em vault/generated_diagrams/ com proteção anti-XSS.",
            category="architecture",
            parameters_schema={
                "type": "object",
                "properties": {
                    "target": {"type": "string"},
                    "target_type": {"type": "string", "enum": ["auto", "codebase", "plan"]},
                    "title": {"type": "string"},
                    "plan_data": {"type": "object"},
                },
                "required": [],
                "additionalProperties": False,
            },
            handler=_archify_diagram_tool,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            timeout_sec=15.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="agency_prospect_packager",
            description="Gera pacote completo de prospecção comercial em vault/prospection/<slug_cliente>/ sem inventar dados e sem envio automático (envio externo exige Nível 3 na fila ACTION).",
            category="prospection",
            parameters_schema={
                "type": "object",
                "properties": {
                    "niche": {"type": "string"},
                    "city": {"type": "string"},
                    "client_name": {"type": "string"},
                    "public_url": {"type": "string"},
                    "provided_facts": {"type": "object"},
                    "request_external_send": {"type": "boolean"},
                    "recipient_contact": {"type": "string"},
                    "channel": {"type": "string", "enum": ["whatsapp", "instagram"]},
                },
                "required": ["niche", "city"],
                "additionalProperties": False,
            },
            handler=_agency_prospect_packager_tool,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            timeout_sec=25.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="swarm_site_builder_tool",
            description="Constrói site profissional completo em vault/generated_sites/<slug_cliente>/index.html via pipeline de 10 estágios e seleção dinâmica da Legião 281.",
            category="web_builder",
            parameters_schema={
                "type": "object",
                "properties": {
                    "briefing": {"type": "string"},
                    "client_name": {"type": "string"},
                    "niche": {"type": "string"},
                    "city": {"type": "string"},
                    "whatsapp": {"type": "string"},
                    "address": {"type": "string"},
                    "prices_info": {"type": "string"},
                },
                "required": ["briefing"],
                "additionalProperties": False,
            },
            handler=_swarm_site_builder_tool,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            timeout_sec=25.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="ui_ux_pro_max_search",
            description="Executa busca local BM25 de estilos, paletas, tipografia, diretrizes UX e presets de nichos (UI/UX Pro Max).",
            category="design",
            parameters_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "top_k": {"type": "integer"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
            handler=_ui_ux_pro_max_search_tool,
            permission_level=PermissionLevel.LEVEL_0_READ,
            timeout_sec=5.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="anthropic_office_document_tool",
            description="Gera e valida arquivos PDF, DOCX, XLSX e PPTX compatíveis com as especificações Anthropic Official Skills.",
            category="documents",
            parameters_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "doc_type": {"type": "string", "enum": ["pdf", "docx", "xlsx", "pptx"]},
                    "title": {"type": "string"},
                    "lines": {"type": "array"},
                },
                "required": ["path", "doc_type", "title"],
                "additionalProperties": False,
            },
            handler=_anthropic_office_doc_tool,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            timeout_sec=12.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="export_jarvis_dataset_for_unsloth",
            description="Exporta dataset JSONL validado para fine-tuning Unsloth apenas com memórias aprovadas e sem segredos.",
            category="dataset",
            parameters_schema={
                "type": "object",
                "properties": {
                    "output_path": {"type": "string"},
                    "categories": {"type": "array"},
                    "limit": {"type": "integer"},
                },
                "required": [],
                "additionalProperties": False,
            },
            handler=_unsloth_export_tool,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            timeout_sec=15.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="diagnostic_python_solver",
            description="Executa solver diagnóstico Python com UTF-8 garantido sob governança do ToolManager.",
            category="diagnostics",
            parameters_schema={
                "type": "object",
                "properties": {"script_path": {"type": "string"}},
                "required": [],
                "additionalProperties": False,
            },
            handler=_diagnostic_python_solver,
            permission_level=PermissionLevel.LEVEL_1_LOCAL_SAFE,
            timeout_sec=12.0,
        )
    )

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 9. FASE 12: OLHO DE DEUS (OSINT / RADAR), PONTE MOBILE BIDIRECIONAL E MÓDULOS ÓRFÃOS
    # ═══════════════════════════════════════════════════════════════════════════════════════
    from .gods_eye_osint import GodsEyeOsintEngine
    from .mobile_bridge_hub import MobileBridgeHub
    from .orphan_modules_bridge import OrphanModulesBridge

    gods_eye_engine = GodsEyeOsintEngine(workspace_root=workspace_root)
    mobile_hub = MobileBridgeHub(workspace_root=workspace_root)
    orphan_bridge = OrphanModulesBridge(workspace_root=workspace_root)

    def _gods_eye_tool(
        action: str = "radar_lan_wifi",
        query: str = "",
        target_host: str = "127.0.0.1",
        lat: float = -16.3285,
        lon: float = -48.9534,
        camera_name: str = "",
        camera_url: str = "",
    ) -> Dict[str, Any]:
        return gods_eye_engine.execute_action(
            action=action,
            query=query,
            target_host=target_host,
            lat=lat,
            lon=lon,
            camera_name=camera_name,
            camera_url=camera_url,
        )

    def _mobile_transfer_hub_tool(
        action: str = "status",
        filename: str = "",
        content_base64: str = "",
        category: str = "file",
        text: str = "",
        direction: str = "mobile_to_pc",
        requested_path: str = "",
    ) -> Dict[str, Any]:
        return mobile_hub.execute_hub_action(
            action=action,
            filename=filename,
            content_base64=content_base64,
            category=category,
            text=text,
            direction=direction,
            requested_path=requested_path,
        )

    def _orphan_modules_hub_tool(
        action: str = "status",
        query: str = "",
        target_url: str = "http://127.0.0.1:8080",
    ) -> Dict[str, Any]:
        return orphan_bridge.execute_action(
            action=action,
            query=query,
            target_url=target_url,
        )

    tool_manager.register_tool(
        ToolContract(
            name="gods_eye_osint_radar",
            description="Olho de Deus: radar de rede local LAN/Wi-Fi, OSINT de fontes públicas legítimas (GitHub, NPM, Gravatar, XposedOrNot), inspeção defensiva de portas/headers e telemetria geoespacial ADS-B.",
            category="osint_radar",
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "radar_lan_wifi",
                            "public_osint",
                            "inspect_surface",
                            "geospatial",
                            "list_cameras",
                            "add_local_camera",
                        ],
                    },
                    "query": {"type": "string"},
                    "target_host": {"type": "string"},
                    "lat": {"type": "number"},
                    "lon": {"type": "number"},
                    "camera_name": {"type": "string"},
                    "camera_url": {"type": "string"},
                },
                "required": [],
                "additionalProperties": False,
            },
            handler=_gods_eye_tool,
            permission_level=PermissionLevel.LEVEL_0_READ,
            dynamic_level_evaluator=lambda args: (
                (
                    PermissionLevel.LEVEL_1_LOCAL_SAFE
                    if str(args.get("target_host", "127.0.0.1")).strip().lower() in ("127.0.0.1", "localhost", "")
                    else PermissionLevel.LEVEL_3_EXTERNAL
                )
                if str(args.get("action", "")).lower() in ("inspect_surface", "surface", "live_pentest")
                else PermissionLevel.LEVEL_0_READ
            ),
            timeout_sec=18.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="mobile_transfer_hub",
            description="Ponte Mobile Unificada (ADB/PhoneController/Artemis) e transferência bidirecional PC <-> Celular (upload de arquivos/prints para vault/mobile_inbox/, download com allowlist e textos/links).",
            category="mobile_bridge",
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["status", "inbox", "upload", "upload_screenshot", "clipboard", "validate_download"],
                    },
                    "filename": {"type": "string"},
                    "content_base64": {"type": "string"},
                    "category": {"type": "string"},
                    "text": {"type": "string"},
                    "direction": {"type": "string", "enum": ["mobile_to_pc", "pc_to_mobile"]},
                    "requested_path": {"type": "string"},
                },
                "required": [],
                "additionalProperties": False,
            },
            handler=_mobile_transfer_hub_tool,
            permission_level=PermissionLevel.LEVEL_0_READ,
            dynamic_level_evaluator=lambda args: (
                PermissionLevel.LEVEL_1_LOCAL_SAFE
                if str(args.get("action", "")).lower() in ("upload", "upload_file", "upload_screenshot", "clipboard", "send_text", "send_link")
                else PermissionLevel.LEVEL_0_READ
            ),
            timeout_sec=15.0,
        )
    )

    tool_manager.register_tool(
        ToolContract(
            name="orphan_modules_hub",
            description="Conecta e executa os módulos db_integrity_and_backup, pentest_engine (FocoScan), app_cloner_engine, knowledge_vault, telegram_bot e o catálogo completo de 19+ skills.",
            category="orphan_integration",
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["status", "db_integrity", "focoscan_audit", "app_cloner", "knowledge_vault", "search_skills"],
                    },
                    "query": {"type": "string"},
                    "target_url": {"type": "string"},
                },
                "required": [],
                "additionalProperties": False,
            },
            handler=_orphan_modules_hub_tool,
            permission_level=PermissionLevel.LEVEL_0_READ,
            dynamic_level_evaluator=lambda args: (
                PermissionLevel.LEVEL_1_LOCAL_SAFE
                if str(args.get("action", "")).lower() in ("focoscan", "focoscan_audit", "pentest_engine")
                else PermissionLevel.LEVEL_0_READ
            ),
            timeout_sec=20.0,
        )
    )

    return {
        "registered_count": len(tool_manager.list_tools()),
        "artemis_ready": True,
    }
