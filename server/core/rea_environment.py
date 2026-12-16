"""
Fonte única de verdade para descoberta, validação leve e montagem de ambiente
allowlisted do REA CLI, JDK 25, Ghidra 12.2 e JADX 0.8.0 (paridade Python + Node).

Regras:
  - Diferencia sempre `detected`, `installed`, `usable` e `version`.
  - Nunca injeta variáveis inexistentes no ambiente de subprocessos.
  - Usa allowlist estrita de variáveis (nunca propaga API keys/tokens/.env para subprocessos REA).
  - Verificações leves e seguras (sem iniciar descompilações ou tarefas pesadas).
  - Todo subprocesso usa timeout, captura de exit_code e cleanup em `try/finally`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Allowlist estrita de variáveis de ambiente seguras para subprocessos REA/Node/Java
ALLOWED_SUBPROCESS_ENV_KEYS: Tuple[str, ...] = (
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "HOMEDRIVE",
    "HOMEPATH",
    "HOME",
    "APPDATA",
    "LOCALAPPDATA",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "COMMONPROGRAMFILES",
    "PROCESSOR_ARCHITECTURE",
    "NUMBER_OF_PROCESSORS",
    "OS",
    "LANG",
    "LC_ALL",
    "NODE_OPTIONS",
    "PYTHONIOENCODING",
    "PYTHONUTF8",
    "JAVA_HOME",
    "GHIDRA_INSTALL_DIR",
    "REA_JADX_MCP_JAR",
    "REA_APKTOOL_COMMAND",
)


def _parse_semver(ver: Optional[str]) -> Tuple[int, int, int]:
    if not ver:
        return (0, 0, 0)
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", str(ver))
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))


def _read_windows_user_env(var_name: str) -> Optional[str]:
    if os.name != "nt":
        return None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
            val, _ = winreg.QueryValueEx(key, var_name)
            cleaned = str(val or "").strip()
            return cleaned or None
    except Exception:
        return None


def _run_lightweight_probe(cmd: List[str], env: Optional[Dict[str, str]] = None, timeout: float = 5.0) -> Tuple[int, str, str, bool]:
    proc: Optional[subprocess.Popen] = None
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        out, err = proc.communicate(timeout=timeout)
        return int(proc.returncode or 0), (out or "").strip(), (err or "").strip(), False
    except subprocess.TimeoutExpired:
        return -1, "", f"timeout_after_{timeout}s", True
    except Exception as exc:
        return -1, "", str(exc), False
    finally:
        if proc is not None and proc.poll() is None:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=3)
                proc.kill()
            except Exception:
                pass


def _resolve_java(base_env: Dict[str, str], allow_fallback_scan: bool = True) -> Dict[str, Any]:
    candidates: List[Tuple[str, str]] = []
    env_jh = (base_env.get("JAVA_HOME") or "").strip()
    if env_jh:
        candidates.append(("process_env", env_jh))
    if allow_fallback_scan:
        reg_jh = _read_windows_user_env("JAVA_HOME")
        if reg_jh and reg_jh != env_jh:
            candidates.append(("windows_registry", reg_jh))
        jdk25_root = Path.home() / "tools" / "jdk-25"
        if jdk25_root.is_dir():
            for entry in sorted(jdk25_root.iterdir()):
                if entry.is_dir() and (entry / "bin" / ("javac.exe" if os.name == "nt" else "javac")).is_file():
                    candidates.append(("default_tools_dir", str(entry)))
                    break

    detected_path: Optional[str] = candidates[0][1] if candidates else None
    detected_source: str = candidates[0][0] if candidates else "none"

    best_usable: Optional[Dict[str, Any]] = None
    best_installed: Optional[Dict[str, Any]] = None

    java_exe_name = "java.exe" if os.name == "nt" else "java"
    javac_exe_name = "javac.exe" if os.name == "nt" else "javac"

    for src, cand_home in candidates:
        p_home = Path(cand_home)
        java_bin = p_home / "bin" / java_exe_name
        javac_bin = p_home / "bin" / javac_exe_name
        installed = p_home.is_dir() and java_bin.is_file()
        has_jdk = installed and javac_bin.is_file()
        version: Optional[str] = None
        major = 0
        executable_ok = False
        reason: Optional[str] = None

        if installed:
            rc, out, err, timed_out = _run_lightweight_probe([str(java_bin), "-version"], timeout=5.0)
            combined = f"{out}\n{err}".strip()
            if rc == 0 and not timed_out:
                executable_ok = True
                m_ver = re.search(r'version\s+"([^"]+)"', combined)
                if m_ver:
                    version = m_ver.group(1).strip()
                    m_maj = re.match(r"(\d+)", version)
                    major = int(m_maj.group(1)) if m_maj else 0
            else:
                reason = "java_probe_timeout" if timed_out else f"java_probe_failed_rc_{rc}"
        else:
            reason = "java_home_path_not_found"

        compatible_25 = bool(executable_ok and has_jdk and major >= 25)
        usable = bool(executable_ok and has_jdk)
        if installed and not has_jdk:
            reason = "jre_only_missing_javac"
        elif usable and not compatible_25:
            reason = f"jdk_version_{version or 'unknown'}_below_25"

        rec = {
            "env_var": "JAVA_HOME",
            "detected": True,
            "installed": installed,
            "usable": usable,
            "compatible_jdk_25": compatible_25,
            "has_jdk_compiler": has_jdk,
            "version": version,
            "major_version": major,
            "path": str(java_bin) if installed else None,
            "java_home": str(p_home) if installed else cand_home,
            "source": src,
            "reason": None if compatible_25 else reason,
        }
        if compatible_25:
            return rec
        if usable and best_usable is None:
            best_usable = rec
        if installed and best_installed is None:
            best_installed = rec

    if best_usable is not None:
        return best_usable
    if best_installed is not None:
        return best_installed

    # Fallback para java no PATH apenas como diagnóstico (nunca injeta JAVA_HOME inexistente)
    path_java = shutil.which("java", path=base_env.get("PATH"))
    if path_java:
        rc, out, err, timed_out = _run_lightweight_probe([path_java, "-version"], timeout=5.0)
        combined = f"{out}\n{err}".strip()
        version = None
        major = 0
        if rc == 0 and not timed_out:
            m_ver = re.search(r'version\s+"([^"]+)"', combined)
            if m_ver:
                version = m_ver.group(1).strip()
                m_maj = re.match(r"(\d+)", version)
                major = int(m_maj.group(1)) if m_maj else 0
        javac_path = shutil.which("javac", path=base_env.get("PATH"))
        has_jdk = bool(javac_path)
        return {
            "env_var": "JAVA_HOME",
            "detected": bool(detected_path or path_java),
            "installed": True,
            "usable": bool(rc == 0 and has_jdk),
            "compatible_jdk_25": bool(rc == 0 and has_jdk and major >= 25),
            "has_jdk_compiler": has_jdk,
            "version": version,
            "major_version": major,
            "path": path_java,
            "java_home": None,
            "source": "path" if not detected_path else detected_source,
            "reason": "java_home_unset_or_missing_jdk25",
        }

    return {
        "env_var": "JAVA_HOME",
        "detected": bool(detected_path),
        "installed": False,
        "usable": False,
        "compatible_jdk_25": False,
        "has_jdk_compiler": False,
        "version": None,
        "major_version": 0,
        "path": None,
        "java_home": detected_path,
        "source": detected_source,
        "reason": "java_not_found",
    }


def _resolve_ghidra(base_env: Dict[str, str], java_info: Dict[str, Any], allow_fallback_scan: bool = True) -> Dict[str, Any]:
    candidates: List[Tuple[str, str]] = []
    env_gd = (base_env.get("GHIDRA_INSTALL_DIR") or "").strip()
    if env_gd:
        candidates.append(("process_env", env_gd))
    if allow_fallback_scan:
        reg_gd = _read_windows_user_env("GHIDRA_INSTALL_DIR")
        if reg_gd and reg_gd != env_gd:
            candidates.append(("windows_registry", reg_gd))
        gh_parent = Path.home() / "tools" / "ghidra"
        if gh_parent.is_dir():
            for entry in sorted(gh_parent.iterdir(), reverse=True):
                if entry.is_dir() and (entry / "Ghidra" / "application.properties").is_file():
                    candidates.append(("default_tools_dir", str(entry)))
                    break

    if not candidates:
        return {
            "env_var": "GHIDRA_INSTALL_DIR",
            "detected": False,
            "installed": False,
            "usable": False,
            "version": None,
            "install_dir": None,
            "headless_path": None,
            "required_version": "12.2",
            "supported_formats": [".exe", ".dll", ".sys"],
            "source": "none",
            "reason": "ghidra_install_dir_not_configured",
        }

    for src, raw_dir in candidates:
        p_dir = Path(raw_dir)
        props = p_dir / "Ghidra" / "application.properties"
        headless = p_dir / "support" / ("analyzeHeadless.bat" if os.name == "nt" else "analyzeHeadless")
        decompiler = (
            p_dir / "Ghidra" / "Features" / "Decompiler" / "os" / "win_x86_64" / "decompile.exe"
            if os.name == "nt"
            else p_dir / "Ghidra" / "Features" / "Decompiler"
        )
        installed = p_dir.is_dir() and props.is_file() and headless.is_file()
        version: Optional[str] = None
        if props.is_file():
            try:
                txt = props.read_text(encoding="utf-8", errors="ignore")
                m = re.search(r"^\s*application\.version\s*=\s*(.+?)\s*$", txt, re.MULTILINE)
                if m:
                    version = m.group(1).strip()
            except Exception:
                version = None

        ver_ok = _parse_semver(version) >= (12, 2, 0)
        jdk25_ok = bool(java_info.get("compatible_jdk_25"))
        decomp_ok = decompiler.exists()
        usable = bool(installed and ver_ok and jdk25_ok and decomp_ok)

        reason: Optional[str] = None
        if not installed:
            reason = "ghidra_dir_or_headless_missing"
        elif not ver_ok:
            reason = f"ghidra_version_{version or 'unknown'}_incompatible_requires_12_2"
        elif not decomp_ok:
            reason = "ghidra_native_decompiler_missing"
        elif not jdk25_ok:
            reason = f"jdk25_required_for_ghidra_12_2 ({java_info.get('reason') or java_info.get('version') or 'missing'})"

        if installed or src == candidates[-1][0]:
            return {
                "env_var": "GHIDRA_INSTALL_DIR",
                "detected": True,
                "installed": installed,
                "usable": usable,
                "version": version,
                "install_dir": str(p_dir) if installed else raw_dir,
                "headless_path": str(headless) if headless.is_file() else None,
                "required_version": "12.2",
                "supported_formats": [".exe", ".dll", ".sys"],
                "source": src,
                "reason": reason,
            }

    return {
        "env_var": "GHIDRA_INSTALL_DIR",
        "detected": False,
        "installed": False,
        "usable": False,
        "version": None,
        "install_dir": None,
        "headless_path": None,
        "required_version": "12.2",
        "supported_formats": [".exe", ".dll", ".sys"],
        "source": "none",
        "reason": "ghidra_not_found",
    }


def _resolve_jadx(base_env: Dict[str, str], java_info: Dict[str, Any], allow_fallback_scan: bool = True) -> Dict[str, Any]:
    candidates: List[Tuple[str, str]] = []
    env_jar = (base_env.get("REA_JADX_MCP_JAR") or "").strip()
    if env_jar:
        candidates.append(("process_env", env_jar))
    if allow_fallback_scan:
        reg_jar = _read_windows_user_env("REA_JADX_MCP_JAR")
        if reg_jar and reg_jar != env_jar:
            candidates.append(("windows_registry", reg_jar))
        jadx_dir = Path.home() / "tools" / "jadx"
        if jadx_dir.is_dir():
            for entry in sorted(jadx_dir.glob("jadx-headless-mcp-*.jar"), reverse=True):
                candidates.append(("default_tools_dir", str(entry)))
                break

    if not candidates:
        return {
            "env_var": "REA_JADX_MCP_JAR",
            "detected": False,
            "installed": False,
            "usable": False,
            "version": None,
            "jar_path": None,
            "required_version": "0.8.0",
            "supported_formats": [".apk"],
            "source": "none",
            "reason": "rea_jadx_mcp_jar_not_configured",
        }

    for src, raw_jar in candidates:
        p_jar = Path(raw_jar)
        installed = p_jar.is_file() and p_jar.stat().st_size > 0
        valid_jar = False
        version: Optional[str] = None
        if installed:
            m_name = re.search(r"(\d+\.\d+\.\d+)", p_jar.name)
            if m_name:
                version = m_name.group(1)
            try:
                if zipfile.is_zipfile(p_jar):
                    with zipfile.ZipFile(p_jar, "r") as zf:
                        names = zf.namelist()
                        valid_jar = "META-INF/MANIFEST.MF" in names
                        if valid_jar and not version:
                            mf = zf.read("META-INF/MANIFEST.MF").decode("utf-8", errors="ignore")
                            m_v = re.search(r"Implementation-Version:\s*([0-9]+\.[0-9]+\.[0-9]+)", mf)
                            if m_v:
                                version = m_v.group(1)
            except Exception:
                valid_jar = False

        ver_ok = _parse_semver(version) >= (0, 8, 0)
        java_ok = bool(java_info.get("usable"))
        usable = bool(installed and valid_jar and ver_ok and java_ok)

        reason: Optional[str] = None
        if not installed:
            reason = "jadx_jar_not_found"
        elif not valid_jar:
            reason = "jadx_jar_invalid_or_corrupt"
        elif not ver_ok:
            reason = f"jadx_version_{version or 'unknown'}_incompatible_requires_0_8_0"
        elif not java_ok:
            reason = f"jdk_required_for_jadx ({java_info.get('reason') or 'missing'})"

        if installed or src == candidates[-1][0]:
            return {
                "env_var": "REA_JADX_MCP_JAR",
                "detected": True,
                "installed": installed,
                "usable": usable,
                "version": version,
                "jar_path": str(p_jar) if installed else raw_jar,
                "required_version": "0.8.0",
                "supported_formats": [".apk"],
                "source": src,
                "reason": reason,
            }

    return {
        "env_var": "REA_JADX_MCP_JAR",
        "detected": False,
        "installed": False,
        "usable": False,
        "version": None,
        "jar_path": None,
        "required_version": "0.8.0",
        "supported_formats": [".apk"],
        "source": "none",
        "reason": "jadx_not_found",
    }


def _read_json_version(pkg_path: Path) -> Optional[str]:
    if not pkg_path.is_file():
        return None
    try:
        data = json.loads(pkg_path.read_text(encoding="utf-8", errors="ignore"))
        ver = data.get("version")
        return str(ver).strip() if ver else None
    except Exception:
        return None


def resolve_rea_installation(project_root: Optional[Path] = None) -> Dict[str, Any]:
    """
    Resolve de forma determinística a instalação efetiva do `rea-agents` CLI,
    comparando versão declarada (package.json), lockfile (package-lock.json),
    local (node_modules/rea-agents), global (npm) e legado (server/rea).
    Prioridade: local_node_modules -> global_npm -> local_server_rea -> path_shim.
    """
    root = Path(project_root or PROJECT_ROOT).resolve()
    node_exe = shutil.which("node") or (r"C:\Program Files\nodejs\node.exe" if os.name == "nt" else "/usr/bin/node")

    declared_spec: Optional[str] = None
    root_pkg = root / "package.json"
    if root_pkg.is_file():
        try:
            deps = json.loads(root_pkg.read_text(encoding="utf-8", errors="ignore")).get("dependencies") or {}
            if isinstance(deps.get("rea-agents"), str):
                declared_spec = deps["rea-agents"].strip()
        except Exception:
            declared_spec = None

    lockfile_ver: Optional[str] = None
    root_lock = root / "package-lock.json"
    if root_lock.is_file():
        try:
            ldata = json.loads(root_lock.read_text(encoding="utf-8", errors="ignore"))
            pkgs = ldata.get("packages") or {}
            entry = pkgs.get("node_modules/rea-agents") or {}
            if entry.get("version"):
                lockfile_ver = str(entry["version"]).strip()
        except Exception:
            lockfile_ver = None

    local_pkg_root = root / "node_modules" / "rea-agents"
    global_pkg_root = Path.home() / "AppData" / "Roaming" / "npm" / "node_modules" / "rea-agents"
    legacy_pkg_root = root / "server" / "rea"

    local_ver = _read_json_version(local_pkg_root / "package.json")
    global_ver = _read_json_version(global_pkg_root / "package.json")
    legacy_ver = _read_json_version(legacy_pkg_root / "package.json")

    # Se global_npm e local_node_modules estiverem ambos na mesma versão (ex.: 7.0.0),
    # prioriza global_npm para manter paridade exata com os registros MCP dos clientes sem causar config_drift.
    if global_ver and local_ver and _parse_semver(global_ver) >= _parse_semver(local_ver):
        candidates = [
            ("global_npm", global_pkg_root),
            ("local_node_modules", local_pkg_root),
            ("local_server_rea", legacy_pkg_root),
        ]
    else:
        candidates = [
            ("local_node_modules", local_pkg_root),
            ("global_npm", global_pkg_root),
            ("local_server_rea", legacy_pkg_root),
        ]

    effective: Dict[str, Any] = {
        "installed": False,
        "detected": False,
        "usable": False,
        "origin": "none",
        "version": "unknown",
        "command": ["npx", "-y", "rea-agents@latest"],
        "script_path": None,
        "package_root": None,
    }

    if node_exe and os.path.exists(node_exe):
        for origin, pkg_root in candidates:
            mjs = pkg_root / "scripts" / "rea.mjs"
            dist_cli = pkg_root / "dist" / "cli-runtime" / "cli.js"
            if mjs.is_file() and dist_cli.is_file():
                ver = _read_json_version(pkg_root / "package.json") or "unknown"
                effective = {
                    "installed": True,
                    "detected": True,
                    "usable": True,
                    "origin": origin,
                    "version": ver,
                    "command": [node_exe, str(mjs)],
                    "script_path": str(mjs),
                    "package_root": str(pkg_root),
                }
                break

    if not effective["installed"]:
        rea_cmd = shutil.which("rea") or str(Path.home() / "AppData" / "Roaming" / "npm" / "rea.cmd")
        if rea_cmd and os.path.exists(rea_cmd):
            effective = {
                "installed": True,
                "detected": True,
                "usable": True,
                "origin": "path_shim",
                "version": global_ver or "unknown",
                "command": [rea_cmd],
                "script_path": rea_cmd,
                "package_root": str(Path(rea_cmd).parent),
            }

    declared_clean = re.sub(r"^[\^~>=<=\s]+", "", declared_spec or "") or None
    eff_ver = effective.get("version")
    versions_aligned = bool(
        effective.get("usable")
        and eff_ver
        and eff_ver != "unknown"
        and (declared_clean is None or declared_clean == eff_ver)
        and (lockfile_ver is None or lockfile_ver == eff_ver)
        and (local_ver is None or local_ver == eff_ver)
        and (global_ver is None or global_ver == eff_ver)
    )

    effective.update(
        {
            "declared_spec": declared_spec,
            "declared_version": declared_clean,
            "lockfile_version": lockfile_ver,
            "local_version": local_ver,
            "global_version": global_ver,
            "legacy_vendored_server_rea_version": legacy_ver,
            "aligned": versions_aligned,
        }
    )
    return effective


def discover_rea_environment(
    *,
    env_override: Optional[Dict[str, str]] = None,
    allow_fallback_scan: bool = True,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Executa descoberta + validação leve completa do ambiente REA (CLI, JDK, Ghidra, JADX)
    e constrói `subprocess_env` estritamente allowlisted sem injetar caminhos inexistentes.
    """
    base_env = dict(os.environ if env_override is None else env_override)

    java_info = _resolve_java(base_env, allow_fallback_scan=allow_fallback_scan)
    ghidra_info = _resolve_ghidra(base_env, java_info, allow_fallback_scan=allow_fallback_scan)
    jadx_info = _resolve_jadx(base_env, java_info, allow_fallback_scan=allow_fallback_scan)
    rea_info = resolve_rea_installation(project_root=project_root)

    # Monta ambiente allowlisted para subprocessos (zero segredos / zero .env keys)
    safe_env: Dict[str, str] = {}
    for k in ALLOWED_SUBPROCESS_ENV_KEYS:
        if k in ("JAVA_HOME", "GHIDRA_INSTALL_DIR", "REA_JADX_MCP_JAR"):
            continue
        val = base_env.get(k)
        if val is not None and str(val) != "":
            safe_env[k] = str(val)

    # Só injeta variáveis de motor quando o caminho realmente existe e foi validado
    path_parts: List[str] = []
    if java_info.get("installed") and java_info.get("java_home") and os.path.isdir(str(java_info["java_home"])):
        safe_env["JAVA_HOME"] = str(java_info["java_home"])
        jbin = os.path.join(safe_env["JAVA_HOME"], "bin")
        if os.path.isdir(jbin):
            path_parts.append(jbin)

    if ghidra_info.get("installed") and ghidra_info.get("install_dir") and os.path.isdir(str(ghidra_info["install_dir"])):
        safe_env["GHIDRA_INSTALL_DIR"] = str(ghidra_info["install_dir"])

    if jadx_info.get("installed") and jadx_info.get("jar_path") and os.path.isfile(str(jadx_info["jar_path"])):
        safe_env["REA_JADX_MCP_JAR"] = str(jadx_info["jar_path"])

    npm_global = str(Path.home() / "AppData" / "Roaming" / "npm")
    if os.path.isdir(npm_global):
        path_parts.append(npm_global)

    existing_path = safe_env.get("PATH", "")
    sep = ";" if os.name == "nt" else ":"
    merged_path = sep.join([p for p in path_parts if p and p not in existing_path] + ([existing_path] if existing_path else []))
    if merged_path:
        safe_env["PATH"] = merged_path

    safe_env.setdefault("PYTHONIOENCODING", "utf-8")
    safe_env.setdefault("PYTHONUTF8", "1")

    return {
        "contract_version": "1.0.0",
        "rea": rea_info,
        "jdk": java_info,
        "ghidra": ghidra_info,
        "jadx": jadx_info,
        "allowlisted_env_keys": sorted(safe_env.keys()),
        "subprocess_env": safe_env,
    }


def main() -> int:
    include_env = "--include-env" in sys.argv
    info = discover_rea_environment()
    if not include_env:
        # Retorna apenas metadados seguros + lista de variáveis injetadas (com caminhos locais, sem segredos)
        injected = {
            k: info["subprocess_env"][k]
            for k in ("JAVA_HOME", "GHIDRA_INSTALL_DIR", "REA_JADX_MCP_JAR")
            if k in info["subprocess_env"]
        }
        payload = {
            "contract_version": info["contract_version"],
            "rea": info["rea"],
            "jdk": info["jdk"],
            "ghidra": info["ghidra"],
            "jadx": info["jadx"],
            "allowlisted_env_keys": info["allowlisted_env_keys"],
            "injected_tool_env": injected,
        }
    else:
        payload = info
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
