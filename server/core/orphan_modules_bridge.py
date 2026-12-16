"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // PONTE UNIFICADA DE MÓDULOS E SKILLS ÓRFÃOS (FASE 12 — ESCOPO 4)
═══════════════════════════════════════════════════════════════════════════════════════════
Conecta ao ToolManager e à API Core os 5 módulos Python de server/ e os repositórios
de skills instalados em server/design_skills/ e vault/skills/ que estavam desconectados:
  1. db_integrity_and_backup.py -> verify_all_databases / plan_and_dryrun_migration
  2. pentest_engine.py          -> PentestSwarmEngine (auditoria defensiva local/autorizada)
  3. app_cloner_engine.py       -> UniversalAppCloner.classify_prompt & blueprint modular
  4. knowledge_vault.py         -> KarpathyKnowledgeVault (grafo e consulta contextual)
  5. telegram_bot.py            -> TelegramRemoteBridge (diagnóstico seguro sem expor token)
  6. Catálogo de 19+ Skills     -> Indexa andrej-karpathy-skills, emilkowalski-skills,
                                   vercel-skills, voicestudio e demais skills em disco.
Limite de Qualidade: <= 350 linhas.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


class OrphanModulesBridge:
    """
    Ponte operacional que integra módulos e repositórios de skills antes desconectados
    ao ToolManager sob governança de níveis de permissão (Níveis 0 a 4).
    """

    def __init__(self, workspace_root: Optional[Path] = None):
        self.workspace_root = Path(workspace_root or Path(__file__).resolve().parents[2]).resolve()
        self.design_skills_dir = self.workspace_root / "server" / "design_skills"
        self.vault_skills_dir = self.workspace_root / "vault" / "skills"

    def get_all_connected_status(self) -> Dict[str, Any]:
        """
        Verifica a disponibilidade e conexão real dos 5 módulos Python e dos repositórios
        de skills instalados em disco.
        """
        modules_status: Dict[str, Any] = {}

        # 1. db_integrity_and_backup
        try:
            try:
                import db_integrity_and_backup as db_ib
            except ImportError:
                from server import db_integrity_and_backup as db_ib
            modules_status["db_integrity_and_backup"] = {
                "connected": True,
                "functions": ["verify_all_databases", "plan_and_dryrun_migration", "create_atomic_backup"],
                "module_file": str(Path(db_ib.__file__).relative_to(self.workspace_root)).replace("\\", "/"),
            }
        except Exception as exc:
            modules_status["db_integrity_and_backup"] = {"connected": False, "error": str(exc)}

        # 2. pentest_engine
        try:
            try:
                from pentest_engine import PentestSwarmEngine
            except ImportError:
                from server.pentest_engine import PentestSwarmEngine
            eng = PentestSwarmEngine()
            modules_status["pentest_engine"] = {
                "connected": True,
                "class": eng.__class__.__name__,
                "methods": ["normalize_target", "run_full_swarm_audit", "format_markdown_report"],
            }
        except Exception as exc:
            modules_status["pentest_engine"] = {"connected": False, "error": str(exc)}

        # 3. app_cloner_engine
        try:
            try:
                from app_cloner_engine import UniversalAppCloner
            except ImportError:
                from server.app_cloner_engine import UniversalAppCloner
            sample_cls = UniversalAppCloner.classify_prompt("streaming")
            modules_status["app_cloner_engine"] = {
                "connected": True,
                "class": "UniversalAppCloner",
                "sample_archetype": sample_cls.get("archetype", "media_streaming"),
            }
        except Exception as exc:
            modules_status["app_cloner_engine"] = {"connected": False, "error": str(exc)}

        # 4. knowledge_vault
        try:
            try:
                from knowledge_vault import KarpathyKnowledgeVault
            except ImportError:
                from server.knowledge_vault import KarpathyKnowledgeVault
            kv = KarpathyKnowledgeVault(self.workspace_root)
            graph = kv.get_graph_visualization_data()
            modules_status["knowledge_vault"] = {
                "connected": True,
                "class": "KarpathyKnowledgeVault",
                "nodes_count": len(graph.get("nodes", [])),
                "edges_count": len(graph.get("edges", [])),
            }
        except Exception as exc:
            modules_status["knowledge_vault"] = {"connected": False, "error": str(exc)}

        # 5. telegram_bot
        try:
            try:
                from telegram_bot import TelegramRemoteBridge
            except ImportError:
                from server.telegram_bot import TelegramRemoteBridge
            tb = TelegramRemoteBridge()
            modules_status["telegram_bot"] = {
                "connected": True,
                "class": "TelegramRemoteBridge",
                "token_configured": bool(tb.bot_token),
                "token_redacted": True,
            }
        except Exception as exc:
            modules_status["telegram_bot"] = {"connected": False, "error": str(exc)}

        skills_catalog = self.index_installed_skills()
        return {
            "timestamp": datetime.now().isoformat(),
            "all_modules_connected": all(m.get("connected") for m in modules_status.values()),
            "modules": modules_status,
            "skills_summary": {
                "total_repositories": len(skills_catalog),
                "previously_unindexed_connected": [
                    s["name"]
                    for s in skills_catalog
                    if s["name"] in ("andrej-karpathy-skills", "emilkowalski-skills", "vercel-skills", "voicestudio")
                ],
            },
        }

    def run_db_integrity_check(self) -> Dict[str, Any]:
        try:
            import db_integrity_and_backup as db_ib
        except ImportError:
            from server import db_integrity_and_backup as db_ib
        return db_ib.verify_all_databases()

    def run_focoscan_audit(self, target_url: str = "http://127.0.0.1:8080") -> Dict[str, Any]:
        """
        Executa auditoria defensiva FocoScan (PentestSwarmEngine) restrita a localhost
        ou alvos de laboratório próprios.
        """
        try:
            from pentest_engine import PentestSwarmEngine
        except ImportError:
            from server.pentest_engine import PentestSwarmEngine

        engine = PentestSwarmEngine()
        base_url, host = engine.normalize_target(target_url)
        if host not in ("localhost", "127.0.0.1", "0.0.0.0") and not host.startswith("192.168."):
            return {
                "target": base_url,
                "host": host,
                "restricted": True,
                "note": "Escopo defensivo: varredura ativa completa permitida apenas em localhost ou LAN 192.168.x.x.",
            }
        report = engine.run_full_swarm_audit(base_url)
        report["markdown_summary"] = engine.format_markdown_report(report)[:2500]
        return report

    def classify_app_cloner_blueprint(self, prompt: str) -> Dict[str, Any]:
        try:
            from app_cloner_engine import UniversalAppCloner
        except ImportError:
            from server.app_cloner_engine import UniversalAppCloner
        info = UniversalAppCloner.classify_prompt(prompt or "Dashboard Analítico")
        return {
            "prompt": prompt,
            "classification": info,
            "modular_files": [
                "index.html",
                "styles.css",
                "script.js",
                "src/config_and_seed.js",
                "src/api_client.js",
                "src/state_manager.js",
                "src/media_engine.js",
                "src/ui_components.js",
                "src/app_controller.js",
            ],
        }

    def query_karpathy_knowledge_vault(self, query: str = "") -> Dict[str, Any]:
        try:
            from knowledge_vault import KarpathyKnowledgeVault
        except ImportError:
            from server.knowledge_vault import KarpathyKnowledgeVault
        kv = KarpathyKnowledgeVault(self.workspace_root)
        graph = kv.get_graph_visualization_data()
        ctx = kv.query_relevant_context(query, limit=5) if query else ""
        return {
            "stats": graph.get("stats", {}),
            "nodes_count": len(graph.get("nodes", [])),
            "edges_count": len(graph.get("edges", [])),
            "relevant_context": ctx,
        }

    def index_installed_skills(self, query: str = "") -> List[Dict[str, Any]]:
        """
        Indexa todos os repositórios de skills instalados em server/design_skills/
        e vault/skills/ (incluindo andrej-karpathy-skills, emilkowalski-skills,
        vercel-skills e voicestudio).
        """
        catalog: List[Dict[str, Any]] = []
        roots = [
            ("server/design_skills", self.design_skills_dir),
            ("vault/skills", self.vault_skills_dir),
        ]
        q_low = (query or "").strip().lower()

        for label, folder in roots:
            if not folder.exists():
                continue
            for item in sorted(folder.iterdir()):
                if not item.is_dir() or item.name.startswith("."):
                    continue
                md_files = list(item.rglob("*.md"))[:12]
                summary = ""
                for mf in md_files:
                    if mf.name.lower() in ("skill.md", "readme.md", "claude.md"):
                        try:
                            txt = mf.read_text(encoding="utf-8", errors="replace").strip()
                            summary = " ".join(txt.splitlines()[:6])[:260]
                            break
                        except Exception:
                            continue
                entry = {
                    "name": item.name,
                    "location": f"{label}/{item.name}",
                    "markdown_docs_count": len(md_files),
                    "sample_docs": [mf.name for mf in md_files[:5]],
                    "summary": summary or f"Repositório de skill especializado ({item.name}).",
                }
                if not q_low or q_low in item.name.lower() or q_low in entry["summary"].lower():
                    catalog.append(entry)
        return catalog

    def discover_cli_skills(self) -> Dict[str, Any]:
        """
        Descobre empiricamente skills no formato Gemini/Antigravity CLI (`.agent/skills/*/SKILL.md`
        e `.gemini/skills/*/SKILL.md`), validando frontmatter YAML, visibilidade ao modelo
        (`disable-model-invocation` ausente/false) e ausência total de duplicatas por nome.
        """
        import re

        scan_roots = [
            (".agent/skills", self.workspace_root / ".agent" / "skills"),
            (".agents/skills", self.workspace_root / ".agents" / "skills"),
            (".gemini/skills", self.workspace_root / ".gemini" / "skills"),
        ]
        discovered: List[Dict[str, Any]] = []
        seen_names: Dict[str, List[str]] = {}

        for label, root in scan_roots:
            if not root.exists():
                continue
            for item in sorted(root.iterdir()):
                if not item.is_dir() or item.name.startswith("."):
                    continue
                skill_md = item / "SKILL.md"
                if not skill_md.exists():
                    continue
                raw = skill_md.read_text(encoding="utf-8", errors="replace")
                fm_match = re.match(r"^---\s*\n(.*?)\n---", raw, flags=re.DOTALL)
                fm_text = fm_match.group(1) if fm_match else ""
                name_match = re.search(r"^name:\s*['\"]?([^'\"\n]+)['\"]?", fm_text, flags=re.MULTILINE)
                desc_match = re.search(r"^description:\s*(.+)", fm_text, flags=re.MULTILINE)
                disabled_match = re.search(r"^disable-model-invocation:\s*true", fm_text, flags=re.MULTILINE | re.IGNORECASE)
                skill_name = (name_match.group(1).strip() if name_match else item.name)
                rel_path = f"{label}/{item.name}/SKILL.md"
                seen_names.setdefault(skill_name, []).append(rel_path)
                discovered.append(
                    {
                        "name": skill_name,
                        "dir_name": item.name,
                        "path": rel_path,
                        "has_frontmatter": bool(fm_match),
                        "has_description": bool(desc_match),
                        "discoverable_by_model": bool(fm_match and not disabled_match),
                    }
                )

        duplicates = {k: v for k, v in seen_names.items() if len(v) > 1}
        return {
            "total_discovered": len(discovered),
            "discoverable_names": sorted([d["name"] for d in discovered if d["discoverable_by_model"]]),
            "duplicates": duplicates,
            "has_duplicates": len(duplicates) > 0,
            "skills": discovered,
        }

    def execute_action(
        self,
        action: str = "status",
        query: str = "",
        target_url: str = "http://127.0.0.1:8080",
    ) -> Dict[str, Any]:
        act = (action or "status").strip().lower()
        if act == "status":
            return self.get_all_connected_status()
        if act in ("db_integrity", "db_integrity_check"):
            return self.run_db_integrity_check()
        if act in ("focoscan", "focoscan_audit", "pentest_engine"):
            return self.run_focoscan_audit(target_url=target_url)
        if act in ("app_cloner", "app_cloner_blueprint"):
            return self.classify_app_cloner_blueprint(prompt=query or "Dashboard")
        if act in ("knowledge_vault", "karpathy_vault"):
            return self.query_karpathy_knowledge_vault(query=query)
        if act in ("skills", "search_skills", "index_skills"):
            res = self.index_installed_skills(query=query)
            return {"query": query, "count": len(res), "skills": res}
        raise ValueError(f"Ação desconhecida no OrphanModulesBridge: {action}")
