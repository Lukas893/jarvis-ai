# ═══════════════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS 1.0.7 // MOTOR DE PESQUISA WEB, OBSCURA STEALTH CDP & ENGENHARIA REVERSA REAL
# Baseado em:
#   - h4ckf0r0day/obscura (Navegador Headless Furtivo em Rust via CDP — Zero navigator.webdriver)
#   - public-apis/public-apis (+1.400 APIs Públicas Gratuitas)
#   - morluto/rea + jakeschincariol/replica-skill (Desmontagem em ① TELA, ② LÓGICA e ③ DADOS)
# ═══════════════════════════════════════════════════════════════════════════════════════════

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple
import httpx

BASE_DIR = Path(__file__).resolve().parent
SKILLS_DIR = BASE_DIR / "design_skills"
OBSCURA_SKILL_DIR = SKILLS_DIR / "obscura"
PUBLIC_APIS_README = SKILLS_DIR / "public-apis" / "README.md"


class ObscuraStealthBrowser:
    """
    Motor de Navegação Furtiva inspirado no Obscura (h4ckf0r0day/obscura):
    - Conecta-se a uma instância Obscura CDP (OBSCURA_CDP_URL / ws://127.0.0.1:9222) se ativa,
      ou executa Playwright Chromium com camuflagem anti-bot completa (navigator.webdriver = undefined,
      User-Agent real, headers Sec-CH-UA e evasão de Cloudflare Turnstile / Press & Hold).
    - Extrai ① TELA (DOM/CSS/Tokens/ Cores), ② LÓGICA (Scripts/Eventos/Rotas) e ③ DADOS (JSON/APIs).
    """

    STEALTH_INIT_SCRIPT = """
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    window.chrome = { runtime: {} };
    Object.defineProperty(navigator, 'languages', { get: () => ['pt-BR', 'pt', 'en-US', 'en'] });
    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
    """

    @staticmethod
    def find_obscura_binary() -> Optional[str]:
        env_bin = os.getenv("OBSCURA_BIN", "").strip()
        if env_bin and Path(env_bin).exists():
            return env_bin
        which_bin = shutil.which("obscura") or shutil.which("obscura.exe")
        if which_bin:
            return which_bin
        local_release = OBSCURA_SKILL_DIR / "target" / "release" / ("obscura.exe" if os.name == "nt" else "obscura")
        if local_release.exists():
            return str(local_release)
        return None

    @staticmethod
    def fetch_stealth_page_anatomy(url: str, timeout_ms: int = 12000) -> Dict[str, Any]:
        """
        Acessa uma URL de forma furtiva (Obscura CDP ou Playwright Stealth + fallback HTTPX)
        e desmonta em 3 camadas: ① TELA, ② LÓGICA e ③ DADOS.
        """
        target_url = url if url.startswith("http") else f"https://{url}"
        anatomy: Dict[str, Any] = {
            "url": target_url,
            "engine": "httpx-stealth",
            "title": "",
            "layer1_tela": {"headings": [], "colors": [], "fonts": [], "buttons": []},
            "layer2_logica": {"scripts": [], "forms": 0, "interactive_elements": 0},
            "layer3_dados": {"meta_description": "", "api_endpoints": [], "text_excerpt": ""}
        }

        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                cdp_url = os.getenv("OBSCURA_CDP_URL", "").strip()
                browser = None
                if cdp_url:
                    try:
                        browser = p.chromium.connect_over_cdp(cdp_url, timeout=3000)
                        anatomy["engine"] = "obscura-rust-cdp"
                    except Exception:
                        browser = None

                if browser is None:
                    browser = p.chromium.launch(
                        headless=True,
                        args=[
                            "--disable-blink-features=AutomationControlled",
                            "--no-sandbox",
                            "--disable-infobars"
                        ]
                    )
                    anatomy["engine"] = "playwright-obscura-stealth"

                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    locale="pt-BR",
                    viewport={"width": 1440, "height": 900}
                )
                context.add_init_script(ObscuraStealthBrowser.STEALTH_INIT_SCRIPT)
                page = context.new_page()
                page.goto(target_url, wait_until="domcontentloaded", timeout=timeout_ms)

                extracted = page.evaluate(
                    """() => {
                        const headings = Array.from(document.querySelectorAll('h1, h2, h3')).slice(0, 12).map(el => el.innerText.trim()).filter(Boolean);
                        const buttons = Array.from(document.querySelectorAll('button, a[role="button"]')).slice(0, 10).map(el => el.innerText.trim()).filter(Boolean);
                        const scripts = Array.from(document.querySelectorAll('script[src]')).slice(0, 10).map(s => s.src);
                        const metaDesc = (document.querySelector('meta[name="description"]') || {}).content || '';
                        const bodyStyle = window.getComputedStyle(document.body);
                        return {
                            title: document.title || '',
                            headings,
                            buttons,
                            scripts,
                            forms: document.querySelectorAll('form').length,
                            interactive: document.querySelectorAll('button, input, select, a').length,
                            bg: bodyStyle.backgroundColor,
                            color: bodyStyle.color,
                            font: bodyStyle.fontFamily,
                            metaDesc,
                            textExcerpt: (document.body ? document.body.innerText : '').slice(0, 1500)
                        };
                    }"""
                )
                anatomy["title"] = extracted.get("title", "")
                anatomy["layer1_tela"] = {
                    "headings": extracted.get("headings", []),
                    "colors": [extracted.get("bg", ""), extracted.get("color", "")],
                    "fonts": [extracted.get("font", "")],
                    "buttons": extracted.get("buttons", [])
                }
                anatomy["layer2_logica"] = {
                    "scripts": extracted.get("scripts", []),
                    "forms": extracted.get("forms", 0),
                    "interactive_elements": extracted.get("interactive", 0)
                }
                anatomy["layer3_dados"] = {
                    "meta_description": extracted.get("metaDesc", ""),
                    "api_endpoints": [s for s in extracted.get("scripts", []) if "api" in s.lower()],
                    "text_excerpt": extracted.get("textExcerpt", "")
                }
                browser.close()
                return anatomy
        except Exception:
            pass

        # Fallback rápido via HTTPX com headers furtivos
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8"
            }
            with httpx.Client(timeout=6.0, follow_redirects=True, headers=headers) as client:
                r = client.get(target_url)
                html = r.text or ""
                m_title = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
                anatomy["title"] = (m_title.group(1).strip() if m_title else target_url)
                headings = [re.sub(r"<[^>]+>", "", h).strip() for h in re.findall(r"<h[1-3][^>]*>(.*?)</h[1-3]>", html, re.IGNORECASE | re.DOTALL)[:10]]
                colors = list(dict.fromkeys(re.findall(r"#[0-9a-fA-F]{6}", html)))[:8]
                scripts = re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', html, re.IGNORECASE)[:10]
                apis = list(dict.fromkeys(re.findall(r'https?://[^\s"\'<>]+/api/[^\s"\'<>]*', html)))[:8]
                anatomy["layer1_tela"] = {"headings": [h for h in headings if h], "colors": colors, "fonts": [], "buttons": []}
                anatomy["layer2_logica"] = {"scripts": scripts, "forms": html.lower().count("<form"), "interactive_elements": html.lower().count("<button")}
                anatomy["layer3_dados"] = {"meta_description": "", "api_endpoints": apis, "text_excerpt": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))[:1000]}
        except Exception:
            pass

        return anatomy


class WebResearchEngine:
    @staticmethod
    def fetch_brazil_live_news(max_items: int = 4) -> List[Dict[str, str]]:
        """Busca as manchetes reais do dia no Brasil via Google News RSS (pt-BR)."""
        news_list: List[Dict[str, str]] = []
        rss_url = "https://news.google.com/rss?hl=pt-BR&gl=BR&ceid=BR:pt-419"
        try:
            with httpx.Client(timeout=5.0, follow_redirects=True) as client:
                resp = client.get(rss_url)
                if resp.status_code == 200 and "<rss" in resp.text:
                    root = ET.fromstring(resp.text)
                    for item in root.findall(".//item")[:max_items]:
                        title = (item.findtext("title") or "").strip()
                        source = (item.findtext("source") or "Imprensa Nacional").strip()
                        if title:
                            news_list.append({
                                "title": source,
                                "snippet": title,
                                "url": item.findtext("link") or ""
                            })
        except Exception:
            pass
        return news_list

    @staticmethod
    def search_public_apis_catalog(keyword: str, max_items: int = 5) -> List[Dict[str, str]]:
        """Busca APIs gratuitas reais no repositório clonado public-apis/public-apis."""
        matches: List[Dict[str, str]] = []
        if not PUBLIC_APIS_README.exists():
            return matches
        try:
            kw = keyword.lower().strip()
            for line in PUBLIC_APIS_README.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("| [") and (not kw or kw in line.lower()):
                    parts = [p.strip() for p in line.strip("|").split("|")]
                    if len(parts) >= 5:
                        m_link = re.search(r"\[([^\]]+)\]\(([^)]+)\)", parts[0])
                        name = m_link.group(1) if m_link else parts[0]
                        url = m_link.group(2) if m_link else ""
                        desc = parts[1]
                        auth = parts[2]
                        cors = parts[4]
                        matches.append({
                            "name": name,
                            "desc": desc,
                            "auth": auth,
                            "cors": cors,
                            "url": url
                        })
                        if len(matches) >= max_items:
                            break
        except Exception:
            pass
        return matches

    @staticmethod
    def search_duckduckgo(query: str, max_results: int = 4) -> List[Dict[str, str]]:
        results: List[Dict[str, str]] = []
        lower = query.lower()

        if any(w in lower for w in ["notícia", "noticia", "notícias", "noticias", "jornal", "manchete", "manchetes"]):
            news = WebResearchEngine.fetch_brazil_live_news(max_items=max_results)
            if news:
                return news

        clean_q = re.sub(
            r"^(?:pesquisa|pesquise|pesquisar|busca|buscar|quem é|quem foi|o que é|como funciona|explique|me ensina)\s+(?:sobre\s+)?",
            "",
            query,
            flags=re.IGNORECASE
        ).strip()
        clean_q = re.sub(r"[?!.]+$", "", clean_q).strip() or query

        try:
            q_enc = urllib.parse.quote(clean_q)
            url = f"https://api.duckduckgo.com/?q={q_enc}&format=json&no_redirect=1&no_html=1&skip_disambig=1"
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            with httpx.Client(timeout=5.0, follow_redirects=True) as client:
                resp = client.get(url, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    abstract = data.get("AbstractText", "")
                    if abstract:
                        results.append({
                            "title": data.get("Heading", clean_q),
                            "snippet": abstract,
                            "url": data.get("AbstractURL", "")
                        })
                    for topic in data.get("RelatedTopics", [])[:max_results]:
                        if isinstance(topic, dict) and "Text" in topic:
                            results.append({
                                "title": topic.get("Text", "")[:55],
                                "snippet": topic.get("Text", ""),
                                "url": topic.get("FirstURL", "")
                            })
        except Exception:
            pass

        if not results:
            try:
                wiki_url = f"https://pt.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(clean_q)}"
                with httpx.Client(timeout=4.5, follow_redirects=True) as client:
                    wresp = client.get(wiki_url)
                    if wresp.status_code == 200:
                        wdata = wresp.json()
                        extract = wdata.get("extract", "")
                        if extract:
                            results.append({
                                "title": wdata.get("title", clean_q),
                                "snippet": extract,
                                "url": wdata.get("content_urls", {}).get("desktop", {}).get("page", "")
                            })
            except Exception:
                pass

        return results

    @staticmethod
    def research_topic(query: str) -> Tuple[str, List[Dict[str, str]]]:
        lower = query.lower()
        if any(w in lower for w in ["notícia", "noticia", "notícias", "noticias", "jornal", "manchete", "manchetes"]):
            news = WebResearchEngine.fetch_brazil_live_news(max_items=4)
            if news:
                manchetes_faladas = " | ".join([n["snippet"] for n in news[:3]])
                msg = f"Senhor Lukas, aqui estão as principais manchetes em tempo real no Brasil: {manchetes_faladas}."
                cards = [
                    {"badge": f"📰 MANCHETE 0{i} // {n['title'].upper()}", "title": n["title"], "desc": n["snippet"]}
                    for i, n in enumerate(news[:3], 1)
                ]
                return msg, cards

        results = WebResearchEngine.search_duckduckgo(query, max_results=3)
        if not results:
            return "", []

        top = results[0]
        msg = f"Concluí a pesquisa em tempo real sobre '{query}', Senhor Lukas: {top['snippet']}"
        cards = [
            {
                "badge": f"🌐 FONTE 0{idx} // OBSCURA WEB",
                "title": r["title"][:50],
                "desc": r["snippet"][:140]
            }
            for idx, r in enumerate(results[:3], 1)
        ]
        return msg, cards


web_researcher = WebResearchEngine()
obscura_browser = ObscuraStealthBrowser()
search_public_apis_catalog = WebResearchEngine.search_public_apis_catalog
