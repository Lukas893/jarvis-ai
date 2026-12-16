"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // TRANSACTIONAL STAGING & REAL PLAYWRIGHT BEHAVIORAL QA GATE (FASE 6 & 7)
═══════════════════════════════════════════════════════════════════════════════════════════
Garante:
  1. Isolamento transacional em `vault/outputs/apps/.tmp_<slug>_<timestamp>/` — nenhuma
     geração escreve diretamente no destino final `vault/outputs/apps/<slug>/`.
  2. Servidor HTTP local efêmero servindo o diretório `.tmp_*` para validação real no navegador.
  3. Quality Gate comportamental REAL no Playwright (zero mocks / zero simulações) cobrindo
     os 7 grupos obrigatórios:
       (1) Console e Rede Limpos (`pageerror == 0`, `console.error == 0`, HTTP >= 400 == 0,
           e confirmação de carregamento HTTP 200 de todos os módulos CSS/JS)
       (2) Imagens e Conteúdo (`naturalWidth > 0` em todas as `<img>` visíveis, seções não vazias)
       (3) Navegação Real (cliques reais em todas as abas/rotas e renderização efetiva)
       (4) Busca Funcional (digitação real filtrando catálogo)
       (5) Favoritos / Fila / Persistência após `page.reload()`
       (6) Player Reproduzível (quando aplicável, `<audio>` carrega e reproduz mídia real)
       (7) Responsividade Desktop `1440x900` e Mobile `390x844` sem overflow horizontal
  4. Promoção transacional segura no Windows preservando qualquer versão funcional anterior
     caso o QA falhe após no máximo 1 rodada de correção direcionada.
"""
from __future__ import annotations

import csv
import functools
import hashlib
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
REPLICA_IMGDIFF_SCRIPT = _PROJECT_ROOT / "server" / "design_skills" / "replica-skill" / "replica-diff" / "imgdiff.py"
REPLICA_PARITY_SCRIPT = _PROJECT_ROOT / "server" / "design_skills" / "replica-skill" / "replica-diff" / "parity.py"
REPLICA_CONTRAST_SCRIPT = _PROJECT_ROOT / "server" / "design_skills" / "replica-skill" / "replica-design" / "contrast.py"


REQUIRED_MODULAR_FILES: Tuple[str, ...] = (
    "index.html",
    "styles/tokens.css",
    "styles/app.css",
    "src/data.js",
    "src/store.js",
    "src/components.js",
    "src/pages.js",
    "src/main.js",
)


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".webmanifest": "application/manifest+json; charset=utf-8",
        ".svg": "image/svg+xml",
        ".wav": "audio/wav",
        ".png": "image/png",
        ".ico": "image/x-icon",
    }

    def log_message(self, format: str, *args: Any) -> None:
        return


class _ThreadedStagingServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 64


class _LocalStaticStagingServer:
    """Serve um diretório de staging em 127.0.0.1:<porta_livre> (multi-thread) durante o QA do Playwright."""

    def __init__(self, directory: Path):
        self.directory = Path(directory).resolve()
        self.httpd: Optional[socketserver.ThreadingTCPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.port: int = 0

    def __enter__(self) -> str:
        handler = functools.partial(_QuietHandler, directory=str(self.directory))
        self.httpd = _ThreadedStagingServer(("127.0.0.1", 0), handler)
        self.port = int(self.httpd.server_address[1])
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return f"http://127.0.0.1:{self.port}/"

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if self.httpd is not None:
            try:
                self.httpd.shutdown()
                self.httpd.server_close()
            except Exception:
                pass
        if self.thread is not None:
            self.thread.join(timeout=2.0)


class TransactionalStagingManager:
    """Gerencia criação de `.tmp_<slug>_<timestamp>/` e promoção transacional segura no Windows."""

    def __init__(self, apps_root: Path):
        self.apps_root = Path(apps_root).resolve()
        self.apps_root.mkdir(parents=True, exist_ok=True)

    def create_staging_dir(self, slug: str) -> Path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:19]
        staging_dir = self.apps_root / f".tmp_{slug}_{ts}"
        staging_dir.mkdir(parents=True, exist_ok=True)
        (staging_dir / "styles").mkdir(exist_ok=True)
        (staging_dir / "src").mkdir(exist_ok=True)
        return staging_dir

    @staticmethod
    def verify_modular_structure(app_dir: Path) -> Dict[str, Any]:
        missing: List[str] = []
        empty: List[str] = []
        files_inventory: List[Dict[str, Any]] = []
        for rel in REQUIRED_MODULAR_FILES:
            p = app_dir / rel
            if not p.exists() or not p.is_file():
                missing.append(rel)
            else:
                raw = p.read_text(encoding="utf-8", errors="ignore")
                size_b = p.stat().st_size
                lines = len(raw.splitlines())
                if size_b < 20 or lines < 2:
                    empty.append(rel)
                files_inventory.append({"path": rel, "bytes": size_b, "lines": lines})

        # Verifica que index.html importa os módulos reais em vez de ser monolítico
        imports_ok = False
        index_p = app_dir / "index.html"
        if index_p.exists():
            idx_txt = index_p.read_text(encoding="utf-8", errors="ignore")
            imports_ok = (
                "styles/tokens.css" in idx_txt
                and "styles/app.css" in idx_txt
                and "src/main.js" in idx_txt
            )

        return {
            "valid": (len(missing) == 0 and len(empty) == 0 and imports_ok),
            "missing": missing,
            "empty": empty,
            "imports_ok": imports_ok,
            "files": files_inventory,
        }

    def promote_staging_to_final(
        self,
        staging_dir: Path,
        slug: str,
        qa_report: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Promove `.tmp_<slug>_<ts>/` para `vault/outputs/apps/<slug>/` SOMENTE após aprovação
        integral no QA comportamental + validação modular. Preserva versão anterior em falha.
        """
        final_dir = self.apps_root / slug
        had_previous = final_dir.exists()
        struct_check = self.verify_modular_structure(staging_dir)

        if not qa_report.get("passed") or not struct_check["valid"]:
            failure_payload = {
                "promoted": False,
                "blocked": True,
                "slug": slug,
                "staging_dir": str(staging_dir),
                "previous_version_preserved": had_previous,
                "modular_structure": struct_check,
                "qa_report": qa_report,
                "timestamp": datetime.now().isoformat(),
            }
            (staging_dir / "QA_FAILURE_REPORT.json").write_text(
                json.dumps(failure_payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return failure_payload

        backup_prev: Optional[Path] = None
        try:
            if final_dir.exists():
                backup_prev = self.apps_root / f".prev_{slug}_{int(time.time() * 1000)}"
                shutil.move(str(final_dir), str(backup_prev))

            shutil.move(str(staging_dir), str(final_dir))

            # Confirma integridade no destino promovido
            post_check = self.verify_modular_structure(final_dir)
            if not post_check["valid"]:
                raise RuntimeError(f"Integridade modular falhou após promoção: {post_check}")

            if backup_prev and backup_prev.exists():
                shutil.rmtree(backup_prev, ignore_errors=True)

            return {
                "promoted": True,
                "blocked": False,
                "slug": slug,
                "final_dir": str(final_dir),
                "previous_version_replaced": had_previous,
                "modular_structure": post_check,
                "timestamp": datetime.now().isoformat(),
            }
        except Exception as exc:
            # Rollback determinístico para preservar a versão funcional anterior
            if backup_prev and backup_prev.exists():
                if final_dir.exists():
                    shutil.rmtree(final_dir, ignore_errors=True)
                try:
                    shutil.move(str(backup_prev), str(final_dir))
                except Exception:
                    pass
            return {
                "promoted": False,
                "blocked": True,
                "slug": slug,
                "error": str(exc),
                "previous_version_preserved": final_dir.exists(),
                "timestamp": datetime.now().isoformat(),
            }


class PlaywrightBehavioralQAGate:
    """
    Executa os 7 grupos obrigatórios de QA comportamental REAL no Playwright contra o
    diretório de staging servido via HTTP local, mais auditoria estática/DOM opcional
    via CLI oficial `impeccable detect --json` (contrato verificado empiricamente).
    """

    @staticmethod
    def _npx_executable() -> str:
        return "npx.cmd" if sys.platform == "win32" else "npx"

    @staticmethod
    def _extract_json_payload(raw_stdout: str) -> Any:
        text = (raw_stdout or "").strip()
        if not text:
            return None
        indices = [i for i in (text.find("["), text.find("{")) if i != -1]
        if not indices:
            return None
        return json.loads(text[min(indices):])

    @classmethod
    def list_impeccable_rules(cls, timeout_sec: float = 35.0) -> Dict[str, Any]:
        """Consulta empiricamente o catálogo real de regras ativas da CLI `impeccable detect --list-rules --json`."""
        cmd = [cls._npx_executable(), "-y", "impeccable", "detect", "--list-rules", "--json"]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_sec,
            )
            parsed = cls._extract_json_payload(proc.stdout)
            rules = parsed if isinstance(parsed, list) else []
            return {
                "available": proc.returncode == 0 and len(rules) > 0,
                "exit_code": proc.returncode,
                "rules_count": len(rules),
                "rule_ids": [r.get("id") for r in rules if isinstance(r, dict) and r.get("id")],
                "stderr": (proc.stderr or "")[:400],
            }
        except Exception as exc:
            return {
                "available": False,
                "exit_code": -1,
                "rules_count": 0,
                "rule_ids": [],
                "error": str(exc)[:300],
            }

    @classmethod
    def run_impeccable_detect(
        cls,
        target: Path | str,
        timeout_sec: float = 45.0,
        extra_args: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Executa a CLI real `npx -y impeccable detect --json <target>`.
        Contrato empírico verificado (impeccable v4.13.2):
          - exit 0: scan concluído sem findings primários (JSON array vazio ou apenas advisories)
          - exit 2: scan concluído com findings primários (JSON array com objetos de finding)
          - exit 1: erro operacional / alvo ilegível
        """
        target_str = str(target)
        cmd = [cls._npx_executable(), "-y", "impeccable", "detect", "--json"]
        if extra_args:
            cmd.extend(extra_args)
        cmd.append(target_str)
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_sec,
            )
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            findings = cls._extract_json_payload(proc.stdout)
            if not isinstance(findings, list):
                findings = []
            scan_executed = proc.returncode in (0, 2)
            status = (
                "PASS_CLEAN"
                if proc.returncode == 0
                else ("SCAN_WITH_FINDINGS" if proc.returncode == 2 else "SCAN_ERROR")
            )
            return {
                "executed": scan_executed,
                "status": status,
                "exit_code": proc.returncode,
                "target": target_str,
                "findings_count": len(findings),
                "findings": findings,
                "duration_ms": duration_ms,
                "stderr": (proc.stderr or "")[:400],
            }
        except Exception as exc:
            return {
                "executed": False,
                "status": "SCAN_ERROR",
                "exit_code": -1,
                "target": target_str,
                "findings_count": 0,
                "findings": [],
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "error": str(exc)[:300],
            }

    @staticmethod
    def _script_version_hash(script_path: Path) -> Optional[str]:
        try:
            if script_path.is_file():
                return hashlib.sha256(script_path.read_bytes()).hexdigest()[:12]
        except Exception:
            pass
        return None

    @staticmethod
    def _sanitize_cmd_for_report(cmd: List[str]) -> List[str]:
        sanitized: List[str] = []
        for idx, tok in enumerate(cmd):
            s = str(tok)
            if idx == 0 and ("python" in Path(s).name.lower()):
                sanitized.append("python")
                continue
            try:
                p = Path(s)
                if p.is_absolute():
                    try:
                        rel = p.resolve().relative_to(_PROJECT_ROOT.resolve())
                        sanitized.append(str(rel).replace("\\", "/"))
                        continue
                    except Exception:
                        sanitized.append(p.name)
                        continue
            except Exception:
                pass
            sanitized.append(s)
        return sanitized

    @classmethod
    def _run_controlled_python_script(
        cls,
        script_path: Path,
        args: List[str],
        *,
        timeout_sec: float = 30.0,
    ) -> Dict[str, Any]:
        """
        Executa script Python auxiliar via subprocesso controlado com timeout e encerramento
        determinístico (`try ... finally`), sem simular resultados.
        """
        script_p = Path(script_path)
        t0 = time.perf_counter()
        if not script_p.exists() or not script_p.is_file():
            return {
                "executed": False,
                "status": "BLOCKED",
                "script_path": str(script_p),
                "script_version_hash": None,
                "command": cls._sanitize_cmd_for_report([sys.executable, str(script_p), *args]),
                "exit_code": None,
                "timed_out": False,
                "duration_ms": 0.0,
                "stdout": "",
                "stderr": "",
                "error": f"script_not_found:{script_p.name}",
            }

        cmd = [sys.executable, str(script_p), *args]
        proc: Optional[subprocess.Popen] = None
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(_PROJECT_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            try:
                stdout_str, stderr_str = proc.communicate(timeout=timeout_sec)
                duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                return {
                    "executed": True,
                    "status": "OK",
                    "script_path": str(script_p),
                    "script_version_hash": cls._script_version_hash(script_p),
                    "command": cls._sanitize_cmd_for_report(cmd),
                    "exit_code": int(proc.returncode),
                    "timed_out": False,
                    "duration_ms": duration_ms,
                    "stdout": stdout_str or "",
                    "stderr": (stderr_str or "")[:600],
                    "error": None,
                }
            except subprocess.TimeoutExpired:
                try:
                    proc.kill()
                except Exception:
                    pass
                try:
                    out_t, err_t = proc.communicate(timeout=3.0)
                except Exception:
                    out_t, err_t = "", ""
                duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                return {
                    "executed": True,
                    "status": "FAIL",
                    "script_path": str(script_p),
                    "script_version_hash": cls._script_version_hash(script_p),
                    "command": cls._sanitize_cmd_for_report(cmd),
                    "exit_code": -1,
                    "timed_out": True,
                    "duration_ms": duration_ms,
                    "stdout": out_t or "",
                    "stderr": (err_t or "")[:600],
                    "error": f"timeout_after_{timeout_sec}s",
                }
        except Exception as exc:
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "executed": False,
                "status": "BLOCKED",
                "script_path": str(script_p),
                "script_version_hash": cls._script_version_hash(script_p),
                "command": cls._sanitize_cmd_for_report(cmd),
                "exit_code": -1,
                "timed_out": False,
                "duration_ms": duration_ms,
                "stdout": "",
                "stderr": "",
                "error": f"spawn_error:{type(exc).__name__}:{str(exc)[:180]}",
            }
        finally:
            if proc is not None and proc.poll() is None:
                try:
                    proc.kill()
                    proc.wait(timeout=3.0)
                except Exception:
                    pass

    @staticmethod
    def _css_color_to_hex(raw_val: str) -> Optional[str]:
        val = str(raw_val or "").strip()
        m_hex = re.match(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})(?:[0-9a-fA-F]{2})?$", val)
        if m_hex:
            h = m_hex.group(1)
            if len(h) == 3:
                h = "".join(ch * 2 for ch in h)
            return f"#{h.lower()}"
        m_rgb = re.match(r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(?:\s*,\s*([0-9.]+))?\s*\)$", val)
        if m_rgb:
            r, g, b = int(m_rgb.group(1)), int(m_rgb.group(2)), int(m_rgb.group(3))
            alpha = float(m_rgb.group(4)) if m_rgb.group(4) is not None else 1.0
            if 0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255 and alpha >= 0.85:
                return f"#{r:02x}{g:02x}{b:02x}"
        return None

    @classmethod
    def extract_contrast_tokens_from_css(cls, tokens_css_path: Path, out_json_path: Path) -> Optional[Path]:
        """Extrai pares reais de cor (texto/UI vs fundo/superfície) de `styles/tokens.css` para `contrast.py`."""
        css_p = Path(tokens_css_path)
        if not css_p.is_file():
            return None
        raw = css_p.read_text(encoding="utf-8", errors="ignore")
        var_colors: Dict[str, str] = {}
        for m in re.finditer(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;{}]+);", raw):
            vname = m.group(1).strip()
            hx = cls._css_color_to_hex(m.group(2).strip())
            if hx:
                var_colors[vname] = hx

        def _pick(*names: str) -> Optional[Tuple[str, str]]:
            for n in names:
                if n in var_colors:
                    return n, var_colors[n]
            return None

        bg = _pick("--bg", "--background", "--bg-primary", "--color-bg", "--canvas")
        surface = _pick("--surface", "--surface-1", "--bg-surface", "--card-bg", "--panel-bg", "--surface-elevated")
        text_primary = _pick("--text", "--text-primary", "--fg", "--foreground", "--color-text", "--ink")
        text_muted = _pick("--text-muted", "--text-secondary", "--muted", "--fg-muted", "--color-text-muted")
        accent = _pick("--accent", "--primary", "--brand", "--color-primary", "--color-accent")

        color_map: Dict[str, str] = {}
        pairs: List[List[str]] = []
        seen_pairs: set[Tuple[str, str]] = set()

        def _add_pair(fg_t: Optional[Tuple[str, str]], bg_t: Optional[Tuple[str, str]], size: str) -> None:
            if not fg_t or not bg_t:
                return
            fk, fv = fg_t
            bk, bv = bg_t
            if fv.lower() == bv.lower():
                return
            k_pair = (fk, bk)
            if k_pair in seen_pairs:
                return
            seen_pairs.add(k_pair)
            color_map[fk] = fv
            color_map[bk] = bv
            pairs.append([fk, bk, size])

        _add_pair(text_primary, bg, "normal")
        _add_pair(text_primary, surface, "normal")
        _add_pair(text_muted, bg, "normal")
        _add_pair(accent, bg, "ui")
        _add_pair(accent, surface, "ui")

        if not pairs:
            return None
        out_p = Path(out_json_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps({"color": color_map, "pairs": pairs}, ensure_ascii=False, indent=2), encoding="utf-8")
        return out_p

    @classmethod
    def run_replica_imgdiff(
        cls,
        reference_png: Optional[Path | str],
        clone_png: Optional[Path | str],
        *,
        out_diff_png: Optional[Path | str] = None,
        out_json_path: Optional[Path | str] = None,
        mode: str = "layout",
        width: int = 480,
        cols: int = 12,
        fail_under: Optional[float] = None,
        timeout_sec: float = 30.0,
        script_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Executa o script real `replica-diff/imgdiff.py` via subprocesso controlado."""
        script_p = Path(script_path) if script_path else REPLICA_IMGDIFF_SCRIPT
        if reference_png is None or not str(reference_png).strip():
            return {
                "tool": "replica_imgdiff",
                "status": "SKIPPED",
                "skipped_reason": "no_reference_screenshot",
                "executed": False,
                "script_path": str(script_p),
                "script_version_hash": cls._script_version_hash(script_p),
                "command": [],
                "exit_code": None,
                "duration_ms": 0.0,
                "metrics": None,
                "artifacts": {},
                "error": None,
            }
        ref_p = Path(reference_png)
        if not ref_p.is_file():
            return {
                "tool": "replica_imgdiff",
                "status": "FAIL",
                "executed": False,
                "script_path": str(script_p),
                "script_version_hash": cls._script_version_hash(script_p),
                "command": [],
                "exit_code": 2,
                "duration_ms": 0.0,
                "metrics": None,
                "artifacts": {},
                "error": f"reference_screenshot_not_found:{ref_p.name}",
            }
        if clone_png is None or not Path(clone_png).is_file():
            return {
                "tool": "replica_imgdiff",
                "status": "FAIL",
                "executed": False,
                "script_path": str(script_p),
                "script_version_hash": cls._script_version_hash(script_p),
                "command": [],
                "exit_code": 2,
                "duration_ms": 0.0,
                "metrics": None,
                "artifacts": {},
                "error": "clone_screenshot_not_found",
            }

        clone_p = Path(clone_png)
        args = [str(ref_p), str(clone_p), "--mode", str(mode), "--width", str(width), "--cols", str(cols), "--json"]
        if out_diff_png:
            args.extend(["--out", str(out_diff_png)])
        if fail_under is not None:
            args.extend(["--fail-under", str(fail_under)])

        run = cls._run_controlled_python_script(script_p, args, timeout_sec=timeout_sec)
        if run["status"] in ("BLOCKED", "FAIL"):
            return {
                "tool": "replica_imgdiff",
                "status": run["status"],
                "executed": run["executed"],
                "script_path": run["script_path"],
                "script_version_hash": run["script_version_hash"],
                "command": run["command"],
                "exit_code": run["exit_code"],
                "duration_ms": run["duration_ms"],
                "metrics": None,
                "artifacts": {},
                "error": run["error"] or run["stderr"],
            }

        parsed = None
        try:
            parsed = cls._extract_json_payload(run["stdout"])
        except Exception:
            parsed = None

        artifacts: Dict[str, str] = {}
        if out_diff_png and Path(out_diff_png).is_file():
            artifacts["diff_png"] = str(Path(out_diff_png))
        if isinstance(parsed, dict) and out_json_path:
            oj = Path(out_json_path)
            oj.parent.mkdir(parents=True, exist_ok=True)
            oj.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
            artifacts["imgdiff_json"] = str(oj)

        rc = run["exit_code"]
        if rc == 0 and isinstance(parsed, dict):
            status = "PASS"
            err = None
        elif rc == 1 and isinstance(parsed, dict):
            status = "FAIL"
            err = f"visual_score_below_fail_under:{parsed.get('score')}"
        else:
            status = "FAIL"
            err = (run["stderr"] or f"imgdiff_failed_exit_{rc}")[:240]

        return {
            "tool": "replica_imgdiff",
            "status": status,
            "executed": True,
            "script_path": run["script_path"],
            "script_version_hash": run["script_version_hash"],
            "command": run["command"],
            "exit_code": rc,
            "duration_ms": run["duration_ms"],
            "metrics": parsed if isinstance(parsed, dict) else None,
            "artifacts": artifacts,
            "error": err,
        }

    @classmethod
    def run_replica_contrast(
        cls,
        tokens_json_or_css: Optional[Path | str],
        *,
        staging_dir: Optional[Path] = None,
        out_json_path: Optional[Path | str] = None,
        timeout_sec: float = 20.0,
        script_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Executa o script real `replica-design/contrast.py` via subprocesso controlado."""
        script_p = Path(script_path) if script_path else REPLICA_CONTRAST_SCRIPT
        if tokens_json_or_css is None or not str(tokens_json_or_css).strip():
            return {
                "tool": "replica_contrast",
                "status": "SKIPPED",
                "skipped_reason": "no_tokens_source",
                "executed": False,
                "script_path": str(script_p),
                "script_version_hash": cls._script_version_hash(script_p),
                "command": [],
                "exit_code": None,
                "duration_ms": 0.0,
                "metrics": None,
                "artifacts": {},
                "error": None,
            }

        src_p = Path(tokens_json_or_css)
        artifacts: Dict[str, str] = {}
        target_tokens_json: Path
        if src_p.suffix.lower() == ".css":
            base_dir = Path(staging_dir) if staging_dir else src_p.parent
            extracted = cls.extract_contrast_tokens_from_css(src_p, base_dir / "replica_contrast_tokens.json")
            if extracted is None:
                return {
                    "tool": "replica_contrast",
                    "status": "SKIPPED",
                    "skipped_reason": "no_extractable_color_pairs",
                    "executed": False,
                    "script_path": str(script_p),
                    "script_version_hash": cls._script_version_hash(script_p),
                    "command": [],
                    "exit_code": None,
                    "duration_ms": 0.0,
                    "metrics": None,
                    "artifacts": {},
                    "error": None,
                }
            target_tokens_json = extracted
            artifacts["tokens_json"] = str(extracted)
        else:
            target_tokens_json = src_p

        run = cls._run_controlled_python_script(script_p, [str(target_tokens_json), "--json"], timeout_sec=timeout_sec)
        if run["status"] in ("BLOCKED", "FAIL"):
            return {
                "tool": "replica_contrast",
                "status": run["status"],
                "executed": run["executed"],
                "script_path": run["script_path"],
                "script_version_hash": run["script_version_hash"],
                "command": run["command"],
                "exit_code": run["exit_code"],
                "duration_ms": run["duration_ms"],
                "metrics": None,
                "artifacts": artifacts,
                "error": run["error"] or run["stderr"],
            }

        parsed = None
        try:
            parsed = cls._extract_json_payload(run["stdout"])
        except Exception:
            parsed = None

        metrics: Optional[Dict[str, Any]] = None
        if isinstance(parsed, list):
            aa_pass = sum(1 for r in parsed if isinstance(r, dict) and r.get("aa") is True and "error" not in r)
            aa_fail = sum(1 for r in parsed if isinstance(r, dict) and (r.get("aa") is False or "error" in r))
            aaa_pass = sum(1 for r in parsed if isinstance(r, dict) and r.get("aaa") is True and "error" not in r)
            metrics = {
                "summary": {
                    "total": len(parsed),
                    "aa_pass": aa_pass,
                    "aa_fail": aa_fail,
                    "aaa_pass": aaa_pass,
                },
                "pairs": parsed,
            }
        elif isinstance(parsed, dict):
            metrics = parsed

        if isinstance(metrics, dict) and out_json_path:
            oj = Path(out_json_path)
            oj.parent.mkdir(parents=True, exist_ok=True)
            oj.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
            artifacts["contrast_json"] = str(oj)

        rc = run["exit_code"]
        if rc == 0 and isinstance(metrics, dict):
            status = "PASS"
            err = None
        elif rc == 1 and isinstance(metrics, dict):
            status = "FAIL"
            aa_fail = ((metrics.get("summary") or {}).get("aa_fail"))
            err = f"wcag_aa_contrast_failures:{aa_fail}"
        else:
            status = "FAIL"
            err = (run["stderr"] or f"contrast_failed_exit_{rc}")[:240]

        return {
            "tool": "replica_contrast",
            "status": status,
            "executed": True,
            "script_path": run["script_path"],
            "script_version_hash": run["script_version_hash"],
            "command": run["command"],
            "exit_code": rc,
            "duration_ms": run["duration_ms"],
            "metrics": metrics,
            "artifacts": artifacts,
            "error": err,
        }

    @classmethod
    def build_parity_features_csv(
        cls,
        out_csv_path: Path,
        *,
        reverse_ir: Optional[Dict[str, Any]],
        qa_groups: Dict[str, Any],
    ) -> Path:
        """Gera matriz `features.csv` factual (rotas do ReverseIR + grupos comportamentais QA) para `parity.py`."""
        rows: List[Dict[str, str]] = []
        nav_grp = qa_groups.get("navigation") or {}
        visited_routes = {
            str(v.get("route") or "").strip()
            for v in (nav_grp.get("visited") or [])
            if isinstance(v, dict) and int(v.get("content_len") or 0) >= 4
        }

        ir_routes = (reverse_ir or {}).get("routes_graph") if isinstance(reverse_ir, dict) else None
        if isinstance(ir_routes, list) and ir_routes:
            for r in ir_routes:
                if not isinstance(r, dict):
                    continue
                rid = str(r.get("id") or "").strip()
                rlbl = str(r.get("label") or rid).strip()
                if not rid:
                    continue
                is_done = (rid in visited_routes) or (nav_grp.get("status") == "PASS" and len(visited_routes) >= len(ir_routes))
                rows.append({
                    "feature": f"route:{rid} ({rlbl})",
                    "area": "navigation",
                    "priority": "must",
                    "original": "yes",
                    "clone": "done" if is_done else "missing",
                    "notes": f"source={r.get('source', 'unknown')}",
                })
        elif visited_routes:
            for rid in sorted(visited_routes):
                rows.append({
                    "feature": f"route:{rid}",
                    "area": "navigation",
                    "priority": "must",
                    "original": "yes",
                    "clone": "done",
                    "notes": "verified_via_playwright",
                })

        group_specs = [
            ("console_and_network", "runtime", "must"),
            ("images_and_content", "content", "must"),
            ("visual_layout", "layout", "must"),
            ("search", "interaction", "should"),
            ("favorites_queue_persistence", "state", "should"),
            ("interactive_integrity", "interaction", "must"),
            ("responsiveness", "responsive", "must"),
        ]
        for g_key, area, prio in group_specs:
            if g_key in qa_groups:
                st = str((qa_groups[g_key] or {}).get("status") or "FAIL")
                rows.append({
                    "feature": f"qa_group:{g_key}",
                    "area": area,
                    "priority": prio,
                    "original": "yes",
                    "clone": "done" if st == "PASS" else "missing",
                    "notes": f"qa_status={st}",
                })
        media_grp = qa_groups.get("player_media") or {}
        if media_grp.get("applicable"):
            st = str(media_grp.get("status") or "FAIL")
            rows.append({
                "feature": "qa_group:player_media",
                "area": "media",
                "priority": "must",
                "original": "yes",
                "clone": "done" if st == "PASS" else "missing",
                "notes": f"qa_status={st}",
            })

        out_p = Path(out_csv_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        with out_p.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["feature", "area", "priority", "original", "clone", "notes"])
            writer.writeheader()
            writer.writerows(rows)
        return out_p

    @classmethod
    def run_replica_parity(
        cls,
        features_csv: Optional[Path | str],
        *,
        visual_json: Optional[Path | str] = None,
        out_json_path: Optional[Path | str] = None,
        fail_under: Optional[float] = None,
        timeout_sec: float = 20.0,
        script_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Executa o script real `replica-diff/parity.py` via subprocesso controlado."""
        script_p = Path(script_path) if script_path else REPLICA_PARITY_SCRIPT
        if features_csv is None or not str(features_csv).strip():
            return {
                "tool": "replica_parity",
                "status": "SKIPPED",
                "skipped_reason": "no_features_csv",
                "executed": False,
                "script_path": str(script_p),
                "script_version_hash": cls._script_version_hash(script_p),
                "command": [],
                "exit_code": None,
                "duration_ms": 0.0,
                "metrics": None,
                "artifacts": {},
                "error": None,
            }

        args = [str(features_csv), "--json"]
        artifacts: Dict[str, str] = {"features_csv": str(features_csv)}
        if visual_json and Path(visual_json).is_file():
            args.extend(["--visual", str(visual_json)])
            artifacts["visual_json"] = str(visual_json)
        if fail_under is not None:
            args.extend(["--fail-under", str(fail_under)])

        run = cls._run_controlled_python_script(script_p, args, timeout_sec=timeout_sec)
        if run["status"] in ("BLOCKED", "FAIL"):
            return {
                "tool": "replica_parity",
                "status": run["status"],
                "executed": run["executed"],
                "script_path": run["script_path"],
                "script_version_hash": run["script_version_hash"],
                "command": run["command"],
                "exit_code": run["exit_code"],
                "duration_ms": run["duration_ms"],
                "metrics": None,
                "artifacts": artifacts,
                "error": run["error"] or run["stderr"],
            }

        parsed = None
        try:
            parsed = cls._extract_json_payload(run["stdout"])
        except Exception:
            parsed = None

        if isinstance(parsed, dict) and out_json_path:
            oj = Path(out_json_path)
            oj.parent.mkdir(parents=True, exist_ok=True)
            oj.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
            artifacts["parity_json"] = str(oj)

        rc = run["exit_code"]
        if rc == 0 and isinstance(parsed, dict):
            status = "PASS"
            err = None
        elif rc == 1 and isinstance(parsed, dict):
            status = "FAIL"
            err = f"parity_score_below_fail_under:{parsed.get('overall')}"
        else:
            status = "FAIL"
            err = (run["stderr"] or f"parity_failed_exit_{rc}")[:240]

        return {
            "tool": "replica_parity",
            "status": status,
            "executed": True,
            "script_path": run["script_path"],
            "script_version_hash": run["script_version_hash"],
            "command": run["command"],
            "exit_code": rc,
            "duration_ms": run["duration_ms"],
            "metrics": parsed if isinstance(parsed, dict) else None,
            "artifacts": artifacts,
            "error": err,
        }

    @classmethod
    def run_behavioral_qa(
        cls,
        staging_dir: Path,
        requires_playable_media: bool = False,
        save_screenshots: bool = True,
        run_impeccable: bool = True,
        *,
        reference_screenshot: Optional[Path | str] = None,
        reverse_ir: Optional[Dict[str, Any]] = None,
        run_replica_skill: bool = True,
        replica_imgdiff_fail_under: Optional[float] = None,
        replica_parity_fail_under: Optional[float] = None,
        replica_script_overrides: Optional[Dict[str, Path]] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        staging_dir = Path(staging_dir).resolve()
        struct_check = TransactionalStagingManager.verify_modular_structure(staging_dir)

        report: Dict[str, Any] = {
            "passed": False,
            "staging_dir": str(staging_dir),
            "timestamp": datetime.now().isoformat(),
            "duration_ms": 0.0,
            "modular_structure": struct_check,
            "loaded_modules_http_200": [],
            "groups": {},
            "errors": [],
        }

        if not struct_check["valid"]:
            report["errors"].append(f"Estrutura modular inválida: missing={struct_check['missing']}, empty={struct_check['empty']}, imports_ok={struct_check['imports_ok']}")
            return report

        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:
            report["errors"].append(f"Playwright indisponível: {exc}")
            return report

        page_errors: List[str] = []
        console_errors: List[str] = []
        http_failures: List[Dict[str, Any]] = []
        loaded_200_paths: List[str] = []

        with _LocalStaticStagingServer(staging_dir) as base_url:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    headless=True,
                    args=["--autoplay-policy=no-user-gesture-required"],
                )
                try:
                    context = browser.new_context(viewport={"width": 1440, "height": 900})
                    page = context.new_page()

                    page.on("pageerror", lambda err: page_errors.append(str(err)))
                    page.on(
                        "console",
                        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
                    )

                    def _on_response(resp: Any) -> None:
                        url = resp.url
                        if resp.status >= 400:
                            # Ignora somente favicon.ico opcional fora do app se 404
                            if not url.endswith("/favicon.ico"):
                                http_failures.append({"url": url, "status": resp.status})
                        elif resp.status == 200 and url.startswith(base_url):
                            rel = url[len(base_url):].split("?")[0]
                            if rel and rel not in loaded_200_paths:
                                loaded_200_paths.append(rel)

                    page.on("response", _on_response)

                    page.goto(base_url, wait_until="networkidle", timeout=20000)
                    page.wait_for_timeout(500)

                    # ==============================================================
                    # GRUPO 2: IMAGENS E CONTEÚDO (Desktop 1440x900)
                    # ==============================================================
                    img_content_res = page.evaluate(
                        """() => {
                            const imgs = Array.from(document.querySelectorAll('img')).filter(el => {
                                const st = window.getComputedStyle(el);
                                return st.display !== 'none' && st.visibility !== 'hidden' && el.offsetWidth > 0;
                            });
                            const brokenImgs = imgs.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src);
                            const mainEl = document.querySelector('main') || document.body;
                            const mainTextLen = (mainEl ? mainEl.innerText : '').trim().length;
                            const sections = Array.from(document.querySelectorAll('main section, [data-section]'));
                            const emptySections = sections.filter(s => {
                                const st = window.getComputedStyle(s);
                                return st.display !== 'none' && s.innerText.trim().length < 5;
                            }).length;
                            const cardsCount = document.querySelectorAll('[data-item-id], .media-card, .track-row, .card-item').length;
                            const bodyText = (document.body ? document.body.innerText : '') || '';
                            const undefMatch = bodyText.match(/.{0,40}\\bundefined\\b.{0,40}/i);
                            const hasUndefinedText = Boolean(undefMatch);
                            return {
                                visible_images: imgs.length,
                                loaded_images: imgs.length - brokenImgs.length,
                                broken_images: brokenImgs,
                                main_text_len: mainTextLen,
                                empty_sections: emptySections,
                                cards_count: cardsCount,
                                has_undefined_text: hasUndefinedText,
                                undefined_snippet: undefMatch ? undefMatch[0].trim() : null,
                            };
                        }"""
                    )
                    g2_pass = (
                        len(img_content_res["broken_images"]) == 0
                        and img_content_res["main_text_len"] >= 80
                        and img_content_res["empty_sections"] == 0
                        and img_content_res["cards_count"] >= 3
                        and not img_content_res["has_undefined_text"]
                    )
                    report["groups"]["images_and_content"] = {
                        "status": "PASS" if g2_pass else "FAIL",
                        **img_content_res,
                    }

                    if save_screenshots:
                        page.screenshot(path=str(staging_dir / "print.png"), full_page=False)

                    # ==============================================================
                    # GRUPO 8: LAYOUT VISUAL & INTEGRIDADE CSS NO DESKTOP (1440x900)
                    # Impede HTML cru empilhado em 1 coluna ou descasamento de classes CSS
                    # ==============================================================
                    visual_layout_res = page.evaluate(
                        """() => {
                            const cards = Array.from(document.querySelectorAll('[data-item-id]'))
                                .filter(el => !el.matches('[class*="hero"]'))
                                .map(el => el.getBoundingClientRect())
                                .filter(r => r.width > 40 && r.height > 40);

                            let horizontalPairs = 0;
                            for (let i = 0; i < cards.length; i++) {
                                for (let j = i + 1; j < cards.length; j++) {
                                    if (Math.abs(cards[i].top - cards[j].top) < 48 && Math.abs(cards[i].left - cards[j].left) > 100) {
                                        horizontalPairs++;
                                    }
                                }
                            }
                            const maxCardWidth = cards.length ? Math.round(Math.max(...cards.map(c => c.width))) : 0;
                            const minCardWidth = cards.length ? Math.round(Math.min(...cards.map(c => c.width))) : 0;

                            const searchEl = document.querySelector('[data-search-input]');
                            const searchRect = searchEl ? searchEl.getBoundingClientRect() : null;
                            const searchStyled = Boolean(searchRect && searchRect.height >= 30 && searchRect.width >= 150);

                            // Mede cobertura real das classes usadas no DOM pelas regras CSS carregadas
                            const domClasses = new Set();
                            const rootScope = document.querySelector('#app') || document.body;
                            rootScope.querySelectorAll('[class]').forEach(el => {
                                el.classList.forEach(cls => {
                                    if (cls && cls.length > 1) domClasses.add(cls);
                                });
                            });
                            let cssTextBlob = '';
                            let totalRules = 0;
                            for (const sheet of Array.from(document.styleSheets || [])) {
                                try {
                                    const rules = Array.from(sheet.cssRules || []);
                                    totalRules += rules.length;
                                    for (const r of rules) {
                                        if (r.selectorText) cssTextBlob += ' ' + r.selectorText;
                                        if (r.cssRules) {
                                            for (const sr of Array.from(r.cssRules)) {
                                                totalRules += 1;
                                                if (sr.selectorText) cssTextBlob += ' ' + sr.selectorText;
                                            }
                                        }
                                    }
                                } catch (e) {}
                            }
                            const domClassList = Array.from(domClasses);
                            const matchedClasses = domClassList.filter(cls => cssTextBlob.includes('.' + cls));
                            const unmatchedSample = domClassList.filter(cls => !cssTextBlob.includes('.' + cls)).slice(0, 12);
                            const coverage = domClassList.length > 0 ? Number((matchedClasses.length / domClassList.length).toFixed(3)) : 1.0;

                            return {
                                visible_cards: cards.length,
                                horizontal_card_pairs: horizontalPairs,
                                multi_column_grid: horizontalPairs >= 1,
                                min_card_width_px: minCardWidth,
                                max_card_width_px: maxCardWidth,
                                search_styled: searchStyled,
                                search_dims: searchRect ? { w: Math.round(searchRect.width), h: Math.round(searchRect.height) } : null,
                                css_rules_count: totalRules,
                                dom_classes_count: domClassList.length,
                                matched_classes_count: matchedClasses.length,
                                css_class_coverage: coverage,
                                unmatched_classes_sample: unmatchedSample,
                            };
                        }"""
                    )
                    g8_pass = (
                        visual_layout_res["visible_cards"] >= 3
                        and visual_layout_res["multi_column_grid"]
                        and visual_layout_res["max_card_width_px"] <= 680
                        and visual_layout_res["search_styled"]
                        and visual_layout_res["css_rules_count"] >= 20
                        and visual_layout_res["css_class_coverage"] >= 0.35
                    )
                    report["groups"]["visual_layout"] = {
                        "status": "PASS" if g8_pass else "FAIL",
                        **visual_layout_res,
                    }

                    # ==============================================================
                    # GRUPO 3: NAVEGAÇÃO REAL (Cliques em todas as abas/rotas)
                    # ==============================================================
                    nav_selector = "[data-nav]"
                    nav_btns = page.locator(nav_selector)
                    nav_count = nav_btns.count()
                    nav_visited: List[Dict[str, Any]] = []
                    for idx in range(nav_count):
                        btn = nav_btns.nth(idx)
                        if not btn.is_visible():
                            continue
                        route_id = btn.get_attribute("data-nav") or f"tab_{idx}"
                        btn.click()
                        page.wait_for_timeout(180)
                        view_info = page.evaluate(
                            """() => {
                                const main = document.querySelector('main') || document.body;
                                return {
                                    active_route: document.body.getAttribute('data-route') || '',
                                    heading: (main.querySelector('h1, h2') || {}).innerText || '',
                                    content_len: main.innerText.trim().length,
                                };
                            }"""
                        )
                        nav_visited.append({"route": route_id, **view_info})

                    # Retorna à aba inicial ('home' ou primeira rota dinâmica [data-nav])
                    if page.locator('[data-nav="home"]').count() > 0:
                        page.locator('[data-nav="home"]').first.click()
                        page.wait_for_timeout(150)
                    elif nav_btns.count() > 0:
                        nav_btns.first.click()
                        page.wait_for_timeout(150)

                    g3_pass = (
                        len(nav_visited) >= 3
                        and all(v["content_len"] >= 4 for v in nav_visited)
                        and len({v["heading"] for v in nav_visited if v["heading"]}) >= 3
                    )
                    report["groups"]["navigation"] = {
                        "status": "PASS" if g3_pass else "FAIL",
                        "tabs_clicked": len(nav_visited),
                        "visited": nav_visited,
                    }

                    # ==============================================================
                    # GRUPO 4: BUSCA FUNCIONAL REAL NO CATÁLOGO
                    # ==============================================================
                    search_input = page.locator('[data-search-input]').first
                    search_res: Dict[str, Any] = {"found_input": search_input.count() > 0}
                    g4_pass = False
                    if search_input.count() > 0:
                        sample_query = page.evaluate(
                            """() => {
                                const firstTitle = document.querySelector('[data-item-title]');
                                if (!firstTitle) return 'a';
                                const txt = (firstTitle.getAttribute('data-item-title') || firstTitle.innerText || '').trim();
                                return txt.split(/\\s+/)[0] || txt.slice(0, 6);
                            }"""
                        )
                        before_cnt = page.locator('[data-item-id]').count()
                        search_input.fill(sample_query)
                        page.wait_for_timeout(250)
                        filtered_cnt = page.locator('[data-item-id]').count()
                        matched_text = page.evaluate(
                            "(q) => (document.querySelector('main')?.innerText || '').toLowerCase().includes(q.toLowerCase())",
                            sample_query,
                        )
                        # Testa consulta inexistente para provar filtragem real (não estática)
                        search_input.fill("zzz_no_match_99999")
                        page.wait_for_timeout(200)
                        empty_cnt = page.locator('[data-item-id]').count()
                        search_input.fill("")
                        page.wait_for_timeout(200)
                        restored_cnt = page.locator('[data-item-id]').count()

                        g4_pass = (
                            filtered_cnt >= 1
                            and matched_text
                            and empty_cnt == 0
                            and restored_cnt >= before_cnt
                        )
                        search_res.update(
                            {
                                "query": sample_query,
                                "before_count": before_cnt,
                                "filtered_count": filtered_cnt,
                                "no_match_count": empty_cnt,
                                "restored_count": restored_cnt,
                            }
                        )
                    report["groups"]["search"] = {
                        "status": "PASS" if g4_pass else "FAIL",
                        **search_res,
                    }

                    # ==============================================================
                    # GRUPO 5: FAVORITOS + FILA + PERSISTÊNCIA EM page.reload()
                    # ==============================================================
                    fav_btn = page.locator('[data-action="favorite"]').first
                    queue_btn = page.locator('[data-action="queue"], [data-action="add-queue"]').first
                    fav_id = fav_btn.get_attribute("data-id") if fav_btn.count() > 0 else ""
                    queue_id = queue_btn.get_attribute("data-id") if queue_btn.count() > 0 else ""

                    g5_pass = False
                    persist_metrics: Dict[str, Any] = {"favorite_id": fav_id, "queue_id": queue_id}
                    if fav_btn.count() > 0 and queue_btn.count() > 0:
                        fav_btn.click()
                        page.wait_for_timeout(150)
                        queue_btn.click()
                        page.wait_for_timeout(150)

                        pre_reload = page.evaluate(
                            """() => {
                                const favs = document.querySelectorAll('[data-action="favorite"][aria-pressed="true"]').length;
                                const lsKeys = Object.keys(window.localStorage);
                                const lsSnapshot = {};
                                for (const k of lsKeys) lsSnapshot[k] = window.localStorage.getItem(k);
                                return { favs_pressed: favs, ls_keys: lsKeys, ls_snapshot: lsSnapshot };
                            }"""
                        )

                        page.reload(wait_until="networkidle", timeout=20000)
                        page.wait_for_timeout(400)

                        post_reload = page.evaluate(
                            """(ids) => {
                                const favEl = document.querySelector(`[data-action="favorite"][data-id="${ids.fav_id}"]`);
                                const favPressed = favEl ? favEl.getAttribute('aria-pressed') === 'true' : false;
                                const lsRaw = JSON.stringify(window.localStorage);
                                const hasFavInStorage = ids.fav_id ? lsRaw.includes(ids.fav_id) : false;
                                const hasQueueInStorage = ids.queue_id ? lsRaw.includes(ids.queue_id) : false;
                                const queueBadge = (document.querySelector('[data-queue-count]') || {}).innerText || '0';
                                return {
                                    fav_pressed_after_reload: favPressed,
                                    has_fav_in_storage: hasFavInStorage,
                                    has_queue_in_storage: hasQueueInStorage,
                                    queue_count_after_reload: parseInt(queueBadge, 10) || 0,
                                };
                            }""",
                            {"fav_id": fav_id, "queue_id": queue_id},
                        )

                        g5_pass = (
                            post_reload["fav_pressed_after_reload"]
                            and post_reload["has_fav_in_storage"]
                            and post_reload["has_queue_in_storage"]
                            and post_reload["queue_count_after_reload"] >= 1
                        )
                        persist_metrics.update({"pre_reload": pre_reload["ls_keys"], **post_reload})

                    report["groups"]["favorites_queue_persistence"] = {
                        "status": "PASS" if g5_pass else "FAIL",
                        **persist_metrics,
                    }

                    # ==============================================================
                    # GRUPO 6: PLAYER REPRODUZÍVEL (Quando aplicável)
                    # ==============================================================
                    has_audio_el = page.locator("audio").count() > 0
                    if requires_playable_media or has_audio_el:
                        play_btn = page.locator('[data-action="play"]').first
                        player_metrics: Dict[str, Any] = {"applicable": True, "play_button_found": play_btn.count() > 0}
                        g6_pass = False
                        if play_btn.count() > 0 and has_audio_el:
                            play_btn.click()
                            page.wait_for_timeout(900)
                            audio_state = page.evaluate(
                                """() => {
                                    const a = document.querySelector('audio');
                                    if (!a) return null;
                                    return {
                                        src: a.currentSrc || a.src || '',
                                        readyState: a.readyState,
                                        paused: a.paused,
                                        currentTime: Number((a.currentTime || 0).toFixed(3)),
                                        duration: Number.isFinite(a.duration) ? Number(a.duration.toFixed(3)) : 0,
                                        error: a.error ? a.error.code : null,
                                    };
                                }"""
                            )
                            player_metrics["audio_state"] = audio_state
                            if audio_state:
                                g6_pass = (
                                    audio_state["error"] is None
                                    and audio_state["readyState"] >= 2
                                    and audio_state["duration"] > 0
                                    and (not audio_state["paused"] or audio_state["currentTime"] > 0)
                                )
                        report["groups"]["player_media"] = {
                            "status": "PASS" if g6_pass else "FAIL",
                            **player_metrics,
                        }
                    else:
                        report["groups"]["player_media"] = {
                            "status": "PASS",
                            "applicable": False,
                            "note": "Não aplicável ao domínio (app sem streaming de mídia).",
                        }

                    # ==============================================================
                    # GRUPO 9: INTEGRIDADE INTERATIVA (AUDITORIA ZERO BOTÃO MORTO)
                    # Garante que chips, coleções, modais (perfil/config/letras) e remoção funcionam
                    # ==============================================================
                    interactive_checks: Dict[str, Any] = {
                        "category_chip_works": True,
                        "collection_shortcut_works": True,
                        "modal_buttons_checked": [],
                        "dead_buttons_detected": [],
                    }
                    # 9a. Testa chip de categoria != 'Todos'
                    cat_chips = page.locator('[data-category]')
                    if cat_chips.count() >= 2:
                        non_all_chip = None
                        for c_idx in range(min(cat_chips.count(), 8)):
                            el = cat_chips.nth(c_idx)
                            val = (el.get_attribute("data-category") or "").strip()
                            if val and val.lower() != "todos" and el.is_visible():
                                non_all_chip = el
                                break
                        if non_all_chip is not None:
                            before_cards = page.locator('[data-item-id]').count()
                            before_main = page.evaluate("() => (document.querySelector('main')?.innerText || '').slice(0, 300)")
                            non_all_chip.click()
                            page.wait_for_timeout(160)
                            after_cards = page.locator('[data-item-id]').count()
                            after_main = page.evaluate("() => (document.querySelector('main')?.innerText || '').slice(0, 300)")
                            after_pressed = non_all_chip.get_attribute("aria-pressed") == "true" or "active" in (non_all_chip.get_attribute("class") or "")
                            if after_cards == before_cards and after_main == before_main and not after_pressed:
                                interactive_checks["category_chip_works"] = False
                                interactive_checks["dead_buttons_detected"].append("category_chip")
                            # Volta para Todos
                            all_chip = page.locator('[data-category="Todos"]').first
                            if all_chip.count() > 0:
                                all_chip.click()
                                page.wait_for_timeout(120)

                    # 9b. Testa atalho de coleção da sidebar (se existir)
                    col_btn = page.locator('[data-collection]').first
                    if col_btn.count() > 0 and col_btn.is_visible():
                        before_html = page.evaluate("() => (document.querySelector('main')?.innerHTML || '').length")
                        before_cards_c = page.locator('[data-item-id]').count()
                        col_btn.click()
                        page.wait_for_timeout(180)
                        after_html = page.evaluate("() => (document.querySelector('main')?.innerHTML || '').length")
                        after_cards_c = page.locator('[data-item-id]').count()
                        has_clear = page.locator('[data-action="clear-collection"]').count() > 0
                        if after_html == before_html and after_cards_c == before_cards_c and not has_clear:
                            interactive_checks["collection_shortcut_works"] = False
                            interactive_checks["dead_buttons_detected"].append("sidebar_collection")
                        if has_clear:
                            page.locator('[data-action="clear-collection"]').first.click()
                            page.wait_for_timeout(120)
                        elif page.locator('[data-nav="home"]').count() > 0:
                            page.locator('[data-nav="home"]').first.click()
                            page.wait_for_timeout(120)
                        elif page.locator('[data-nav]').count() > 0:
                            page.locator('[data-nav]').first.click()
                            page.wait_for_timeout(120)

                    # 9c. Testa botões de modal (profile, settings, lyrics) — se existirem, DEVEM abrir modal real!
                    for m_act in ("profile", "settings", "lyrics"):
                        m_btn = page.locator(f'button[data-action="{m_act}"], [data-action="{m_act}"]').first
                        if m_btn.count() > 0:
                            try:
                                try:
                                    m_btn.click(timeout=2500)
                                except Exception:
                                    m_btn.evaluate("el => el.click()")
                                page.wait_for_timeout(200)
                                modal_info = page.evaluate(
                                    """() => {
                                        const m = document.querySelector('[data-modal], .app-modal, [role="dialog"]');
                                        if (!m) return { opened: false, text_len: 0 };
                                        const st = window.getComputedStyle(m);
                                        const vis = st.display !== 'none' && st.visibility !== 'hidden' && m.offsetWidth > 0;
                                        return { opened: vis, text_len: (m.innerText || '').trim().length };
                                    }"""
                                )
                                interactive_checks["modal_buttons_checked"].append({"action": m_act, **modal_info})
                                if not modal_info["opened"] or modal_info["text_len"] < 15:
                                    interactive_checks["dead_buttons_detected"].append(f"modal_{m_act}")
                                close_btn = page.locator('button[data-action="close-modal"]').first
                                if close_btn.count() == 0:
                                    close_btn = page.locator('[data-action="close-modal"]').last
                                if close_btn.count() > 0:
                                    try:
                                        close_btn.click(timeout=2500)
                                    except Exception:
                                        close_btn.evaluate("el => el.click()")
                                    page.wait_for_timeout(150)
                            except Exception as exc:
                                interactive_checks["modal_buttons_checked"].append({"action": m_act, "opened": False, "error": str(exc)[:120]})
                                interactive_checks["dead_buttons_detected"].append(f"modal_{m_act}")

                    g9_pass = len(interactive_checks["dead_buttons_detected"]) == 0
                    report["groups"]["interactive_integrity"] = {
                        "status": "PASS" if g9_pass else "FAIL",
                        **interactive_checks,
                    }

                    # ==============================================================
                    # GRUPO 10 (informativo / P0.2): ROTA 404 REAL EM PATH DESCONHECIDO
                    # ==============================================================
                    page.evaluate("() => { window.location.hash = '#/rota_desconhecida_qa_404'; }")
                    page.wait_for_timeout(200)
                    not_found_check = page.evaluate(
                        """() => {
                            const nf = document.querySelector('[data-page-404="true"], .page-404');
                            const routeAttr = document.body.getAttribute('data-route') || '';
                            const h1 = (document.querySelector('main h1') || {}).innerText || '';
                            return {
                                rendered_404: Boolean(nf) || routeAttr === '__404__' || h1.includes('404'),
                                route_attr: routeAttr,
                                heading: h1,
                            };
                        }"""
                    )
                    # Restaura rota inicial limpa (sem travar se algum overlay existir)
                    try:
                        target_nav = (
                            page.locator('[data-nav="home"]').first
                            if page.locator('[data-nav="home"]').count() > 0
                            else page.locator('[data-nav]').first
                        )
                        if target_nav.count() > 0:
                            try:
                                target_nav.click(timeout=3000)
                            except Exception:
                                target_nav.evaluate("el => el.click()")
                    except Exception:
                        pass
                    page.wait_for_timeout(150)
                    report["not_found_404_check"] = {
                        "status": "PASS" if not_found_check["rendered_404"] else "NOT_IMPLEMENTED",
                        **not_found_check,
                    }

                    # ==============================================================
                    # GRUPO 7: RESPONSIVIDADE (Desktop 1440x900 e Mobile 390x844)
                    # ==============================================================
                    def _check_viewport(w: int, h: int, shot_name: Optional[str] = None) -> Dict[str, Any]:
                        page.set_viewport_size({"width": w, "height": h})
                        page.wait_for_timeout(300)
                        if shot_name and save_screenshots:
                            page.screenshot(path=str(staging_dir / shot_name), full_page=False)
                        return page.evaluate(
                            """() => {
                                const doc = document.documentElement;
                                const overflowX = Math.max(0, doc.scrollWidth - window.innerWidth);
                                const navVisible = Array.from(document.querySelectorAll('[data-nav]')).some(el => el.offsetWidth > 0 && el.offsetHeight > 0);
                                return {
                                    inner_width: window.innerWidth,
                                    scroll_width: doc.scrollWidth,
                                    overflow_x_px: overflowX,
                                    nav_visible: navVisible,
                                };
                            }"""
                        )

                    vp_desktop = _check_viewport(1440, 900, None)
                    vp_mobile = _check_viewport(390, 844, "print_mobile.png")
                    g7_pass = (
                        vp_desktop["overflow_x_px"] <= 2
                        and vp_mobile["overflow_x_px"] <= 2
                        and vp_desktop["nav_visible"]
                        and vp_mobile["nav_visible"]
                    )
                    report["groups"]["responsiveness"] = {
                        "status": "PASS" if g7_pass else "FAIL",
                        "desktop_1440x900": vp_desktop,
                        "mobile_390x844": vp_mobile,
                    }

                    # ==============================================================
                    # GRUPO 1: CONSOLE, REDE E CARREGAMENTO REAL DOS MÓDULOS
                    # ==============================================================
                    required_browser_assets = [
                        "styles/tokens.css",
                        "styles/app.css",
                        "src/data.js",
                        "src/store.js",
                        "src/components.js",
                        "src/pages.js",
                        "src/main.js",
                    ]
                    missing_loaded = [m for m in required_browser_assets if m not in loaded_200_paths]
                    g1_pass = (
                        len(page_errors) == 0
                        and len(console_errors) == 0
                        and len(http_failures) == 0
                        and len(missing_loaded) == 0
                    )
                    report["groups"]["console_and_network"] = {
                        "status": "PASS" if g1_pass else "FAIL",
                        "pageerror_count": len(page_errors),
                        "console_error_count": len(console_errors),
                        "http_4xx_5xx_count": len(http_failures),
                        "page_errors": page_errors[:10],
                        "console_errors": console_errors[:10],
                        "http_failures": http_failures[:10],
                        "modules_loaded_200": [m for m in required_browser_assets if m in loaded_200_paths],
                        "modules_missing_from_network": missing_loaded,
                    }
                    report["loaded_modules_http_200"] = loaded_200_paths

                finally:
                    browser.close()

        failed_groups = [name for name, g in report["groups"].items() if g.get("status") != "PASS"]
        if run_impeccable:
            index_target = staging_dir / "index.html"
            report["impeccable_audit"] = cls.run_impeccable_detect(
                index_target if index_target.exists() else staging_dir
            )

        # ==============================================================
        # REPLICA SKILL REAL (P1.5): imgdiff.py, contrast.py e parity.py
        # ==============================================================
        if run_replica_skill:
            ov = replica_script_overrides or {}
            clone_shot = staging_dir / "print.png"
            imgdiff_json_out = staging_dir / "replica_imgdiff.json"
            imgdiff_diff_png = staging_dir / "replica_diff.png"
            imgdiff_res = cls.run_replica_imgdiff(
                reference_screenshot,
                clone_shot if clone_shot.is_file() else None,
                out_diff_png=imgdiff_diff_png,
                out_json_path=imgdiff_json_out,
                fail_under=replica_imgdiff_fail_under,
                script_path=ov.get("imgdiff"),
            )

            tokens_css_path = staging_dir / "styles" / "tokens.css"
            contrast_res = cls.run_replica_contrast(
                tokens_css_path if tokens_css_path.is_file() else None,
                staging_dir=staging_dir,
                out_json_path=staging_dir / "replica_contrast.json",
                script_path=ov.get("contrast"),
            )

            features_csv_path = cls.build_parity_features_csv(
                staging_dir / "replica_features.csv",
                reverse_ir=reverse_ir,
                qa_groups=report["groups"],
            )
            parity_res = cls.run_replica_parity(
                features_csv_path,
                visual_json=imgdiff_json_out if imgdiff_json_out.is_file() else None,
                out_json_path=staging_dir / "replica_parity.json",
                fail_under=replica_parity_fail_under,
                script_path=ov.get("parity"),
            )

            tools_map = {
                "imgdiff": imgdiff_res,
                "contrast": contrast_res,
                "parity": parity_res,
            }
            failed_tools = [k for k, v in tools_map.items() if v.get("status") in ("FAIL", "BLOCKED")]
            skipped_tools = {
                k: v.get("skipped_reason")
                for k, v in tools_map.items()
                if v.get("status") == "SKIPPED"
            }
            if any(v.get("status") == "BLOCKED" for v in tools_map.values()):
                agg_status = "BLOCKED"
            elif failed_tools:
                agg_status = "FAIL"
            elif any(v.get("status") == "PASS" for v in tools_map.values()):
                agg_status = "PASS"
            else:
                agg_status = "SKIPPED"

            report["replica_skill"] = {
                "status": agg_status,
                "failed_tools": failed_tools,
                "skipped_tools": skipped_tools,
                "tools": tools_map,
            }
            if failed_tools:
                failed_groups.append("replica_skill")
                tool_err_details = "; ".join(
                    f"{t}={tools_map[t].get('status')}({tools_map[t].get('error')})"
                    for t in failed_tools
                )
                report["errors"].append(f"Replica Skill reprovado/bloqueado: {tool_err_details}")

        report["failed_groups"] = failed_groups
        report["passed"] = len(failed_groups) == 0 and len(report["groups"]) >= 9
        report["duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        if failed_groups:
            report["errors"].append(f"Grupos reprovados no QA comportamental: {', '.join(failed_groups)}")

        # Persiste relatório comportamental completo (incluindo Replica Skill) no staging
        try:
            qa_report_path = staging_dir / "QA_BEHAVIORAL_REPORT.json"
            qa_report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            report["report_path"] = str(qa_report_path)
        except Exception:
            pass
        return report
