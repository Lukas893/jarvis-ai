"""
J.A.R.V.I.S. CORE // MCP 5-STAGE LIFECYCLE VALIDATOR & DECOUPLED FIGMA REST BRIDGE
Validates Playwright MCP (5 stages), Figma A Official Remote MCP (https://mcp.figma.com/mcp),
and Figma B Decoupled Local REST Bridge (GET /v1/me via server/.env FIGMA_API_KEY).
Zero false PASS policy: REQUER_OAUTH, HTTP_401, HTTP_403, AUSENTE are never reported as PASS/OK.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .model_router import sanitize_payload, sanitize_secrets

FIGMA_REMOTE_MCP_URL = "https://mcp.figma.com/mcp"
FIGMA_REST_ME_URL = "https://api.figma.com/v1/me"

_SECRET_LITERAL_PATTERNS = (
    re.compile(r"figd_[0-9A-Za-z\-_]{12,}"),
    re.compile(r"gsk_[0-9A-Za-z\-_]{10,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"sk-or-[0-9A-Za-z\-_]{12,}"),
    re.compile(r"sk-[0-9A-Za-z\-_]{20,}"),
)


def _read_json_utf8(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def detect_exposed_secrets_in_text(text: str) -> List[str]:
    """Retorna lista de tipos de credenciais detectadas em texto bruto (nunca retorna o segredo)."""
    hits: List[str] = []
    for rgx in _SECRET_LITERAL_PATTERNS:
        if rgx.search(text or ""):
            hits.append(rgx.pattern[:20])
    return hits


def sync_mcp_configs_idempotent(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """
    Atualiza de forma estritamente idempotente `mcp.json`, `.mcp.json`,
    `~/.gemini/settings.json` e `~/.gemini/config/mcp_config.json`:
      - Registra `playwright` (`@playwright/mcp`) sem duplicatas;
      - Registra `figma-remote` (`https://mcp.figma.com/mcp`) separado de `FIGMA_API_KEY`;
      - Remove entrada quebrada `octopus` em Windows nativo;
      - Remove chaves literais (`FIGMA_API_KEY`) de arquivos JSON (mantendo apenas `server/.env`).
    """
    root = (project_root or Path(__file__).resolve().parents[2]).resolve()
    project_mcp = root / "mcp.json"
    dot_mcp = root / ".mcp.json"
    home_gemini = Path.home() / ".gemini"
    settings_json = home_gemini / "settings.json"
    mcp_config_json = home_gemini / "config" / "mcp_config.json"

    updated: List[str] = []

    # 1. mcp.json (versionado no projeto — zero chaves, formato npx padrão + figma-remote)
    desired_project_mcp = {
        "mcpServers": {
            "playwright": {
                "command": "npx",
                "args": ["-y", "@playwright/mcp@latest", "--browser", "msedge", "--caps", "vision,pdf"],
            },
            "figma-remote": {
                "type": "http",
                "url": FIGMA_REMOTE_MCP_URL,
            },
            "rea": {
                "command": "rea",
                "args": ["mcp"],
            },
        }
    }
    project_mcp.write_text(json.dumps(desired_project_mcp, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    updated.append(str(project_mcp))

    # 2. Local / User MCP configs (.mcp.json, ~/.gemini/settings.json, ~/.gemini/config/mcp_config.json)
    for cfg_path in (dot_mcp, settings_json, mcp_config_json):
        if not cfg_path.exists():
            continue
        data = _read_json_utf8(cfg_path)
        servers = data.setdefault("mcpServers", {})
        if not isinstance(servers, dict):
            servers = {}
            data["mcpServers"] = servers

        # Garantir playwright sem duplicar
        if "playwright" not in servers:
            servers["playwright"] = {
                "command": "npx",
                "args": ["-y", "@playwright/mcp@latest", "--browser", "msedge", "--caps", "vision,pdf"],
            }

        # Garantir Figma A Remoto Oficial separado sem qualquer API key
        servers["figma-remote"] = {
            "type": "http",
            "url": FIGMA_REMOTE_MCP_URL,
        }

        # Limpar qualquer chave literal de `figma.env` (deve vir apenas via --env server/.env)
        if "figma" in servers and isinstance(servers["figma"], dict):
            env_block = servers["figma"].get("env")
            if isinstance(env_block, dict) and "FIGMA_API_KEY" in env_block:
                del env_block["FIGMA_API_KEY"]
                if not env_block:
                    del servers["figma"]["env"]

        # Remover entrada quebrada do octopus em Windows
        if sys.platform == "win32" and "octopus" in servers:
            del servers["octopus"]

        cfg_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        updated.append(str(cfg_path))

    return {"updated_files": updated, "figma_remote_url": FIGMA_REMOTE_MCP_URL}


def _send_jsonrpc(proc: subprocess.Popen, payload: Dict[str, Any]) -> None:
    line = json.dumps(payload, separators=(",", ":")) + "\n"
    assert proc.stdin is not None
    proc.stdin.write(line)
    proc.stdin.flush()


def _read_jsonrpc_response(proc: subprocess.Popen, expected_id: int, timeout_sec: float = 25.0) -> Optional[Dict[str, Any]]:
    assert proc.stdout is not None
    deadline = time.perf_counter() + timeout_sec
    while time.perf_counter() < deadline:
        line = proc.stdout.readline()
        if not line:
            if proc.poll() is not None:
                return None
            time.sleep(0.05)
            continue
        s = line.strip()
        if not s.startswith("{"):
            continue
        try:
            msg = json.loads(s)
        except Exception:
            continue
        if msg.get("id") == expected_id:
            return msg
    return None


def validate_playwright_mcp_5_stages(
    project_root: Optional[Path] = None,
    target_url: str = "http://localhost:8080/health",
    timeout_sec: float = 35.0,
) -> Dict[str, Any]:
    """
    Executa validação real em 5 estágios do Playwright MCP (Microsoft):
      1. config_written
      2. server_started
      3. auth_status
      4. tools_discovered
      5. real_call_executed (navegação e inspeção real em target_url)
    """
    root = (project_root or Path(__file__).resolve().parents[2]).resolve()
    mcp_json_path = root / "mcp.json"
    stages: Dict[str, Any] = {
        "config_written": {"passed": False, "status": "FAIL"},
        "server_started": {"passed": False, "status": "FAIL"},
        "auth_status": {"passed": False, "status": "FAIL"},
        "tools_discovered": {"passed": False, "status": "FAIL", "tools_count": 0, "sample_tools": []},
        "real_call_executed": {"passed": False, "status": "FAIL", "target_url": target_url},
    }

    # Estágio 1: config_written
    if mcp_json_path.exists():
        cfg = _read_json_utf8(mcp_json_path)
        pw = cfg.get("mcpServers", {}).get("playwright")
        if isinstance(pw, dict) and "@playwright/mcp" in " ".join(pw.get("args", [])):
            stages["config_written"] = {"passed": True, "status": "PASS", "file": "mcp.json"}

    # Resolve comando executável local/npx para inicializar o servidor MCP stdio real
    local_cli = root / "node_modules" / "@playwright" / "mcp" / "cli.js"
    if local_cli.exists():
        cmd = ["node", str(local_cli), "--headless", "--browser", "msedge"]
    else:
        npx_bin = "npx.cmd" if sys.platform == "win32" else "npx"
        cmd = [npx_bin, "-y", "@playwright/mcp@latest", "--headless", "--browser", "msedge"]

    proc: Optional[subprocess.Popen] = None
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(root),
        )

        # Estágio 2: server_started (MCP initialize)
        _send_jsonrpc(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "jarvis-mcp-validator", "version": "2.0"},
                },
            },
        )
        init_resp = _read_jsonrpc_response(proc, expected_id=1, timeout_sec=timeout_sec)
        if not init_resp or "result" not in init_resp:
            stages["server_started"] = {"passed": False, "status": "FAIL", "error": "Sem resposta ao handshake initialize"}
            return sanitize_payload({"server": "playwright", "overall_status": "FAIL", "stages": stages})

        server_info = init_resp["result"].get("serverInfo", {})
        stages["server_started"] = {"passed": True, "status": "PASS", "server_info": server_info}

        # Notificação initialized
        _send_jsonrpc(proc, {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})

        # Estágio 3: auth_status (servidor stdio local não requer OAuth)
        stages["auth_status"] = {"passed": True, "status": "PASS", "mode": "LOCAL_STDIO_NO_AUTH_REQUIRED"}

        # Estágio 4: tools_discovered (tools/list)
        _send_jsonrpc(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tools_resp = _read_jsonrpc_response(proc, expected_id=2, timeout_sec=timeout_sec)
        tools_list = (tools_resp or {}).get("result", {}).get("tools", [])
        tool_names = [t.get("name") for t in tools_list if isinstance(t, dict) and t.get("name")]
        if tool_names and "browser_navigate" in tool_names:
            stages["tools_discovered"] = {
                "passed": True,
                "status": "PASS",
                "tools_count": len(tool_names),
                "sample_tools": tool_names[:10],
            }
        else:
            stages["tools_discovered"] = {"passed": False, "status": "FAIL", "tools_count": len(tool_names)}
            return sanitize_payload({"server": "playwright", "overall_status": "FAIL", "stages": stages})

        # Estágio 5: real_call_executed (browser_navigate real em target_url)
        _send_jsonrpc(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "browser_navigate", "arguments": {"url": target_url}},
            },
        )
        nav_resp = _read_jsonrpc_response(proc, expected_id=3, timeout_sec=timeout_sec)
        nav_result = (nav_resp or {}).get("result", {})
        is_error = bool(nav_result.get("isError")) or ("error" in (nav_resp or {}))
        content_blocks = nav_result.get("content", []) if isinstance(nav_result, dict) else []
        text_out = "\n".join(
            b.get("text", "") for b in content_blocks if isinstance(b, dict) and b.get("type") == "text"
        ).strip()

        # Fecha o navegador limpo
        if "browser_close" in tool_names:
            _send_jsonrpc(
                proc,
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "browser_close", "arguments": {}}},
            )
            _read_jsonrpc_response(proc, expected_id=4, timeout_sec=10.0)

        call_ok = (not is_error) and len(text_out) > 0 and ("ERR_CONNECTION_REFUSED" not in text_out)
        stages["real_call_executed"] = {
            "passed": call_ok,
            "status": "PASS" if call_ok else "FAIL",
            "target_url": target_url,
            "tool": "browser_navigate",
            "output_preview": text_out[:350],
        }
    except Exception as exc:
        stages["real_call_executed"] = {
            "passed": False,
            "status": "FAIL",
            "target_url": target_url,
            "error": sanitize_secrets(str(exc))[:240],
        }
    finally:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=3.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    all_passed = all(s.get("passed") is True for s in stages.values())
    return sanitize_payload(
        {
            "server": "playwright",
            "overall_status": "PASS" if all_passed else "FAIL",
            "stages": stages,
        }
    )


def validate_figma_a_remote_mcp(
    project_root: Optional[Path] = None,
    endpoint: str = FIGMA_REMOTE_MCP_URL,
    timeout_sec: float = 12.0,
) -> Dict[str, Any]:
    """
    Valida Integração Figma A — Figma MCP Server Remoto Oficial (`https://mcp.figma.com/mcp`).
    Totalmente separada de `FIGMA_API_KEY`.
    Se exigir OAuth interativo, interrompe no estágio 3 marcando `REQUER_OAUTH` (NUNCA PASS/OK).
    """
    root = (project_root or Path(__file__).resolve().parents[2]).resolve()
    mcp_json_path = root / "mcp.json"
    stages: Dict[str, Any] = {
        "config_written": {"passed": False, "status": "FAIL"},
        "server_started": {"passed": False, "status": "FAIL"},
        "auth_status": {"passed": False, "status": "FAIL"},
        "tools_discovered": {"passed": False, "status": "SKIPPED_OAUTH_REQUIRED"},
        "real_call_executed": {"passed": False, "status": "SKIPPED_OAUTH_REQUIRED"},
    }

    # Estágio 1: config_written (verifica separação estrita sem API key)
    if mcp_json_path.exists():
        cfg = _read_json_utf8(mcp_json_path)
        fr = cfg.get("mcpServers", {}).get("figma-remote")
        has_url = isinstance(fr, dict) and fr.get("url") == endpoint
        has_no_key = isinstance(fr, dict) and "env" not in fr and "FIGMA_API_KEY" not in json.dumps(fr)
        if has_url and has_no_key:
            stages["config_written"] = {"passed": True, "status": "PASS", "endpoint": endpoint, "decoupled_from_api_key": True}

    # Estágios 2 & 3: handshake HTTP remoto
    payload = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "jarvis-figma-a-validator", "version": "2.0"},
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "JARVIS-RAFAEL-OS/2.0",
        },
        method="POST",
    )
    overall_status = "FAIL"
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            stages["server_started"] = {"passed": True, "status": "PASS", "http_status": resp.status}
            stages["auth_status"] = {"passed": True, "status": "PASS", "http_status": resp.status}
            overall_status = "PASS"
    except urllib.error.HTTPError as exc:
        www_auth = exc.headers.get("WWW-Authenticate", "")
        if exc.code in (401, 403) and ("oauth" in www_auth.lower() or "bearer" in www_auth.lower() or exc.code == 401):
            stages["server_started"] = {"passed": True, "status": "PASS", "http_status": exc.code, "reachable": True}
            stages["auth_status"] = {
                "passed": False,
                "status": "REQUER_OAUTH",
                "http_status": exc.code,
                "www_authenticate": sanitize_secrets(www_auth)[:200],
            }
            overall_status = "REQUER_OAUTH"
        else:
            stages["server_started"] = {"passed": False, "status": "BLOQUEADO_EXTERNO", "http_status": exc.code}
            overall_status = "BLOQUEADO_EXTERNO"
    except Exception as exc:
        stages["server_started"] = {
            "passed": False,
            "status": "BLOQUEADO_EXTERNO",
            "error": sanitize_secrets(str(exc))[:200],
        }
        overall_status = "BLOQUEADO_EXTERNO"

    return sanitize_payload(
        {
            "server": "figma-remote",
            "integration": "Figma A — MCP Server Remoto Oficial",
            "endpoint": endpoint,
            "overall_status": overall_status,
            "stages": stages,
        }
    )


class FigmaRestBridge:
    """
    Integração Figma B — Ponte REST Local via `FIGMA_API_KEY` lida exclusivamente de `server/.env`.
    100% desacoplada do MCP Remoto Oficial (Figma A). Nunca expõe ou registra a chave.
    """

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or Path(__file__).resolve().parents[2]).resolve()
        self.env_file = self.project_root / "server" / ".env"

    def _read_api_key_from_server_env(self) -> str:
        if not self.env_file.exists():
            return ""
        for raw_line in self.env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("FIGMA_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
        return ""

    def validate_read_only_me(self, timeout_sec: float = 12.0) -> Dict[str, Any]:
        """Executa chamada real somente leitura `GET https://api.figma.com/v1/me` sem jamais expor a chave."""
        key = self._read_api_key_from_server_env()
        if not key:
            return {
                "integration": "Figma B — Ponte REST Local",
                "endpoint": FIGMA_REST_ME_URL,
                "env_source": "server/.env",
                "key_present": False,
                "status": "AUSENTE",
                "http_status": None,
            }

        req = urllib.request.Request(
            FIGMA_REST_ME_URL,
            headers={
                "X-Figma-Token": key,
                "Accept": "application/json",
                "User-Agent": "JARVIS-RAFAEL-OS/2.0",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                return sanitize_payload(
                    {
                        "integration": "Figma B — Ponte REST Local",
                        "endpoint": FIGMA_REST_ME_URL,
                        "env_source": "server/.env",
                        "key_present": True,
                        "status": "OK",
                        "http_status": resp.status,
                        "account_handle": data.get("handle", ""),
                        "account_id_present": bool(data.get("id")),
                    }
                )
        except urllib.error.HTTPError as exc:
            err_body = exc.read(300).decode("utf-8", errors="replace")
            return sanitize_payload(
                {
                    "integration": "Figma B — Ponte REST Local",
                    "endpoint": FIGMA_REST_ME_URL,
                    "env_source": "server/.env",
                    "key_present": True,
                    "status": f"HTTP_{exc.code}",
                    "http_status": exc.code,
                    "detail": sanitize_secrets(err_body)[:220],
                }
            )
        except Exception as exc:
            return sanitize_payload(
                {
                    "integration": "Figma B — Ponte REST Local",
                    "endpoint": FIGMA_REST_ME_URL,
                    "env_source": "server/.env",
                    "key_present": True,
                    "status": "BLOQUEADO_EXTERNO",
                    "http_status": None,
                    "detail": sanitize_secrets(str(exc))[:220],
                }
            )
