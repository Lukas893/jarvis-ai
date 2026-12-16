"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // LEGION 281 REGISTRY & DYNAMIC SQUAD SCHEDULER (FASE 11 — SEÇÃO 3)
═══════════════════════════════════════════════════════════════════════════════════════════
Localiza, audita e registra os 281 agentes reais (A001–A281) a partir dos manifestos .md
em server/agency_agents/<divisão>/ e .claude/agents/, organizando-os em 10 esquadrões
associados aos 10 diretores do SpecialistOrchestrator e indexando em jarvis://agent/legion_281/.
"""
from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


class AgentLifecycleState(str, Enum):
    INSTALLED, REGISTERED, AVAILABLE = "INSTALLED", "REGISTERED", "AVAILABLE"
    SELECTED, RUNNING, COMPLETED = "SELECTED", "RUNNING", "COMPLETED"
    FAILED, DISABLED = "FAILED", "DISABLED"


SQUAD_DEFINITIONS: Dict[str, Dict[str, str]] = {
    "chief_architect": {"squad_id": "SQ01", "squad_name": "Esquadrão 01 — Arquitetura & Estratégia", "director_title": "Chief Architect"},
    "senior_developer": {"squad_id": "SQ02", "squad_name": "Esquadrão 02 — Engenharia & Desenvolvimento", "director_title": "Senior Developer"},
    "research_agent": {"squad_id": "SQ03", "squad_name": "Esquadrão 03 — Pesquisa, Academia & Mercado", "director_title": "Research Agent"},
    "debugging_agent": {"squad_id": "SQ04", "squad_name": "Esquadrão 04 — Diagnóstico, Suporte & Resiliência", "director_title": "Debugging Agent"},
    "security_agent": {"squad_id": "SQ05", "squad_name": "Esquadrão 05 — Cibersegurança & Governança", "director_title": "Security Agent"},
    "ui_ux_agent": {"squad_id": "SQ06", "squad_name": "Esquadrão 06 — Design UI/UX & Computação Espacial", "director_title": "UI/UX Agent"},
    "data_agent": {"squad_id": "SQ07", "squad_name": "Esquadrão 07 — Dados, Finanças & Geoespacial", "director_title": "Data Agent"},
    "automation_agent": {"squad_id": "SQ08", "squad_name": "Esquadrão 08 — Automação, Vendas & Operações", "director_title": "Automation Agent"},
    "memory_agent": {"squad_id": "SQ09", "squad_name": "Esquadrão 09 — Memória, Curadoria & Conhecimento", "director_title": "Memory Agent"},
    "qa_agent": {"squad_id": "SQ10", "squad_name": "Esquadrão 10 — Qualidade, Testes & Auditoria", "director_title": "QA Agent"},
}

DIRECTOR_DEFAULT_TOOLS: Dict[str, List[str]] = {
    "chief_architect": ["read_workspace_file", "list_workspace_directory", "fs_read_file", "fs_search_files", "git_status_and_diff", "memory_search", "memory_browse_hierarchy", "archify_diagram"],
    "senior_developer": ["read_workspace_file", "fs_read_file", "fs_write_file", "fs_edit_file", "fs_search_files", "run_python_linter", "run_pytest_suite", "git_status_and_diff"],
    "research_agent": ["browser_fetch_and_extract", "read_workspace_file", "fs_read_file", "fs_search_files", "memory_search", "academic_solve_multiple_choice"],
    "debugging_agent": ["read_workspace_file", "fs_read_file", "fs_search_files", "run_python_linter", "run_pytest_suite", "git_status_and_diff", "android_artemis_logcat"],
    "security_agent": ["read_workspace_file", "fs_read_file", "fs_search_files", "run_python_linter", "git_status_and_diff"],
    "ui_ux_agent": ["read_workspace_file", "fs_read_file", "fs_write_file", "fs_edit_file", "fs_search_files", "browser_fetch_and_extract", "windows_capture_screen", "ui_ux_pro_max_search"],
    "data_agent": ["read_workspace_file", "fs_read_file", "fs_search_files", "memory_search", "memory_browse_hierarchy", "memory_store_fact"],
    "automation_agent": ["terminal_execute", "windows_capture_screen", "windows_gui_action", "android_artemis_status", "android_artemis_logcat", "android_artemis_action", "system_health_snapshot"],
    "memory_agent": ["memory_search", "memory_browse_hierarchy", "memory_store_fact"],
    "qa_agent": ["run_pytest_suite", "run_python_linter", "read_workspace_file", "fs_read_file", "fs_search_files", "git_status_and_diff", "verify_modular_quality_gate"],
}


@dataclass
class LegionAgentRecord:
    agent_id: str
    slug: str
    name: str
    division: str
    director_id: str
    director_title: str
    squad_id: str
    squad_name: str
    specialty: str
    capabilities: List[str]
    allowed_tools: List[str]
    dependencies: List[str]
    source_file: str
    emoji: str = "🤖"
    color: str = "#00F0FF"
    state: AgentLifecycleState = AgentLifecycleState.INSTALLED
    installed: bool = True
    registered: bool = False
    available: bool = False
    last_latency_ms: float = 0.0
    executions_count: int = 0
    failures_count: int = 0
    last_error: Optional[str] = None
    prompt_excerpt: str = ""

    @property
    def uri(self) -> str:
        return f"jarvis://agent/legion_281/{self.agent_id}"

    def to_dict(self) -> Dict[str, Any]:
        d = {k: getattr(self, k) for k in ("agent_id", "slug", "name", "division", "director_id", "director_title", "squad_id", "squad_name", "specialty", "capabilities", "allowed_tools", "dependencies", "source_file", "emoji", "color", "installed", "registered", "available", "last_latency_ms", "executions_count", "failures_count", "last_error")}
        d["uri"] = self.uri
        d["state"] = self.state.value
        return d


class Legion281Registry:
    """Registro auditável e escalonador dinâmico da Legião de 281 Agentes (A001–A281)."""

    EXCLUDED_DIRS = {".github", "playbooks", "runbooks", "coordination", "mcp-memory", "integrations"}
    EXCLUDED_FILES = {"agents-orchestrator.md", "readme.md", "contributing.md", "license.md", "skill.md"}

    # Divisões e tokens estritamente bloqueados em aplicativos web tradicionais, streaming, delivery, finanças tradicionais e redes sociais
    TRADITIONAL_WEB_DOMAINS = {
        "music_streaming",
        "video_streaming",
        "delivery",
        "social_network",
        "traditional_finance",
        "ecommerce",
        "general_web",
    }
    OUT_OF_DOMAIN_DIVISIONS = {
        "godot",
        "unity",
        "unreal-engine",
        "game-development",
        "blender",
        "spatial-computing",
        "roblox",
    }
    OUT_OF_DOMAIN_KEYWORDS = (
        "solidity",
        "smart-contract",
        "smart contract",
        "web3",
        "blockchain",
        "evm",
        "defi",
        "godot",
        "unity",
        "unreal",
        "roblox",
        "blender",
        "visionos",
        "xr-",
        "shader",
        "gameplay",
        "focus-music",
        "neuroacoustic",
        "salesforce",
        "mainframe",
        "cobol",
        "sap-",
        "firmware",
        "embedded",
    )

    # Perfis determinísticos de competências e tarefas por domínio
    DOMAIN_ROLE_PROFILES: Dict[str, List[Dict[str, Any]]] = {
        "music_streaming": [
            {"role": "frontend_architecture", "task": "Implementar arquitetura frontend modular, player HTML5 Audio e integração de módulos ES", "modules": ["index.html", "src/main.js"], "keywords": ("frontend-developer", "frontend", "web-app", "javascript", "software-architect")},
            {"role": "ui_design_system", "task": "Definir identidade visual fiel (tokens CSS, tipografia, paleta dark streaming e responsividade 1440/390)", "modules": ["styles/tokens.css", "styles/app.css"], "keywords": ("ui-designer", "design-system", "visual", "brand")},
            {"role": "ux_navigation_search", "task": "Projetar navegação multi-tela (Início, Explorar, Biblioteca, Fila), busca em tempo real e componentes interativos", "modules": ["src/components.js", "src/pages.js"], "keywords": ("ux-architect", "ux-researcher", "interaction")},
            {"role": "data_state_persistence", "task": "Estruturar catálogo realista de músicas/álbuns/artistas e store reativo persistido em localStorage (favoritos, fila, histórico)", "modules": ["src/data.js", "src/store.js"], "keywords": ("backend-architect", "data-engineer", "database", "software-architect", "api")},
            {"role": "accessibility_audit", "task": "Garantir acessibilidade WCAG, contraste, navegação por teclado e controles de áudio semânticos", "modules": ["index.html", "src/components.js"], "keywords": ("accessibility-auditor", "section-508", "a11y", "accessibility")},
            {"role": "behavioral_qa", "task": "Validar QA comportamental end-to-end (console/rede limpos, busca, persistência em reload, player e viewports)", "modules": ["qa_gate"], "keywords": ("reality-checker", "qa", "test", "finish-gate", "quality")},
        ],
        "delivery": [
            {"role": "frontend_architecture", "task": "Implementar frontend responsivo, listagem de restaurantes e checkout modular", "modules": ["index.html", "src/main.js"], "keywords": ("frontend-developer", "software-architect", "frontend")},
            {"role": "ui_design_system", "task": "Criar tokens visuais, cards de cardápio e layout responsivo desktop/mobile", "modules": ["styles/tokens.css", "styles/app.css"], "keywords": ("ui-designer", "ux-architect")},
            {"role": "data_state_persistence", "task": "Modelar catálogo de lojas/pratos, sacola persistida e rastreamento de pedidos", "modules": ["src/data.js", "src/store.js"], "keywords": ("backend-architect", "database", "payments", "api")},
            {"role": "ux_navigation_search", "task": "Projetar busca por pratos/categorias, filtros de entrega e fluxo de pedido", "modules": ["src/components.js", "src/pages.js"], "keywords": ("ux-architect", "ux-researcher", "product")},
            {"role": "security_payments", "task": "Validar integridade de pedidos, sanitização e regras de pagamento", "modules": ("src/store.js",), "keywords": ("security-architect", "security", "compliance")},
            {"role": "behavioral_qa", "task": "Executar validação comportamental de busca, carrinho e reload", "modules": ["qa_gate"], "keywords": ("reality-checker", "accessibility-auditor", "qa")},
        ],
        "traditional_finance": [
            {"role": "frontend_architecture", "task": "Construir painel financeiro modular com navegação e componentes reativos", "modules": ["index.html", "src/main.js"], "keywords": ("frontend-developer", "software-architect")},
            {"role": "ui_design_system", "task": "Definir design system financeiro legível com tokens e tabelas responsivas", "modules": ["styles/tokens.css", "styles/app.css"], "keywords": ("ui-designer", "ux-architect")},
            {"role": "data_state_persistence", "task": "Estruturar catálogo de ativos, carteira, histórico e persistência localStorage", "modules": ["src/data.js", "src/store.js"], "keywords": ("backend-architect", "finance", "data", "analytics")},
            {"role": "security_audit", "task": "Assegurar segurança de dados, validação de transações e auditoria", "modules": ["src/store.js", "src/pages.js"], "keywords": ("security-architect", "security", "audit")},
            {"role": "ux_navigation_search", "task": "Projetar filtros de ativos, favoritos e detalhamento de contas", "modules": ["src/components.js", "src/pages.js"], "keywords": ("ux-researcher", "ux-architect", "accessibility-auditor")},
            {"role": "behavioral_qa", "task": "Executar QA comportamental completo em desktop e mobile", "modules": ["qa_gate"], "keywords": ("reality-checker", "qa", "test")},
        ],
        "social_network": [
            {"role": "frontend_architecture", "task": "Construir feed interativo modular, postagens e roteamento cliente", "modules": ["index.html", "src/main.js"], "keywords": ("frontend-developer", "software-architect")},
            {"role": "ui_design_system", "task": "Definir sistema visual responsivo para feed, perfis e interações", "modules": ["styles/tokens.css", "styles/app.css"], "keywords": ("ui-designer", "ux-architect")},
            {"role": "data_state_persistence", "task": "Modelar feed, perfis, curtidas, salvos e persistência localStorage", "modules": ["src/data.js", "src/store.js"], "keywords": ("backend-architect", "database", "api")},
            {"role": "ux_navigation_search", "task": "Projetar navegação, busca de publicações/usuários e modais", "modules": ["src/components.js", "src/pages.js"], "keywords": ("ux-architect", "ux-researcher")},
            {"role": "security_trust", "task": "Garantir sanitização contra XSS, autenticação e moderação", "modules": ["src/components.js", "src/store.js"], "keywords": ("security-architect", "security", "trust")},
            {"role": "behavioral_qa", "task": "Validar fluxos reais de feed, busca, salvos e reload no Playwright", "modules": ["qa_gate"], "keywords": ("reality-checker", "accessibility-auditor", "qa")},
        ],
        "general_web": [
            {"role": "frontend_architecture", "task": "Implementar arquitetura frontend modular limpa e entrypoint JS", "modules": ["index.html", "src/main.js"], "keywords": ("frontend-developer", "software-architect", "frontend")},
            {"role": "ui_design_system", "task": "Criar tokens CSS, sistema visual autoral e responsividade 1440/390", "modules": ["styles/tokens.css", "styles/app.css"], "keywords": ("ui-designer", "design-system", "brand")},
            {"role": "ux_navigation_search", "task": "Projetar páginas, componentes interativos e busca funcional", "modules": ["src/components.js", "src/pages.js"], "keywords": ("ux-architect", "ux-researcher")},
            {"role": "data_state_persistence", "task": "Estruturar catálogo de dados do domínio e store reativo com localStorage", "modules": ["src/data.js", "src/store.js"], "keywords": ("backend-architect", "database", "api", "data")},
            {"role": "accessibility_audit", "task": "Garantir acessibilidade WCAG e semântica HTML5", "modules": ["index.html", "src/components.js"], "keywords": ("accessibility-auditor", "section-508", "accessibility")},
            {"role": "behavioral_qa", "task": "Validar QA comportamental completo em navegador real", "modules": ["qa_gate"], "keywords": ("reality-checker", "qa", "test")},
        ],
    }

    @classmethod
    def classify_app_domain(cls, goal: str) -> str:
        """Classifica deterministicamente o domínio do aplicativo alvo."""
        low = (goal or "").lower()
        if any(w in low for w in ("solidity", "smart contract", "blockchain", "dapp", "nft", "erc-20", "web3", "defi")):
            return "web3_crypto"
        if any(w in low for w in ("godot", "unity", "unreal", "jogo 3d", "fps game", "rpg game", "game engine")):
            return "game_3d"
        if any(w in low for w in ("podcast", "podcasts", "audiobook", "episódios de podcast", "episodios de podcast")) and not any(
            m in low for m in ("youtube music", "yt music", "spotify", "apple music", "deezer", "soundcloud", "tidal", "streaming de música", "streaming de musica", "streaming musical")
        ):
            return "podcast_media"
        has_negated_music = bool(re.search(r"\b(?:sem|nao|não|no|without)\s+(?:conector\s+|player\s+|streaming\s+)?(?:m[uú]sic\w*|musical)\b", low))
        if not has_negated_music and (
            any(w in low for w in ("youtube music", "yt music", "spotify", "apple music", "deezer", "soundcloud", "tidal", "streaming de música", "streaming de musica", "streaming musical", "player de música", "player de musica"))
            or bool(re.search(r"\bm[uú]sicas?\b", low))
        ):
            return "music_streaming"
        if any(w in low for w in ("netflix", "prime video", "disney", "hbo", "crunchyroll", "youtube", "twitch", "streaming de vídeo", "streaming de video")):
            return "video_streaming"
        if any(w in low for w in ("ifood", "uber eats", "ubereats", "rappi", "delivery", "restaurante", "cardápio", "cardapio", "entrega de comida")):
            return "delivery"
        if any(w in low for w in ("instagram", "twitter", "tiktok", "facebook", "linkedin", "rede social", "social network", "feed social")):
            return "social_network"
        if any(w in low for w in ("banco", "nubank", "fintech", "finanças", "financas", "gestão financeira", "gestao financeira", "financeiro", "investimento", "pagamentos", "carteira", "nexusvault")):
            return "traditional_finance"
        if any(w in low for w in ("loja", "e-commerce", "ecommerce", "marketplace", "roupa", "mercado livre", "amazon", "shopee")):
            return "ecommerce"
        return "general_web"

    @classmethod
    def is_agent_out_of_domain(cls, ag: LegionAgentRecord, domain: str, goal: str) -> Tuple[bool, str]:
        """Filtro negativo rígido: impede escalar agentes fora de domínio (ex: Solidity/Web3/Godot em web/streaming)."""
        if domain not in cls.TRADITIONAL_WEB_DOMAINS:
            return False, ""
        low_goal = (goal or "").lower()
        div_low = (ag.division or "").lower()
        ident_low = f"{ag.slug} {ag.name} {ag.specialty}".lower()

        if div_low in cls.OUT_OF_DOMAIN_DIVISIONS:
            if div_low not in low_goal:
                return True, f"Divisão '{ag.division}' incompatível com o domínio '{domain}'"

        for kw in cls.OUT_OF_DOMAIN_KEYWORDS:
            if kw in ident_low and kw not in low_goal:
                return True, f"Especialidade fora de domínio ('{kw}') bloqueada para '{domain}'"
        return False, ""

    def __init__(
        self, project_root: Optional[Path] = None, memory_manager: Optional[Any] = None,
        specialist_orchestrator: Optional[Any] = None, tool_manager: Optional[Any] = None, model_router: Optional[Any] = None,
    ):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.memory_manager = memory_manager
        self.specialist_orchestrator = specialist_orchestrator
        self.tool_manager = tool_manager or getattr(specialist_orchestrator, "tool_manager", None)
        self.model_router = model_router or getattr(specialist_orchestrator, "model_router", None)
        self.agents: Dict[str, LegionAgentRecord] = {}
        self.slug_to_id: Dict[str, str] = {}
        self.execution_events: List[Dict[str, Any]] = []
        self._cancel_requested: bool = False
        self.discover_and_register_all()

    @staticmethod
    def _parse_frontmatter(raw_md: str) -> Tuple[Dict[str, str], str]:
        txt = raw_md.lstrip()
        if not txt.startswith("---"):
            return {}, raw_md.strip()
        parts = txt.split("---", 2)
        if len(parts) < 3:
            return {}, raw_md.strip()
        meta = {line.split(":", 1)[0].strip().lower(): line.split(":", 1)[1].strip().strip('"').strip("'") for line in parts[1].splitlines() if ":" in line}
        return meta, parts[2].strip()

    @staticmethod
    def _assign_director_and_capabilities(division: str, slug: str, description: str) -> Tuple[str, List[str]]:
        low_slug = f"{division} {slug}".lower()
        low_all = f"{low_slug} {description}".lower()
        caps: List[str] = [division]
        if any(w in low_all for w in ("memory", "knowledge", "documentation", "librarian", "archivist", "historian", "narratologist", "curator", "taxonomy", "ontology", "wiki", "second-brain")):
            return "memory_agent", caps + ["memory", "knowledge", "documentation"]
        if division == "security" or any(w in low_slug for w in ("security", "pentest", "owasp", "threat", "red-team", "blue-team", "audit", "privacy", "trust", "zk-")):
            return "security_agent", caps + ["security", "auditing", "reasoning"]
        if division == "testing" or any(w in low_slug for w in ("testing", "qa-", "quality", "test-", "reality-checker", "accessibility", "finish-gate", "verifier", "evaluator")):
            return "qa_agent", caps + ["qa", "testing", "validation"]
        if division in ("design", "spatial-computing", "blender") or any(w in low_slug for w in ("ui-", "ux-", "frontend", "visual", "3d", "xr-", "shader", "spatial", "brand", "css")):
            return "ui_ux_agent", caps + ["ui_ux", "frontend", "design", "spatial_3d"]
        if division in ("finance", "gis") or any(w in low_slug for w in ("data-", "database", "sql", "analytics", "statistician", "financial", "gis", "cartographer", "quant", "consolidation")):
            return "data_agent", caps + ["data", "analytics", "database"]
        if division == "support" or any(w in low_slug for w in ("debug", "incident", "troubleshoot", "sre", "diagnostics", "error", "maintenance", "support", "service")):
            return "debugging_agent", caps + ["debugging", "resilience", "diagnostics"]
        if division in ("paid-media", "sales") or any(w in low_slug for w in ("automation", "devops", "workflow", "pipeline", "sales", "outreach", "crm", "ads", "campaign", "growth")):
            return "automation_agent", caps + ["automation", "sales_outreach", "workflows"]
        if division in ("academic", "research", "healthcare", "marketing") or any(w in low_slug for w in ("research", "academic", "anthropologist", "geographer", "psychologist", "marketing", "seo", "copy", "content")):
            return "research_agent", caps + ["research", "content", "analysis"]
        if division in ("product", "project-management", "strategy") or any(w in low_slug for w in ("architect", "strategy", "product", "program-manager", "roadmap", "governance", "orchestrator", "consultant")):
            return "chief_architect", caps + ["architecture", "planning", "reasoning"]
        return "senior_developer", caps + ["coding", "engineering", "implementation"]

    def discover_and_register_all(self) -> Dict[str, Any]:
        agency_dir = self.project_root / "server" / "agency_agents"
        candidates: List[Tuple[str, Path]] = []
        if agency_dir.exists():
            for p in sorted(agency_dir.rglob("*.md"), key=lambda x: (x.parent.name.lower(), x.name.lower())):
                if p.parent == agency_dir:
                    continue
                div = p.parent.name
                if div.lower() in self.EXCLUDED_DIRS or p.name.lower() in self.EXCLUDED_FILES:
                    continue
                if p.read_text(encoding="utf-8", errors="ignore").lstrip().startswith("---"):
                    candidates.append((div, p))
        if not candidates:
            claude_dir = self.project_root / ".claude" / "agents"
            if claude_dir.exists():
                for p in sorted(claude_dir.glob("*.md"), key=lambda x: x.name.lower()):
                    if p.name.lower() not in self.EXCLUDED_FILES and p.read_text(encoding="utf-8", errors="ignore").lstrip().startswith("---"):
                        candidates.append(("specialized", p))

        self.agents.clear()
        self.slug_to_id.clear()
        for idx, (div, md_path) in enumerate(candidates[:281], start=1):
            ag_id = f"A{idx:03d}"
            meta, body = self._parse_frontmatter(md_path.read_text(encoding="utf-8", errors="ignore"))
            slug = md_path.stem
            name = meta.get("name") or slug.replace("-", " ").title()
            desc = meta.get("description") or "Especialista técnico registrado na Legião 281."
            director_id, caps = self._assign_director_and_capabilities(div, slug, desc)
            sq_meta = SQUAD_DEFINITIONS[director_id]
            allowed_tools = list(DIRECTOR_DEFAULT_TOOLS.get(director_id, ["read_workspace_file", "memory_search"]))
            if self.specialist_orchestrator and director_id in getattr(self.specialist_orchestrator, "contracts", {}):
                orch_tools = self.specialist_orchestrator.contracts[director_id].allowed_tools
                allowed_tools = list(dict.fromkeys(orch_tools + allowed_tools))

            is_installed = md_path.exists()
            is_registered = is_installed and bool(name and desc and len(body) >= 40 and allowed_tools)
            state = AgentLifecycleState.AVAILABLE if is_registered else (AgentLifecycleState.REGISTERED if is_registered else AgentLifecycleState.INSTALLED)
            rel_path = str(md_path.relative_to(self.project_root)).replace("\\", "/")
            rec = LegionAgentRecord(
                agent_id=ag_id, slug=slug, name=name, division=div, director_id=director_id,
                director_title=sq_meta["director_title"], squad_id=sq_meta["squad_id"], squad_name=sq_meta["squad_name"],
                specialty=desc, capabilities=list(dict.fromkeys(caps)), allowed_tools=allowed_tools,
                dependencies=[f"director:{director_id}", "tool_manager", "memory_manager"], source_file=rel_path,
                emoji=meta.get("emoji", "🤖"), color=meta.get("color", "#00F0FF"), state=state,
                installed=is_installed, registered=is_registered, available=is_registered, prompt_excerpt=body[:500],
            )
            self.agents[ag_id] = rec
            self.slug_to_id[slug] = ag_id

        if self.memory_manager is not None:
            self.index_in_memory()
        return self.get_audit_summary()

    def index_in_memory(self) -> int:
        if self.memory_manager is None:
            return 0
        for ag in self.agents.values():
            summary_val = f"[{ag.agent_id}] {ag.name} ({ag.squad_name} | Diretor: {ag.director_title}) — Especialidade: {ag.specialty} | Estado: {ag.state.value} | Fonte: {ag.source_file}"
            self.memory_manager.store_semantic_fact(
                fact_key=f"legion_281_{ag.agent_id.lower()}", value=summary_val, category="legion_281",
                title=f"{ag.agent_id} — {ag.name}", source=ag.source_file, confidence=1.0,
                sensitivity="internal", namespace="agent/legion_281", force_confirm=True,
            )
        return len(self.agents)

    def get_agent(self, id_or_slug: str) -> Optional[LegionAgentRecord]:
        key = (id_or_slug or "").strip()
        if key.upper() in self.agents:
            return self.agents[key.upper()]
        mapped = self.slug_to_id.get(key.lower())
        return self.agents.get(mapped) if mapped else None

    def set_agent_state(self, id_or_slug: str, new_state: AgentLifecycleState, error: Optional[str] = None) -> bool:
        ag = self.get_agent(id_or_slug)
        if not ag:
            return False
        ag.state = new_state
        ag.available = new_state not in (AgentLifecycleState.DISABLED, AgentLifecycleState.FAILED)
        if error:
            ag.last_error = error
        return True

    def select_agents_with_audit(
        self,
        goal: str,
        required_capabilities: Optional[List[str]] = None,
        max_agents: int = 6,
        complexity: str = "medium",
        max_latency_ms: float = 15000.0,
        budget_usd: float = 0.0,
        domain: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Seleção determinística, auditável e orientada por competência dos 281 agentes:
          - Classifica o domínio do aplicativo e aplica exclusão rígida fora de domínio.
          - Pontua por especialidade técnica, compatibilidade com a stack/módulos,
            ferramentas disponíveis, correspondência direta com a tarefa e histórico REAL
            (somente quando `executions_count > 0`).
          - Garante cobertura funcional equilibrada dos papéis exigidos pelo domínio.
          - Diferencia registrados, disponíveis, elegíveis, excluídos e selecionados.
        """
        resolved_domain = domain or self.classify_app_domain(goal)
        tokens = [w for w in re.split(r"[^a-zA-Z0-9À-ÿ\-]+", (goal or "").lower()) if len(w) >= 3]
        req_caps = {c.lower() for c in (required_capabilities or [])}
        cap_limit = min(max(1, int(max_agents)), 16 if complexity == "high" else (8 if complexity == "medium" else 4))

        registered_count = len(self.agents)
        available_agents = [ag for ag in self.agents.values() if ag.available and ag.state != AgentLifecycleState.DISABLED]

        eligible_agents: List[LegionAgentRecord] = []
        excluded_records: List[Dict[str, str]] = []
        for ag in available_agents:
            if ag.last_latency_ms > 0 and ag.last_latency_ms > max_latency_ms:
                excluded_records.append({"agent_id": ag.agent_id, "slug": ag.slug, "reason": "latency_exceeded"})
                continue
            is_ood, reason = self.is_agent_out_of_domain(ag, resolved_domain, goal)
            if is_ood:
                excluded_records.append({"agent_id": ag.agent_id, "slug": ag.slug, "division": ag.division, "reason": reason})
                continue
            eligible_agents.append(ag)

        profile = self.DOMAIN_ROLE_PROFILES.get(resolved_domain) or self.DOMAIN_ROLE_PROFILES.get(
            "music_streaming" if resolved_domain == "video_streaming" else "general_web"
        )

        def _score_for_role(ag: LegionAgentRecord, role_spec: Dict[str, Any]) -> Tuple[float, List[str]]:
            haystack = f"{ag.slug} {ag.name} {ag.specialty} {ag.division} {' '.join(ag.capabilities)}".lower()
            reasons: List[str] = []
            score = 0.0

            # 1. Correspondência direta com especialidade/papel do módulo
            role_kws = role_spec.get("keywords", ())
            for rank_i, rkw in enumerate(role_kws):
                if rkw in ag.slug.lower():
                    pts = 14.0 - (rank_i * 1.5)
                    score += max(6.0, pts)
                    reasons.append(f"slug compatível com '{rkw}' (+{max(6.0, pts):.1f})")
                elif rkw in haystack:
                    score += 4.5
                    reasons.append(f"especialidade cobre '{rkw}' (+4.5)")

            # 2. Compatibilidade de divisão com stack web
            if ag.division in ("engineering", "design", "testing", "security"):
                score += 3.0
                reasons.append(f"divisão núcleo '{ag.division}' (+3.0)")

            # 3. Capacidades solicitadas e ferramentas disponíveis
            cap_hits = [rc for rc in req_caps if rc in haystack or rc in ag.capabilities]
            if cap_hits:
                pts_cap = min(8.0, 2.5 * len(cap_hits))
                score += pts_cap
                reasons.append(f"capacidades {cap_hits[:3]} (+{pts_cap:.1f})")

            if ag.allowed_tools:
                score += min(2.0, len(ag.allowed_tools) * 0.25)

            # 4. Aderência ao objetivo específico (tokens do prompt)
            tok_hits = [t for t in tokens if t in haystack][:4]
            if tok_hits:
                pts_tok = 1.5 * len(tok_hits)
                score += pts_tok
                reasons.append(f"aderência ao objetivo {tok_hits} (+{pts_tok:.1f})")

            # 5. Desempenho histórico SOMENTE se houver execuções reais registradas
            if ag.executions_count > 0:
                success_rate = max(0.0, (ag.executions_count - ag.failures_count) / max(1, ag.executions_count))
                hist_bonus = round((success_rate - 0.5) * 4.0, 2)
                score += hist_bonus
                reasons.append(f"histórico real ({ag.executions_count} exec, {success_rate*100:.0f}% ok: {hist_bonus:+.1f})")
            elif ag.failures_count > 0:
                score -= ag.failures_count * 2.0

            return round(score, 2), reasons

        selected: List[LegionAgentRecord] = []
        selected_details: List[Dict[str, Any]] = []
        used_ids: set[str] = set()

        # Passagem 1: atribui o especialista determinístico de maior pontuação para cada papel do domínio
        for role_spec in profile:
            if len(selected) >= cap_limit:
                break
            ranked: List[Tuple[float, str, LegionAgentRecord, List[str]]] = []
            for ag in eligible_agents:
                if ag.agent_id in used_ids:
                    continue
                sc, reasons = _score_for_role(ag, role_spec)
                ranked.append((sc, ag.agent_id, ag, reasons))
            ranked.sort(key=lambda item: (-item[0], item[1]))
            if ranked:
                best_sc, _, best_ag, best_reasons = ranked[0]
                best_ag.state = AgentLifecycleState.SELECTED
                used_ids.add(best_ag.agent_id)
                selected.append(best_ag)
                selected_details.append(
                    {
                        "agent_id": best_ag.agent_id,
                        "slug": best_ag.slug,
                        "name": best_ag.name,
                        "domain": resolved_domain,
                        "division": best_ag.division,
                        "specialty": best_ag.specialty,
                        "score": best_sc,
                        "role": role_spec["role"],
                        "assigned_task": role_spec["task"],
                        "assigned_modules": list(role_spec.get("modules", [])),
                        "justification": "; ".join(best_reasons[:4]) or "Competência verificada na stack do domínio",
                    }
                )

        # Passagem 2: caso cap_limit seja maior que o perfil, completa deterministicamente pelos melhores elegíveis restantes
        if len(selected) < cap_limit:
            fallback_role = {"role": "domain_support", "task": f"Suporte especializado para {resolved_domain}", "modules": ["src/components.js"], "keywords": ("frontend", "backend", "ui", "ux", "qa")}
            remaining: List[Tuple[float, str, LegionAgentRecord, List[str]]] = []
            for ag in eligible_agents:
                if ag.agent_id in used_ids:
                    continue
                sc, reasons = _score_for_role(ag, fallback_role)
                remaining.append((sc, ag.agent_id, ag, reasons))
            remaining.sort(key=lambda item: (-item[0], item[1]))
            for sc, _, ag, reasons in remaining:
                if len(selected) >= cap_limit:
                    break
                ag.state = AgentLifecycleState.SELECTED
                used_ids.add(ag.agent_id)
                selected.append(ag)
                selected_details.append(
                    {
                        "agent_id": ag.agent_id,
                        "slug": ag.slug,
                        "name": ag.name,
                        "domain": resolved_domain,
                        "division": ag.division,
                        "specialty": ag.specialty,
                        "score": sc,
                        "role": fallback_role["role"],
                        "assigned_task": fallback_role["task"],
                        "assigned_modules": list(fallback_role["modules"]),
                        "justification": "; ".join(reasons[:4]) or "Competência complementar verificada",
                    }
                )

        # Destaca exemplos relevantes de exclusão (ex: A072 Solidity, A107 Godot) para auditoria transparente
        notable_excluded = [e for e in excluded_records if e["agent_id"] in ("A072", "A107", "A108", "A109", "A274", "A278")]
        other_excluded = [e for e in excluded_records if e not in notable_excluded][:6]

        return {
            "domain": resolved_domain,
            "counts": {
                "registered": registered_count,
                "available": len(available_agents),
                "eligible": len(eligible_agents),
                "excluded_out_of_domain": len(excluded_records),
                "selected": len(selected),
            },
            "selected_records": selected,
            "selected_details": selected_details,
            "excluded_out_of_domain_sample": notable_excluded + other_excluded,
        }

    def select_agents_dynamically(
        self, goal: str, required_capabilities: Optional[List[str]] = None,
        max_agents: int = 6, complexity: str = "medium", max_latency_ms: float = 15000.0, budget_usd: float = 0.0,
    ) -> List[LegionAgentRecord]:
        audit = self.select_agents_with_audit(
            goal=goal,
            required_capabilities=required_capabilities,
            max_agents=max_agents,
            complexity=complexity,
            max_latency_ms=max_latency_ms,
            budget_usd=budget_usd,
        )
        return audit["selected_records"]

    def cancel_active_executions(self) -> Dict[str, Any]:
        self._cancel_requested = True
        cancelled_ids = []
        for ag in self.agents.values():
            if ag.state in (AgentLifecycleState.SELECTED, AgentLifecycleState.RUNNING):
                ag.state = AgentLifecycleState.AVAILABLE
                cancelled_ids.append(ag.agent_id)
        return {"cancelled": True, "cancelled_agents": cancelled_ids}

    async def execute_selected_agents(
        self, goal: str, selected_agents: Optional[List[LegionAgentRecord]] = None,
        max_concurrency: int = 4, timeout_per_agent_sec: float = 35.0, max_retries: int = 1,
        task_runner: Optional[Callable[[LegionAgentRecord, str], Any]] = None,
        use_llm: bool = True,
        tier: str = "planning",
        selection_details: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        self._cancel_requested = False
        audit_sel = None
        if selected_agents is None:
            audit_sel = self.select_agents_with_audit(goal=goal, max_agents=4)
            chosen = audit_sel["selected_records"]
            details_by_id = {d["agent_id"]: d for d in audit_sel["selected_details"]}
        else:
            chosen = selected_agents
            details_by_id = {d["agent_id"]: d for d in (selection_details or [])}
        if use_llm and self.model_router is None:
            try:
                from .model_router import ModelRouter
                self.model_router = ModelRouter()
            except Exception:
                pass
        sem = asyncio.Semaphore(max(1, min(int(max_concurrency), 8)))
        t0 = time.perf_counter()

        async def _run_one(ag: LegionAgentRecord) -> Dict[str, Any]:
            async with sem:
                if self._cancel_requested:
                    ag.state = AgentLifecycleState.AVAILABLE
                    return {"agent_id": ag.agent_id, "name": ag.name, "state": "CANCELLED", "success": False}
                ag.state = AgentLifecycleState.RUNNING
                ag_meta = details_by_id.get(ag.agent_id, {})
                assigned_task = ag_meta.get("assigned_task") or f"Especialidade {ag.specialty}"
                md_path = self.project_root / ag.source_file
                raw_manifest = md_path.read_text(encoding="utf-8", errors="ignore").strip() if md_path.exists() else ag.prompt_excerpt
                manifest_bytes = len(raw_manifest.encode("utf-8"))
                self._emit_event("AGENT_RUNNING", ag, {"goal": goal[:120], "use_llm": use_llm, "tier": tier, "manifest_bytes": manifest_bytes})
                for attempt in range(max_retries + 1):
                    t_ag = time.perf_counter()
                    try:
                        llm_provider = "deterministic"
                        llm_model = "none"
                        fallbacks_used: List[str] = []
                        failure_reason: Optional[str] = None
                        artifact_text = ""
                        if task_runner is not None:
                            coro = task_runner(ag, goal)
                            out = await asyncio.wait_for(coro, timeout=timeout_per_agent_sec) if asyncio.iscoroutine(coro) else coro
                            artifact_text = str(out.get("artifact") or out.get("summary") or out) if isinstance(out, dict) else str(out)
                            llm_provider = out.get("llm_provider", "custom_runner") if isinstance(out, dict) else "custom_runner"
                            llm_model = out.get("llm_model", "custom") if isinstance(out, dict) else "custom"
                        elif use_llm and self.model_router is not None:
                            sys_prompt = (
                                f"Você é o agente especialista [{ag.agent_id}] {ag.name} "
                                f"({ag.squad_name} | Diretor: {ag.director_title} | Divisão: {ag.division}).\n"
                                f"[MANIFESTO OFICIAL DO AGENTE ({ag.source_file})]:\n{raw_manifest}\n"
                            )
                            usr_prompt = (
                                f"MISSÃO: {goal}\n"
                                f"TAREFA DESIGNADA: {assigned_task}\n"
                                f"MÓDULOS ALVO: {', '.join(ag_meta.get('assigned_modules', [])) or 'arquitetura modular'}\n"
                                f"Papel de [{ag.agent_id}] {ag.name} ({ag.specialty}): "
                                "Entregue especificação técnica objetiva, estrutura de dados/componentes, critérios de aceitação e regras concretas para estes módulos (máx 10 linhas em Português)."
                            )
                            rt_res = await asyncio.wait_for(
                                self.model_router.generate(
                                    prompt=usr_prompt,
                                    system_prompt=sys_prompt,
                                    capability="planning" if tier == "planning" else "coding_heavy",
                                    tier=tier,
                                    agent_id=ag.agent_id,
                                    task_name=assigned_task[:80],
                                    max_tokens=500,
                                    temperature=0.35,
                                ),
                                timeout=timeout_per_agent_sec,
                            )
                            fallbacks_used = list(getattr(rt_res, "fallbacks_triggered", []) or [])
                            if rt_res.success and rt_res.text.strip():
                                llm_provider = rt_res.provider
                                llm_model = getattr(rt_res, "resolved_model_id", "") or rt_res.model_id
                                artifact_text = rt_res.text.strip()
                                out = {
                                    "summary": artifact_text,
                                    "provider": llm_provider,
                                    "model_id": llm_model,
                                    "requested_tier": tier,
                                    "fallbacks": fallbacks_used,
                                    "manifest_bytes_injected": manifest_bytes,
                                }
                            else:
                                failure_reason = rt_res.error or f"Falha ao executar LLM no tier '{tier}'"
                                raise RuntimeError(failure_reason)
                        elif self.specialist_orchestrator is not None:
                            sp_res = await asyncio.wait_for(
                                self.specialist_orchestrator.run_specialist(
                                    ag.director_id,
                                    {"goal": f"[{ag.agent_id} {ag.name}] {goal}", "tool_calls": []},
                                    use_llm=use_llm,
                                ),
                                timeout=timeout_per_agent_sec,
                            )
                            out = sp_res.to_dict()
                            artifact_text = str(out.get("summary") or "")
                            llm_provider = "specialist_orchestrator"
                            llm_model = ag.director_id
                        else:
                            artifact_text = f"[{ag.agent_id} {ag.name}] Manifesto ({manifest_bytes} bytes) aplicado."
                            out = {"summary": artifact_text, "manifest_bytes_injected": manifest_bytes}
                        lat = round((time.perf_counter() - t_ag) * 1000.0, 2)
                        ag.last_latency_ms = lat
                        ag.executions_count += 1
                        ag.state = AgentLifecycleState.COMPLETED
                        self._emit_event("AGENT_COMPLETED", ag, {"latency_ms": lat, "attempt": attempt + 1, "llm_provider": llm_provider, "llm_model": llm_model, "manifest_bytes": manifest_bytes})
                        return {
                            "agent_id": ag.agent_id,
                            "slug": ag.slug,
                            "name": ag.name,
                            "division": ag.division,
                            "domain": ag_meta.get("domain", ""),
                            "specialty": ag.specialty,
                            "score": ag_meta.get("score", 0.0),
                            "justification": ag_meta.get("justification", ""),
                            "assigned_task": assigned_task,
                            "assigned_modules": ag_meta.get("assigned_modules", []),
                            "squad_id": ag.squad_id,
                            "director_id": ag.director_id,
                            "source_file": ag.source_file,
                            "manifest_bytes_injected": manifest_bytes,
                            "use_llm": bool(use_llm),
                            "requested_tier": tier,
                            "llm_provider": llm_provider,
                            "llm_model": llm_model,
                            "fallbacks": fallbacks_used,
                            "state": ag.state.value,
                            "success": True,
                            "latency_ms": lat,
                            "failure_reason": None,
                            "artifact": artifact_text,
                            "output": out,
                        }
                    except Exception as exc:
                        lat = round((time.perf_counter() - t_ag) * 1000.0, 2)
                        ag.last_error = str(exc)
                        if attempt >= max_retries:
                            ag.failures_count += 1
                            ag.state = AgentLifecycleState.FAILED
                            self._emit_event("AGENT_FAILED", ag, {"error": str(exc), "latency_ms": lat})
                            return {
                                "agent_id": ag.agent_id,
                                "slug": ag.slug,
                                "name": ag.name,
                                "division": ag.division,
                                "domain": ag_meta.get("domain", ""),
                                "specialty": ag.specialty,
                                "score": ag_meta.get("score", 0.0),
                                "justification": ag_meta.get("justification", ""),
                                "assigned_task": assigned_task,
                                "assigned_modules": ag_meta.get("assigned_modules", []),
                                "squad_id": ag.squad_id,
                                "director_id": ag.director_id,
                                "source_file": ag.source_file,
                                "manifest_bytes_injected": manifest_bytes,
                                "use_llm": bool(use_llm),
                                "requested_tier": tier,
                                "llm_provider": "none",
                                "llm_model": "none",
                                "fallbacks": [],
                                "state": ag.state.value,
                                "success": False,
                                "latency_ms": lat,
                                "failure_reason": str(exc),
                                "error": str(exc),
                            }
                        await asyncio.sleep(0.15 * (attempt + 1))

        results = list(await asyncio.gather(*[_run_one(a) for a in chosen]))
        total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        completed_cnt = sum(1 for r in results if r.get("success"))
        failed_cnt = sum(1 for r in results if not r.get("success"))
        total_manifest_bytes = sum(int(r.get("manifest_bytes_injected", 0)) for r in results)
        return {
            "goal": goal,
            "use_llm": bool(use_llm),
            "total_registered": len(self.agents),
            "selected_count": len(chosen),
            "completed_count": completed_cnt,
            "failed_count": failed_cnt,
            "executed_agent_ids": [r["agent_id"] for r in results if r.get("success")],
            "total_manifest_bytes_injected": total_manifest_bytes,
            "partial_failure": completed_cnt > 0 and failed_cnt > 0,
            "total_duration_ms": total_ms,
            "throughput_agents_per_sec": round((completed_cnt / (total_ms / 1000.0)), 2) if total_ms > 0 else 0.0,
            "results": results,
        }

    def _emit_event(self, event_type: str, ag: LegionAgentRecord, extra: Dict[str, Any]) -> None:
        self.execution_events.append({"timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "event_type": event_type, "agent_id": ag.agent_id, "slug": ag.slug, "name": ag.name, "squad_id": ag.squad_id, "director_id": ag.director_id, "state": ag.state.value, **extra})
        self.execution_events = self.execution_events[-400:]

    def get_squads_summary(self) -> List[Dict[str, Any]]:
        squads = {dir_id: {"squad_id": s["squad_id"], "squad_name": s["squad_name"], "director_id": dir_id, "director_title": s["director_title"], "count": 0, "available_count": 0, "agent_ids": [], "issues": []} for dir_id, s in SQUAD_DEFINITIONS.items()}
        for ag in self.agents.values():
            sq = squads[ag.director_id]
            sq["count"] += 1
            if ag.available:
                sq["available_count"] += 1
            else:
                sq["issues"].append(f"{ag.agent_id}: {ag.last_error or ag.state.value}")
            sq["agent_ids"].append(ag.agent_id)
        return list(squads.values())

    def get_audit_summary(self) -> Dict[str, Any]:
        states = {s.value: 0 for s in AgentLifecycleState}
        for ag in self.agents.values():
            states[ag.state.value] = states.get(ag.state.value, 0) + 1
        return {"total_found": len(self.agents), "total_installed": sum(1 for a in self.agents.values() if a.installed), "total_registered": sum(1 for a in self.agents.values() if a.registered), "total_available": sum(1 for a in self.agents.values() if a.available), "states": states, "squads": self.get_squads_summary()}
