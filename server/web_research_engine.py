# ═══════════════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS // MOTOR DE PESQUISA WEB, NOTÍCIAS EM TEMPO REAL (GOOGLE NEWS BR) & WIKIPEDIA
# ═══════════════════════════════════════════════════════════════════════════════════════════

import re
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Dict, List, Tuple
import httpx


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
    def search_duckduckgo(query: str, max_results: int = 4) -> List[Dict[str, str]]:
        results: List[Dict[str, str]] = []
        lower = query.lower()

        # Se for pedido de notícias ou jornal, busca no Google News Brasil em tempo real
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
                "badge": f"🌐 FONTE 0{idx} // WEB",
                "title": r["title"][:50],
                "desc": r["snippet"][:140]
            }
            for idx, r in enumerate(results[:3], 1)
        ]
        return msg, cards


web_researcher = WebResearchEngine()
