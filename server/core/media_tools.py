"""
Detecção centralizada e verificação operacional real de `ffmpeg`, `ffprobe` e `imageio_ffmpeg` (P1.6).

Regras:
  - Verifica executabilidade e versão real via `-version` com timeout e cleanup em `finally`.
  - `ffmpeg_available` só é True quando `ffmpeg` E `ffprobe` são ambos utilizáveis.
  - Nunca assume que `imageio_ffmpeg` equivale a uma instalação completa de `ffmpeg + ffprobe`.
  - Nunca baixa nem instala ferramentas externas sem autorização explícita.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _candidate_winget_ffmpeg_dirs() -> List[str]:
    """Resolve diretórios reais instalados pelo WinGet (Gyan.FFmpeg) caso o shell ainda não tenha recarregado o PATH."""
    if os.name != "nt":
        return []
    local_app = os.environ.get("LOCALAPPDATA") or ""
    if not local_app:
        return []
    dirs: List[str] = []
    links_dir = Path(local_app) / "Microsoft" / "WinGet" / "Links"
    if links_dir.is_dir():
        dirs.append(str(links_dir))
    pkgs_dir = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
    if pkgs_dir.is_dir():
        try:
            for pkg in sorted(pkgs_dir.glob("Gyan.FFmpeg*"), reverse=True):
                for bin_dir in sorted(pkg.glob("*/bin"), reverse=True):
                    if bin_dir.is_dir():
                        dirs.append(str(bin_dir))
                direct_bin = pkg / "bin"
                if direct_bin.is_dir():
                    dirs.append(str(direct_bin))
        except Exception:
            pass
    return dirs


def _probe_binary(exe_path: Optional[str], timeout: float = 5.0) -> Tuple[bool, Optional[str], Optional[str]]:
    if not exe_path or not os.path.isfile(exe_path):
        return False, None, "binary_not_found"
    proc: Optional[subprocess.Popen] = None
    try:
        proc = subprocess.Popen(
            [exe_path, "-version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        out, err = proc.communicate(timeout=timeout)
        combined = f"{out or ''}\n{err or ''}".strip()
        if proc.returncode != 0:
            return False, None, f"exit_code_{proc.returncode}"
        first_line = combined.splitlines()[0].strip() if combined else ""
        m = re.search(r"version\s+([^\s]+)", first_line, re.IGNORECASE)
        ver = m.group(1) if m else (first_line[:64] or "unknown")
        return True, ver, None
    except subprocess.TimeoutExpired:
        return False, None, f"timeout_after_{timeout}s"
    except Exception as exc:
        return False, None, str(exc)[:160]
    finally:
        if proc is not None and proc.poll() is None:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=3)
                proc.kill()
            except Exception:
                pass


def detect_media_tools(
    *,
    path_override: Optional[str] = None,
    check_imageio: bool = True,
) -> Dict[str, Any]:
    """
    Detecta e valida operacionalmente `ffmpeg` e `ffprobe` (PATH) + `imageio_ffmpeg` (informativo).
    Não tenta remux/transcode nem instala dependências externas.
    """
    if path_override is None:
        base_path = os.environ.get("PATH", "")
        extra_dirs = _candidate_winget_ffmpeg_dirs()
        parts = [p for p in base_path.split(os.pathsep) if p]
        for d in extra_dirs:
            if d not in parts:
                parts.append(d)
        search_path = os.pathsep.join(parts)
    else:
        search_path = path_override
    ffmpeg_path = shutil.which("ffmpeg", path=search_path) if search_path else None
    ffprobe_path = shutil.which("ffprobe", path=search_path) if search_path else None

    ff_ok, ff_ver, ff_err = _probe_binary(ffmpeg_path) if ffmpeg_path else (False, None, "not_on_path")
    fp_ok, fp_ver, fp_err = _probe_binary(ffprobe_path) if ffprobe_path else (False, None, "not_on_path")

    imageio_info: Dict[str, Any] = {
        "installed": False,
        "exe_path": None,
        "usable_binary": False,
        "version": None,
        "note": "imageio_ffmpeg não instalado (e não substitui ffprobe/ffmpeg completo).",
    }
    if check_imageio:
        try:
            import imageio_ffmpeg  # type: ignore

            img_exe = imageio_ffmpeg.get_ffmpeg_exe()
            img_ok, img_ver, _ = _probe_binary(img_exe)
            imageio_info = {
                "installed": True,
                "exe_path": img_exe,
                "usable_binary": img_ok,
                "version": img_ver,
                "note": "Pacote Python imageio_ffmpeg detectado (somente ffmpeg embutido; não fornece ffprobe completo).",
            }
        except Exception:
            pass

    both_usable = bool(ff_ok and fp_ok)
    recommended_cmd = (
        "winget install --id Gyan.FFmpeg -e" if os.name == "nt" else "sudo apt-get install -y ffmpeg"
    )
    degradation_note: Optional[str] = None
    if not both_usable:
        missing_parts: List[str] = []
        if not ff_ok:
            missing_parts.append(f"ffmpeg ({ff_err})")
        if not fp_ok:
            missing_parts.append(f"ffprobe ({fp_err})")
        degradation_note = (
            f"Ferramentas indisponíveis: {', '.join(missing_parts)}. "
            "Remux/transcode desativado; operando em modo progressivo compatível. "
            f"Instalação manual recomendada (não executada automaticamente): {recommended_cmd}"
        )

    return {
        "ffmpeg_available": both_usable,
        "remux_supported": both_usable,
        "progressive_fallback_mode": not both_usable,
        "ffmpeg": {
            "detected": bool(ffmpeg_path),
            "usable": ff_ok,
            "path": ffmpeg_path,
            "version": ff_ver,
            "error": None if ff_ok else ff_err,
        },
        "ffprobe": {
            "detected": bool(ffprobe_path),
            "usable": fp_ok,
            "path": ffprobe_path,
            "version": fp_ver,
            "error": None if fp_ok else fp_err,
        },
        "imageio_ffmpeg": imageio_info,
        "recommended_install_command": None if both_usable else recommended_cmd,
        "degradation_note": degradation_note,
    }


def main() -> int:
    print(json.dumps(detect_media_tools(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
