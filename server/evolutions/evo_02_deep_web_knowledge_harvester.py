"""
MÓDULO FUNCIONAL 02: COLETOR AUTÔNOMO DE APRENDIZADO MÁXIMO NA INTERNET
"""
from datetime import datetime
from pathlib import Path
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

LEARNING_DOMAINS = [
    "Inteligência_artificial",
    "Segurança_de_computadores",
    "Arquitetura_de_software",
    "Aprendizado_profundo",
    "Computação_quântica",
    "Engenharia_reversa",
    "Criptografia",
    "Sistemas_distribuídos"
]

class DeepWebKnowledgeHarvester:
    @staticmethod
    def harvest_wikipedia_summary(topic: str) -> dict:
        slug = urllib.parse.quote(topic.strip().replace(" ", "_"))
        url = f"https://pt.wikipedia.org/api/rest_v1/page/summary/{slug}"
        req = urllib.request.Request(url, headers={"User-Agent": "RafaelOS/5.6 (Anapolis-GO)"})
        try:
            with urllib.request.urlopen(req, timeout=4.5) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                if data.get("extract"):
                    return {
                        "title": data.get("title", topic),
                        "summary": data.get("extract", ""),
                        "url": data.get("content_urls", {}).get("desktop", {}).get("page", url)
                    }
        except Exception:
            pass
        return {}

    @staticmethod
    def harvest_tech_news_rss(max_items: int = 4) -> list:
        url = "https://news.google.com/rss/search?q=inteligencia+artificial+OR+ciberseguranca+OR+programacao&hl=pt-BR&gl=BR&ceid=BR:pt-419"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        items = []
        try:
            with urllib.request.urlopen(req, timeout=4.5) as resp:
                raw_xml = resp.read().decode("utf-8", errors="ignore")
                root = ET.fromstring(raw_xml)
                for item in root.findall(".//item")[:max_items]:
                    t = (item.findtext("title") or "").strip()
                    if t:
                        items.append(t)
        except Exception:
            pass
        return items

def execute_evolution_hook(vault_dir: Path) -> dict:
    wiki_dir = vault_dir / "wiki"
    wiki_dir.mkdir(parents=True, exist_ok=True)
    return {
        "module": "evo_02_deep_web_knowledge_harvester",
        "wiki_notes_count": len(list(wiki_dir.glob("*.md"))),
        "status": "HARVESTER_READY"
    }
