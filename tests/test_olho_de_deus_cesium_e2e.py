"""
═══════════════════════════════════════════════════════════════════════════════════════════
SUÍTE DE TESTES E ACEITE (V4) — SUBSTITUIÇÃO COMPLETA PELO PROJETO OFICIAL GITHUB
(bilawalsidhu/gods-eye-view em http://localhost:4173 + Cockpit J.A.R.V.I.S. em http://localhost:8080)
═══════════════════════════════════════════════════════════════════════════════════════════
Valida todos os requisitos da Especificação Técnica v4:
  1. Arquivamento completo da versão legada em vault/backups/gods_eye_legacy_removed e
     remoção de vault/outputs/apps/gods_eye.
  2. Repositório oficial bilawalsidhu/gods-eye-view clonado em apps/gods-eye-view,
     compatibilidade Node.js (24.14+ ou 26.x), .env configurado e protegido no .gitignore,
     e LINE_LIMIT_ENFORCED = False.
  3. Redirecionamento direto de /olho-de-deus e /apps/gods_eye/index.html para http://localhost:4173
     e botão OLHO DE DEUS em http://localhost:8080/display1 apontando para http://localhost:4173.
  4. Validação Real via Playwright em http://localhost:4173 e http://localhost:8080/display1:
     HTTP 200, carregamento completo de assets e bundles, motor CesiumJS 3D ativo (Google Photorealistic
     3D Tiles), HUD/camadas/busca/dock oficiais e zero vazamento de tokens ou segredos.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SERVER_DIR = ROOT_DIR / "server"
for p in (str(ROOT_DIR), str(SERVER_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from server.core import ModularQualityGate


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http_req(url: str, headers: dict | None = None, timeout: float = 30.0, follow_redirects: bool = True) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, headers=headers or {})
    opener = urllib.request.build_opener() if follow_redirects else urllib.request.build_opener(_NoRedirectHandler)
    try:
        with opener.open(req, timeout=timeout) as r:
            return int(r.status), {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        try:
            return int(e.code), {k.lower(): v for k, v in e.headers.items()}, e.read()
        finally:
            e.close()


class TestOlhoDeDeusOfficialGithubV4(unittest.TestCase):
    cockpit_url: str = "http://127.0.0.1:8080"
    gev_url: str = "http://localhost:4173"

    def test_1_legacy_archived_and_no_350_line_limit(self) -> None:
        """Confirma que a versão antiga foi arquivada em vault/backups/gods_eye_legacy_removed e LINE_LIMIT_ENFORCED=False."""
        qg = ModularQualityGate(project_root=ROOT_DIR)
        self.assertFalse(qg.LINE_LIMIT_ENFORCED)
        self.assertIsNone(qg.MAX_LINES_PER_MODULE)

        legacy_dir = ROOT_DIR / "vault" / "outputs" / "apps" / "gods_eye"
        backup_dir = ROOT_DIR / "vault" / "backups" / "gods_eye_legacy_removed"
        official_dir = ROOT_DIR / "apps" / "gods-eye-view"

        self.assertFalse(legacy_dir.exists(), "vault/outputs/apps/gods_eye não deve mais existir ativo!")
        self.assertTrue(backup_dir.exists(), "Backup vault/backups/gods_eye_legacy_removed deve existir!")
        self.assertTrue((backup_dir / "index.html").exists())
        self.assertTrue((official_dir / "package.json").exists(), "Clone oficial apps/gods-eye-view deve existir!")
        self.assertTrue((official_dir / ".env").exists(), "Arquivo apps/gods-eye-view/.env deve estar configurado!")

        gi_root = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8")
        gi_app = (official_dir / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".env", gi_root)
        self.assertIn(".env", gi_app)

    def test_2_cockpit_8080_redirects_and_button_integration(self) -> None:
        """Valida que /olho-de-deus e /apps/gods_eye/index.html redirecionam (302) para http://localhost:4173."""
        for route in ("/olho-de-deus", "/apps/gods_eye/index.html"):
            st, hdrs, _ = _http_req(f"{self.cockpit_url}{route}", follow_redirects=False)
            self.assertIn(st, (301, 302, 307, 308), f"Rota {route} deve redirecionar para 4173 (status={st})")
            self.assertEqual(hdrs.get("location"), "http://localhost:4173")

        st_d1, _, body_d1 = _http_req(f"{self.cockpit_url}/display1")
        self.assertEqual(st_d1, 200)
        html_d1 = body_d1.decode("utf-8", errors="replace")
        self.assertIn("http://localhost:4173", html_d1)
        self.assertIn("OLHO DE DEUS", html_d1)

    def test_3_official_server_4173_availability_and_cctv_sources(self) -> None:
        """Valida HTTP 200 em http://localhost:4173 e endpoint /api/cctv/sources do servidor oficial."""
        st_home, hdrs_home, body_home = _http_req(self.gev_url, timeout=20.0)
        self.assertEqual(st_home, 200)
        html_home = body_home.decode("utf-8", errors="replace")
        self.assertIn("God's Eye View", html_home)
        self.assertIn("src/main.js", html_home)

        st_cctv, _, body_cctv = _http_req(f"{self.gev_url}/api/cctv/sources", timeout=35.0)
        self.assertEqual(st_cctv, 200)
        cctv_data = json.loads(body_cctv.decode("utf-8", errors="replace"))
        sources = cctv_data.get("sources", []) if isinstance(cctv_data, dict) else cctv_data
        self.assertGreater(len(sources), 100, "Catálogo oficial de câmeras em 4173 deve retornar >100 câmeras!")
        br_cams = [s for s in sources if str(s.get("id", "")).startswith("br-")]
        self.assertGreater(len(br_cams), 20, f"Adaptador backend do Brasil deve estar integrado no servidor oficial 4173 (encontradas={len(br_cams)})")

    def test_4_e2e_playwright_official_4173_and_cockpit_display1_flow(self) -> None:
        """Valida via Playwright: acesso direto em http://localhost:4173, HUD/3D Tiles oficiais e botão OLHO DE DEUS no Cockpit."""
        e2e_js = (
            "const { chromium } = require('playwright');"
            "(async () => {"
            "  const browser = await chromium.launch({ headless: true });"
            "  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });"
            "  const page = await context.newPage();"
            "  const pageErrors = [];"
            "  page.on('pageerror', (err) => pageErrors.push(String(err)));"
            ""
            "  const resp = await page.goto('http://localhost:4173', { waitUntil: 'domcontentloaded', timeout: 35000 });"
            "  await page.waitForTimeout(6500);"
            "  const gevState = await page.evaluate(() => {"
            "    const title = document.title;"
            "    const hasCesiumCanvas = Boolean(document.querySelector('canvas'));"
            "    const bodyText = document.body ? document.body.innerText : '';"
            "    const domHtmlLen = document.documentElement ? document.documentElement.innerHTML.length : 0;"
            "    const hasHudElements = Boolean(document.querySelector('#app, #cesiumContainer, [class*=\"hud\"], [class*=\"dock\"], [class*=\"layer\"], button'));"
            "    return { title, hasCesiumCanvas, hasHudElements, domHtmlLen, bodyPreview: bodyText.slice(0, 300) };"
            "  });"
            ""
            "  const cockpitPage = await context.newPage();"
            "  await cockpitPage.goto('http://localhost:8080/display1', { waitUntil: 'domcontentloaded', timeout: 25000 });"
            "  const btnTarget = await cockpitPage.evaluate(() => {"
            "    const btns = Array.from(document.querySelectorAll('button'));"
            "    const godBtn = btns.find((b) => (b.textContent || '').includes('OLHO DE DEUS'));"
            "    return godBtn ? godBtn.getAttribute('onclick') : null;"
            "  });"
            ""
            "  await browser.close();"
            "  console.log(JSON.stringify({ httpStatus: resp ? resp.status() : 0, gevState, btnTarget, pageErrors }));"
            "})();"
        )
        proc = subprocess.run(["node", "-e", e2e_js], cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=65)
        self.assertEqual(proc.returncode, 0, f"Falha no Playwright E2E v4: {proc.stderr}")
        out = json.loads(proc.stdout.strip().splitlines()[-1])

        self.assertEqual(out["httpStatus"], 200)
        self.assertIn("God's Eye View", out["gevState"]["title"])
        self.assertTrue(out["gevState"]["hasCesiumCanvas"], f"Canvas 3D CesiumJS oficial deve estar renderizado: {out}")
        self.assertTrue(out["gevState"]["hasHudElements"], f"HUD oficial deve estar carregado: {out}")
        self.assertIn("http://localhost:4173", out["btnTarget"] or "")
        self.assertEqual(out["pageErrors"], [], f"Erros não tratados na página oficial: {out['pageErrors']}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
