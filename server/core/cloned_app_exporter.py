"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // STAGING, EXPLICIT APPROVAL & MULTIPLATFORM EXPORTER (PC & CELULAR)
═══════════════════════════════════════════════════════════════════════════════════════════
Gerencia:
  1. Isolamento em Staging (`vault/outputs/apps/<slug>/`) — nenhum aplicativo é gravado
     em `<CLONED_APPS_EXPORT_DIR>` antes da aprovação explícita do usuário.
  2. Geração de bundle PWA instalável no celular (Android/iOS):
     - `manifest.webmanifest`
     - `sw.js` (Service Worker funcional com cache offline/network-first)
     - `icons/icon-192.png` e `icons/icon-512.png` (imagens PNG reais 192x192 e 512x512 com IHDR/IDAT/IEND válidos)
     - Meta tags mobile (`apple-mobile-web-app-capable`, `theme-color`, `apple-touch-icon`)
  3. Exportação Multiplataforma após aprovação explícita (`POST /api/clones/:slug/approve-export`
     ou comando `"aprovar clone <nome>"`):
     - `<CLONED_APPS_EXPORT_DIR>\<slug>\` (Bundle Web + PWA completo)
     - `<CLONED_APPS_EXPORT_DIR>\<slug>\pc\Instalar_no_PC.bat` + `pc\electron\package.json`, `main.js` e `build-exe.bat`
     - `<CLONED_APPS_EXPORT_DIR>\<slug>\mobile\capacitor.config.json`, `package.json` e `build-apk.bat`
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import struct
import time
import urllib.parse
import urllib.request
import zlib
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from dotenv import load_dotenv
    _CORE_DIR = Path(__file__).resolve().parent
    load_dotenv(_CORE_DIR.parent / ".env", override=False)
    load_dotenv(_CORE_DIR.parent.parent / ".env", override=False)
except Exception:
    pass


DEFAULT_EXPORT_DIR = r"C:\Users\LUCAS\Documents\Aplicativos Clonados"


class ClonedAppExporter:
    """Gerenciador de Staging, Empacotamento PWA/PC/Android e Exportação Aprovada."""

    PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
    STAGING_APPS_DIR = PROJECT_ROOT / "vault" / "outputs" / "apps"
    EXPORT_CONFIG_FILE = PROJECT_ROOT / "vault" / "outputs" / "_export_config.json"

    @classmethod
    def get_local_lan_ip(cls) -> str:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.5)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            if ip and not ip.startswith("127."):
                return ip
        except Exception:
            pass
        return "127.0.0.1"

    @classmethod
    def get_export_base_dir(cls) -> Path:
        # 1. Check runtime override saved from Cockpit if present
        if cls.EXPORT_CONFIG_FILE.exists():
            try:
                cfg = json.loads(cls.EXPORT_CONFIG_FILE.read_text(encoding="utf-8"))
                custom_dir = (cfg.get("export_dir") or "").strip()
                if custom_dir:
                    p = Path(custom_dir)
                    p.mkdir(parents=True, exist_ok=True)
                    return p
            except Exception:
                pass
        # 2. Check environment variable CLONED_APPS_EXPORT_DIR
        env_dir = (os.getenv("CLONED_APPS_EXPORT_DIR") or DEFAULT_EXPORT_DIR).strip()
        p = Path(env_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @classmethod
    def set_export_base_dir(cls, new_dir: str) -> Dict[str, Any]:
        cleaned = (new_dir or DEFAULT_EXPORT_DIR).strip()
        target = Path(cleaned)
        target.mkdir(parents=True, exist_ok=True)
        cls.EXPORT_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        cls.EXPORT_CONFIG_FILE.write_text(
            json.dumps({"export_dir": str(target), "updated_at": datetime.now().isoformat()}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.environ["CLONED_APPS_EXPORT_DIR"] = str(target)
        return {"ok": True, "export_dir": str(target)}

    @staticmethod
    def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
        h = (hex_color or "#00F0FF").lstrip("#").strip()
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) != 6:
            return (0, 240, 255)
        try:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        except Exception:
            return (0, 240, 255)

    @classmethod
    def generate_real_png_icon(cls, width: int, height: int, primary_hex: str = "#00F0FF", bg_hex: str = "#0A0E17") -> bytes:
        """
        Gera um arquivo binário PNG 100% real e válido (assinatura PNG + IHDR + IDAT comprimido + IEND)
        com dimensões exatas `width x height` (ex: 192x192 ou 512x512), gradiente da marca e emblema central.
        """
        pr, pg, pb = cls._hex_to_rgb(primary_hex)
        br, bg_g, bb = cls._hex_to_rgb(bg_hex)

        raw_rows = bytearray()
        cx, cy = width / 2.0, height / 2.0
        outer_r = min(width, height) * 0.36
        inner_r = min(width, height) * 0.20
        ring_r = min(width, height) * 0.28
        border_margin = max(6, int(min(width, height) * 0.06))

        for y in range(height):
            raw_rows.append(0)  # Filtro PNG None (0) no início de cada scanline
            fy = y / max(1, height - 1)
            dy = y - cy
            dy2 = dy * dy
            for x in range(width):
                fx = x / max(1, width - 1)
                dx = x - cx
                dist2 = dx * dx + dy2

                # Moldura externa ou emblema circular central
                is_border = (
                    x < border_margin or x >= width - border_margin or
                    y < border_margin or y >= height - border_margin
                )
                if dist2 <= inner_r * inner_r:
                    r, g, b = pr, pg, pb
                elif abs(dist2 - (ring_r * ring_r)) <= (min(width, height) * 1.4):
                    r, g, b = min(255, pr + 45), min(255, pg + 45), min(255, pb + 45)
                elif dist2 <= outer_r * outer_r:
                    mix = 0.35
                    r = int(br * (1 - mix) + pr * mix)
                    g = int(bg_g * (1 - mix) + pg * mix)
                    b = int(bb * (1 - mix) + pb * mix)
                elif is_border:
                    r, g, b = pr, pg, pb
                else:
                    grad = 0.22 * (fx * 0.5 + fy * 0.5)
                    r = min(255, int(br + pr * grad))
                    g = min(255, int(bg_g + pg * grad))
                    b = min(255, int(bb + pb * grad))
                raw_rows.extend((r, g, b, 255))

        def _make_chunk(chunk_type: bytes, data: bytes) -> bytes:
            crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

        png_sig = b"\x89PNG\r\n\x1a\n"
        # bit depth = 8, color type = 6 (RGBA), compression = 0, filter = 0, interlace = 0
        ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
        compressed = zlib.compress(bytes(raw_rows), level=6)
        return (
            png_sig
            + _make_chunk(b"IHDR", ihdr_data)
            + _make_chunk(b"IDAT", compressed)
            + _make_chunk(b"IEND", b"")
        )

    @classmethod
    def ensure_pwa_assets_in_bundle(
        cls,
        app_dir: Path,
        app_title: str,
        slug: str,
        theme_color: str = "#00F0FF",
        bg_color: str = "#0A0E17",
    ) -> Dict[str, Any]:
        """
        Injeta no bundle web (`app_dir`):
          - `manifest.webmanifest`
          - `sw.js`
          - `icons/icon-192.png` (PNG real 192x192)
          - `icons/icon-512.png` (PNG real 512x512)
          - Meta tags mobile e registro do Service Worker em `index.html`
        """
        app_dir = Path(app_dir)
        app_dir.mkdir(parents=True, exist_ok=True)
        icons_dir = app_dir / "icons"
        icons_dir.mkdir(parents=True, exist_ok=True)

        # 1. Ícones PNG reais 192x192 e 512x512 + ícone ICO nativo Windows (app.ico)
        icon_192_path = icons_dir / "icon-192.png"
        icon_512_path = icons_dir / "icon-512.png"
        icon_ico_path = icons_dir / "app.ico"
        icon_192_bytes = cls.generate_real_png_icon(192, 192, theme_color, bg_color)
        icon_512_bytes = cls.generate_real_png_icon(512, 512, theme_color, bg_color)
        icon_192_path.write_bytes(icon_192_bytes)
        icon_512_path.write_bytes(icon_512_bytes)
        # Empacota o PNG 192x192 em contêiner ICO padrão Windows (ICONDIR + ICONDIRENTRY + PNG payload)
        ico_header = struct.pack("<HHH", 0, 1, 1)
        ico_entry = struct.pack("<BBBBHHII", 192, 192, 0, 0, 1, 32, len(icon_192_bytes), 22)
        icon_ico_path.write_bytes(ico_header + ico_entry + icon_192_bytes)

        # 2. manifest.webmanifest válido
        manifest_data = {
            "name": f"{app_title} — J.A.R.V.I.S. App",
            "short_name": app_title[:24],
            "description": f"Aplicativo multiplataforma {app_title} gerado e validado pelo J.A.R.V.I.S. OS.",
            "start_url": "./index.html",
            "scope": "./",
            "display": "standalone",
            "orientation": "any",
            "background_color": bg_color,
            "theme_color": theme_color,
            "icons": [
                {
                    "src": "./icons/icon-192.png",
                    "sizes": "192x192",
                    "type": "image/png",
                    "purpose": "any maskable",
                },
                {
                    "src": "./icons/icon-512.png",
                    "sizes": "512x512",
                    "type": "image/png",
                    "purpose": "any maskable",
                },
            ],
        }
        manifest_path = app_dir / "manifest.webmanifest"
        manifest_path.write_text(json.dumps(manifest_data, ensure_ascii=False, indent=2), encoding="utf-8")

        # 3. sw.js (Service Worker funcional com cache)
        sw_code = f"""const CACHE_NAME = 'jarvis-pwa-{slug}-v1';
const CORE_ASSETS = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icons/icon-192.png',
  './icons/icon-512.png'
];

self.addEventListener('install', (event) => {{
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(CORE_ASSETS)).then(() => self.skipWaiting())
  );
}});

self.addEventListener('activate', (event) => {{
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
    )).then(() => self.clients.claim())
  );
}});

self.addEventListener('fetch', (event) => {{
  if (event.request.method !== 'GET') return;
  event.respondWith(
    fetch(event.request)
      .then((networkResp) => {{
        if (networkResp && networkResp.status === 200 && event.request.url.startsWith(self.location.origin)) {{
          const respClone = networkResp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, respClone));
        }}
        return networkResp;
      }})
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match('./index.html')))
  );
}});
"""
        sw_path = app_dir / "sw.js"
        sw_path.write_text(sw_code, encoding="utf-8")

        # 4. Injeta meta tags mobile + manifest + Service Worker em index.html
        index_path = app_dir / "index.html"
        if index_path.exists():
            html_txt = index_path.read_text(encoding="utf-8", errors="ignore")
            pwa_head_tags = (
                f'\n  <meta name="theme-color" content="{theme_color}" />\n'
                '  <meta name="apple-mobile-web-app-capable" content="yes" />\n'
                '  <meta name="mobile-web-app-capable" content="yes" />\n'
                '  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />\n'
                f'  <meta name="apple-mobile-web-app-title" content="{app_title[:24]}" />\n'
                '  <link rel="manifest" href="./manifest.webmanifest" />\n'
                '  <link rel="apple-touch-icon" href="./icons/icon-192.png" />\n'
            )
            if 'rel="manifest"' not in html_txt:
                if "</head>" in html_txt:
                    html_txt = html_txt.replace("</head>", pwa_head_tags + "</head>", 1)
                else:
                    html_txt = pwa_head_tags + html_txt

            sw_reg_script = """
  <script>
    if ('serviceWorker' in navigator) {
      window.addEventListener('load', function() {
        navigator.serviceWorker.register('./sw.js').catch(function() {});
      });
    }
  </script>
"""
            if "serviceWorker.register" not in html_txt:
                if "</body>" in html_txt:
                    html_txt = html_txt.replace("</body>", sw_reg_script + "</body>", 1)
                else:
                    html_txt = html_txt + sw_reg_script
            index_path.write_text(html_txt, encoding="utf-8")

        return {
            "manifest": str(manifest_path),
            "sw": str(sw_path),
            "icon_192": str(icon_192_path),
            "icon_512": str(icon_512_path),
            "icon_ico": str(icon_ico_path),
            "icon_192_bytes": len(icon_192_bytes),
            "icon_512_bytes": len(icon_512_bytes),
        }

    @classmethod
    def register_staging_clone(
        cls,
        slug: str,
        app_title: str,
        theme_color: str = "#00F0FF",
        bg_color: str = "#0A0E17",
        swarm_execution_meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Prepara o aplicativo em Staging (`vault/outputs/apps/<slug>/`) com assets PWA completos
        e registra `STAGING_STATUS.json` com `approved=False` (bloqueando gravação em `CLONED_APPS_EXPORT_DIR`
        até aprovação explícita do usuário).
        """
        app_dir = cls.STAGING_APPS_DIR / slug
        pwa_info = cls.ensure_pwa_assets_in_bundle(app_dir, app_title, slug, theme_color, bg_color)
        lan_ip = cls.get_local_lan_ip()
        staging_url = f"http://localhost:8080/apps/{slug}/"
        mobile_lan_url = f"http://{lan_ip}:8080/apps/{slug}/"
        qr_code_url = f"https://api.qrserver.com/v1/create-qr-code/?size=220x220&data={urllib.parse.quote(mobile_lan_url)}"

        status_data = {
            "slug": slug,
            "title": app_title,
            "status": "STAGING_PENDING_APPROVAL",
            "approved": False,
            "created_at": datetime.now().isoformat(),
            "approved_at": None,
            "staging_dir": str(app_dir),
            "staging_url": staging_url,
            "mobile_lan_url": mobile_lan_url,
            "qr_code_url": qr_code_url,
            "target_export_base_dir": str(cls.get_export_base_dir()),
            "exported_dir": None,
            "pwa": pwa_info,
            "swarm_execution": swarm_execution_meta or {},
        }
        (app_dir / "STAGING_STATUS.json").write_text(
            json.dumps(status_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return status_data

    @classmethod
    def _build_pc_wrappers(cls, export_dir: Path, slug: str, app_title: str, mobile_lan_url: str) -> Dict[str, str]:
        pc_dir = export_dir / "pc"
        electron_dir = pc_dir / "electron"
        electron_dir.mkdir(parents=True, exist_ok=True)

        safe_title = re.sub(r'[\\/:*?"<>|]+', "", app_title).strip() or slug
        # 1. Instalar_no_PC.bat (Cria atalho .lnk na Área de Trabalho abrindo em janela dedicada estilo app nativo)
        bat_installer = f"""@echo off
chcp 65001 >nul
title Instalador Desktop — {safe_title} (J.A.R.V.I.S. OS)
echo ============================================================================
echo   INSTALANDO {safe_title.upper()} NO SEU PC (ATALHO + JANELA DEDICADA NATIVA)
echo ============================================================================

set "APP_ROOT=%~dp0.."
for %%I in ("%APP_ROOT%") do set "APP_ROOT=%%~fI"
set "INDEX_HTML=%APP_ROOT%\\index.html"
set "DESKTOP_DIR=%USERPROFILE%\\Desktop"
set "SHORTCUT_PATH=%DESKTOP_DIR%\\{safe_title}.lnk"

set "BROWSER_EXE=msedge.exe"
if exist "%ProgramFiles(x86)%\\Microsoft\\Edge\\Application\\msedge.exe" set "BROWSER_EXE=%ProgramFiles(x86)%\\Microsoft\\Edge\\Application\\msedge.exe"
if exist "%ProgramFiles%\\Google\\Chrome\\Application\\chrome.exe" set "BROWSER_EXE=%ProgramFiles%\\Google\\Chrome\\Application\\chrome.exe"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; ^
   $s = $ws.CreateShortcut('%SHORTCUT_PATH%'); ^
   $s.TargetPath = '%BROWSER_EXE%'; ^
   $s.Arguments = '--app=\"file:///' + ('%INDEX_HTML%' -replace '\\\\','/') + '\" --window-size=1280,820'; ^
   $s.WorkingDirectory = '%APP_ROOT%'; ^
   if (Test-Path '%APP_ROOT%\\icons\\app.ico') {{ $s.IconLocation = '%APP_ROOT%\\icons\\app.ico,0' }} else {{ $s.IconLocation = '%BROWSER_EXE%,0' }}; ^
   $s.Description = '{safe_title} - Aplicativo Desktop J.A.R.V.I.S.'; ^
   $s.Save()"

echo.
echo [OK] Atalho criado na Area de Trabalho: "%SHORTCUT_PATH%"
echo [OK] Iniciando {safe_title} em janela dedicada...
start "" "%BROWSER_EXE%" --app="http://localhost:8080/apps/{slug}/" --window-size=1280,820
exit /b 0
"""
        inst_bat_path = pc_dir / "Instalar_no_PC.bat"
        inst_bat_path.write_text(bat_installer, encoding="utf-8")

        # 2. electron/package.json
        electron_pkg = {
            "name": f"jarvis-{slug.replace('_', '-')}-desktop",
            "version": "1.0.0",
            "description": f"{app_title} — Aplicativo Desktop Nativo Windows (.exe)",
            "main": "main.js",
            "scripts": {
                "start": "electron .",
                "build:exe": "npx --yes electron-packager . --platform=win32 --arch=x64 --out=dist --overwrite"
            },
            "devDependencies": {
                "electron": "^33.0.0"
            }
        }
        el_pkg_path = electron_dir / "package.json"
        el_pkg_path.write_text(json.dumps(electron_pkg, ensure_ascii=False, indent=2), encoding="utf-8")

        # 3. electron/main.js
        el_main_js = f"""const {{ app, BrowserWindow }} = require('electron');
const path = require('path');

function createWindow() {{
  const win = new BrowserWindow({{
    width: 1280,
    height: 820,
    minWidth: 390,
    minHeight: 640,
    title: {json.dumps(app_title)},
    icon: path.join(__dirname, '..', '..', 'icons', 'icon-512.png'),
    autoHideMenuBar: true,
    backgroundColor: '#0A0E17',
    webPreferences: {{
      nodeIntegration: false,
      contextIsolation: true
    }}
  }});
  win.loadFile(path.join(__dirname, '..', '..', 'index.html'));
}}

app.whenReady().then(createWindow);
app.on('window-all-closed', () => {{
  if (process.platform !== 'darwin') app.quit();
}});
"""
        (electron_dir / "main.js").write_text(el_main_js, encoding="utf-8")

        # 4. electron/build-exe.bat
        build_exe_bat = f"""@echo off
chcp 65001 >nul
title Compilador Nativo Windows (.EXE) — {safe_title}
cd /d "%~dp0"
echo ============================================================================
echo   GERANDO EXECUTAVEL NATIVO (.EXE) PARA {safe_title.upper()}
echo ============================================================================
call npm install
call npx --yes electron-packager . "{safe_title}" --platform=win32 --arch=x64 --out=dist --overwrite
echo.
echo [OK] Executavel .exe gerado na pasta: "%~dp0dist"
pause
"""
        build_exe_path = electron_dir / "build-exe.bat"
        build_exe_path.write_text(build_exe_bat, encoding="utf-8")

        return {
            "pc_installer_bat": str(inst_bat_path),
            "electron_package_json": str(el_pkg_path),
            "electron_build_exe_bat": str(build_exe_path),
        }

    @classmethod
    def _build_mobile_capacitor_wrappers(cls, export_dir: Path, slug: str, app_title: str) -> Dict[str, str]:
        mobile_dir = export_dir / "mobile"
        mobile_dir.mkdir(parents=True, exist_ok=True)
        clean_id = re.sub(r"[^a-z0-9]", "", slug.lower()) or "clonedapp"

        # 1. capacitor.config.json apontando para o bundle web gerado (..)
        cap_config = {
            "appId": f"com.jarvis.cloned.{clean_id}",
            "appName": app_title,
            "webDir": "..",
            "bundledWebRuntime": False,
            "server": {
                "androidScheme": "https"
            }
        }
        cap_cfg_path = mobile_dir / "capacitor.config.json"
        cap_cfg_path.write_text(json.dumps(cap_config, ensure_ascii=False, indent=2), encoding="utf-8")

        # 2. mobile/package.json
        mob_pkg = {
            "name": f"jarvis-{slug.replace('_', '-')}-mobile",
            "version": "1.0.0",
            "description": f"{app_title} — Projeto Android Nativo Capacitor (.APK)",
            "scripts": {
                "cap:add": "npx cap add android",
                "cap:sync": "npx cap sync android",
                "build:apk": "build-apk.bat"
            },
            "dependencies": {
                "@capacitor/android": "^6.0.0",
                "@capacitor/cli": "^6.0.0",
                "@capacitor/core": "^6.0.0"
            }
        }
        mob_pkg_path = mobile_dir / "package.json"
        mob_pkg_path.write_text(json.dumps(mob_pkg, ensure_ascii=False, indent=2), encoding="utf-8")

        # 3. mobile/build-apk.bat
        build_apk_bat = f"""@echo off
chcp 65001 >nul
title Compilador Android (.APK) — {app_title}
cd /d "%~dp0"
echo ============================================================================
echo   COMPILANDO PACOTE ANDROID (.APK) VIA CAPACITOR — {app_title.upper()}
echo ============================================================================
call npm install
if not exist "android" (
  call npx cap add android
)
call npx cap sync android
if exist "android\\gradlew.bat" (
  cd android
  call gradlew.bat assembleDebug
  echo.
  echo [OK] APK gerado em: "%~dp0android\\app\\build\\outputs\\apk\\debug\\app-debug.apk"
) else (
  echo [AVISO] Projeto Capacitor sincronizado. Abra a pasta android no Android Studio ou configure ANDROID_HOME/JAVA_HOME para gerar o APK.
)
pause
"""
        build_apk_path = mobile_dir / "build-apk.bat"
        build_apk_path.write_text(build_apk_bat, encoding="utf-8")

        return {
            "capacitor_config_json": str(cap_cfg_path),
            "mobile_package_json": str(mob_pkg_path),
            "mobile_build_apk_bat": str(build_apk_path),
        }

    @classmethod
    def approve_and_export_clone(cls, slug: str, custom_export_dir: Optional[str] = None) -> Dict[str, Any]:
        """
        Valida o bundle em Staging (`vault/outputs/apps/<slug>/`), gera os pacotes multiplataforma
        (PWA + PC Windows + Android Capacitor) e copia o conjunto completo para
        `<CLONED_APPS_EXPORT_DIR>\<slug>\`.
        """
        clean_slug = (slug or "").strip().strip("/\\")
        if not clean_slug:
            return {"ok": False, "error": "Slug do aplicativo não informado."}

        staging_dir = cls.STAGING_APPS_DIR / clean_slug
        if not staging_dir.exists() or not (staging_dir / "index.html").exists():
            # Tenta localizar por correspondência parcial do slug
            candidates = [
                d for d in cls.STAGING_APPS_DIR.iterdir()
                if d.is_dir() and (clean_slug.lower() in d.name.lower() or d.name.lower() in clean_slug.lower())
                and (d / "index.html").exists()
            ] if cls.STAGING_APPS_DIR.exists() else []
            if candidates:
                staging_dir = candidates[0]
                clean_slug = staging_dir.name
            else:
                return {"ok": False, "error": f"Aplicativo em staging não encontrado: vault/outputs/apps/{clean_slug}/index.html"}

        if custom_export_dir and custom_export_dir.strip():
            cls.set_export_base_dir(custom_export_dir.strip())

        export_base = cls.get_export_base_dir()
        export_target = export_base / clean_slug

        # Lê metadados existentes em STAGING_STATUS.json ou extrai <title> do index.html
        app_title = clean_slug.replace("_", " ").title()
        theme_color = "#00F0FF"
        bg_color = "#0A0E17"
        status_file = staging_dir / "STAGING_STATUS.json"
        staging_meta: Dict[str, Any] = {}
        if status_file.exists():
            try:
                staging_meta = json.loads(status_file.read_text(encoding="utf-8"))
                app_title = staging_meta.get("title") or app_title
            except Exception:
                pass
        else:
            try:
                html_head = (staging_dir / "index.html").read_text(encoding="utf-8", errors="ignore")[:2000]
                m_t = re.search(r"<title>([^<]+)</title>", html_head, re.IGNORECASE)
                if m_t:
                    app_title = m_t.group(1).split("—")[0].strip() or app_title
            except Exception:
                pass

        # 1. Garante que todos os artefatos PWA (manifest.webmanifest, sw.js, icons 192 e 512) existam no staging
        pwa_assets = cls.ensure_pwa_assets_in_bundle(staging_dir, app_title, clean_slug, theme_color, bg_color)

        # 2. Copia o bundle completo de staging para <CLONED_APPS_EXPORT_DIR>\<slug>\
        if export_target.exists():
            shutil.rmtree(export_target)
        shutil.copytree(staging_dir, export_target)

        lan_ip = cls.get_local_lan_ip()
        mobile_lan_url = f"http://{lan_ip}:8080/apps/{clean_slug}/"
        qr_code_url = f"https://api.qrserver.com/v1/create-qr-code/?size=220x220&data={urllib.parse.quote(mobile_lan_url)}"

        # 3. Gera os pacotes PC (Instalar_no_PC.bat + electron/) e Mobile (Capacitor)
        pc_files = cls._build_pc_wrappers(export_target, clean_slug, app_title, mobile_lan_url)
        mobile_files = cls._build_mobile_capacitor_wrappers(export_target, clean_slug, app_title)

        # 4. Atualiza STAGING_STATUS.json como APPROVED_AND_EXPORTED
        now_iso = datetime.now().isoformat()
        staging_meta.update({
            "slug": clean_slug,
            "title": app_title,
            "status": "APPROVED_AND_EXPORTED",
            "approved": True,
            "approved_at": now_iso,
            "staging_dir": str(staging_dir),
            "staging_url": f"http://localhost:8080/apps/{clean_slug}/",
            "mobile_lan_url": mobile_lan_url,
            "qr_code_url": qr_code_url,
            "exported_dir": str(export_target),
            "pwa": pwa_assets,
            "pc": pc_files,
            "mobile": mobile_files,
        })
        status_json = json.dumps(staging_meta, ensure_ascii=False, indent=2)
        (staging_dir / "STAGING_STATUS.json").write_text(status_json, encoding="utf-8")
        (export_target / "STAGING_STATUS.json").write_text(status_json, encoding="utf-8")

        exported_files = sorted([
            str(p.relative_to(export_target)).replace("\\", "/")
            for p in export_target.rglob("*") if p.is_file()
        ])

        return {
            "ok": True,
            "slug": clean_slug,
            "title": app_title,
            "status": "APPROVED_AND_EXPORTED",
            "approved": True,
            "approved_at": now_iso,
            "staging_dir": str(staging_dir),
            "exported_dir": str(export_target),
            "staging_url": f"http://localhost:8080/apps/{clean_slug}/",
            "mobile_lan_url": mobile_lan_url,
            "qr_code_url": qr_code_url,
            "exported_files": exported_files,
            "pc": pc_files,
            "mobile": mobile_files,
        }

    @classmethod
    def extract_real_reverse_context(cls, user_prompt: str, clean_entity: str) -> Dict[str, Any]:
        """
        Extrai evidências reais de engenharia reversa:
          - Se houver um caminho local no prompt, executa `ReaReverseEngineeringEngine.inspect_target` (`rea-agents` v6.8.0).
          - Se houver uma URL HTTP/HTTPS no prompt, faz extração real de cabeçalhos, título, meta tags,
            headings, links, scripts e tokens de cor do DOM real.
          - Carrega diretrizes da skill `replica-skill` e `reverse-engineer-anything` instaladas no projeto.
        """
        evidence: Dict[str, Any] = {
            "target_entity": clean_entity,
            "timestamp": datetime.now().isoformat(),
            "extraction_mode": "domain_and_replica_skill_analysis",
            "local_rea_inspection": None,
            "live_url_dom_extraction": None,
            "replica_skill_loaded": False,
        }

        # 1. Verifica URL explícita no prompt
        url_match = re.search(r"(https?://[^\s\"'<>]+)", user_prompt)
        if url_match:
            target_url = url_match.group(1).rstrip(".,;)")
            try:
                req = urllib.request.Request(
                    target_url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
                )
                with urllib.request.urlopen(req, timeout=10.0) as resp:
                    raw_html = resp.read(180000).decode("utf-8", errors="ignore")
                    title_m = re.search(r"<title[^>]*>([\s\S]*?)</title>", raw_html, re.IGNORECASE)
                    h1s = [re.sub(r"<[^>]+>", "", h).strip() for h in re.findall(r"<h[12][^>]*>([\s\S]*?)</h[12]>", raw_html, re.IGNORECASE)[:8]]
                    colors = list(dict.fromkeys(re.findall(r"#[0-9a-fA-F]{6}\b", raw_html)))[:12]
                    scripts_cnt = len(re.findall(r"<script\b", raw_html, re.IGNORECASE))
                    evidence["extraction_mode"] = "live_url_dom_extraction"
                    evidence["live_url_dom_extraction"] = {
                        "url": target_url,
                        "http_status": resp.status,
                        "title": title_m.group(1).strip() if title_m else clean_entity,
                        "headings": [h for h in h1s if h],
                        "detected_hex_colors": colors,
                        "scripts_count": scripts_cnt,
                        "html_bytes_sampled": len(raw_html),
                    }
            except Exception as e:
                evidence["live_url_dom_extraction"] = {"url": target_url, "error": str(e)[:160]}

        # 2. Verifica artefato local via REA (morluto/rea v6.8.0)
        try:
            from rea_bridge import ReaReverseEngineeringEngine
            local_target = ReaReverseEngineeringEngine._extract_target_path_from_prompt(user_prompt)
            if local_target and os.path.exists(local_target):
                rea_res = ReaReverseEngineeringEngine.inspect_target(local_target)
                evidence["extraction_mode"] = "rea_static_artifact_inspection"
                evidence["local_rea_inspection"] = {
                    "target": local_target,
                    "workflows_executed": rea_res.get("workflows_executed", []),
                    "saved_evidence_path": rea_res.get("saved_evidence_path"),
                }
        except Exception:
            pass

        # 3. Carrega diretrizes do Replica-Skill / Reverse-Engineer-Anything se presentes
        replica_readme = cls.PROJECT_ROOT / ".agent" / "skills" / "replica-skill" / "README.md"
        if replica_readme.exists():
            evidence["replica_skill_loaded"] = True
            evidence["replica_skill_excerpt"] = replica_readme.read_text(encoding="utf-8", errors="ignore")[:700]

        return evidence
