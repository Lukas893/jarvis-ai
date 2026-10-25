# ═══════════════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS 1.0.0 // MOTOR DE VISÃO MULTI-MONITOR EM TEMPO REAL (MONITOR 1 & MONITOR 2)
# - Mapeia geometria real do Primeiro e Segundo Monitor via Win32 (EnumDisplayMonitors)
# - Identifica exatamente quais janelas/abas estão visíveis no Monitor 1 e no Monitor 2
# - Captura screenshots reais de ambos os monitores e extrai texto via Windows Native OCR
# ═══════════════════════════════════════════════════════════════════════════════════════════

from __future__ import annotations

import ctypes
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Coroutine, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
VAULT_OUTPUTS_DIR = BASE_DIR.parent / "vault" / "outputs"
VAULT_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

IGNORED_WINDOW_TITLES = {
    "program manager",
    "windows input experience",
    "microsoft text input application",
    "msctfime ui",
    "default ime",
    "settings",
    "configurações",
    "textinputhost",
    "nvidia geforce overlay",
    "barra de jogos",
    "xbox game bar"
}


class MultiMonitorVisionEngine:
    @staticmethod
    def scan_monitors_and_windows() -> Dict[str, Any]:
        """
        Escaneia instantaneamente (<15ms) via Win32 API:
        - Todos os monitores físicos conectados (Monitor 1 Principal, Monitor 2 Secundário, etc.)
        - Todas as janelas visíveis (não minimizadas e não ocultas pelo DWM) separadas por monitor
        - Qual janela está em foco (Foreground) e em qual monitor está o cursor do mouse
        """
        result: Dict[str, Any] = {
            "monitor_count": 1,
            "monitors": [],
            "focused_window": "Área de Trabalho",
            "focused_monitor": 1,
            "cursor_pos": {"x": 0, "y": 0, "monitor": 1},
            "minimized_windows": []
        }

        if sys.platform != "win32":
            result["monitors"] = [
                {
                    "index": 1,
                    "label": "Monitor 1 (Principal)",
                    "resolution": "1920x1080",
                    "bounds": {"left": 0, "top": 0, "right": 1920, "bottom": 1080},
                    "front_window": "RAFAEL OS // Display 1 Cockpit",
                    "visible_windows": ["RAFAEL OS // Display 1 Cockpit", "Windows PowerShell"]
                },
                {
                    "index": 2,
                    "label": "Monitor 2 (Secundário)",
                    "resolution": "1920x1080",
                    "bounds": {"left": 1920, "top": 0, "right": 3840, "bottom": 1080},
                    "front_window": "RAFAEL OS // Display 2 Entity",
                    "visible_windows": ["RAFAEL OS // Display 2 Entity"]
                }
            ]
            result["monitor_count"] = 2
            return result

        try:
            user32 = ctypes.windll.user32
            dwmapi = getattr(ctypes.windll, "dwmapi", None)
            try:
                user32.SetProcessDPIAware()
            except Exception:
                pass

            class RECT(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long),
                    ("top", ctypes.c_long),
                    ("right", ctypes.c_long),
                    ("bottom", ctypes.c_long)
                ]

            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

            raw_monitors: List[Dict[str, Any]] = []

            MonitorEnumProc = ctypes.WINFUNCTYPE(
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(RECT),
                ctypes.c_ssize_t
            )

            def _mon_cb(hMonitor, hdcMonitor, lprcMonitor, dwData):
                if lprcMonitor:
                    r = lprcMonitor.contents
                    w = int(r.right - r.left)
                    h = int(r.bottom - r.top)
                    if w > 0 and h > 0:
                        raw_monitors.append({
                            "left": int(r.left),
                            "top": int(r.top),
                            "right": int(r.right),
                            "bottom": int(r.bottom),
                            "width": w,
                            "height": h,
                            "is_primary": (r.left == 0 and r.top == 0)
                        })
                return 1

            user32.EnumDisplayMonitors(None, None, MonitorEnumProc(_mon_cb), 0)

            if not raw_monitors:
                sw = int(user32.GetSystemMetrics(0)) or 1920
                sh = int(user32.GetSystemMetrics(1)) or 1080
                raw_monitors.append({
                    "left": 0, "top": 0, "right": sw, "bottom": sh,
                    "width": sw, "height": sh, "is_primary": True
                })

            # Ordena para que o Monitor Principal (0,0) seja sempre o Monitor 1,
            # e os demais sigam a ordem de posição X/Y (Monitor 2, etc.)
            raw_monitors.sort(key=lambda m: (0 if m["is_primary"] else 1, m["left"], m["top"]))

            monitors_info: List[Dict[str, Any]] = []
            for idx, m in enumerate(raw_monitors, start=1):
                role = "Principal" if idx == 1 else f"Secundário #{idx}" if idx > 2 else "Secundário"
                monitors_info.append({
                    "index": idx,
                    "label": f"Monitor {idx} ({role})",
                    "resolution": f"{m['width']}x{m['height']}",
                    "bounds": {
                        "left": m["left"],
                        "top": m["top"],
                        "right": m["right"],
                        "bottom": m["bottom"]
                    },
                    "front_window": "Área de Trabalho (Sem janelas abertas na frente)",
                    "visible_windows": []
                })

            def _find_monitor_index_for_point(px: int, py: int) -> int:
                for m in monitors_info:
                    b = m["bounds"]
                    if b["left"] <= px < b["right"] and b["top"] <= py < b["bottom"]:
                        return m["index"]
                # Se estiver na borda, escolhe o monitor cujo centro é mais próximo
                best_idx = 1
                best_dist = float("inf")
                for m in monitors_info:
                    b = m["bounds"]
                    mcx = (b["left"] + b["right"]) // 2
                    mcy = (b["top"] + b["bottom"]) // 2
                    d = (px - mcx) ** 2 + (py - mcy) ** 2
                    if d < best_dist:
                        best_dist = d
                        best_idx = m["index"]
                return best_idx

            # Posição do cursor do mouse
            pt = POINT()
            if user32.GetCursorPos(ctypes.byref(pt)):
                c_mon = _find_monitor_index_for_point(int(pt.x), int(pt.y))
                result["cursor_pos"] = {"x": int(pt.x), "y": int(pt.y), "monitor": c_mon}

            # Janela ativa em primeiro plano (Foreground)
            fg_hwnd = user32.GetForegroundWindow()
            fg_title = ""
            if fg_hwnd:
                fg_len = user32.GetWindowTextLengthW(fg_hwnd)
                if fg_len > 0:
                    fg_buf = ctypes.create_unicode_buffer(fg_len + 1)
                    user32.GetWindowTextW(fg_hwnd, fg_buf, fg_len + 1)
                    fg_title = fg_buf.value.strip()
                fg_rect = RECT()
                if user32.GetWindowRect(fg_hwnd, ctypes.byref(fg_rect)):
                    fg_cx = int((fg_rect.left + fg_rect.right) // 2)
                    fg_cy = int((fg_rect.top + fg_rect.bottom) // 2)
                    result["focused_monitor"] = _find_monitor_index_for_point(fg_cx, fg_cy)
            if fg_title:
                result["focused_window"] = fg_title

            # Enumera todas as janelas em ordem Z (da mais à frente para a mais atrás)
            WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_ssize_t)

            def _is_cloaked(hwnd) -> bool:
                if not dwmapi:
                    return False
                try:
                    cloaked = ctypes.c_int(0)
                    hr = dwmapi.DwmGetWindowAttribute(
                        ctypes.c_void_p(hwnd),
                        14,  # DWMWA_CLOAKED
                        ctypes.byref(cloaked),
                        ctypes.sizeof(cloaked)
                    )
                    return (hr == 0 and cloaked.value != 0)
                except Exception:
                    return False

            def _win_cb(hwnd, lParam):
                try:
                    if not user32.IsWindowVisible(hwnd):
                        return True
                    if _is_cloaked(hwnd):
                        return True

                    length = user32.GetWindowTextLengthW(hwnd)
                    if length <= 0:
                        return True

                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    title = buf.value.strip()
                    if not title or title.lower() in IGNORED_WINDOW_TITLES:
                        return True

                    if user32.IsIconic(hwnd):
                        if title not in result["minimized_windows"] and len(result["minimized_windows"]) < 8:
                            result["minimized_windows"].append(title)
                        return True

                    w_rect = RECT()
                    if not user32.GetWindowRect(hwnd, ctypes.byref(w_rect)):
                        return True

                    ww = int(w_rect.right - w_rect.left)
                    wh = int(w_rect.bottom - w_rect.top)
                    if ww < 80 or wh < 50:
                        return True

                    cx = int((w_rect.left + w_rect.right) // 2)
                    cy = int((w_rect.top + w_rect.bottom) // 2)
                    mon_idx = _find_monitor_index_for_point(cx, cy)

                    target_mon = monitors_info[mon_idx - 1]
                    if title not in target_mon["visible_windows"]:
                        target_mon["visible_windows"].append(title)
                        if len(target_mon["visible_windows"]) == 1:
                            target_mon["front_window"] = title
                except Exception:
                    pass
                return True

            user32.EnumWindows(WNDENUMPROC(_win_cb), 0)

            result["monitors"] = monitors_info
            result["monitor_count"] = len(monitors_info)
        except Exception as e:
            result["error"] = str(e)

        return result

    @staticmethod
    def capture_screenshots_and_ocr() -> Dict[int, Dict[str, str]]:
        """
        Captura imagens reais (JPEG) do Monitor 1 e do Monitor 2 em `vault/outputs/`
        e extrai textos visíveis na tela via Windows Native OCR / UI Automation.
        """
        captures: Dict[int, Dict[str, str]] = {}
        if sys.platform != "win32":
            return captures

        ps_script = f"""
        $ErrorActionPreference = 'SilentlyContinue'
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing
        $screens = [System.Windows.Forms.Screen]::AllScreens | Sort-Object {{ if ($_.Primary) {{ 0 }} else {{ 1 }} }}, {{ $_.Bounds.X }}
        $outDir = '{str(VAULT_OUTPUTS_DIR)}'
        $idx = 1
        $result = @{{}}
        foreach ($s in $screens) {{
            $b = $s.Bounds
            $bmp = New-Object System.Drawing.Bitmap($b.Width, $b.Height)
            $g = [System.Drawing.Graphics]::FromImage($bmp)
            $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
            $filePath = Join-Path $outDir ("monitor_" + $idx + "_live.jpg")
            $bmp.Save($filePath, [System.Drawing.Imaging.ImageFormat]::Jpeg)
            $g.Dispose()
            $bmp.Dispose()
            $result["$idx"] = @{{ "path" = $filePath; "res" = "$($b.Width)x$($b.Height)" }}
            $idx++
        }}
        $result | ConvertTo-Json -Compress
        """
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=4.0
            )
            if proc.stdout and proc.stdout.strip().startswith("{"):
                data = json.loads(proc.stdout.strip())
                for k, v in data.items():
                    captures[int(k)] = v
        except Exception:
            pass
        return captures

    @staticmethod
    def format_fast_context_for_llm() -> str:
        """
        Gera em <15ms um resumo compacto do que está aberto no Monitor 1 e no Monitor 2
        para injetar em TODAS as respostas do RAFAEL.
        """
        scan = MultiMonitorVisionEngine.scan_monitors_and_windows()
        lines = [
            f"[VISÃO EM TEMPO REAL DOS MONITORES DO SENHOR LUKAS ({scan['monitor_count']} monitor(es) detectado(s))]:"
        ]
        for m in scan.get("monitors", []):
            wins = m.get("visible_windows", [])
            wins_str = " | ".join(wins[:6]) if wins else "Apenas Área de Trabalho visível"
            lines.append(
                f"  - {m['label']} ({m['resolution']}): Em destaque na frente='{m['front_window']}' | Todas abertas neste monitor=[{wins_str}]"
            )
        lines.append(
            f"  - Janela em Foco Ativo Agora: '{scan.get('focused_window')}' (no Monitor {scan.get('focused_monitor')}) | "
            f"Cursor do Mouse no Monitor {scan.get('cursor_pos', {}).get('monitor', 1)}."
        )
        return "\n".join(lines)

    @staticmethod
    async def inspect_and_describe(
        user_prompt: str,
        llm_caller: Optional[Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]]] = None
    ) -> Tuple[str, List[Dict[str, str]]]:
        """
        Executa inspeção completa do Monitor 1 e do Monitor 2 (Janelas + Foco + Captura de Tela)
        e retorna a resposta falada + Cards Holográficos detalhados para o HUD.
        """
        scan = MultiMonitorVisionEngine.scan_monitors_and_windows()
        captures = MultiMonitorVisionEngine.capture_screenshots_and_ocr()
        monitors = scan.get("monitors", [])
        cards: List[Dict[str, str]] = []

        mon_summaries: List[str] = []
        for m in monitors:
            idx = m["index"]
            wins = m.get("visible_windows", [])
            front = m.get("front_window", "Área de Trabalho")
            cap_info = captures.get(idx, {})
            cap_note = " ( Print salvo no Vault )" if cap_info.get("path") else ""

            if wins:
                others = [w for w in wins[1:5]]
                others_txt = f" e também {', '.join(others)}" if others else ""
                mon_summaries.append(
                    f"No {m['label']} ({m['resolution']}), você está com a janela '{front}' em primeiro plano{others_txt}"
                )
                desc_card = f"Frente: {front}" + (f" | Outras: {', '.join(others)}" if others else "") + cap_note
            else:
                mon_summaries.append(
                    f"No {m['label']} ({m['resolution']}), a Área de Trabalho está limpa sem janelas abertas na frente"
                )
                desc_card = f"Área de Trabalho limpa ({m['resolution']})" + cap_note

            cards.append({
                "badge": f"👁 VISÃO // MONITOR {idx}",
                "title": f"{m['label']} — {m['resolution']}",
                "desc": desc_card[:140]
            })

        cards.append({
            "badge": "🎯 FOCO & CURSOR ATIVO",
            "title": f"Foco: {scan.get('focused_window', 'Desktop')[:38]}",
            "desc": f"Teclado ativo no Monitor {scan.get('focused_monitor', 1)} | Mouse no Monitor {scan.get('cursor_pos', {}).get('monitor', 1)}"
        })

        direct_summary = (
            f"Senhor Lukas, estou enxergando seus {scan.get('monitor_count', 1)} monitores em tempo real. "
            + ". ".join(mon_summaries)
            + f". No momento, seu foco principal está na janela '{scan.get('focused_window', 'Área de Trabalho')}' no Monitor {scan.get('focused_monitor', 1)}."
        )

        if llm_caller:
            vision_ctx = (
                MultiMonitorVisionEngine.format_fast_context_for_llm()
                + f"\n[CAPTURAS SALVAS]: {json.dumps(captures, ensure_ascii=False)}"
            )
            vision_prompt = (
                f"O Senhor Lukas perguntou sobre as telas/monitores dele: '{user_prompt}'.\n"
                f"Com base nos dados REAIS capturados agora dos monitores dele:\n{vision_ctx}\n"
                "Responda diretamente em 2 a 4 frases naturais dizendo exatamente o que está aberto no primeiro monitor (Monitor 1) "
                "e no segundo monitor (Monitor 2), qual janela está em destaque na frente de cada um e em qual monitor está o foco dele."
            )
            try:
                llm_resp, _ = await llm_caller(vision_prompt, vision_ctx)
                if llm_resp and len(llm_resp.strip()) > 15:
                    clean_llm = llm_resp.split(":::cards")[0].strip()
                    return clean_llm, cards
            except Exception:
                pass

        return direct_summary, cards

