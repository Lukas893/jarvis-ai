"""
Módulo de Integração Oficial REA (morluto/rea — Reverse Engineer Anything) para o Rafael System.
Conecta o CLI e o Servidor MCP do `rea-agents` (153 comandos CLI / 207 ferramentas MCP)
ao Cérebro do Rafael (`cerebro.py`), ao Orquestrador de 280 Agentes (`the_agency_orchestrator.py`)
e à API HTTP/WebSocket (`server.js`).

Repositório Oficial: https://github.com/morluto/rea
Documentação PT-BR: https://github.com/morluto/rea/blob/main/docs/readme/README_pt-BR.md
"""

import asyncio
import concurrent.futures
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

try:
    from core.rea_environment import discover_rea_environment, resolve_rea_installation
    from core.media_tools import detect_media_tools
except ImportError:
    from server.core.rea_environment import discover_rea_environment, resolve_rea_installation
    from server.core.media_tools import detect_media_tools


class ReaReverseEngineeringEngine:
    """
    Motor de integração com a ferramenta REA (`morluto/rea` / `rea-agents` v7.0.0+).
    Executa diagnósticos de prontidão (`rea doctor`), verificação MCP (`rea mcp doctor`),
    configuração de agentes MCP (`rea setup`), análise estática de aplicações JavaScript/Electron
    (`analyze-javascript-application`), inspeção de artefatos PE/ELF/Go/Rust/.NET/SQLite/PyC/Modelos,
    verificação honesta de motores nativos (Ghidra/JADX) e geração de Evidence Bundles.
    """

    PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    OUTPUTS_DIR = os.path.join(PROJECT_ROOT, "vault", "outputs", "rea_evidence")

    @classmethod
    def get_installation_info(cls) -> Dict[str, Any]:
        """
        Identifica a origem efetiva, caminho do script e versão instalada do REA (`rea-agents`)
        usando a fonte única de verdade `server/core/rea_environment.py`.
        """
        return resolve_rea_installation(Path(cls.PROJECT_ROOT))

    @classmethod
    def get_installed_version(cls) -> str:
        """Retorna a versão efetivamente instalada do `rea-agents` (ex.: `7.0.0`)."""
        info = cls.get_installation_info()
        ver = str(info.get("version") or "unknown").strip()
        if ver and ver != "unknown":
            return ver
        res = cls.run_cli(["--version"], timeout=15)
        raw = (res.get("raw_stdout") or "").strip().splitlines()
        if raw:
            m = re.search(r"(\d+\.\d+\.\d+)", raw[-1])
            if m:
                return m.group(1)
        return "unknown"

    @classmethod
    def get_rea_command(cls) -> List[str]:
        """
        Localiza o executável ou script `rea.mjs` instalado no ambiente (local ou global).
        """
        return list(cls.get_installation_info()["command"])

    @classmethod
    def check_mcp_health(cls, timeout: int = 25) -> Dict[str, Any]:
        """
        Valida a inicialização real, inventário de tools e fluxo `binary_session` do servidor MCP REA
        via `rea mcp doctor --format json`.
        """
        res = cls.run_cli(["mcp", "doctor", "--format", "json"], timeout=timeout)
        data = res.get("data") if isinstance(res.get("data"), dict) else {}
        inv_tools = ((data.get("inventory") or {}).get("tools") or {})
        srv = data.get("server") or {}
        req_flow = data.get("request_flow") or {}
        healthy = bool(res.get("ok") and data.get("healthy") is True and req_flow.get("ok") is True)
        return {
            "healthy": healthy,
            "ok": healthy,
            "server_name": srv.get("name") or "rea",
            "server_version": srv.get("version") or cls.get_installed_version(),
            "protocol_version": srv.get("protocol_version"),
            "tools_expected": int(inv_tools.get("expected") or 0),
            "tools_observed": int(inv_tools.get("observed") or 0),
            "prompts_observed": int(((data.get("inventory") or {}).get("prompts") or {}).get("observed") or 0),
            "request_flow_ok": bool(req_flow.get("ok")),
            "checks": data.get("checks") or [],
            "error": None if healthy else (res.get("error") or res.get("raw_stderr") or "MCP doctor falhou"),
        }

    @classmethod
    def _build_rea_env(
        cls,
        *,
        env_override: Optional[Dict[str, str]] = None,
        allow_fallback_scan: bool = True,
    ) -> Dict[str, str]:
        """Monta ambiente estritamente allowlisted com JDK 25, Ghidra 12.2 e JADX 0.8.0 validados."""
        return discover_rea_environment(
            env_override=env_override,
            allow_fallback_scan=allow_fallback_scan,
            project_root=Path(cls.PROJECT_ROOT),
        )["subprocess_env"]

    @classmethod
    def check_media_tools(
        cls,
        *,
        path_override: Optional[str] = None,
        check_imageio: bool = True,
    ) -> Dict[str, Any]:
        """Audita disponibilidade real de `ffmpeg`/`ffprobe` via fonte centralizada `server/core/media_tools.py`."""
        return detect_media_tools(path_override=path_override, check_imageio=check_imageio)

    @classmethod
    def inspect_electron_fuses_mcp(cls, target_path: str | Path, *, timeout: float = 30.0) -> Dict[str, Any]:
        """Executa `inspect_electron_fuses` via `ReaMcpClient` (retorna SKIPPED se alvo não for binário Electron)."""
        with ReaMcpClient(default_timeout=timeout) as client:
            return client.inspect_electron_fuses(target_path, timeout=timeout)

    @classmethod
    def project_android_application_graph_mcp(cls, target_path: str | Path, *, timeout: float = 60.0) -> Dict[str, Any]:
        """Executa `project_android_application_graph` via `ReaMcpClient` (retorna SKIPPED se alvo não for APK)."""
        with ReaMcpClient(default_timeout=timeout) as client:
            return client.project_android_application_graph(target_path, timeout=timeout)

    @classmethod
    def check_native_engines(
        cls,
        *,
        env_override: Optional[Dict[str, str]] = None,
        allow_fallback_scan: bool = True,
    ) -> Dict[str, Any]:
        """
        Audita a disponibilidade real dos motores nativos opcionais (Ghidra 12.2 + JDK 25 para .exe/.dll/.sys
        e JADX 0.8.0 + JDK para .apk) diferenciando `detected`, `installed`, `usable` e `version`.
        Nunca simula descompilação quando ausentes ou incompatíveis.
        """
        discovered = discover_rea_environment(
            env_override=env_override,
            allow_fallback_scan=allow_fallback_scan,
            project_root=Path(cls.PROJECT_ROOT),
        )
        jdk = discovered["jdk"]
        gh = discovered["ghidra"]
        jx = discovered["jadx"]

        ghidra_ready = bool(gh.get("usable"))
        jadx_ready = bool(jx.get("usable"))

        free_gb = None
        try:
            usage = shutil.disk_usage(cls.PROJECT_ROOT)
            free_gb = round(usage.free / (1024 ** 3), 2)
        except Exception:
            free_gb = None

        return {
            "java": {
                "detected": bool(jdk.get("detected")),
                "installed": bool(jdk.get("installed")),
                "usable": bool(jdk.get("usable")),
                "compatible_jdk_25": bool(jdk.get("compatible_jdk_25")),
                "has_jdk_compiler": bool(jdk.get("has_jdk_compiler")),
                "version": jdk.get("version"),
                "path": jdk.get("path"),
                "java_home": jdk.get("java_home"),
                "java_home_set": bool(jdk.get("java_home")),
                "source": jdk.get("source"),
                "reason": jdk.get("reason"),
            },
            "disk_free_gb": free_gb,
            "ghidra": {
                "detected": bool(gh.get("detected")),
                "installed": bool(gh.get("installed")),
                "usable": ghidra_ready,
                "ready": ghidra_ready,
                "version": gh.get("version"),
                "env_var": "GHIDRA_INSTALL_DIR",
                "configured": bool(gh.get("detected")),
                "install_dir": gh.get("install_dir"),
                "headless_path": gh.get("headless_path"),
                "required_version": "Ghidra 12.x (>=12.2) + JDK 25",
                "supported_formats": [".exe", ".dll", ".sys"],
                "source": gh.get("source"),
                "reason": gh.get("reason"),
                "note": (
                    f"Ghidra {gh.get('version')} headless validado ({gh.get('install_dir')}) com JDK {jdk.get('version')}."
                    if ghidra_ready
                    else f"Indisponível/incompatível ({gh.get('reason') or 'ausente'}). Apenas inspeção estática PE será executada."
                ),
            },
            "jadx": {
                "detected": bool(jx.get("detected")),
                "installed": bool(jx.get("installed")),
                "usable": jadx_ready,
                "ready": jadx_ready,
                "version": jx.get("version"),
                "env_var": "REA_JADX_MCP_JAR",
                "configured": bool(jx.get("detected")),
                "jar_path": jx.get("jar_path"),
                "required_version": "jadx-headless-mcp 0.8.0",
                "supported_formats": [".apk"],
                "source": jx.get("source"),
                "reason": jx.get("reason"),
                "note": (
                    f"JADX headless MCP {jx.get('version')} validado ({jx.get('jar_path')}) com JDK {jdk.get('version')}."
                    if jadx_ready
                    else f"Indisponível/incompatível ({jx.get('reason') or 'ausente'}). Nenhuma descompilação APK será simulada."
                ),
            },
            "rea": discovered["rea"],
            "allowlisted_env_keys": discovered["allowlisted_env_keys"],
            "unsupported_without_native_engines": (
                ([] if ghidra_ready else [".exe (descompilação nativa)", ".dll (descompilação nativa)"])
                + ([] if jadx_ready else [".apk (descompilação Java/Smali)"])
            ),
        }

    @classmethod
    def run_cli(cls, args: List[str], timeout: int = 90) -> Dict[str, Any]:
        """
        Executa um subcomando oficial do `rea` CLI com encerramento determinístico (try ... finally)
        garantindo zero processos residuais em caso de sucesso, erro ou timeout.
        """
        cmd = cls.get_rea_command() + args
        started_at = datetime.now(timezone.utc).isoformat()
        t0 = time.perf_counter()
        proc: Optional[subprocess.Popen] = None
        try:
            env = cls._build_rea_env()

            proc = subprocess.Popen(
                cmd,
                cwd=cls.PROJECT_ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
            )
            raw_out, raw_err = proc.communicate(timeout=timeout)
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            stdout_str = (raw_out or "").strip()
            stderr_str = (raw_err or "").strip()

            parsed_json = None
            if stdout_str:
                try:
                    parsed_json = json.loads(stdout_str)
                except Exception:
                    idx = stdout_str.find("{")
                    if idx != -1:
                        try:
                            parsed_json = json.loads(stdout_str[idx:])
                        except Exception:
                            parsed_json = None

            is_rea_error = (
                isinstance(parsed_json, dict)
                and "category" in parsed_json
                and parsed_json.get("code") in (
                    "invalid_request", "error", "provider_timeout", "not_found",
                    "internal_error", "capability_unavailable", "target_unavailable",
                )
            )
            ok = (proc.returncode == 0) and not is_rea_error
            result_payload: Dict[str, Any] = {
                "ok": ok,
                "exit_code": proc.returncode,
                "command": " ".join(cmd),
                "command_id": args[0] if args else "rea",
                "started_at": started_at,
                "duration_ms": duration_ms,
                "timeout_hit": False,
                "data": parsed_json,
                "raw_stdout": stdout_str[:15000],
                "raw_stderr": stderr_str[:4000],
            }
            if is_rea_error:
                result_payload["error"] = str(parsed_json.get("message") or parsed_json.get("code"))
            elif not ok and stderr_str:
                result_payload["error"] = stderr_str[:400]
            return result_payload
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "exit_code": -1,
                "command": " ".join(cmd),
                "command_id": args[0] if args else "rea",
                "started_at": started_at,
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "timeout_hit": True,
                "error": f"Timeout após {timeout}s executando REA CLI.",
            }
        except Exception as e:
            return {
                "ok": False,
                "exit_code": -1,
                "command": " ".join(cmd),
                "command_id": args[0] if args else "rea",
                "started_at": started_at,
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "timeout_hit": False,
                "error": str(e),
            }
        finally:
            if proc is not None and proc.poll() is None:
                try:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=3)
                    proc.terminate()
                except Exception:
                    pass
                try:
                    proc.kill()
                except Exception:
                    pass

    @classmethod
    def run_doctor(cls, provider: Optional[str] = None) -> Dict[str, Any]:
        """
        Executa `rea doctor --json` para auditar o ambiente, clientes MCP e provedores.
        """
        args = ["doctor"]
        if provider:
            args.extend(["--provider", provider])
        else:
            args.extend([
                "--skill",
                "--client", "antigravity",
                "--client", "claude_code",
                "--client", "claude_desktop",
                "--client", "copilot_cli",
                "--client", "gemini_cli",
                "--client", "vscode",
            ])
        args.append("--json")
        return cls.run_cli(args, timeout=30)

    @classmethod
    def run_setup(cls) -> Dict[str, Any]:
        """
        Executa `rea setup --yes --all-detected --format json` para alinhar todos os agentes MCP e skills.
        """
        return cls.run_cli(["setup", "--yes", "--all-detected", "--format", "json"], timeout=45)

    @classmethod
    def get_capabilities(cls) -> Dict[str, Any]:
        """
        Retorna os provedores e capacidades ativas (`rea capabilities --json`).
        """
        return cls.run_cli(["capabilities", "--json"], timeout=25)

    @staticmethod
    def _make_stage_result(
        *,
        stage: str,
        status: str,
        tool: str,
        tool_version: Optional[str],
        command_id: str,
        started_at: Optional[str] = None,
        duration_ms: float = 0.0,
        exit_code: Optional[int] = None,
        counts: Optional[Dict[str, Any]] = None,
        timeout_hit: bool = False,
        skipped_reason: Optional[str] = None,
        error: Optional[str] = None,
    ) -> Dict[str, Any]:
        norm_status = status if status in ("PASS", "FAIL", "BLOCKED", "SKIPPED") else "FAIL"
        return {
            "stage": stage,
            "status": norm_status,
            "tool": tool,
            "tool_version": tool_version,
            "command_id": command_id,
            "started_at": started_at or datetime.now(timezone.utc).isoformat(),
            "duration_ms": round(float(duration_ms or 0.0), 2),
            "exit_code": exit_code,
            "counts": dict(counts or {}),
            "timeout_hit": bool(timeout_hit),
            "skipped_reason": skipped_reason,
            "error": error,
        }

    @staticmethod
    def _extract_local_web_js_artifacts(abs_target: str, max_files: int = 120) -> Dict[str, Any]:
        """
        Extrai de forma segura e determinística rotas reais, tokens CSS (:root --*) e assets locais
        de pastas JS/HTML/CSS (ignorando node_modules, .git, binários e arquivos .env/segredos).
        """
        root = Path(abs_target)
        out: Dict[str, Any] = {
            "routes": [],
            "css_tokens": {},
            "hex_colors": [],
            "fonts": [],
            "assets": [],
            "files_scanned": 0,
            "has_electron_package": False,
            "electron_binary_candidates": [],
        }
        if not root.is_dir():
            return out

        skip_dirs = {"node_modules", ".git", "__pycache__", ".venv", "venv", "dist_tmp", ".tmp"}
        seen_routes: Dict[str, Dict[str, Any]] = {}
        seen_hex: List[str] = []
        seen_fonts: List[str] = []

        def _add_route(raw_path: str, label: str, evidence_ref: str) -> None:
            p = raw_path.strip()
            if not p or p.startswith(("http://", "https://", "mailto:", "tel:", "javascript:")):
                return
            if p.startswith("#"):
                p = p.lstrip("#")
            if not p.startswith("/"):
                p = "/" + p
            p = re.sub(r"/{2,}", "/", p).split("?")[0].split("#")[0]
            if any(p.lower().endswith(ext) for ext in (".css", ".js", ".svg", ".png", ".jpg", ".ico", ".woff2", ".json")):
                return
            if p == "/" and not label:
                return
            rid = re.sub(r"[^a-zA-Z0-9_-]+", "_", p.strip("/").split("/")[-1].lower()).strip("_-") or "home"
            if rid not in seen_routes:
                seen_routes[rid] = {
                    "id": rid,
                    "label": (label or rid.replace("_", " ").replace("-", " ").title()).strip()[:48],
                    "path": p,
                    "evidence_ref": evidence_ref,
                }

        scanned = 0
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs and not d.startswith("."))
            for fname in sorted(filenames):
                if fname.startswith(".env") or fname.endswith((".key", ".pem", ".pfx")):
                    continue
                fpath = Path(dirpath) / fname
                rel = fpath.relative_to(root).as_posix()
                ext = fpath.suffix.lower()

                if ext in (".svg", ".png", ".jpg", ".jpeg", ".webp", ".ico", ".woff2", ".wav", ".mp3"):
                    out["assets"].append({"path": rel, "ext": ext, "bytes": fpath.stat().st_size})
                    continue
                if ext == ".exe" and "electron" in fname.lower():
                    out["electron_binary_candidates"].append(str(fpath))
                    continue
                if fname == "package.json":
                    try:
                        pkg = json.loads(fpath.read_text(encoding="utf-8", errors="ignore"))
                        all_deps = {
                            **(pkg.get("dependencies") or {}),
                            **(pkg.get("devDependencies") or {}),
                        }
                        if "electron" in all_deps:
                            out["has_electron_package"] = True
                    except Exception:
                        pass
                    continue
                if ext not in (".html", ".htm", ".css", ".js", ".mjs", ".jsx", ".ts", ".tsx"):
                    continue
                if scanned >= max_files:
                    continue
                try:
                    if fpath.stat().st_size > 512 * 1024:
                        continue
                    txt = fpath.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                scanned += 1

                if ext == ".css":
                    for var_name, var_val in re.findall(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;{}\n]+);", txt):
                        if var_name not in out["css_tokens"]:
                            out["css_tokens"][var_name] = var_val.strip()
                    for hx in re.findall(r"#[0-9a-fA-F]{6}\b", txt):
                        if hx not in seen_hex:
                            seen_hex.append(hx)
                    for fm in re.findall(r"font-family\s*:\s*([^;{}\n]+);", txt, re.IGNORECASE):
                        for part in fm.split(","):
                            fc = part.strip().strip("\"'")
                            if fc and not fc.startswith("var(") and fc not in seen_fonts:
                                seen_fonts.append(fc)
                elif ext in (".html", ".htm"):
                    if fname.lower() not in ("index.html", "index.htm"):
                        _add_route("/" + fpath.stem, fpath.stem.replace("-", " ").replace("_", " ").title(), f"local_html:{rel}")
                    for m in re.finditer(r'<(?:a|button)[^>]*(?:href=["\']([^"\']+)["\']|data-route=["\']([^"\']+)["\']|data-nav=["\']([^"\']+)["\'])[^>]*>([^<]{0,60})</(?:a|button)>', txt, re.IGNORECASE):
                        r_val = m.group(1) or m.group(2) or m.group(3) or ""
                        lbl = re.sub(r"\s+", " ", m.group(4) or "").strip()
                        if r_val:
                            _add_route(r_val, lbl, f"local_html:{rel}")
                else:
                    # Rotas declaradas em objetos JS (ex.: { id: 'overview', label: 'Overview', path: '/overview' })
                    for m in re.finditer(
                        r"\{[^{}]{0,220}?(?:path|route)\s*:\s*['\"](/[a-zA-Z0-9/_-]+)['\"][^{}]{0,220}?\}",
                        txt,
                    ):
                        blk = m.group(0)
                        rp = m.group(1)
                        m_lbl = re.search(r"(?:label|title|name)\s*:\s*['\"]([^'\"]{1,48})['\"]", blk)
                        _add_route(rp, m_lbl.group(1) if m_lbl else "", f"local_js:{rel}")
                    for m in re.finditer(r"""['"]#(/[a-zA-Z0-9/_-]+)['"]""", txt):
                        _add_route(m.group(1), "", f"local_js:{rel}")

        out["routes"] = list(seen_routes.values())
        out["hex_colors"] = seen_hex[:30]
        out["fonts"] = seen_fonts[:12]
        out["files_scanned"] = scanned
        return out

    @staticmethod
    def _extract_android_class_names(search_data: Any) -> List[str]:
        names: List[str] = []
        if not isinstance(search_data, dict):
            return names
        containers = [search_data]
        for k in ("normalized_result", "result", "data"):
            if isinstance(search_data.get(k), dict):
                containers.append(search_data[k])
        for rec in (search_data.get("records") or []):
            if isinstance(rec, dict) and isinstance(rec.get("normalized_result"), dict):
                containers.append(rec["normalized_result"])
        for c in containers:
            for key in ("classes", "items", "matches", "results"):
                val = c.get(key)
                if isinstance(val, list):
                    for item in val:
                        cname = item.get("name") or item.get("class_name") or item.get("className") if isinstance(item, dict) else str(item)
                        if cname and cname not in names:
                            names.append(str(cname))
        return names

    @staticmethod
    def _prioritize_android_classes(class_names: List[str], limit: int = 5) -> List[str]:
        noise_prefixes = ("android.", "androidx.", "kotlin.", "kotlinx.", "java.", "javax.", "dalvik.", "org.jetbrains.")
        priority_tokens = ("mainactivity", "activity", "application", "service", "receiver", "router", "api", "auth", "manager", "controller")

        def _score(name: str) -> Tuple[int, int, str]:
            low = name.lower()
            is_noise = 1 if low.startswith(noise_prefixes) else 0
            prio = 0 if any(t in low for t in priority_tokens) else 1
            return (is_noise, prio, name)

        ranked = sorted(class_names, key=_score)
        return ranked[: max(0, int(limit))]

    @staticmethod
    def _extract_native_procedures(list_data: Any) -> List[Dict[str, Any]]:
        procs: List[Dict[str, Any]] = []
        raw_lists: List[List[Any]] = []
        if isinstance(list_data, list):
            raw_lists.append(list_data)
        elif isinstance(list_data, dict):
            for k in ("normalized_result", "result", "data", "procedures", "functions", "items"):
                v = list_data.get(k)
                if isinstance(v, list):
                    raw_lists.append(v)
                elif isinstance(v, dict):
                    for sub_k in ("procedures", "functions", "items"):
                        sv = v.get(sub_k)
                        if isinstance(sv, list):
                            raw_lists.append(sv)
            for rec in (list_data.get("records") or []):
                if isinstance(rec, dict):
                    nr = rec.get("normalized_result")
                    if isinstance(nr, list):
                        raw_lists.append(nr)
                    elif isinstance(nr, dict):
                        for sub_k in ("procedures", "functions", "items"):
                            sv = nr.get(sub_k)
                            if isinstance(sv, list):
                                raw_lists.append(sv)

        seen: set[str] = set()
        for lst in raw_lists:
            for item in lst:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or item.get("value") or "").strip()
                addr = str(item.get("address") or item.get("entry") or "").strip()
                proc_meta = item.get("procedure") if isinstance(item.get("procedure"), dict) else {}
                sym_meta = item.get("symbol") if isinstance(item.get("symbol"), dict) else {}
                is_external = bool(proc_meta.get("external") or sym_meta.get("external") or addr.upper().startswith("EXTERNAL:"))
                is_thunk = bool(proc_meta.get("thunk"))
                key_id = addr or name
                if key_id and key_id not in seen:
                    seen.add(key_id)
                    procs.append({
                        "name": name,
                        "address": addr,
                        "external": is_external,
                        "thunk": is_thunk,
                    })
        return procs

    @staticmethod
    def _prioritize_native_procedures(procs: List[Dict[str, Any]], limit: int = 3) -> List[Dict[str, Any]]:
        prio_names = ("entry", "main", "wmain", "winmain", "wwinmain", "dllmain", "_start", "start")
        internal = [p for p in procs if not p.get("external")]

        def _score(p: Dict[str, Any]) -> Tuple[int, int, str]:
            low = (p.get("name") or "").lower()
            is_exact = 0 if low in prio_names else (1 if any(k in low for k in prio_names) else 2)
            is_thunk = 1 if (p.get("thunk") or low.startswith(("thunk_", "__imp_", "external_"))) else 0
            return (is_thunk, is_exact, str(p.get("address") or low))

        return sorted(internal, key=_score)[: max(0, int(limit))]

    @classmethod
    def project_structured_evidence(
        cls,
        reports: Dict[str, Any],
        *,
        max_chars: int = 6000,
        source_evidence_path: Optional[str] = None,
        source_sha256: Optional[str] = None,
        priority_keys: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Projeta relatórios estruturados por seção/item completo sem NUNCA cortar JSON ao meio
        (`silent_truncation: False`), registrando exatamente itens incluídos e omitidos.
        """
        try:
            from core.model_router import sanitize_payload
        except ImportError:
            from server.core.model_router import sanitize_payload

        safe_reports = sanitize_payload(reports or {})
        default_prio = [
            "local_web_inventory",
            "analyze-javascript-application",
            "inspect-electron-fuses",
            "inspect-android-package",
            "search-android-classes",
            "inspect-android-class",
            "decode-android-resources",
            "inspect-apk-signature",
            "inspect-pe-imports",
            "inspect-native-exports",
            "inspect-pe-resources",
            "inspect-pe-certificates",
            "ghidra:analyze",
            "ghidra:list-procedures",
            "ghidra:decompile",
        ]
        ordered_keys: List[str] = []
        for k in (priority_keys or default_prio):
            if k in safe_reports and k not in ordered_keys:
                ordered_keys.append(k)
        for k in safe_reports.keys():
            if k not in ordered_keys:
                ordered_keys.append(k)

        projected: Dict[str, Any] = {}
        omitted_sections: List[Dict[str, Any]] = []
        included_items = 0
        omitted_items = 0
        source_items = 0

        for key in ordered_keys:
            val = safe_reports[key]
            if isinstance(val, list):
                source_items += len(val)
                kept: List[Any] = []
                for item in val:
                    trial = {**projected, key: kept + [item]}
                    if len(json.dumps(trial, ensure_ascii=False)) <= max_chars:
                        kept.append(item)
                    else:
                        break
                if kept or not val:
                    projected[key] = kept
                included_items += len(kept)
                dropped = len(val) - len(kept)
                if dropped > 0:
                    omitted_items += dropped
                    omitted_sections.append({
                        "section": key,
                        "included_count": len(kept),
                        "omitted_count": dropped,
                        "reason": f"exceeded_projection_budget_{max_chars}_chars",
                    })
            elif isinstance(val, dict):
                source_items += max(1, len(val))
                trial_full = {**projected, key: val}
                if len(json.dumps(trial_full, ensure_ascii=False)) <= max_chars:
                    projected[key] = val
                    included_items += max(1, len(val))
                else:
                    # Seleciona chaves inteiras do dicionário sem nunca cortar JSON ao meio
                    kept_dict: Dict[str, Any] = {}
                    dropped_keys: List[str] = []
                    for sub_k, sub_v in val.items():
                        trial_sub = {**projected, key: {**kept_dict, sub_k: sub_v}}
                        if len(json.dumps(trial_sub, ensure_ascii=False)) <= max_chars:
                            kept_dict[sub_k] = sub_v
                        else:
                            dropped_keys.append(sub_k)
                    if kept_dict:
                        projected[key] = kept_dict
                        included_items += len(kept_dict)
                    omitted_count = len(dropped_keys) if dropped_keys else max(1, len(val))
                    omitted_items += omitted_count
                    omitted_sections.append({
                        "section": key,
                        "included_count": len(kept_dict),
                        "omitted_count": omitted_count,
                        "omitted_keys": dropped_keys[:20],
                        "reason": f"exceeded_projection_budget_{max_chars}_chars",
                    })
            else:
                source_items += 1
                trial = {**projected, key: val}
                if len(json.dumps(trial, ensure_ascii=False)) <= max_chars:
                    projected[key] = val
                    included_items += 1
                else:
                    omitted_items += 1
                    omitted_sections.append({
                        "section": key,
                        "included_count": 0,
                        "omitted_count": 1,
                        "reason": f"exceeded_projection_budget_{max_chars}_chars",
                    })

        projection_json = json.dumps(projected, ensure_ascii=False, indent=2)
        return {
            "budget_chars": max_chars,
            "used_chars": len(projection_json),
            "silent_truncation": False,
            "source_evidence_path": source_evidence_path,
            "source_sha256": source_sha256,
            "source_items": source_items,
            "included_items": included_items,
            "omitted_items": omitted_items,
            "omitted_sections": omitted_sections,
            "projection": projected,
            "projection_json": projection_json,
        }

    @classmethod
    def inspect_target(
        cls,
        target_path: str,
        explicit_command: Optional[str] = None,
        *,
        max_android_classes: int = 64,
        max_android_inspect_classes: int = 5,
        max_ghidra_decompile_functions: int = 3,
        env_override: Optional[Dict[str, str]] = None,
        allow_fallback_scan: bool = True,
    ) -> Dict[str, Any]:
        """
        Inspeciona um arquivo ou diretório local usando comandos empiricamente verificados do REA 7.0.0:
          - Pasta JS/ASAR/Electron: `analyze-javascript-application` + extração estática de rotas/tokens +
            `inspect-electron-fuses` (quando binário Electron aplicável; limitação MCP documentada).
          - APK/JADX: `inspect-apk-signature` + (quando JADX 0.8.0 usável) `inspect-android-package`,
            `decode-android-resources` (se apktool disponível, senão SKIPPED), `search-android-classes`
            e amostra priorizada via `inspect-android-class`.
          - EXE/DLL/SYS/Ghidra: inspetores estáticos PE + (quando Ghidra 12.2 + JDK 25 usáveis)
            `analyze --provider ghidra`, `list-procedures --provider ghidra` e descompilação controlada
            de entrypoints/funções priorizadas via `decompile --provider ghidra`.
        Salva o Evidence Bundle íntegro em `vault/outputs/rea_evidence/` com SHA-256 e `silent_truncation: False`.
        """
        os.makedirs(cls.OUTPUTS_DIR, exist_ok=True)
        abs_target = os.path.abspath(target_path)
        if not os.path.exists(abs_target):
            return {
                "ok": False,
                "status": "FAIL",
                "error": f"Caminho alvo não encontrado: {abs_target}",
                "target": abs_target,
                "stages": [],
                "silent_truncation": False,
            }

        ext = os.path.splitext(abs_target)[1].lower()
        rea_ver = cls.get_installed_version()
        native_engines = cls.check_native_engines(
            env_override=env_override,
            allow_fallback_scan=allow_fallback_scan,
        )
        stages: List[Dict[str, Any]] = []
        results: Dict[str, Any] = {
            "ok": False,
            "status": "FAIL",
            "rea_version": rea_ver,
            "target": abs_target,
            "is_directory": os.path.isdir(abs_target),
            "extension": ext,
            "workflows_executed": [],
            "stages": stages,
            "reports": {},
            "limitations": [],
            "native_engines_snapshot": {
                "java": native_engines["java"],
                "ghidra": native_engines["ghidra"],
                "jadx": native_engines["jadx"],
            },
            "silent_truncation": False,
        }

        if explicit_command:
            res = cls.run_cli([explicit_command, abs_target, "--json"], timeout=120)
            results["workflows_executed"].append(explicit_command)
            results["reports"][explicit_command] = res.get("data") or res.get("raw_stdout")
            ok_cmd = bool(res.get("ok") and results["reports"][explicit_command])
            stages.append(cls._make_stage_result(
                stage=explicit_command,
                status="PASS" if ok_cmd else "FAIL",
                tool="rea_cli",
                tool_version=rea_ver,
                command_id=explicit_command,
                started_at=res.get("started_at"),
                duration_ms=res.get("duration_ms", 0.0),
                exit_code=res.get("exit_code"),
                timeout_hit=bool(res.get("timeout_hit")),
                error=None if ok_cmd else res.get("error"),
            ))
            results["ok"] = ok_cmd

        elif os.path.isdir(abs_target) or ext == ".asar":
            t_loc0 = time.perf_counter()
            local_inv = cls._extract_local_web_js_artifacts(abs_target) if os.path.isdir(abs_target) else {}
            if local_inv:
                results["reports"]["local_web_inventory"] = local_inv
                stages.append(cls._make_stage_result(
                    stage="local_web_inventory",
                    status="PASS",
                    tool="static_web_extractor",
                    tool_version="1.0.0",
                    command_id="local_web_inventory",
                    duration_ms=(time.perf_counter() - t_loc0) * 1000.0,
                    exit_code=0,
                    counts={
                        "files_scanned": local_inv.get("files_scanned", 0),
                        "routes": len(local_inv.get("routes") or []),
                        "css_tokens": len(local_inv.get("css_tokens") or {}),
                        "assets": len(local_inv.get("assets") or []),
                    },
                ))

            cli_args = ["analyze-javascript-application", abs_target, "--json"]
            if ext == ".asar":
                cli_args = ["analyze-javascript-application", abs_target, "--artifact-format", "asar", "--json"]
            res = cls.run_cli(cli_args, timeout=120)
            results["workflows_executed"].append("analyze-javascript-application")
            results["reports"]["analyze-javascript-application"] = res.get("data") or res.get("raw_stdout")
            ok_js = bool(res.get("ok") and results["reports"]["analyze-javascript-application"])
            stages.append(cls._make_stage_result(
                stage="analyze-javascript-application",
                status="PASS" if ok_js else "FAIL",
                tool="rea_cli",
                tool_version=rea_ver,
                command_id="analyze-javascript-application",
                started_at=res.get("started_at"),
                duration_ms=res.get("duration_ms", 0.0),
                exit_code=res.get("exit_code"),
                counts={"has_report": 1 if results["reports"]["analyze-javascript-application"] else 0},
                timeout_hit=bool(res.get("timeout_hit")),
                error=None if ok_js else res.get("error"),
            ))

            # Electron: só aciona CLI confirmado no REA 7.0.0 (`inspect-electron-fuses`) em binário Electron;
            # documenta explicitamente quando inspeção runtime Electron exige sessão CDP/MCP ativa.
            is_electron_target = ext == ".asar" or bool(local_inv.get("has_electron_package")) or bool(local_inv.get("electron_binary_candidates"))
            if is_electron_target:
                elec_bins = local_inv.get("electron_binary_candidates") or []
                if elec_bins:
                    f_res = cls.run_cli(["inspect-electron-fuses", elec_bins[0], "--json"], timeout=30)
                    results["workflows_executed"].append("inspect-electron-fuses")
                    results["reports"]["inspect-electron-fuses"] = f_res.get("data") or f_res.get("raw_stdout")
                    stages.append(cls._make_stage_result(
                        stage="inspect-electron-fuses",
                        status="PASS" if f_res.get("ok") else "FAIL",
                        tool="rea_cli",
                        tool_version=rea_ver,
                        command_id="inspect-electron-fuses",
                        started_at=f_res.get("started_at"),
                        duration_ms=f_res.get("duration_ms", 0.0),
                        exit_code=f_res.get("exit_code"),
                        timeout_hit=bool(f_res.get("timeout_hit")),
                        error=None if f_res.get("ok") else f_res.get("error"),
                    ))
                else:
                    stages.append(cls._make_stage_result(
                        stage="inspect-electron-fuses",
                        status="SKIPPED",
                        tool="rea_cli",
                        tool_version=rea_ver,
                        command_id="inspect-electron-fuses",
                        skipped_reason="electron_binary_absent_only_asar_or_js_sources_present",
                    ))
                results["limitations"].append(
                    "Electron: análise estática via `analyze-javascript-application` concluída; "
                    "inspeção passiva de janelas/páginas Electron (`list-electron-targets`, `inspect-electron-page`) "
                    "requer endpoint CDP ativo de uma instância Electron em execução ou sessão MCP dedicada."
                )

            results["ok"] = bool(ok_js or (local_inv and (local_inv.get("files_scanned", 0) > 0)))

        elif ext in (".db", ".sqlite", ".sqlite3"):
            res = cls.run_cli(["inspect-sqlite-database", abs_target, "--json"], timeout=60)
            results["workflows_executed"].append("inspect-sqlite-database")
            results["reports"]["inspect-sqlite-database"] = res.get("data") or res.get("raw_stdout")
            ok_db = bool(res.get("ok") and results["reports"]["inspect-sqlite-database"])
            stages.append(cls._make_stage_result(
                stage="inspect-sqlite-database",
                status="PASS" if ok_db else "FAIL",
                tool="rea_cli",
                tool_version=rea_ver,
                command_id="inspect-sqlite-database",
                started_at=res.get("started_at"),
                duration_ms=res.get("duration_ms", 0.0),
                exit_code=res.get("exit_code"),
                timeout_hit=bool(res.get("timeout_hit")),
                error=None if ok_db else res.get("error"),
            ))
            results["ok"] = ok_db

        elif ext in (".exe", ".dll", ".sys"):
            # 1. Preserva inspetores estáticos PE
            static_pe_wfs = (
                "inspect-pe-certificates",
                "inspect-pe-imports",
                "inspect-pe-resources",
                "inspect-native-exports",
                "inspect-managed-artifact",
                "inspect-go-binary",
                "inspect-rust-binary",
            )
            for wf in static_pe_wfs:
                r = cls.run_cli([wf, abs_target, "--json"], timeout=45)
                ok_wf = bool(r.get("ok") and r.get("data"))
                if ok_wf:
                    results["workflows_executed"].append(wf)
                    results["reports"][wf] = r["data"]
                stages.append(cls._make_stage_result(
                    stage=wf,
                    status="PASS" if ok_wf else "SKIPPED",
                    tool="rea_cli",
                    tool_version=rea_ver,
                    command_id=wf,
                    started_at=r.get("started_at"),
                    duration_ms=r.get("duration_ms", 0.0),
                    exit_code=r.get("exit_code"),
                    timeout_hit=bool(r.get("timeout_hit")),
                    skipped_reason=None if ok_wf else (r.get("error") or "not_applicable_to_pe"),
                ))

            # 2. Ghidra 12.2 + JDK 25 controlados (somente quando realmente instalados, validados e compatíveis)
            gh_info = native_engines["ghidra"]
            if not gh_info.get("usable"):
                skip_reason = str(gh_info.get("reason") or "ghidra_12_2_or_jdk25_unavailable")
                stages.append(cls._make_stage_result(
                    stage="ghidra:controlled_analysis",
                    status="SKIPPED",
                    tool="ghidra",
                    tool_version=gh_info.get("version"),
                    command_id="analyze+list-procedures+decompile",
                    skipped_reason=skip_reason,
                ))
                results["limitations"].append(
                    f"Formato nativo ({ext}): descompilação Ghidra pulada (SKIPPED: {skip_reason}). "
                    "Apenas inspeção estática PE foi executada."
                )
                results["native_decompilation_supported"] = False
                results["native_engine_required"] = "ghidra"
            else:
                results["native_decompilation_supported"] = True
                gh_ver = gh_info.get("version") or "12.2"
                an_res = cls.run_cli(["analyze", abs_target, "--provider", "ghidra", "--json"], timeout=90)
                an_ok = bool(an_res.get("ok") and (an_res.get("data") or an_res.get("raw_stdout")))
                if an_ok:
                    results["workflows_executed"].append("analyze")
                    results["reports"]["ghidra:analyze"] = an_res.get("data") or an_res.get("raw_stdout")
                stages.append(cls._make_stage_result(
                    stage="ghidra:analyze",
                    status="PASS" if an_ok else "FAIL",
                    tool="ghidra",
                    tool_version=gh_ver,
                    command_id="analyze --provider ghidra",
                    started_at=an_res.get("started_at"),
                    duration_ms=an_res.get("duration_ms", 0.0),
                    exit_code=an_res.get("exit_code"),
                    timeout_hit=bool(an_res.get("timeout_hit")),
                    error=None if an_ok else an_res.get("error"),
                ))

                lp_res = cls.run_cli(["list-procedures", abs_target, "--provider", "ghidra", "--json"], timeout=60)
                lp_ok = bool(lp_res.get("ok") and lp_res.get("data"))
                procs_all = cls._extract_native_procedures(lp_res.get("data")) if lp_ok else []
                procs_selected = cls._prioritize_native_procedures(procs_all, limit=max_ghidra_decompile_functions)
                if lp_ok:
                    results["workflows_executed"].append("list-procedures")
                    results["reports"]["ghidra:list-procedures"] = {
                        "total_procedures": len(procs_all),
                        "selected_for_decompile": procs_selected,
                        "sample_procedures": procs_all[:30],
                    }
                stages.append(cls._make_stage_result(
                    stage="ghidra:list-procedures",
                    status="PASS" if lp_ok else "FAIL",
                    tool="ghidra",
                    tool_version=gh_ver,
                    command_id="list-procedures --provider ghidra",
                    started_at=lp_res.get("started_at"),
                    duration_ms=lp_res.get("duration_ms", 0.0),
                    exit_code=lp_res.get("exit_code"),
                    counts={"total_procedures": len(procs_all), "selected": len(procs_selected)},
                    timeout_hit=bool(lp_res.get("timeout_hit")),
                    error=None if lp_ok else lp_res.get("error"),
                ))

                decompiled_items: List[Dict[str, Any]] = []
                if procs_selected:
                    for proc_item in procs_selected:
                        target_sym = proc_item.get("address") or proc_item.get("name")
                        if not target_sym:
                            continue
                        dec_res = cls.run_cli(
                            ["decompile", abs_target, "--procedure", target_sym, "--provider", "ghidra", "--json"],
                            timeout=45,
                        )
                        dec_ok = bool(dec_res.get("ok") and (dec_res.get("data") or dec_res.get("raw_stdout")))
                        if dec_ok:
                            decompiled_items.append({
                                "procedure": proc_item,
                                "result": dec_res.get("data") or dec_res.get("raw_stdout"),
                            })
                        stages.append(cls._make_stage_result(
                            stage=f"ghidra:decompile:{target_sym}",
                            status="PASS" if dec_ok else "FAIL",
                            tool="ghidra",
                            tool_version=gh_ver,
                            command_id="decompile --provider ghidra",
                            started_at=dec_res.get("started_at"),
                            duration_ms=dec_res.get("duration_ms", 0.0),
                            exit_code=dec_res.get("exit_code"),
                            timeout_hit=bool(dec_res.get("timeout_hit")),
                            error=None if dec_ok else dec_res.get("error"),
                        ))
                    if decompiled_items:
                        results["workflows_executed"].append("decompile")
                        results["reports"]["ghidra:decompile"] = decompiled_items
                else:
                    stages.append(cls._make_stage_result(
                        stage="ghidra:decompile",
                        status="SKIPPED",
                        tool="ghidra",
                        tool_version=gh_ver,
                        command_id="decompile --provider ghidra",
                        skipped_reason="no_procedures_discovered_for_controlled_decompile",
                    ))

            results["ok"] = len(results["workflows_executed"]) > 0

        elif ext == ".apk":
            # Sempre executa verificação leve de assinatura APK
            sig_res = cls.run_cli(["inspect-apk-signature", abs_target, "--json"], timeout=45)
            sig_ok = bool(sig_res.get("ok") and sig_res.get("data"))
            if sig_ok:
                results["workflows_executed"].append("inspect-apk-signature")
                results["reports"]["inspect-apk-signature"] = sig_res["data"]
            stages.append(cls._make_stage_result(
                stage="inspect-apk-signature",
                status="PASS" if sig_ok else "FAIL",
                tool="rea_cli",
                tool_version=rea_ver,
                command_id="inspect-apk-signature",
                started_at=sig_res.get("started_at"),
                duration_ms=sig_res.get("duration_ms", 0.0),
                exit_code=sig_res.get("exit_code"),
                timeout_hit=bool(sig_res.get("timeout_hit")),
                error=None if sig_ok else sig_res.get("error"),
            ))

            jx_info = native_engines["jadx"]
            if not jx_info.get("usable"):
                skip_reason = str(jx_info.get("reason") or "jadx_0_8_0_unavailable")
                stages.append(cls._make_stage_result(
                    stage="jadx:android_pipeline",
                    status="SKIPPED",
                    tool="jadx",
                    tool_version=jx_info.get("version"),
                    command_id="inspect-android-package+search-android-classes+inspect-android-class",
                    skipped_reason=skip_reason,
                ))
                results["limitations"].append(
                    f"Formato Android (.apk): pipeline JADX pulado (SKIPPED: {skip_reason}). Nenhuma descompilação foi simulada."
                )
                results["native_decompilation_supported"] = False
                results["native_engine_required"] = "jadx"
                results["ok"] = len(results["workflows_executed"]) > 0
            else:
                jx_ver = jx_info.get("version") or "0.8.0"
                results["native_decompilation_supported"] = True

                # 1. Pacote + manifesto decodificado
                pkg_res = cls.run_cli(["inspect-android-package", abs_target, "--json"], timeout=60)
                pkg_ok = bool(pkg_res.get("ok") and (pkg_res.get("data") or pkg_res.get("raw_stdout")))
                if pkg_ok:
                    results["workflows_executed"].append("inspect-android-package")
                    results["reports"]["inspect-android-package"] = pkg_res.get("data") or pkg_res.get("raw_stdout")
                stages.append(cls._make_stage_result(
                    stage="inspect-android-package",
                    status="PASS" if pkg_ok else "FAIL",
                    tool="jadx",
                    tool_version=jx_ver,
                    command_id="inspect-android-package",
                    started_at=pkg_res.get("started_at"),
                    duration_ms=pkg_res.get("duration_ms", 0.0),
                    exit_code=pkg_res.get("exit_code"),
                    timeout_hit=bool(pkg_res.get("timeout_hit")),
                    error=None if pkg_ok else pkg_res.get("error"),
                ))

                # 2. decode-android-resources somente se apktool realmente disponível
                apktool_probe = cls.run_cli(["inspect-apktool-client", "--json"], timeout=10)
                if apktool_probe.get("ok"):
                    dec_res = cls.run_cli(
                        [
                            "decode-android-resources", abs_target,
                            "--string-limit", "200",
                            "--max-total-strings", "500",
                            "--decode-timeout-ms", "45000",
                            "--json",
                        ],
                        timeout=55,
                    )
                    dec_ok = bool(dec_res.get("ok") and (dec_res.get("data") or dec_res.get("raw_stdout")))
                    if dec_ok:
                        results["workflows_executed"].append("decode-android-resources")
                        results["reports"]["decode-android-resources"] = dec_res.get("data") or dec_res.get("raw_stdout")
                    stages.append(cls._make_stage_result(
                        stage="decode-android-resources",
                        status="PASS" if dec_ok else "FAIL",
                        tool="apktool",
                        tool_version=rea_ver,
                        command_id="decode-android-resources",
                        started_at=dec_res.get("started_at"),
                        duration_ms=dec_res.get("duration_ms", 0.0),
                        exit_code=dec_res.get("exit_code"),
                        timeout_hit=bool(dec_res.get("timeout_hit")),
                        error=None if dec_ok else dec_res.get("error"),
                    ))
                else:
                    stages.append(cls._make_stage_result(
                        stage="decode-android-resources",
                        status="SKIPPED",
                        tool="apktool",
                        tool_version=None,
                        command_id="decode-android-resources",
                        skipped_reason="apktool_launcher_not_installed_manifest_covered_by_inspect_android_package",
                    ))

                # 3. Inventário limitado de classes via search-android-classes
                cls_res = cls.run_cli(
                    ["search-android-classes", abs_target, "", "--limit", str(max_android_classes), "--json"],
                    timeout=60,
                )
                cls_ok = bool(cls_res.get("ok") and cls_res.get("data"))
                all_classes = cls._extract_android_class_names(cls_res.get("data")) if cls_ok else []
                prioritized_classes = cls._prioritize_android_classes(all_classes, limit=max_android_inspect_classes)
                if cls_ok:
                    results["workflows_executed"].append("search-android-classes")
                    results["reports"]["search-android-classes"] = {
                        "total_returned": len(all_classes),
                        "limit": max_android_classes,
                        "prioritized_sample": prioritized_classes,
                        "classes": all_classes,
                    }
                stages.append(cls._make_stage_result(
                    stage="search-android-classes",
                    status="PASS" if cls_ok else "FAIL",
                    tool="jadx",
                    tool_version=jx_ver,
                    command_id="search-android-classes",
                    started_at=cls_res.get("started_at"),
                    duration_ms=cls_res.get("duration_ms", 0.0),
                    exit_code=cls_res.get("exit_code"),
                    counts={"returned": len(all_classes), "selected": len(prioritized_classes)},
                    timeout_hit=bool(cls_res.get("timeout_hit")),
                    error=None if cls_ok else cls_res.get("error"),
                ))

                # 4. Amostra priorizada de classes/atividades via inspect-android-class
                inspected_classes: List[Dict[str, Any]] = []
                for cname in prioritized_classes:
                    ic_res = cls.run_cli(["inspect-android-class", abs_target, cname, "--json"], timeout=30)
                    ic_ok = bool(ic_res.get("ok") and (ic_res.get("data") or ic_res.get("raw_stdout")))
                    if ic_ok:
                        inspected_classes.append({
                            "class_name": cname,
                            "report": ic_res.get("data") or ic_res.get("raw_stdout"),
                        })
                    stages.append(cls._make_stage_result(
                        stage=f"inspect-android-class:{cname}",
                        status="PASS" if ic_ok else "FAIL",
                        tool="jadx",
                        tool_version=jx_ver,
                        command_id="inspect-android-class",
                        started_at=ic_res.get("started_at"),
                        duration_ms=ic_res.get("duration_ms", 0.0),
                        exit_code=ic_res.get("exit_code"),
                        timeout_hit=bool(ic_res.get("timeout_hit")),
                        error=None if ic_ok else ic_res.get("error"),
                    ))
                if inspected_classes:
                    results["workflows_executed"].append("inspect-android-class")
                    results["reports"]["inspect-android-class"] = inspected_classes

                results["ok"] = bool(pkg_ok or cls_ok or sig_ok)

        elif ext == ".pyc":
            res = cls.run_cli(["inspect-python-pyc", abs_target, "--json"], timeout=45)
            results["workflows_executed"].append("inspect-python-pyc")
            results["reports"]["inspect-python-pyc"] = res.get("data") or res.get("raw_stdout")
            ok_pyc = bool(res.get("ok") and results["reports"]["inspect-python-pyc"])
            stages.append(cls._make_stage_result(
                stage="inspect-python-pyc", status="PASS" if ok_pyc else "FAIL", tool="rea_cli",
                tool_version=rea_ver, command_id="inspect-python-pyc", started_at=res.get("started_at"),
                duration_ms=res.get("duration_ms", 0.0), exit_code=res.get("exit_code"),
                timeout_hit=bool(res.get("timeout_hit")), error=None if ok_pyc else res.get("error"),
            ))
            results["ok"] = ok_pyc
        elif ext in (".gguf", ".safetensors"):
            res = cls.run_cli(["inspect-model-artifact", abs_target, "--json"], timeout=60)
            results["workflows_executed"].append("inspect-model-artifact")
            results["reports"]["inspect-model-artifact"] = res.get("data") or res.get("raw_stdout")
            ok_m = bool(res.get("ok") and results["reports"]["inspect-model-artifact"])
            stages.append(cls._make_stage_result(
                stage="inspect-model-artifact", status="PASS" if ok_m else "FAIL", tool="rea_cli",
                tool_version=rea_ver, command_id="inspect-model-artifact", started_at=res.get("started_at"),
                duration_ms=res.get("duration_ms", 0.0), exit_code=res.get("exit_code"),
                timeout_hit=bool(res.get("timeout_hit")), error=None if ok_m else res.get("error"),
            ))
            results["ok"] = ok_m
        elif ext in (".har", ".saz"):
            res = cls.run_cli(["inspect-web-network-capture", abs_target, "--json"], timeout=60)
            results["workflows_executed"].append("inspect-web-network-capture")
            results["reports"]["inspect-web-network-capture"] = res.get("data") or res.get("raw_stdout")
            ok_h = bool(res.get("ok") and results["reports"]["inspect-web-network-capture"])
            stages.append(cls._make_stage_result(
                stage="inspect-web-network-capture", status="PASS" if ok_h else "FAIL", tool="rea_cli",
                tool_version=rea_ver, command_id="inspect-web-network-capture", started_at=res.get("started_at"),
                duration_ms=res.get("duration_ms", 0.0), exit_code=res.get("exit_code"),
                timeout_hit=bool(res.get("timeout_hit")), error=None if ok_h else res.get("error"),
            ))
            results["ok"] = ok_h
        else:
            res = cls.run_cli(["inspect-artifact", abs_target, "--json"], timeout=60)
            results["workflows_executed"].append("inspect-artifact")
            results["reports"]["inspect-artifact"] = res.get("data") or res.get("raw_stdout")
            ok_a = bool(res.get("ok") and results["reports"]["inspect-artifact"])
            stages.append(cls._make_stage_result(
                stage="inspect-artifact", status="PASS" if ok_a else "FAIL", tool="rea_cli",
                tool_version=rea_ver, command_id="inspect-artifact", started_at=res.get("started_at"),
                duration_ms=res.get("duration_ms", 0.0), exit_code=res.get("exit_code"),
                timeout_hit=bool(res.get("timeout_hit")), error=None if ok_a else res.get("error"),
            ))
            results["ok"] = ok_a

        results["status"] = "PASS" if results["ok"] else "FAIL"

        # Persiste artefato completo (sanitizado de segredos) com SHA-256 verificável
        try:
            from core.model_router import sanitize_payload
        except ImportError:
            from server.core.model_router import sanitize_payload

        timestamp = int(time.time())
        base_name = re.sub(r"[^a-zA-Z0-9_-]", "_", os.path.basename(abs_target)) or "target"
        evidence_file = os.path.join(cls.OUTPUTS_DIR, f"rea_{base_name}_{timestamp}.json")
        try:
            sanitized_full = sanitize_payload(results)
            serialized = json.dumps(sanitized_full, ensure_ascii=False, indent=2)
            with open(evidence_file, "w", encoding="utf-8") as f:
                f.write(serialized)
            ev_sha = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
            results["saved_evidence_path"] = evidence_file
            results["saved_evidence_sha256"] = ev_sha
        except Exception:
            results["saved_evidence_sha256"] = None

        return results

    @classmethod
    def _extract_target_path_from_prompt(cls, prompt: str) -> Optional[str]:
        """
        Extrai caminhos de arquivos ou pastas mencionados no comando do usuário.
        """
        # 1. Caminho entre aspas
        quoted = re.findall(r'["\']([A-Za-z]:[\\/][^"\']+|(?:\.\.?[\\/]|/)[^"\']+)["\']', prompt)
        for q in quoted:
            if os.path.exists(q):
                return os.path.abspath(q)

        # 2. Caminho Windows explícito (C:\...)
        win_paths = re.findall(r'([A-Za-z]:[\\/][^\s"\'<>|]+)', prompt)
        for wp in win_paths:
            cleaned = wp.rstrip(".,;)")
            if os.path.exists(cleaned):
                return os.path.abspath(cleaned)

        # 3. Pastas/arquivos relativos ao projeto
        tokens = prompt.split()
        for tok in tokens:
            cleaned = tok.strip("\"'.,;()")
            if not cleaned or cleaned.lower() in ("rea", "doctor", "setup", "analisar", "inspecionar", "projeto"):
                continue
            cand = os.path.join(cls.PROJECT_ROOT, cleaned)
            if os.path.exists(cand):
                return os.path.abspath(cand)

        # 4. Se o usuário pedir para analisar o próprio frontend/display1_core ou servidor
        p_low = prompt.lower()
        if "display1_core" in p_low or "hud" in p_low or "frontend" in p_low:
            return os.path.join(cls.PROJECT_ROOT, "display1_core")
        if "display2_entity" in p_low:
            return os.path.join(cls.PROJECT_ROOT, "display2_entity")

        return None

    @staticmethod
    def _run_coro_safe(coro: Any) -> Any:
        """
        Executa uma corrotina com segurança sem disparar
        `RuntimeError: asyncio.run() cannot be called from a running event loop`.
        """
        try:
            asyncio.get_running_loop()
            loop_running = True
        except RuntimeError:
            loop_running = False

        if not loop_running:
            return asyncio.run(coro)

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()

    @classmethod
    def _build_setup_response(cls, doc_res: Dict[str, Any], mcp_res: Dict[str, Any]) -> Tuple[str, List[Dict[str, str]]]:
        doc_data = doc_res.get("data") or {}
        identity = doc_data.get("identity") or {}
        catalog = (identity.get("catalog") or {}).get("counts") or {}
        skill_info = identity.get("skill") or {}
        registrations = identity.get("registrations") or []
        aligned_clients = [r.get("client") for r in registrations if r.get("state") == "aligned"]
        rea_ver = identity.get("cli_package_version") or cls.get_installed_version()
        cli_count = catalog.get("cli_commands") or 0
        mcp_count = mcp_res.get("tools_observed") or catalog.get("mcp_tools") or 0
        mcp_state = "OPERACIONAL" if mcp_res.get("healthy") else "DEGRADADO"

        summary_md = (
            f"### 🔬 REA (`morluto/rea`) — Setup & Integração MCP\n"
            f"- **Pacote CLI**: `rea-agents` v`{rea_ver}`\n"
            f"- **Catálogo Ativo**: `{cli_count}` comandos CLI | `{mcp_count}` ferramentas MCP | `{catalog.get('mcp_prompts', 6)}` prompts MCP\n"
            f"- **Servidor MCP (`rea mcp doctor`)**: `{mcp_state}`\n"
            f"- **Skill Instalada**: `reverse-engineer-anything` (v`{skill_info.get('installed_version', 'N/A')}`, estado: `{skill_info.get('state', 'unknown')}`)\n"
            f"- **Clientes MCP Alinhados**: `{', '.join(aligned_clients) if aligned_clients else 'nenhum'}`"
        )
        return (
            f"Senhor, a ferramenta oficial REA (morluto/rea) versão {rea_ver} foi sincronizada com "
            f"{len(aligned_clients)} clientes MCP e status MCP {mcp_state}.",
            [
                {
                    "badge": "🔬 REA // SETUP & MCP",
                    "title": f"🔬 REA v{rea_ver} — STATUS DE INTEGRAÇÃO",
                    "desc": f"CLI rea-agents v{rea_ver} • {mcp_count} tools MCP ({mcp_state}) • Skill v{skill_info.get('installed_version', 'N/A')} ({skill_info.get('state', 'unknown')}).",
                    "content": summary_md,
                    "card_type": "info",
                }
            ],
        )

    @classmethod
    def _build_doctor_response(cls, doc_res: Dict[str, Any], mcp_res: Dict[str, Any]) -> Tuple[str, List[Dict[str, str]]]:
        doc_data = doc_res.get("data") or {}
        identity = doc_data.get("identity") or {}
        catalog = (identity.get("catalog") or {}).get("counts") or {}
        skill_info = identity.get("skill") or {}
        registrations = identity.get("registrations") or []
        aligned_clients = [r.get("client") for r in registrations if r.get("state") == "aligned"]
        native_engines = cls.check_native_engines()
        rea_ver = identity.get("cli_package_version") or cls.get_installed_version()
        cli_count = catalog.get("cli_commands") or 0
        mcp_count = mcp_res.get("tools_observed") or catalog.get("mcp_tools") or 0
        mcp_ok = bool(mcp_res.get("healthy"))
        node_ver = (doc_data.get("scope_checks") or [{}])[0].get("detail") or "N/A"
        status_label = "READY" if (doc_res.get("ok") and mcp_ok) else "DEGRADED"

        doctor_card = (
            f"### 🔬 Diagnóstico REA (`rea doctor --json` + `rea mcp doctor`)\n"
            f"- **Status Geral**: `{status_label}`\n"
            f"- **Versão CLI / MCP**: `rea-agents@{rea_ver}` (Node `{node_ver}`)\n"
            f"- **Servidor MCP**: `{'OK' if mcp_ok else 'ERRO'}` (`{mcp_count}` tools MCP anunciadas | `{cli_count}` comandos CLI)\n"
            f"- **Skill Oficial (`reverse-engineer-anything`)**: Versão `{skill_info.get('installed_version', 'N/A')}` — Estado: `{str(skill_info.get('state', 'unknown')).upper()}`\n"
            f"- **Agentes MCP Registrados**: `{', '.join(aligned_clients) if aligned_clients else 'nenhum'}`\n"
            f"- **Motores Nativos Opcionais**: Ghidra (`{'PRONTO' if native_engines['ghidra']['ready'] else 'AUSENTE'}`), JADX (`{'PRONTO' if native_engines['jadx']['ready'] else 'AUSENTE'}`)\n\n"
            f"#### Comandos Rápidos Integrados ao Rafael:\n"
            f"- `rea inspecionar display1_core` — Reconstrói o grafo JS/HTML da interface\n"
            f"- `rea inspecionar <caminho-do-arquivo-ou-pasta>` — Analisa diretórios JS/Electron, `.asar`, `.sqlite`, `.pyc`, `.gguf` e cabeçalhos PE\n"
            f"- `rea setup` — Ressincroniza todos os clientes MCP e skills"
        )

        return (
            f"Senhor, o motor REA (morluto/rea) versão {rea_ver} está em estado {status_label} com "
            f"{mcp_count} ferramentas MCP e {cli_count} comandos CLI alinhados.",
            [
                {
                    "badge": f"🔬 REA // {status_label}",
                    "title": f"🔬 REA v{rea_ver} — DIAGNÓSTICO E PRONTIDÃO",
                    "desc": f"rea-agents@{rea_ver} • Status: {status_label} • {mcp_count} tools MCP • {cli_count} CLI • Clientes: {', '.join(aligned_clients) or 'nenhum'}.",
                    "content": doctor_card,
                    "card_type": "info",
                }
            ],
        )

    @classmethod
    def _should_route_to_app_clone(cls, user_prompt: str) -> bool:
        p_low = user_prompt.lower()
        try:
            from the_agency_orchestrator import TheAgencyOrchestrator
            meta = TheAgencyOrchestrator.extract_clean_target_and_intent(user_prompt)
            if meta.get("intent_type") == "rea_app_clone":
                return True
        except Exception:
            pass
        return any(
            w in p_low for w in ("clona", "clonar", "clone", "recriar", "netflix", "spotify", "prime video", "disney", "crunchyroll", "unitv", "youtube", "twitch")
        )

    @classmethod
    async def _summarize_rea_via_model_router(
        cls,
        *,
        ai_prompt: str,
        model_router: Optional[Any] = None,
        execution_id: str = "",
    ) -> Dict[str, Any]:
        """
        Sintetiza diagnóstico técnico REA EXCLUSIVAMENTE via `ModelRouter(tier="planning")`.
        Bloqueio central de flash-lite: jamais faz downgrade silencioso para flash-lite.
        """
        try:
            from core.model_router import ModelRouter, RoutingTier
        except ImportError:
            from server.core.model_router import ModelRouter, RoutingTier

        router = model_router if model_router is not None else ModelRouter(probe_ollama=False)
        resp = await router.generate(
            prompt=ai_prompt,
            system_prompt=(
                "Você é o engenheiro sênior de engenharia reversa do RAFAEL OS usando REA (morluto/rea). "
                "Entregue diagnóstico objetivo em português baseado exclusivamente nas evidências fornecidas."
            ),
            capability="rea_analysis",
            tier=RoutingTier.PLANNING.value,
            max_tokens=768,
            temperature=0.2,
            task_id=execution_id or f"rea_{uuid.uuid4().hex[:8]}",
            agent_id="rea_bridge",
            task_name="rea_local_inspection_summary",
        )

        resolved_model = resp.resolved_model_id or resp.model_id or ""
        if resp.success and resolved_model:
            # Garantia extra pós-resolução alinhada ao bloqueio central do ModelRouter
            ModelRouter.validate_model_for_tier(RoutingTier.PLANNING.value, resolved_model, raise_on_violation=True)
            return {
                "status": "PASS",
                "requested_tier": RoutingTier.PLANNING.value,
                "provider": resp.provider,
                "resolved_model": resolved_model,
                "flash_lite_used": ModelRouter.is_flash_lite_model(resolved_model),
                "text": (resp.text or "").strip(),
                "attempts": resp.attempts,
                "error": None,
            }

        return {
            "status": "BLOCKED",
            "requested_tier": RoutingTier.PLANNING.value,
            "provider": resp.provider or "none",
            "resolved_model": resolved_model or None,
            "flash_lite_used": False,
            "text": "",
            "attempts": resp.attempts,
            "error": resp.error or "Nenhum provedor elegível no tier planning (downgrade para flash-lite proibido).",
        }

    @classmethod
    async def execute_rea_request_async(
        cls,
        user_prompt: str,
        llm_caller: Optional[Any] = None,
        *,
        model_router: Optional[Any] = None,
        execution_id: Optional[str] = None,
        intent_detected: Optional[str] = None,
        routing_decision: Optional[str] = None,
    ) -> Tuple[str, List[Dict[str, str]]]:
        """
        Versão nativa assíncrona compatível com o event loop do `cerebro.py` (chat e voz).
        Separa estritamente inspeção de reconstrução, projeta evidências sem truncamento silencioso
        (`silent_truncation: False`) e usa exclusivamente `ModelRouter(tier="planning")` (zero flash-lite).
        """
        del llm_caller  # Ignorado deliberadamente para impedir bypass de flash-lite via call_best_llm/request_gemini_engine
        exec_id = execution_id or f"rea_{uuid.uuid4().hex[:12]}"
        p_low = user_prompt.lower()
        target_path = cls._extract_target_path_from_prompt(user_prompt)

        try:
            from core.intent_router import IntentRouter, IntentType
        except ImportError:
            from server.core.intent_router import IntentRouter, IntentType

        decision = IntentRouter.classify(user_prompt)
        eff_intent = intent_detected or decision.intent.value
        eff_route = routing_decision or decision.metadata.get("route_decision") or "rea_local_inspection"

        # Caso 1: Setup ou alinhamento de agentes MCP
        if "setup" in p_low or "configurar rea" in p_low or "registrar mcp" in p_low:
            await asyncio.to_thread(cls.run_setup)
            doc_res, mcp_res = await asyncio.gather(
                asyncio.to_thread(cls.run_doctor),
                asyncio.to_thread(cls.check_mcp_health),
            )
            return cls._build_setup_response(doc_res, mcp_res)

        # Caso 2: Alvo local explícito
        if target_path:
            # Se for pedido EXPLÍCITO de clonagem/reconstrução, encaminha ao pipeline completo (não devolve só card curto!)
            if decision.intent == IntentType.CLONE_REVERSE and decision.metadata.get("triggers_builder"):
                from the_agency_orchestrator import TheAgencyOrchestrator

                return await TheAgencyOrchestrator.build_autonomous_site_game_or_clone(
                    user_prompt, None, mode="clone"
                )

            inspection = await asyncio.to_thread(cls.inspect_target, target_path)
            workflows = ", ".join(inspection.get("workflows_executed", [])) or "inspect-artifact"
            saved_path = inspection.get("saved_evidence_path", "N/A")
            saved_sha = inspection.get("saved_evidence_sha256")
            limitations = inspection.get("limitations") or []

            # Projeção íntegra por seção/item completo sem truncamento silencioso de JSON
            projection_bundle = cls.project_structured_evidence(
                inspection.get("reports", {}),
                max_chars=6000,
                source_evidence_path=saved_path if saved_path != "N/A" else None,
                source_sha256=saved_sha,
            )
            projected_json = projection_bundle["projection_json"]

            ai_prompt = (
                f"Você é o RAFAEL usando a ferramenta oficial REA v{inspection.get('rea_version', cls.get_installed_version())}.\n"
                f"Execução ID: {exec_id} | Intenção: {eff_intent} | Roteamento: {eff_route}\n"
                f"Analise a projeção íntegra (silent_truncation=false, {projection_bundle['included_items']}/{projection_bundle['source_items']} itens) "
                f"do Evidence Bundle gerado para `{target_path}` e apresente diagnóstico executivo técnico em Português (máx 6 linhas):\n\n"
                f"{projected_json}"
            )
            llm_audit = await cls._summarize_rea_via_model_router(
                ai_prompt=ai_prompt,
                model_router=model_router,
                execution_id=exec_id,
            )

            lim_note = f" Observação: {limitations[0]}" if limitations else ""
            clarification_hint = decision.metadata.get("clarification_hint")
            hint_suffix = f" {clarification_hint}" if clarification_hint else ""

            if llm_audit["status"] == "PASS" and len(llm_audit["text"]) > 20:
                vocal_msg = f"{llm_audit['text']}{hint_suffix}"
            else:
                vocal_msg = (
                    f"Senhor, executei a inspeção estática com o REA v{inspection.get('rea_version', cls.get_installed_version())} "
                    f"sobre `{os.path.basename(target_path)}` usando {workflows} (ID `{exec_id}`).{lim_note}{hint_suffix}"
                )

            lim_md = ("\n**Limitações:**\n" + "\n".join(f"- {l}" for l in limitations) + "\n") if limitations else ""
            omitted_md = (
                f"\n**Omissões na Projeção (sem truncamento silencioso):** `{len(projection_bundle['omitted_sections'])}` seções / "
                f"`{projection_bundle['omitted_items']}` itens omitidos (artefato completo salvo em `{saved_path}`)."
                if projection_bundle["omitted_items"] > 0
                else ""
            )
            return (
                vocal_msg,
                [
                    {
                        "badge": "🔬 REA // EVIDENCE BUNDLE",
                        "title": f"🔬 REA EVIDENCE: {os.path.basename(target_path).upper()}",
                        "desc": (
                            f"ID: {exec_id} | Intenção: {eff_intent} | Rota: {eff_route} | "
                            f"Workflows: {workflows} | OK: {inspection.get('ok')} | "
                            f"LLM ({llm_audit['requested_tier']}): {llm_audit['provider']}/{llm_audit['resolved_model'] or llm_audit['status']}"
                        ),
                        "content": (
                            f"**Execution ID:** `{exec_id}`\n"
                            f"**Intenção / Roteamento:** `{eff_intent}` → `{eff_route}` (SwarmSiteBuilder: `NAO_ACIONADO`)\n"
                            f"**Alvo Inspecionado:** `{target_path}`\n"
                            f"**Workflows REA:** `{workflows}`\n"
                            f"**Evidence Bundle Completo:** `{saved_path}` (SHA-256: `{saved_sha or 'N/A'}`)\n"
                            f"**LLM Audit (`planning`, zero flash-lite):** `{llm_audit['status']}` (`{llm_audit['provider']}/{llm_audit['resolved_model']}`)"
                            f"{omitted_md}"
                            f"{lim_md}\n"
                            f"```json\n{projected_json}\n```"
                        ),
                        "card_type": "code",
                        "metadata": {
                            "execution_id": exec_id,
                            "intent_detected": eff_intent,
                            "routing_decision": eff_route,
                            "triggers_builder": False,
                            "silent_truncation": False,
                            "saved_evidence_path": saved_path,
                            "saved_evidence_sha256": saved_sha,
                            "stages": inspection.get("stages") or [],
                            "evidence_projection": {
                                k: v for k, v in projection_bundle.items() if k not in ("projection", "projection_json")
                            },
                            "llm_audit": {
                                k: v for k, v in llm_audit.items() if k != "text"
                            },
                        },
                    }
                ],
            )

        # Caso 2.5: Pedido de Engenharia Reversa / Clonagem de App Real via Legião 281 (com `await` nativo)
        if cls._should_route_to_app_clone(user_prompt):
            try:
                from the_agency_orchestrator import TheAgencyOrchestrator
                return await TheAgencyOrchestrator.build_autonomous_site_game_or_clone(
                    user_prompt, None, mode="clone"
                )
            except Exception as e:
                print(f"[REA-BRIDGE] Aviso na execução assíncrona via Legião 281: {e}")

        # Caso 3: Diagnóstico geral (`rea doctor --json` + `rea mcp doctor`)
        doc_res, mcp_res = await asyncio.gather(
            asyncio.to_thread(cls.run_doctor),
            asyncio.to_thread(cls.check_mcp_health),
        )
        return cls._build_doctor_response(doc_res, mcp_res)

    @classmethod
    def execute_rea_request(
        cls, user_prompt: str, llm_caller: Optional[Any] = None
    ) -> Tuple[str, List[Dict[str, str]]]:
        """
        Wrapper síncrono seguro para chamadores fora ou dentro de um event loop ativo.
        Delega para `execute_rea_request_async` via `_run_coro_safe` (nunca chama `asyncio.run`
        diretamente sobre um event loop já em execução).
        """
        return cls._run_coro_safe(cls.execute_rea_request_async(user_prompt, llm_caller=llm_caller))


DEFAULT_RECONSTRUCTION_MIN_COVERAGE = 0.85


def resolve_reconstruction_min_coverage(explicit_min: Optional[float] = None) -> float:
    """Resolve o threshold configurável de cobertura (`RECONSTRUCTION_MIN_COVERAGE`, padrão 0.85)."""
    if explicit_min is not None:
        return max(0.0, min(1.0, float(explicit_min)))
    raw = str(os.environ.get("RECONSTRUCTION_MIN_COVERAGE", "")).strip()
    if raw:
        try:
            val = float(raw)
            return max(0.0, min(1.0, val))
        except ValueError:
            pass
    return DEFAULT_RECONSTRUCTION_MIN_COVERAGE


def _canonical_json_str(value: Any) -> str:
    """Serializa JSON canônico compatível com `rea-agents/dist/domain/canonicalDigest.js` (RFC 8785)."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ",".join(_canonical_json_str(item) for item in value) + "]"
    if isinstance(value, dict):
        keys = sorted(value.keys())
        parts = [f"{json.dumps(k, ensure_ascii=False)}:{_canonical_json_str(value[k])}" for k in keys]
        return "{" + ",".join(parts) + "}"
    return json.dumps(str(value), ensure_ascii=False)


def rea_canonical_digest(value: Any) -> str:
    """Calcula SHA-256 canônico compatível com `digestCanonicalValue` do REA 7.0.0."""
    return hashlib.sha256(_canonical_json_str(value).encode("utf-8")).hexdigest()


def _safe_stable_id(prefix: str, raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._:/-]+", "_", str(raw or "").strip()).strip("._:/-")
    if not cleaned:
        cleaned = "item"
    candidate = f"{prefix}.{cleaned}"
    if not re.match(r"^[A-Za-z]", candidate):
        candidate = f"id.{candidate}"
    return candidate[:190]


class ReaMcpClient:
    """
    Cliente MCP nativo persistente (JSON-RPC 2.0 sobre stdio) para o servidor `rea mcp` (REA 7.0.0+).
    - Reutiliza o mesmo PID em múltiplas chamadas `tools/call` dentro da mesma sessão.
    - Isola ambiente via allowlist de `server/core/rea_environment.py` (zero segredos `.env`).
    - Timeout por operação, reinicialização limpa após crash e encerramento determinístico (`try/finally`).
    """

    PROTOCOL_VERSION = "2024-11-05"

    def __init__(
        self,
        *,
        default_timeout: float = 30.0,
        project_root: Optional[Path] = None,
        env_override: Optional[Dict[str, str]] = None,
    ) -> None:
        self.project_root = Path(project_root or ReaReverseEngineeringEngine.PROJECT_ROOT).resolve()
        self.default_timeout = float(default_timeout)
        self.env_override = env_override
        self._lock = threading.RLock()
        self._proc: Optional[subprocess.Popen] = None
        self._reader_thread: Optional[threading.Thread] = None
        self._stderr_thread: Optional[threading.Thread] = None
        self._msg_queue: "queue.Queue[Optional[Dict[str, Any]]]" = queue.Queue()
        self._stderr_tail: List[str] = []
        self._next_id = 0
        self._initialized = False
        self._pid: Optional[int] = None
        self._session_calls = 0
        self.server_info: Dict[str, Any] = {}
        self.negotiated_protocol: Optional[str] = None

    @property
    def pid(self) -> Optional[int]:
        return self._pid

    @property
    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _spawn_and_initialize(self, timeout: Optional[float] = None) -> None:
        t_out = float(timeout or self.default_timeout)
        self._cleanup_process()
        cmd = ReaReverseEngineeringEngine.get_rea_command() + ["mcp"]
        env = ReaReverseEngineeringEngine._build_rea_env(env_override=self.env_override)
        env.setdefault("REA_MCP_MAX_INPUT_ELEMENTS", "8192")
        self._msg_queue = queue.Queue()
        self._stderr_tail = []
        self._next_id = 0
        self._session_calls = 0

        proc = subprocess.Popen(
            cmd,
            cwd=str(self.project_root),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        self._proc = proc
        self._pid = int(proc.pid)

        def _stdout_reader(p: subprocess.Popen, q_out: "queue.Queue[Optional[Dict[str, Any]]]") -> None:
            try:
                assert p.stdout is not None
                for raw_line in p.stdout:
                    ln = raw_line.strip()
                    if not ln:
                        continue
                    try:
                        q_out.put(json.loads(ln))
                    except Exception:
                        continue
            finally:
                q_out.put(None)

        def _stderr_drainer(p: subprocess.Popen, tail_buf: List[str]) -> None:
            try:
                assert p.stderr is not None
                for raw_line in p.stderr:
                    ln = raw_line.strip()
                    if ln:
                        tail_buf.append(ln[:300])
                        if len(tail_buf) > 40:
                            del tail_buf[:-40]
            except Exception:
                pass

        self._reader_thread = threading.Thread(target=_stdout_reader, args=(proc, self._msg_queue), daemon=True)
        self._stderr_thread = threading.Thread(target=_stderr_drainer, args=(proc, self._stderr_tail), daemon=True)
        self._reader_thread.start()
        self._stderr_thread.start()

        resp = self._rpc_request(
            "initialize",
            {
                "protocolVersion": self.PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "rafael-rea-mcp-client", "version": "1.0.0"},
            },
            timeout=t_out,
        )
        if "error" in resp:
            self._cleanup_process()
            raise RuntimeError(f"MCP initialize failed: {resp['error']}")
        result = resp.get("result") or {}
        self.server_info = result.get("serverInfo") or {}
        self.negotiated_protocol = result.get("protocolVersion")
        self._send_notification("notifications/initialized", {})
        self._initialized = True

    def ensure_started(self, timeout: Optional[float] = None) -> bool:
        """Garante sessão ativa; retorna True se reutilizou o mesmo PID já inicializado."""
        with self._lock:
            if self._initialized and self.is_running:
                return True
            self._spawn_and_initialize(timeout=timeout)
            return False

    def _send_notification(self, method: str, params: Dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None or self._proc.poll() is not None:
            raise RuntimeError("MCP process is not running")
        payload = json.dumps({"jsonrpc": "2.0", "method": method, "params": params}, ensure_ascii=False)
        self._proc.stdin.write(payload + "\n")
        self._proc.stdin.flush()

    def _rpc_request(self, method: str, params: Dict[str, Any], *, timeout: float) -> Dict[str, Any]:
        if self._proc is None or self._proc.stdin is None or self._proc.poll() is not None:
            raise RuntimeError("MCP process is not running")
        self._next_id += 1
        req_id = self._next_id
        payload = json.dumps(
            {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params},
            ensure_ascii=False,
        )
        self._proc.stdin.write(payload + "\n")
        self._proc.stdin.flush()

        deadline = time.perf_counter() + timeout
        while True:
            remaining = deadline - time.perf_counter()
            if remaining <= 0:
                raise TimeoutError(f"MCP JSON-RPC timeout after {timeout}s on {method}")
            try:
                msg = self._msg_queue.get(timeout=min(remaining, 0.5))
            except queue.Empty:
                if self._proc is None or self._proc.poll() is not None:
                    raise RuntimeError(
                        f"MCP child process exited unexpectedly (rc={self._proc.returncode if self._proc else 'none'})"
                    )
                continue
            if msg is None:
                raise RuntimeError("MCP stdout closed before receiving JSON-RPC response")
            if msg.get("id") == req_id:
                return msg

    @staticmethod
    def _parse_tool_call_result(result: Dict[str, Any]) -> Tuple[Any, str, bool]:
        is_err = bool(result.get("isError"))
        raw_texts: List[str] = []
        for item in result.get("content") or []:
            if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str):
                raw_texts.append(item["text"])
        raw_text = "\n".join(raw_texts).strip()
        if isinstance(result.get("structuredContent"), dict):
            return result["structuredContent"], raw_text, is_err
        if raw_text:
            try:
                return json.loads(raw_text), raw_text, is_err
            except Exception:
                return raw_text, raw_text, is_err
        return result, raw_text, is_err

    def list_tools(self, *, timeout: Optional[float] = None) -> Dict[str, Any]:
        t0 = time.perf_counter()
        t_out = float(timeout or self.default_timeout)
        with self._lock:
            was_running = self.ensure_started(timeout=t_out)
            reused = bool(was_running and self._session_calls > 0)
            self._session_calls += 1
            try:
                resp = self._rpc_request("tools/list", {}, timeout=t_out)
            except Exception as exc:
                self._cleanup_process()
                return {
                    "ok": False,
                    "status": "FAIL",
                    "tool_name": "tools/list",
                    "pid": self._pid,
                    "reused_session": reused,
                    "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "tools_count": 0,
                    "tools": [],
                    "error": str(exc)[:300],
                }
            if "error" in resp:
                return {
                    "ok": False,
                    "status": "FAIL",
                    "tool_name": "tools/list",
                    "pid": self._pid,
                    "reused_session": reused,
                    "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "tools_count": 0,
                    "tools": [],
                    "error": str(resp["error"])[:300],
                }
            tools = (resp.get("result") or {}).get("tools") or []
            return {
                "ok": True,
                "status": "PASS",
                "tool_name": "tools/list",
                "pid": self._pid,
                "reused_session": reused,
                "server_info": self.server_info,
                "protocol_version": self.negotiated_protocol,
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "tools_count": len(tools),
                "tools": tools,
                "error": None,
            }

    def call_tool(
        self,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        *,
        timeout: Optional[float] = None,
        retry_on_crash: bool = True,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        t_out = float(timeout or self.default_timeout)
        args = arguments if isinstance(arguments, dict) else {}
        with self._lock:
            was_running = self.ensure_started(timeout=t_out)
            reused = bool(was_running and self._session_calls > 0)
            self._session_calls += 1
            try:
                resp = self._rpc_request(
                    "tools/call",
                    {"name": tool_name, "arguments": args},
                    timeout=t_out,
                )
            except TimeoutError as exc:
                self._cleanup_process()
                return {
                    "ok": False,
                    "status": "FAIL",
                    "tool_name": tool_name,
                    "pid": self._pid,
                    "reused_session": reused,
                    "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "is_error": True,
                    "data": None,
                    "error": str(exc)[:300],
                }
            except Exception as exc:
                self._cleanup_process()
                if retry_on_crash:
                    return self.call_tool(tool_name, args, timeout=t_out, retry_on_crash=False)
                return {
                    "ok": False,
                    "status": "FAIL",
                    "tool_name": tool_name,
                    "pid": self._pid,
                    "reused_session": False,
                    "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "is_error": True,
                    "data": None,
                    "error": str(exc)[:300],
                }

            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            if "error" in resp:
                return {
                    "ok": False,
                    "status": "FAIL",
                    "tool_name": tool_name,
                    "pid": self._pid,
                    "reused_session": reused,
                    "duration_ms": duration_ms,
                    "is_error": True,
                    "data": resp.get("error"),
                    "error": str(resp["error"])[:300],
                }
            result = resp.get("result") or {}
            parsed_data, raw_text, is_err = self._parse_tool_call_result(result)
            ok_flag = not is_err
            err_msg = None
            if is_err:
                if isinstance(parsed_data, dict):
                    err_msg = str(parsed_data.get("message") or parsed_data.get("userMessage") or parsed_data.get("error") or raw_text)[:320]
                else:
                    err_msg = str(raw_text or "MCP tool returned isError=true")[:320]
            return {
                "ok": ok_flag,
                "status": "PASS" if ok_flag else "FAIL",
                "tool_name": tool_name,
                "pid": self._pid,
                "reused_session": reused,
                "duration_ms": duration_ms,
                "is_error": is_err,
                "data": parsed_data,
                "error": err_msg,
            }

    def _cleanup_process(self) -> None:
        proc = self._proc
        self._proc = None
        self._initialized = False
        if proc is None:
            return
        try:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
        except Exception:
            pass
        if proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=3.0)
            except Exception:
                try:
                    if os.name == "nt":
                        subprocess.run(
                            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=4.0,
                        )
                    proc.kill()
                    proc.wait(timeout=3.0)
                except Exception:
                    pass
        try:
            if proc.stdout and not proc.stdout.closed:
                proc.stdout.close()
        except Exception:
            pass
        try:
            if proc.stderr and not proc.stderr.closed:
                proc.stderr.close()
        except Exception:
            pass

    def close(self) -> None:
        with self._lock:
            self._cleanup_process()

    def __del__(self) -> None:
        try:
            self._cleanup_process()
        except Exception:
            pass

    def __enter__(self) -> "ReaMcpClient":
        self.ensure_started()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    async def __aenter__(self) -> "ReaMcpClient":
        await asyncio.to_thread(self.ensure_started)
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await asyncio.to_thread(self.close)

    async def acall_tool(
        self,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        *,
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        return await asyncio.to_thread(self.call_tool, tool_name, arguments, timeout=timeout)

    async def alist_tools(self, *, timeout: Optional[float] = None) -> Dict[str, Any]:
        return await asyncio.to_thread(self.list_tools, timeout=timeout)

    async def aclose(self) -> None:
        await asyncio.to_thread(self.close)

    # =========================================================================
    # FLUXOS DE RECONSTRUÇÃO MCP (P2.8): LEDGER, COVERAGE GATE, VERIFY, ELECTRON, ANDROID
    # =========================================================================

    def inspect_electron_fuses(self, target_path: str | Path, *, timeout: float = 30.0) -> Dict[str, Any]:
        """Executa `inspect_electron_fuses` via sessão MCP; retorna SKIPPED para alvos não-binários/Electron."""
        p = Path(target_path).resolve()
        if not p.exists():
            return {"ok": False, "status": "FAIL", "tool_name": "inspect_electron_fuses", "error": "target_not_found", "data": None}
        ext = p.suffix.lower()
        if p.is_file() and ext not in (".exe", ".dll", ".bin", ".node", ".so", ".dylib", ""):
            return {
                "ok": True,
                "status": "SKIPPED",
                "skipped_reason": f"target_not_electron_binary:{ext}",
                "tool_name": "inspect_electron_fuses",
                "pid": self._pid,
                "reused_session": self.is_running,
                "data": None,
                "error": None,
            }
        return self.call_tool("inspect_electron_fuses", {"path": str(p)}, timeout=timeout)

    def project_android_application_graph(self, target_path: str | Path, *, timeout: float = 60.0) -> Dict[str, Any]:
        """Executa `inspect_artifact` + `project_android_application_graph` na mesma sessão MCP; SKIPPED se não for APK."""
        p = Path(target_path).resolve()
        if not p.exists():
            return {"ok": False, "status": "FAIL", "tool_name": "project_android_application_graph", "error": "target_not_found", "data": None}
        if p.suffix.lower() != ".apk":
            return {
                "ok": True,
                "status": "SKIPPED",
                "skipped_reason": f"target_not_android_apk:{p.suffix.lower() or 'dir'}",
                "tool_name": "project_android_application_graph",
                "pid": self._pid,
                "reused_session": self.is_running,
                "data": None,
                "error": None,
            }
        insp = self.call_tool("inspect_artifact", {"path": str(p)}, timeout=timeout)
        if not insp["ok"] or not isinstance(insp.get("data"), dict):
            return {
                "ok": False,
                "status": "FAIL",
                "tool_name": "project_android_application_graph",
                "pid": insp.get("pid"),
                "reused_session": insp.get("reused_session"),
                "error": f"inspect_artifact_failed:{insp.get('error')}",
                "data": None,
            }
        ev_id = insp["data"].get("evidence_id")
        if not ev_id:
            return {
                "ok": False,
                "status": "FAIL",
                "tool_name": "project_android_application_graph",
                "pid": insp.get("pid"),
                "reused_session": insp.get("reused_session"),
                "error": "inspect_artifact_missing_evidence_id",
                "data": None,
            }
        return self.call_tool(
            "project_android_application_graph",
            {"inventory_evidence": [{"kind": "retained-evidence", "evidence_id": ev_id}]},
            timeout=timeout,
        )

    @staticmethod
    def _extract_obligations_from_reverse_ir(reverse_ir: Dict[str, Any]) -> List[Dict[str, str]]:
        """Deriva a lista determinística de obrigações (rotas do ReverseIR + módulos core)."""
        items: List[Dict[str, str]] = []
        seen: set[str] = set()
        for r in (reverse_ir.get("routes_graph") or []):
            if not isinstance(r, dict):
                continue
            rid = str(r.get("id") or "").strip()
            rlbl = str(r.get("label") or rid).strip()
            if not rid:
                continue
            oid = _safe_stable_id("route", rid)
            if oid not in seen:
                seen.add(oid)
                items.append({
                    "obligation_id": oid,
                    "kind": "route",
                    "route_id": rid,
                    "title": f"Route {rid} ({rlbl})",
                    "family": "navigation-route",
                    "location": f"reverse_ir.routes_graph[{rid}]",
                    "expected_file": "src/pages.js",
                })
        core_files = (
            ("index_html", "index.html", "Entry HTML shell"),
            ("tokens_css", "styles/tokens.css", "Design tokens stylesheet"),
            ("app_css", "styles/app.css", "Application layout stylesheet"),
            ("data_js", "src/data.js", "Domain catalog and routes data module"),
            ("store_js", "src/store.js", "Reactive state store module"),
            ("components_js", "src/components.js", "UI components renderer module"),
            ("pages_js", "src/pages.js", "Route pages renderer module"),
            ("main_js", "src/main.js", "Application bootstrap and event kernel"),
        )
        for key_id, rel_path, title in core_files:
            oid = _safe_stable_id("module", key_id)
            if oid not in seen:
                seen.add(oid)
                items.append({
                    "obligation_id": oid,
                    "kind": "module",
                    "route_id": "",
                    "title": title,
                    "family": "modular-file",
                    "location": rel_path,
                    "expected_file": rel_path,
                })
        return items

    @staticmethod
    def _extract_bundle_from_tool_response(bundle_resp: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        data = bundle_resp.get("data")
        if not isinstance(data, dict):
            return None
        for cand in (data.get("result"), data.get("bundle"), data):
            if isinstance(cand, dict) and "evidence_format" in cand and "records" in cand:
                return cand
        return None

    def build_obligation_ledger_for_reverse_ir(
        self,
        reverse_ir_path: Path | str,
        reverse_ir: Dict[str, Any],
        *,
        out_ledger_path: Optional[Path | str] = None,
        timeout: float = 35.0,
    ) -> Dict[str, Any]:
        """
        Invoca `inspect_artifact` + `get_evidence_bundle` + `build_reconstruction_obligation_ledger`
        na mesma sessão MCP persistente e grava `RECONSTRUCTION_LEDGER.json`.
        """
        import tempfile

        ir_p = Path(reverse_ir_path).resolve()
        calls_audit: List[Dict[str, Any]] = []

        # REA inspect_artifact aceita diretórios (inventário content-addressed) ou pacotes/binários.
        with tempfile.TemporaryDirectory(prefix="rea_ir_snap_") as snap_td:
            snap_dir = Path(snap_td)
            if ir_p.is_file():
                shutil.copy2(ir_p, snap_dir / ir_p.name)
                inspect_target = snap_dir
                art_sha = hashlib.sha256(ir_p.read_bytes()).hexdigest()
            else:
                inspect_target = ir_p
                art_sha = hashlib.sha256(json.dumps(reverse_ir, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

            insp = self.call_tool("inspect_artifact", {"path": str(inspect_target), "integrity_policy": "record-and-continue"}, timeout=timeout)
            calls_audit.append({k: insp.get(k) for k in ("tool_name", "pid", "reused_session", "duration_ms", "status", "error")})
            if not insp["ok"] or not isinstance(insp.get("data"), dict):
                return {
                    "ok": False,
                    "status": "FAIL",
                    "error": f"inspect_artifact_failed:{insp.get('error')}",
                    "calls": calls_audit,
                }

            ev_ir_id = insp["data"].get("evidence_id")
            subj_digest = (insp["data"].get("subject") or {}).get("digest")
            if isinstance(subj_digest, str) and re.match(r"^[0-9a-f]{64}$", subj_digest):
                art_sha = subj_digest

            bnd_res = self.call_tool("get_evidence_bundle", {"detail": "complete"}, timeout=timeout)
            calls_audit.append({k: bnd_res.get(k) for k in ("tool_name", "pid", "reused_session", "duration_ms", "status", "error")})
            bundle = self._extract_bundle_from_tool_response(bnd_res)
            if not bnd_res["ok"] or not isinstance(bundle, dict) or not ev_ir_id:
                return {
                    "ok": False,
                    "status": "FAIL",
                    "error": f"get_evidence_bundle_failed:{bnd_res.get('error')}",
                    "calls": calls_audit,
                }

            obligations_spec = self._extract_obligations_from_reverse_ir(reverse_ir)
            reviewed_obligations: List[Dict[str, Any]] = []
            for ob in obligations_spec:
                reviewed_obligations.append({
                    "obligation_id": ob["obligation_id"],
                    "obligation_version": 1,
                    "title": ob["title"],
                    "application_layer": "application",
                    "family": ob["family"],
                    "target": {
                        "artifact_sha256": art_sha,
                        "application_node_id": None,
                        "semantic_node_id": None,
                        "location": ob["location"],
                    },
                    "required": True,
                    "required_case_kinds": ["positive"],
                    "required_original_authority": "static",
                    "required_fixture_authority": "unit",
                    "required_verifier_authority": "unit",
                    "requires_parser_type": False,
                    "dependency_obligation_ids": [],
                    "residual_unknown_ids": [],
                    "unavailable_authority": [],
                    "required_next_evidence": [],
                    "disposition": "active",
                    "review_evidence_ids": [ev_ir_id],
                })

            ledger_call = self.call_tool(
                "build_reconstruction_obligation_ledger",
                {
                    "evidence_bundle": bundle,
                    "reviewed_obligations": reviewed_obligations,
                    "manifest": {"bindings": [], "contradictions": []},
                },
                timeout=timeout,
            )
            calls_audit.append({k: ledger_call.get(k) for k in ("tool_name", "pid", "reused_session", "duration_ms", "status", "error")})
            if not ledger_call["ok"] or not isinstance(ledger_call.get("data"), dict):
                return {
                    "ok": False,
                    "status": "FAIL",
                    "error": f"build_reconstruction_obligation_ledger_failed:{ledger_call.get('error')}",
                    "calls": calls_audit,
                }

            ledger_data = ledger_call["data"]
            normalized_ledger = ledger_data.get("normalized_result") if isinstance(ledger_data.get("normalized_result"), dict) else ledger_data
            payload = {
                "schema_version": "1.0.0",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "reverse_ir_path": str(ir_p),
                "reverse_ir_sha256": art_sha,
                "source_evidence_id": ev_ir_id,
                "ledger_evidence_id": ledger_data.get("evidence_id"),
                "mcp_session": {
                    "pid": ledger_call.get("pid"),
                    "reused_session": ledger_call.get("reused_session"),
                    "calls": calls_audit,
                },
                "obligations_catalog": obligations_spec,
                "rea_ledger": normalized_ledger,
            }
            if out_ledger_path:
                out_p = Path(out_ledger_path)
                out_p.parent.mkdir(parents=True, exist_ok=True)
                out_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                payload["saved_path"] = str(out_p)
            return {
                "ok": True,
                "status": "PASS",
                "source_evidence_id": ev_ir_id,
                "artifact_sha256": art_sha,
                "ledger_id": normalized_ledger.get("ledger_id"),
                "closure_digest": normalized_ledger.get("closure_digest"),
                "summary": normalized_ledger.get("summary"),
                "obligations_catalog": obligations_spec,
                "payload": payload,
                "calls": calls_audit,
            }

    def evaluate_staging_coverage_and_verify(
        self,
        *,
        slug: str,
        reference_ir_path: Path | str,
        staging_ir_path: Path | str,
        reverse_ir: Dict[str, Any],
        staging_dir: Path | str,
        qa_report: Optional[Dict[str, Any]] = None,
        min_coverage: Optional[float] = None,
        out_coverage_path: Optional[Path | str] = None,
        timeout: float = 40.0,
    ) -> Dict[str, Any]:
        """
        Executa `compare_artifacts` + `get_evidence_bundle` + `evaluate_reconstruction_coverage`
        + `verify_reconstruction` na MESMA sessão MCP persistente e aplica o Gate de Cobertura configurável.
        """
        import tempfile

        ref_ir_p = Path(reference_ir_path).resolve()
        stg_ir_p = Path(staging_ir_path).resolve()
        stg_dir = Path(staging_dir).resolve()
        threshold = resolve_reconstruction_min_coverage(min_coverage)
        calls_audit: List[Dict[str, Any]] = []

        # 1. Compara snapshot de diretório do ReverseIR de referência vs ReverseIR no staging
        with tempfile.TemporaryDirectory(prefix="rea_cmp_snap_") as cmp_td:
            left_dir = Path(cmp_td) / "left"
            right_dir = Path(cmp_td) / "right"
            left_dir.mkdir()
            right_dir.mkdir()
            if ref_ir_p.is_file():
                shutil.copy2(ref_ir_p, left_dir / "REVERSE_IR.json")
            if stg_ir_p.is_file():
                shutil.copy2(stg_ir_p, right_dir / "REVERSE_IR.json")

            # Garante ao menos um registro `inspect_artifact` na sessão mesmo se chamado de forma avulsa
            insp_left = self.call_tool(
                "inspect_artifact",
                {"path": str(left_dir), "integrity_policy": "record-and-continue"},
                timeout=timeout,
            )
            calls_audit.append({k: insp_left.get(k) for k in ("tool_name", "pid", "reused_session", "duration_ms", "status", "error")})

            cmp_call = self.call_tool(
                "compare_artifacts",
                {
                    "left": {"kind": "path", "path": str(left_dir), "integrity_policy": "record-and-continue"},
                    "right": {"kind": "path", "path": str(right_dir), "integrity_policy": "record-and-continue"},
                },
                timeout=timeout,
            )
            calls_audit.append({k: cmp_call.get(k) for k in ("tool_name", "pid", "reused_session", "duration_ms", "status", "error")})
            if not cmp_call["ok"] or not isinstance(cmp_call.get("data"), dict):
                return {
                    "ok": False,
                    "status": "FAIL",
                    "passed": False,
                    "coverage_score": 0.0,
                    "threshold": threshold,
                    "missing_obligations": ["compare_artifacts_failed"],
                    "error": f"compare_artifacts_failed:{cmp_call.get('error')}",
                    "calls": calls_audit,
                }
            cmp_ev_id = cmp_call["data"].get("evidence_id")

            # 2. Obtém o Evidence bundle completo da sessão
            bnd_res = self.call_tool("get_evidence_bundle", {"detail": "complete"}, timeout=timeout)
            calls_audit.append({k: bnd_res.get(k) for k in ("tool_name", "pid", "reused_session", "duration_ms", "status", "error")})
            bundle = self._extract_bundle_from_tool_response(bnd_res)
            if not bnd_res["ok"] or not isinstance(bundle, dict) or not cmp_ev_id:
                return {
                    "ok": False,
                    "status": "FAIL",
                    "passed": False,
                    "coverage_score": 0.0,
                    "threshold": threshold,
                    "missing_obligations": ["evidence_bundle_unavailable"],
                    "error": f"get_evidence_bundle_failed:{bnd_res.get('error')}",
                    "calls": calls_audit,
                }

            # Extrai bundle mínimo 100% canônico contendo apenas os registros de inspect_artifact (evita limite de elementos do MCP)
            records = bundle.get("records") or []
            ir_recs = [r for r in records if isinstance(r, dict) and r.get("operation") == "inspect_artifact"]
            selected_recs = [ir_recs[0]] if ir_recs else ([records[0]] if records else [])
            ev_id_ref = (selected_recs[0].get("evidence_id") if selected_recs else None) or cmp_ev_id
            prov_map: Dict[str, Dict[str, Any]] = {}
            for r in selected_recs:
                pr = r.get("provider")
                if isinstance(pr, dict) and pr.get("id"):
                    prov_map[f"{pr.get('id')}|{pr.get('name')}|{pr.get('version')}"] = pr
            compact_bundle = {
                "evidence_format": bundle.get("evidence_format", 2),
                "artifacts": [],
                "providers": sorted(prov_map.values(), key=lambda p: (str(p.get("id", "")), str(p.get("version", "")))),
                "environments": [],
                "scenarios": [],
                "captures": [],
                "unknowns": [],
                "records": selected_recs,
            }
            subj_digest = ((selected_recs[0].get("subject") or {}).get("digest") if selected_recs else None)
            if isinstance(subj_digest, str) and re.match(r"^[0-9a-f]{64}$", subj_digest):
                art_sha = subj_digest
            else:
                art_sha = hashlib.sha256(ref_ir_p.read_bytes()).hexdigest() if ref_ir_p.is_file() else hashlib.sha256(b"ir").hexdigest()
            env_sha = hashlib.sha256(b"rafael-staging-env").hexdigest()

            # 3. Avalia factualmente quais obrigações do ReverseIR estão presentes no staging
            obligations = self._extract_obligations_from_reverse_ir(reverse_ir)
            pages_txt = (stg_dir / "src" / "pages.js").read_text(encoding="utf-8", errors="ignore") if (stg_dir / "src" / "pages.js").is_file() else ""
            data_txt = (stg_dir / "src" / "data.js").read_text(encoding="utf-8", errors="ignore") if (stg_dir / "src" / "data.js").is_file() else ""
            nav_visited = {
                str(v.get("route") or "").strip()
                for v in (((qa_report or {}).get("groups") or {}).get("navigation") or {}).get("visited") or []
                if isinstance(v, dict) and int(v.get("content_len") or 0) >= 4
            }

            surfaces: List[Dict[str, Any]] = []
            owners: List[Dict[str, Any]] = []
            claims: List[Dict[str, Any]] = []
            satisfied_ids: List[str] = []
            missing_obligations: List[str] = []
            owner_hashes: List[str] = []

            for ob in obligations:
                surf_id = f"surface.{ob['obligation_id']}"
                claim_id = f"claim.{ob['obligation_id']}"
                exp_file = stg_dir / ob["expected_file"]
                file_exists = exp_file.is_file() and exp_file.stat().st_size >= 20

                if ob["kind"] == "route":
                    rid = ob["route_id"]
                    in_code = (rid in data_txt) and (rid in pages_txt or rid in nav_visited)
                    is_satisfied = bool(file_exists and (in_code or rid in nav_visited))
                else:
                    is_satisfied = file_exists

                surfaces.append({
                    "surface_id": surf_id,
                    "family": ob["family"],
                    "artifact_id": "artifact.reverse_ir",
                    "occurrence_id": None,
                    "location": ob["location"],
                    "authority": "observed",
                    "dependency_surface_ids": [],
                    "evidence_ids": [ev_id_ref],
                })
                claims.append({
                    "claim_id": claim_id,
                    "title": ob["title"],
                    "kind": ob["kind"],
                    "surface_ids": [surf_id],
                    "required_dimensions": ["structure"],
                    "required_authority": "shipped-artifact",
                })
                if is_satisfied:
                    f_sha = hashlib.sha256(exp_file.read_bytes()).hexdigest()
                    owner_hashes.append(f_sha)
                    satisfied_ids.append(ob["obligation_id"])
                    owners.append({
                        "surface_id": surf_id,
                        "ownership": {
                            "disposition": "implemented",
                            "owner_path": ob["expected_file"],
                            "owner_export": ob["route_id"] or None,
                            "owner_sha256": f_sha,
                            "path_state": "present",
                            "package_state": "distributed",
                            "authority_route": "none",
                        },
                    })
                else:
                    missing_obligations.append(ob["obligation_id"])

            norm_sha = rea_canonical_digest({"normalizer": "rafael-staging-verifier-v1"})
            all_claim_ids = [c["claim_id"] for c in claims]
            verifier_contract_base = {
                "verifier_id": "verifier.staging_modular",
                "claim_ids": all_claim_ids,
                "dimensions": ["structure"],
                "authority": "shipped-artifact",
                "max_age_ms": 3600000,
                "minimum_repeats": 1,
                "normalization_sha256": norm_sha,
                "normalization_removes_dimensions": False,
            }
            contract_sha = rea_canonical_digest(verifier_contract_base)
            verifier_contract = {**verifier_contract_base, "contract_sha256": contract_sha}

            observed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            verifier_results: List[Dict[str, Any]] = []
            if satisfied_ids:
                verifier_results.append({
                    "verifier_id": "verifier.staging_modular",
                    "contract_sha256": contract_sha,
                    "observed_at": observed_at,
                    "status": "pass",
                    "covered_claim_ids": [f"claim.{oid}" for oid in satisfied_ids],
                    "covered_dimensions": ["structure"],
                    "artifact_sha256s": [art_sha],
                    "owner_sha256s": sorted(set(owner_hashes)),
                    "normalization_sha256": norm_sha,
                    "repeats": 1,
                    "evidence_ids": [ev_id_ref],
                })
            if missing_obligations:
                verifier_results.append({
                    "verifier_id": "verifier.staging_modular",
                    "contract_sha256": contract_sha,
                    "observed_at": observed_at,
                    "status": "fail",
                    "covered_claim_ids": [f"claim.{oid}" for oid in missing_obligations],
                    "covered_dimensions": ["structure"],
                    "artifact_sha256s": [art_sha],
                    "owner_sha256s": [],
                    "normalization_sha256": norm_sha,
                    "repeats": 1,
                    "evidence_ids": [ev_id_ref],
                })

            qa_ok = True if qa_report is None else bool(qa_report.get("passed"))
            build_proof_status = "pass" if (qa_ok and len(missing_obligations) == 0) else "fail"
            pkg_proof_status = "pass" if all((stg_dir / ob["expected_file"]).is_file() for ob in obligations if ob["kind"] == "module") else "fail"

            coverage_payload = {
                "evidence_bundle": compact_bundle,
                "artifacts": [
                    {
                        "artifact_id": "artifact.reverse_ir",
                        "artifact_sha256": art_sha,
                        "version": "1.0.0",
                        "environment_sha256": env_sha,
                        "evidence_ids": [ev_id_ref],
                    }
                ],
                "surfaces": surfaces,
                "owners": owners,
                "claims": claims,
                "verifier_contracts": [verifier_contract],
                "verifier_results": verifier_results,
                "residual_unknown_ids": [],
                "contradictions": [],
                "package_proofs": [
                    {
                        "proof_id": "proof.build",
                        "kind": "build",
                        "status": build_proof_status,
                        "artifact_sha256s": [art_sha],
                        "evidence_ids": [ev_id_ref],
                    },
                    {
                        "proof_id": "proof.package_contents",
                        "kind": "package-contents",
                        "status": pkg_proof_status,
                        "artifact_sha256s": [art_sha],
                        "evidence_ids": [ev_id_ref],
                    },
                ],
                "boundaries": [
                    {
                        "boundary_id": "staging.reconstruction",
                        "title": f"Staging reconstruction boundary for {slug}",
                        "required_surface_ids": [s["surface_id"] for s in surfaces],
                        "required_claim_ids": all_claim_ids,
                        "required_package_proof_kinds": ["build", "package-contents"],
                        "allowed_dispositions": [],
                        "allowed_unknown_ids": [],
                    }
                ],
            }

            # 4. Executa evaluate_reconstruction_coverage via REA MCP
            cov_call = self.call_tool(
                "evaluate_reconstruction_coverage",
                {"coverage": coverage_payload, "boundary_id": "staging.reconstruction"},
                timeout=timeout,
            )
            calls_audit.append({k: cov_call.get(k) for k in ("tool_name", "pid", "reused_session", "duration_ms", "status", "error")})

            # 5. Executa verify_reconstruction via REA MCP na mesma sessão
            ver_call = self.call_tool(
                "verify_reconstruction",
                {
                    "specification": {
                        "name": f"staging-verification-{slug}",
                        "claims": [
                            {
                                "claim_id": "claim_reverse_ir_immutability",
                                "title": "ReverseIR immutability structural artifact verification",
                                "kind": "structural-artifact",
                                "dimension": "overall",
                                "comparison_evidence_id": cmp_ev_id,
                            }
                        ],
                    }
                },
                timeout=timeout,
            )
            calls_audit.append({k: ver_call.get(k) for k in ("tool_name", "pid", "reused_session", "duration_ms", "status", "error")})

        total_ob = max(1, len(obligations))
        coverage_score = round(len(satisfied_ids) / total_ob, 4)

        cov_data = cov_call.get("data") if isinstance(cov_call.get("data"), dict) else {}
        ver_data = ver_call.get("data") if isinstance(ver_call.get("data"), dict) else {}
        ver_norm = ver_data.get("normalized_result") if isinstance(ver_data.get("normalized_result"), dict) else ver_data
        ver_claims = ((ver_norm.get("claims") or {}).get("items") or []) if isinstance(ver_norm, dict) else []
        ver_observed_unchanged = all(
            isinstance(c, dict) and c.get("observed_status") == "unchanged"
            for c in ver_claims
        ) if ver_claims else False

        rea_cov_status = str(cov_data.get("status") or "unknown")
        rea_ver_status = str(ver_norm.get("status") or "unknown")
        verify_ok = bool(ver_call["ok"] and rea_ver_status != "fail" and (rea_ver_status == "pass" or ver_observed_unchanged))

        gate_passed = bool(
            cov_call["ok"]
            and verify_ok
            and coverage_score >= threshold
            and (threshold < 1.0 or rea_cov_status == "ready")
        )
        gate_reason = None
        if not gate_passed:
            reasons_list: List[str] = []
            if not cov_call["ok"]:
                reasons_list.append(f"evaluate_reconstruction_coverage_error:{cov_call.get('error')}")
            if not verify_ok:
                reasons_list.append(f"verify_reconstruction_status:{rea_ver_status}")
            if coverage_score < threshold:
                reasons_list.append(f"coverage_score_below_threshold:{coverage_score}<{threshold}")
            elif threshold >= 1.0 and rea_cov_status != "ready":
                reasons_list.append(f"rea_coverage_status_not_ready:{rea_cov_status}")
            gate_reason = "; ".join(reasons_list) or "coverage_gate_failed"

        report = {
            "schema_version": "1.0.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "slug": slug,
            "boundary_id": "staging.reconstruction",
            "coverage_score": coverage_score,
            "threshold": threshold,
            "passed": gate_passed,
            "status": "PASS" if gate_passed else "FAIL",
            "gate_reason": gate_reason,
            "total_obligations": len(obligations),
            "satisfied_obligations_count": len(satisfied_ids),
            "satisfied_obligations": satisfied_ids,
            "missing_obligations": missing_obligations,
            "rea_coverage_status": rea_cov_status,
            "rea_coverage_result": cov_data,
            "verification_result": ver_norm,
            "verification_evidence_id": ver_data.get("evidence_id"),
            "comparison_evidence_id": cmp_ev_id,
            "mcp_session": {
                "pid": ver_call.get("pid") or cov_call.get("pid"),
                "reused_session": bool(cov_call.get("reused_session") and ver_call.get("reused_session")),
                "calls": calls_audit,
            },
        }
        if out_coverage_path:
            out_p = Path(out_coverage_path)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            report["saved_path"] = str(out_p)
        return report
