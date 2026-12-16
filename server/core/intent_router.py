"""
Roteador Central de Intenções do J.A.R.V.I.S. / RAFAEL OS (100% Genérico).

Responsabilidades:
1. Separar SEMPRE Intenção (ação) de Alvo (nome/URL/slug do aplicativo ou site).
2. Aplicar ordem estrita de precedência global para QUALQUER aplicativo ou site mencionado:
   1) APPROVE_EXPORT: "aprovar clone", "aprovar app", "aprovar aplicativo", "exportar clone"
   2) CLONE_REVERSE: "clonar", "clona", "clone", "recriar", "recria", "engenharia reversa",
      "reverse", "fazer um app igual", "criar um clone", "refazer clone", "ajustar clone"
      -> REGRA ABSOLUTA: open_browser_allowed = False (PROIBIDO abrir navegador/site externo).
   3) MODULE_CONTROL: comandos explícitos de módulos sob demanda (Olho de Deus, Microfone, Reverse).
   4) OPEN_TARGET: SOMENTE quando houver verbo explícito de abertura ("abrir", "abre", "acessar",
      "entrar no", "ir para", "lançar"). Usa ordenação dinâmica por frase mais longa primeiro
      (longest-match-first) com limites de palavra, impedindo que nomes curtos ("youtube", "google",
      "prime") atropelem nomes compostos ("youtube music", "google maps", "prime video").
   5) GENERAL_CHAT: qualquer outra frase segue para o fluxo normal de diálogo.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class IntentType(str, Enum):
    APPROVE_EXPORT = "APPROVE_EXPORT"
    INSPECT_LOCAL = "INSPECT_LOCAL"
    CLONE_REVERSE = "CLONE_REVERSE"
    MODULE_CONTROL = "MODULE_CONTROL"
    OPEN_TARGET = "OPEN_TARGET"
    GENERAL_CHAT = "GENERAL_CHAT"


@dataclass
class TargetCatalogEntry:
    aliases: Tuple[str, ...]
    canonical_name: str
    slug: str
    open_url_or_cmd: str
    project_type: str = "commercial_web_platform"
    brand_color: str = "#00F0FF"
    bg_color: str = "#090B10"


@dataclass
class IntentDecision:
    intent: IntentType
    raw_prompt: str
    action_verb: str
    target_name: str = ""
    target_slug: str = ""
    target_url_or_cmd: Optional[str] = None
    open_browser_allowed: bool = False
    module_name: Optional[str] = None
    module_action: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    execution_id: str = field(default_factory=lambda: f"exec_{uuid.uuid4().hex[:12]}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "intent": self.intent.value,
            "raw_prompt": self.raw_prompt,
            "action_verb": self.action_verb,
            "target_name": self.target_name,
            "target_slug": self.target_slug,
            "target_url_or_cmd": self.target_url_or_cmd,
            "open_browser_allowed": self.open_browser_allowed,
            "module_name": self.module_name,
            "module_action": self.module_action,
            "metadata": dict(self.metadata),
        }


# Catálogo extensível de destinos e metadados de marca (consultado SEMPRE via longest-match-first)
KNOWN_TARGETS_CATALOG: Tuple[TargetCatalogEntry, ...] = (
    # Mídia & Música (Compostos e Simples)
    TargetCatalogEntry(
        aliases=("youtube music", "yt music", "youtube musica", "youtube música", "youtobe music"),
        canonical_name="YouTube Music",
        slug="youtube_music",
        open_url_or_cmd="https://music.youtube.com",
        project_type="music_streaming_platform",
        brand_color="#FF0033",
        bg_color="#030303",
    ),
    TargetCatalogEntry(
        aliases=("youtube studio", "yt studio"),
        canonical_name="YouTube Studio",
        slug="youtube_studio",
        open_url_or_cmd="https://studio.youtube.com",
        project_type="creator_analytics_studio",
        brand_color="#FF0000",
        bg_color="#0F0F0F",
    ),
    TargetCatalogEntry(
        aliases=("youtube", "youtobe", "yotube"),
        canonical_name="YouTube",
        slug="youtube",
        open_url_or_cmd="https://www.youtube.com",
        project_type="streaming_video_platform",
        brand_color="#FF0000",
        bg_color="#0F0F0F",
    ),
    TargetCatalogEntry(
        aliases=("apple music",),
        canonical_name="Apple Music",
        slug="apple_music",
        open_url_or_cmd="https://music.apple.com",
        project_type="music_streaming_platform",
        brand_color="#FA243C",
        bg_color="#111113",
    ),
    TargetCatalogEntry(
        aliases=("spotify", "sportify", "spotfy", "spotifi", "spotyfy"),
        canonical_name="Spotify",
        slug="spotify",
        open_url_or_cmd="spotify:",
        project_type="music_streaming_platform",
        brand_color="#1DB954",
        bg_color="#121212",
    ),
    TargetCatalogEntry(
        aliases=("deezer", "dezer"),
        canonical_name="Deezer",
        slug="deezer",
        open_url_or_cmd="https://www.deezer.com",
        project_type="music_streaming_platform",
        brand_color="#A238FF",
        bg_color="#0F0D15",
    ),
    TargetCatalogEntry(
        aliases=("soundcloud", "sound cloud"),
        canonical_name="SoundCloud",
        slug="soundcloud",
        open_url_or_cmd="https://soundcloud.com",
        project_type="music_streaming_platform",
        brand_color="#FF5500",
        bg_color="#111111",
    ),
    # Streaming de Vídeo
    TargetCatalogEntry(
        aliases=("amazon prime video", "prime video", "amazon prime", "primevideo"),
        canonical_name="Prime Video",
        slug="prime_video",
        open_url_or_cmd="https://www.primevideo.com",
        project_type="streaming_video_platform",
        brand_color="#00A8E1",
        bg_color="#0F171E",
    ),
    TargetCatalogEntry(
        aliases=("netflix", "netiflix", "netfix", "netflx"),
        canonical_name="Netflix",
        slug="netflix",
        open_url_or_cmd="https://www.netflix.com",
        project_type="streaming_video_platform",
        brand_color="#E50914",
        bg_color="#141414",
    ),
    TargetCatalogEntry(
        aliases=("disney plus", "disney+", "disnei plus", "disnei+"),
        canonical_name="Disney+",
        slug="disney_plus",
        open_url_or_cmd="https://www.disneyplus.com",
        project_type="streaming_video_platform",
        brand_color="#0063E5",
        bg_color="#040714",
    ),
    TargetCatalogEntry(
        aliases=("crunchyroll", "crunchroll", "crunchy rol"),
        canonical_name="Crunchyroll",
        slug="crunchyroll",
        open_url_or_cmd="https://www.crunchyroll.com",
        project_type="anime_streaming_platform",
        brand_color="#F47521",
        bg_color="#0B0C10",
    ),
    TargetCatalogEntry(
        aliases=("hbo max", "hbomax"),
        canonical_name="HBO Max",
        slug="hbo_max",
        open_url_or_cmd="https://www.max.com",
        project_type="streaming_video_platform",
        brand_color="#002BE7",
        bg_color="#07051A",
    ),
    TargetCatalogEntry(
        aliases=("globoplay", "globo play"),
        canonical_name="Globoplay",
        slug="globoplay",
        open_url_or_cmd="https://globoplay.globo.com",
        project_type="streaming_video_platform",
        brand_color="#FB283B",
        bg_color="#111111",
    ),
    TargetCatalogEntry(
        aliases=("twitch", "tuitch", "twich"),
        canonical_name="Twitch",
        slug="twitch",
        open_url_or_cmd="https://www.twitch.tv",
        project_type="streaming_video_platform",
        brand_color="#9146FF",
        bg_color="#0E0E10",
    ),
    TargetCatalogEntry(
        aliases=("unitv", "uni tv"),
        canonical_name="UniTV",
        slug="unitv",
        open_url_or_cmd="https://unitv.club",
        project_type="streaming_video_platform",
        brand_color="#00E5FF",
        bg_color="#0A0E17",
    ),
    # Delivery & Mobilidade
    TargetCatalogEntry(
        aliases=("ifood", "i food"),
        canonical_name="iFood",
        slug="ifood",
        open_url_or_cmd="https://www.ifood.com.br",
        project_type="food_delivery_platform",
        brand_color="#EA1D2C",
        bg_color="#12080A",
    ),
    TargetCatalogEntry(
        aliases=("uber eats",),
        canonical_name="Uber Eats",
        slug="uber_eats",
        open_url_or_cmd="https://www.ubereats.com",
        project_type="food_delivery_platform",
        brand_color="#06C167",
        bg_color="#0A0F0D",
    ),
    TargetCatalogEntry(
        aliases=("uber",),
        canonical_name="Uber",
        slug="uber",
        open_url_or_cmd="https://m.uber.com",
        project_type="mobility_ride_hailing_platform",
        brand_color="#00E5FF",
        bg_color="#09090B",
    ),
    TargetCatalogEntry(
        aliases=("99 pop", "99pop", "99 taxi", "99app"),
        canonical_name="99",
        slug="app_99",
        open_url_or_cmd="https://99app.com",
        project_type="mobility_ride_hailing_platform",
        brand_color="#FFB800",
        bg_color="#12100B",
    ),
    TargetCatalogEntry(
        aliases=("rappi",),
        canonical_name="Rappi",
        slug="rappi",
        open_url_or_cmd="https://www.rappi.com.br",
        project_type="food_delivery_platform",
        brand_color="#FF441F",
        bg_color="#140B09",
    ),
    # Fintechs & Bancos
    TargetCatalogEntry(
        aliases=("nubank", "nu bank"),
        canonical_name="Nubank",
        slug="nubank",
        open_url_or_cmd="https://nubank.com.br",
        project_type="fintech_digital_bank_platform",
        brand_color="#820AD1",
        bg_color="#0B0414",
    ),
    TargetCatalogEntry(
        aliases=("banco inter",),
        canonical_name="Banco Inter",
        slug="banco_inter",
        open_url_or_cmd="https://www.inter.co",
        project_type="fintech_digital_bank_platform",
        brand_color="#FF7A00",
        bg_color="#120C07",
    ),
    TargetCatalogEntry(
        aliases=("mercado pago", "mercadopago"),
        canonical_name="Mercado Pago",
        slug="mercado_pago",
        open_url_or_cmd="https://www.mercadopago.com.br",
        project_type="fintech_digital_bank_platform",
        brand_color="#009EE3",
        bg_color="#071018",
    ),
    TargetCatalogEntry(
        aliases=("picpay", "pic pay"),
        canonical_name="PicPay",
        slug="picpay",
        open_url_or_cmd="https://picpay.com",
        project_type="fintech_digital_bank_platform",
        brand_color="#21C25E",
        bg_color="#07120B",
    ),
    # Comunicação & Redes Sociais
    TargetCatalogEntry(
        aliases=("discord",),
        canonical_name="Discord",
        slug="discord",
        open_url_or_cmd="https://discord.com/app",
        project_type="realtime_community_chat_platform",
        brand_color="#5865F2",
        bg_color="#1E1F22",
    ),
    TargetCatalogEntry(
        aliases=("whatsapp web", "whatsapp"),
        canonical_name="WhatsApp",
        slug="whatsapp",
        open_url_or_cmd="https://web.whatsapp.com",
        project_type="realtime_messaging_platform",
        brand_color="#25D366",
        bg_color="#0B141A",
    ),
    TargetCatalogEntry(
        aliases=("telegram",),
        canonical_name="Telegram",
        slug="telegram",
        open_url_or_cmd="https://web.telegram.org",
        project_type="realtime_messaging_platform",
        brand_color="#24A1DE",
        bg_color="#0E1621",
    ),
    TargetCatalogEntry(
        aliases=("instagram",),
        canonical_name="Instagram",
        slug="instagram",
        open_url_or_cmd="https://www.instagram.com",
        project_type="social_media_platform",
        brand_color="#E1306C",
        bg_color="#0A0A0A",
    ),
    TargetCatalogEntry(
        aliases=("tiktok", "tik tok"),
        canonical_name="TikTok",
        slug="tiktok",
        open_url_or_cmd="https://www.tiktok.com",
        project_type="short_video_social_platform",
        brand_color="#00F2FE",
        bg_color="#010101",
    ),
    TargetCatalogEntry(
        aliases=("linkedin",),
        canonical_name="LinkedIn",
        slug="linkedin",
        open_url_or_cmd="https://www.linkedin.com",
        project_type="professional_network_platform",
        brand_color="#0A66C2",
        bg_color="#090D14",
    ),
    TargetCatalogEntry(
        aliases=("twitter", "x.com"),
        canonical_name="X (Twitter)",
        slug="twitter_x",
        open_url_or_cmd="https://x.com",
        project_type="social_media_platform",
        brand_color="#1D9BF0",
        bg_color="#000000",
    ),
    TargetCatalogEntry(
        aliases=("slack",),
        canonical_name="Slack",
        slug="slack",
        open_url_or_cmd="https://app.slack.com",
        project_type="team_collaboration_platform",
        brand_color="#E01E5A",
        bg_color="#1A1D21",
    ),
    # Ecossistema Google (Compostos primeiro via longest-match-first!)
    TargetCatalogEntry(
        aliases=("google maps",),
        canonical_name="Google Maps",
        slug="google_maps",
        open_url_or_cmd="https://maps.google.com",
        project_type="geospatial_navigation_platform",
        brand_color="#34A853",
        bg_color="#0B1218",
    ),
    TargetCatalogEntry(
        aliases=("google drive",),
        canonical_name="Google Drive",
        slug="google_drive",
        open_url_or_cmd="https://drive.google.com",
        project_type="cloud_storage_workspace",
        brand_color="#4285F4",
        bg_color="#0B0F17",
    ),
    TargetCatalogEntry(
        aliases=("google meet",),
        canonical_name="Google Meet",
        slug="google_meet",
        open_url_or_cmd="https://meet.google.com",
        project_type="video_conferencing_platform",
        brand_color="#00897B",
        bg_color="#0B1114",
    ),
    TargetCatalogEntry(
        aliases=("google docs",),
        canonical_name="Google Docs",
        slug="google_docs",
        open_url_or_cmd="https://docs.google.com",
        project_type="collaborative_document_suite",
        brand_color="#4285F4",
        bg_color="#0B0F17",
    ),
    TargetCatalogEntry(
        aliases=("google",),
        canonical_name="Google",
        slug="google",
        open_url_or_cmd="https://www.google.com",
        project_type="search_engine_portal",
        brand_color="#4285F4",
        bg_color="#0B0F17",
    ),
    TargetCatalogEntry(
        aliases=("gmail",),
        canonical_name="Gmail",
        slug="gmail",
        open_url_or_cmd="https://mail.google.com",
        project_type="email_productivity_client",
        brand_color="#EA4335",
        bg_color="#0D1117",
    ),
    # E-commerce & Viagens
    TargetCatalogEntry(
        aliases=("mercado livre", "mercadolivre"),
        canonical_name="Mercado Livre",
        slug="mercado_livre",
        open_url_or_cmd="https://www.mercadolivre.com.br",
        project_type="ecommerce_marketplace_platform",
        brand_color="#FFE600",
        bg_color="#121108",
    ),
    TargetCatalogEntry(
        aliases=("shopee",),
        canonical_name="Shopee",
        slug="shopee",
        open_url_or_cmd="https://shopee.com.br",
        project_type="ecommerce_marketplace_platform",
        brand_color="#EE4D2D",
        bg_color="#140A08",
    ),
    TargetCatalogEntry(
        aliases=("amazon",),
        canonical_name="Amazon",
        slug="amazon",
        open_url_or_cmd="https://www.amazon.com.br",
        project_type="ecommerce_marketplace_platform",
        brand_color="#FF9900",
        bg_color="#0F1111",
    ),
    TargetCatalogEntry(
        aliases=("airbnb",),
        canonical_name="Airbnb",
        slug="airbnb",
        open_url_or_cmd="https://www.airbnb.com.br",
        project_type="hospitality_booking_platform",
        brand_color="#FF385C",
        bg_color="#11090B",
    ),
    TargetCatalogEntry(
        aliases=("booking.com", "booking"),
        canonical_name="Booking.com",
        slug="booking",
        open_url_or_cmd="https://www.booking.com",
        project_type="hospitality_booking_platform",
        brand_color="#003580",
        bg_color="#060D1A",
    ),
    # Dev, Design & Produtividade
    TargetCatalogEntry(
        aliases=("github", "git hub"),
        canonical_name="GitHub",
        slug="github",
        open_url_or_cmd="https://github.com",
        project_type="developer_code_platform",
        brand_color="#58A6FF",
        bg_color="#0D1117",
    ),
    TargetCatalogEntry(
        aliases=("figma",),
        canonical_name="Figma",
        slug="figma",
        open_url_or_cmd="https://www.figma.com",
        project_type="collaborative_design_studio",
        brand_color="#F24E1E",
        bg_color="#1E1E1E",
    ),
    TargetCatalogEntry(
        aliases=("notion",),
        canonical_name="Notion",
        slug="notion",
        open_url_or_cmd="https://www.notion.so",
        project_type="knowledge_workspace_platform",
        brand_color="#E2E8F0",
        bg_color="#191919",
    ),
    TargetCatalogEntry(
        aliases=("trello",),
        canonical_name="Trello",
        slug="trello",
        open_url_or_cmd="https://trello.com",
        project_type="kanban_project_management",
        brand_color="#0079BF",
        bg_color="#09121C",
    ),
    TargetCatalogEntry(
        aliases=("canva",),
        canonical_name="Canva",
        slug="canva",
        open_url_or_cmd="https://www.canva.com",
        project_type="graphic_design_platform",
        brand_color="#00C4CC",
        bg_color="#0E1318",
    ),
    TargetCatalogEntry(
        aliases=("chatgpt", "chat gpt"),
        canonical_name="ChatGPT",
        slug="chatgpt",
        open_url_or_cmd="https://chatgpt.com",
        project_type="ai_assistant_workspace",
        brand_color="#10A37F",
        bg_color="#171717",
    ),
    # Acadêmico & Utilitários do Sistema
    TargetCatalogEntry(
        aliases=(
            "portal do aluno unievangelica", "portal do aluno unievangélica",
            "ava unievangelica", "ava unievangélica",
            "portal unievangelica", "portal unievangélica",
            "unievangelica", "unievangélica", "univangelica", "univangélica",
            "portal do aluno", "ava da faculdade",
        ),
        canonical_name="Portal UniEVANGÉLICA",
        slug="unievangelica",
        open_url_or_cmd="https://aluno.unievangelica.edu.br",
        project_type="academic_university_portal",
        brand_color="#005BAA",
        bg_color="#08101C",
    ),
    TargetCatalogEntry(
        aliases=("lyceum",),
        canonical_name="Lyceum UniEVANGÉLICA",
        slug="lyceum",
        open_url_or_cmd="https://aluno.unievangelica.edu.br",
        project_type="academic_university_portal",
        brand_color="#005BAA",
        bg_color="#08101C",
    ),
    TargetCatalogEntry(
        aliases=("visual studio code", "vs code", "vscode"),
        canonical_name="Visual Studio Code",
        slug="vscode",
        open_url_or_cmd="code",
        project_type="developer_code_ide",
        brand_color="#007ACC",
        bg_color="#1E1E1E",
    ),
    TargetCatalogEntry(
        aliases=("cursor ai", "cursor"),
        canonical_name="Cursor AI IDE",
        slug="cursor",
        open_url_or_cmd="cursor",
        project_type="developer_code_ide",
        brand_color="#00F0FF",
        bg_color="#0D1117",
    ),
    TargetCatalogEntry(
        aliases=("steam",),
        canonical_name="Steam Client",
        slug="steam",
        open_url_or_cmd="steam://open/main",
        project_type="gaming_distribution_platform",
        brand_color="#66C0F4",
        bg_color="#171A21",
    ),
    TargetCatalogEntry(
        aliases=("google chrome", "chrome"),
        canonical_name="Google Chrome",
        slug="chrome",
        open_url_or_cmd="chrome",
        project_type="web_browser_app",
        brand_color="#4285F4",
        bg_color="#0B0F17",
    ),
    TargetCatalogEntry(
        aliases=("microsoft edge", "edge"),
        canonical_name="Microsoft Edge",
        slug="edge",
        open_url_or_cmd="msedge",
        project_type="web_browser_app",
        brand_color="#0078D7",
        bg_color="#0B0F17",
    ),
    TargetCatalogEntry(
        aliases=("gerenciador de tarefas", "taskmgr"),
        canonical_name="Gerenciador de Tarefas",
        slug="taskmgr",
        open_url_or_cmd="taskmgr.exe",
        project_type="utility_desktop_app",
        brand_color="#00F0FF",
        bg_color="#090B10",
    ),
    TargetCatalogEntry(
        aliases=("calculadora", "calc"),
        canonical_name="Calculadora",
        slug="calculadora",
        open_url_or_cmd="calc.exe",
        project_type="utility_desktop_app",
        brand_color="#00F0FF",
        bg_color="#090B10",
    ),
    TargetCatalogEntry(
        aliases=("bloco de notas", "notepad"),
        canonical_name="Bloco de Notas",
        slug="notepad",
        open_url_or_cmd="notepad.exe",
        project_type="utility_desktop_app",
        brand_color="#00F0FF",
        bg_color="#090B10",
    ),
    TargetCatalogEntry(
        aliases=("explorador de arquivos", "explorador", "explorer"),
        canonical_name="Explorador de Arquivos",
        slug="explorer",
        open_url_or_cmd="explorer.exe",
        project_type="utility_desktop_app",
        brand_color="#FFB800",
        bg_color="#090B10",
    ),
)


class IntentRouter:
    """
    Roteador Central de Intenções 100% Genérico.
    Garante separação estrita entre Intenção (verbo/ação) e Alvo (nome/slug/URL),
    precedência absoluta de CLONE_REVERSE sobre OPEN_TARGET e resolução de alvos
    por frase mais longa primeiro (longest-match-first) com limites de palavra.
    """

    # 1. Padrões de APPROVE_EXPORT
    _APPROVE_PATTERNS: Tuple[re.Pattern[str], ...] = (
        re.compile(
            r"(?i)\b(?P<verb>aprovar\s+e\s+exportar|aprovar|aprove|aprova|exportar|exporte|exporta)\s+"
            r"(?:o\s+|a\s+)?(?:clone|app|aplicativo|projeto|staging|site)\s+(?:do\s+|da\s+|de\s+)?(?P<target>.+)$"
        ),
        re.compile(
            r"(?i)\b(?P<verb>aprovar\s+e\s+exportar|aprovar\s+clone|aprovar\s+app|aprovar\s+aplicativo|exportar\s+clone)\s*(?P<target>.+)?$"
        ),
    )

    # 2. Padrões de reconstrução/clonagem explícita vs inspeção local
    _EXPLICIT_RECONSTRUCT_PATTERNS: Tuple[re.Pattern[str], ...] = (
        re.compile(
            r"(?i)\b(?P<verb>refazer\s+(?:o\s+)?clone|ajustar\s+(?:o\s+)?clone|refa[cç]a\s+(?:o\s+)?clone|ajuste\s+(?:o\s+)?clone)\b"
        ),
        re.compile(
            r"(?i)\b(?P<verb>fazer\s+um\s+(?:app|aplicativo|site|sistema)\s+igual|fa[cç]a\s+um\s+(?:app|aplicativo|site|sistema)\s+igual|"
            r"faz\s+um\s+(?:app|aplicativo|site|sistema)\s+igual|criar\s+um\s+(?:app|aplicativo|site|sistema)\s+igual|"
            r"cria\s+um\s+(?:app|aplicativo|site|sistema)\s+igual|crie\s+um\s+(?:app|aplicativo|site|sistema)\s+igual)\b"
        ),
        re.compile(
            r"(?i)\b(?P<verb>criar\s+um\s+clone|cria\s+um\s+clone|crie\s+um\s+clone|fazer\s+um\s+clone|fa[cç]a\s+um\s+clone|faz\s+um\s+clone|gerar\s+um\s+clone)\b"
        ),
        re.compile(
            r"(?i)\b(?P<verb>clonar|clona|clone|clocar|reconstruir|reconstrua|reconstr[oó]i|recriar|recria|recrie)\b"
        ),
    )

    _EXPLICIT_INSPECT_PATTERNS: Tuple[re.Pattern[str], ...] = (
        re.compile(
            r"(?i)\b(?P<verb>rea\s+inspecionar|rea\s+inspecione|rea\s+inspeciona|rea\s+analisar|rea\s+analise|"
            r"inspecionar\s+com\s+rea|analisar\s+com\s+rea|analyze-javascript-application)\b"
        ),
        re.compile(
            r"(?i)\b(?P<verb>inspecionar|inspecione|inspeciona|analisar|analise|analisa|diagnosticar|diagnostique|auditar|audite|examinar|examine)\b"
        ),
    )

    _AMBIGUOUS_REVERSE_PATTERN: re.Pattern[str] = re.compile(
        r"(?i)\b(?P<verb>engenharia\s+reversa|reverse\s+engineer|reverse)\b"
    )

    # 2b. Padrões legados de CLONE_REVERSE (para alvos remotos/nomes de apps)
    _CLONE_PATTERNS: Tuple[re.Pattern[str], ...] = (
        *_EXPLICIT_RECONSTRUCT_PATTERNS,
        _AMBIGUOUS_REVERSE_PATTERN,
    )

    _LOCAL_TARGET_EXTENSIONS: Tuple[str, ...] = (
        ".apk", ".exe", ".dll", ".sys", ".asar", ".sqlite", ".sqlite3", ".db", ".pyc", ".gguf", ".safetensors", ".har", ".saz"
    )

    @classmethod
    def extract_local_target_path(cls, raw_prompt: str) -> Optional[str]:
        """
        Extrai caminho local explícito (pasta JS/Electron, .asar, .apk, .exe/.dll/.sys ou diretório do projeto)
        sem falsos positivos em palavras comuns de briefing.
        """
        prompt = (raw_prompt or "").strip()
        if not prompt:
            return None
        project_root = Path(__file__).resolve().parents[2]

        # 1. Caminho entre aspas (preserva espaços em caminhos Windows/POSIX)
        for q in re.findall(r'["\']([A-Za-z]:[\\/][^"\']+|(?:\.\.?[\\/])[^"\']+)["\']', prompt):
            cleaned = q.strip()
            if os.path.exists(cleaned) or re.match(r"^[A-Za-z]:[\\/]", cleaned) or cleaned.startswith(("./", ".\\", "../", "..\\")):
                return os.path.abspath(cleaned) if not os.path.isabs(cleaned) and os.path.exists(cleaned) else cleaned

        # 2. Caminho Windows explícito (C:\... ou C:/...)
        for wp in re.findall(r'([A-Za-z]:[\\/][^\s"\'<>|]+)', prompt):
            cleaned = wp.rstrip(".,;)?!")
            if cleaned:
                return os.path.abspath(cleaned) if os.path.exists(cleaned) else cleaned

        # 3. Caminho relativo explícito com separador (./foo, .\foo, subdir/app)
        for tok in prompt.split():
            cleaned = tok.strip("\"'.,;()?!")
            if not cleaned or cleaned.startswith(("http://", "https://")):
                continue
            if cleaned.startswith(("./", ".\\", "../", "..\\")) or "/" in cleaned or "\\" in cleaned:
                cand = (project_root / cleaned).resolve()
                if cand.exists():
                    return str(cand)
                if cleaned.startswith(("./", ".\\", "../", "..\\")) or cleaned.lower().endswith(cls._LOCAL_TARGET_EXTENSIONS):
                    return str(cand)

        # 4. Nome de arquivo com extensão local conhecida ou diretórios conhecidos do projeto
        for tok in prompt.split():
            cleaned = tok.strip("\"'.,;()?!")
            low = cleaned.lower()
            if not cleaned:
                continue
            if low.endswith(cls._LOCAL_TARGET_EXTENSIONS):
                cand = (project_root / cleaned).resolve()
                return str(cand) if cand.exists() else cleaned
            if low in ("display1_core", "display2_entity"):
                cand = (project_root / cleaned).resolve()
                if cand.exists():
                    return str(cand)

        return None

    # 4. Padrão de verbo explícito para OPEN_TARGET
    _OPEN_VERB_PATTERN: re.Pattern[str] = re.compile(
        r"(?i)\b(?P<verb>abrir|abre|abra|acessar|acesse|acessa|"
        r"entrar\s+no|entrar\s+na|entrar\s+em|entra\s+no|entra\s+na|entra\s+em|entre\s+no|entre\s+na|entre\s+em|"
        r"ir\s+para|vai\s+para|v[aá]\s+para|lan[cç]ar|lance|lanca)\b"
    )

    # Exclusões conversacionais/mensagens que não são abertura de site/app
    _OPEN_EXCLUSIONS_PATTERN: re.Pattern[str] = re.compile(
        r"(?i)\b(?:(?:abrir|abre|abra)\s+(?:a\s+|uma\s+)?(?:conversa|exce[cç][aã]o|chamado|ticket|m[aã]o|porta|janela)|"
        r"manda(?:r)?\s+mensagem|envia(?:r)?\s+mensagem|responde(?:r)?\s+mensagem)\b"
    )

    @staticmethod
    def _strip_accents(text: str) -> str:
        norm = unicodedata.normalize("NFD", text or "")
        return "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")

    @classmethod
    def _get_sorted_catalog_aliases(cls) -> List[Tuple[str, str, TargetCatalogEntry]]:
        """
        Retorna todos os aliases do catálogo ordenados dinamicamente por
        FRASE MAIS LONGA PRIMEIRO (longest-match-first).
        Isso garante que 'youtube music' (13 chars), 'google maps' (11 chars) e
        'prime video' (11 chars) sejam sempre testados antes de 'youtube' (7 chars),
        'google' (6 chars) ou 'prime' (5 chars).
        """
        pairs: List[Tuple[str, str, TargetCatalogEntry]] = []
        for entry in KNOWN_TARGETS_CATALOG:
            for alias in entry.aliases:
                clean_alias = alias.strip().lower()
                norm_alias = cls._strip_accents(clean_alias)
                pairs.append((clean_alias, norm_alias, entry))
        pairs.sort(key=lambda item: len(item[0]), reverse=True)
        return pairs

    @classmethod
    def match_catalog_target_longest_first(cls, text: str) -> Optional[Tuple[str, TargetCatalogEntry]]:
        """
        Procura no texto um alvo conhecido usando ordenação dinâmica por frase mais longa
        primeiro (longest-match-first) e limites de palavra (word boundaries).
        """
        if not text:
            return None
        lower = text.lower()
        norm_lower = cls._strip_accents(lower)

        for raw_alias, norm_alias, entry in cls._get_sorted_catalog_aliases():
            # Limite de palavra seguro mesmo para aliases com símbolos como 'disney+'
            pattern_raw = r"(?<![a-z0-9_])" + re.escape(raw_alias) + r"(?![a-z0-9_])"
            if re.search(pattern_raw, lower):
                return raw_alias, entry
            pattern_norm = r"(?<![a-z0-9_])" + re.escape(norm_alias) + r"(?![a-z0-9_])"
            if re.search(pattern_norm, norm_lower):
                return raw_alias, entry
        return None

    @classmethod
    def _slugify(cls, name: str) -> str:
        norm = cls._strip_accents((name or "").lower())
        slug = re.sub(r"[^a-z0-9]+", "_", norm).strip("_")
        return slug[:32] or "app_custom"

    @classmethod
    def _extract_generic_target_entity(cls, raw_prompt: str) -> Tuple[str, str, Optional[str], Dict[str, Any]]:
        """
        Extrator 100% genérico de alvo (funciona para QUALQUER aplicativo, marca ou URL,
        mesmo que nunca tenha sido cadastrado no catálogo).
        """
        raw = (raw_prompt or "").strip()

        # 1. Verifica primeiro no catálogo via longest-match-first
        catalog_hit = cls.match_catalog_target_longest_first(raw)

        # Extrai notas de ajuste opcionais ("com ajuste...", "com tema...", "mudando...")
        adjustment_notes = ""
        m_adj = re.search(r"(?i)\b(?:com\s+ajuste|ajustando|mudando|alterando|adicionando|com\s+tema)\s*[:\-]?\s*(.+)$", raw)
        if m_adj:
            adjustment_notes = m_adj.group(1).strip(" .?!")

        if catalog_hit:
            matched_alias, entry = catalog_hit
            return (
                entry.canonical_name,
                entry.slug,
                entry.open_url_or_cmd,
                {
                    "matched_alias": matched_alias,
                    "project_type": entry.project_type,
                    "brand_color": entry.brand_color,
                    "bg_color": entry.bg_color,
                    "catalog_matched": True,
                    "adjustment_notes": adjustment_notes,
                },
            )

        # 2. Verifica se há uma URL explícita na frase
        m_url = re.search(r"(https?://[^\s,;\"'<>]+)", raw, re.IGNORECASE)
        if m_url:
            url_val = m_url.group(1).rstrip(".,;)")
            host = re.sub(r"^https?://(?:www\.)?", "", url_val, flags=re.IGNORECASE).split("/")[0]
            clean_host_name = host.split(".")[0].replace("-", " ").title() or host
            slug = cls._slugify(clean_host_name)
            return (
                clean_host_name,
                slug,
                url_val,
                {
                    "source_url": url_val,
                    "project_type": "rea_app_clone",
                    "brand_color": "#00F0FF",
                    "bg_color": "#090B10",
                    "catalog_matched": False,
                    "adjustment_notes": adjustment_notes,
                },
            )

        # 3. Verifica se o usuário especificou "chamado X" / "chamada X"
        m_named = re.search(
            r"(?i)\b(?:chamad[oa]|com\s+o\s+nome|nome)\s+([A-Za-zÀ-ÿ0-9][A-Za-zÀ-ÿ0-9\s&\-\._\+]{1,36})",
            raw,
        )
        if m_named:
            entity = m_named.group(1).strip(" ,.?!:-")
            slug = cls._slugify(entity)
            return (
                entity.title() if entity.islower() else entity,
                slug,
                f"https://www.{slug.replace('_', '')}.com",
                {
                    "project_type": "rea_app_clone",
                    "brand_color": "#00F0FF",
                    "bg_color": "#090B10",
                    "catalog_matched": False,
                    "adjustment_notes": adjustment_notes,
                },
            )

        # 4. Remoção genérica de verbos de intenção, saudações e preposições para isolar o alvo
        t = raw
        if m_adj:
            t = raw[: m_adj.start()].strip()

        strip_patterns = [
            r"(?i)^\s*(?:oi\s+|ol[aá]\s+)?(?:rafael|jarvis)[,\s:!-]*",
            r"(?i)^\s*(?:por\s+favor|pfv|agora|pra\s+mim|para\s+mim|quero\s+que\s+voc[eê]|quero|preciso\s+que)[,\s]*",
            r"(?i)\b(?:aprovar\s+e\s+exportar|aprovar|aprove|aprova|exportar|exporte|exporta)\b",
            r"(?i)\b(?:refazer\s+(?:o\s+)?clone|ajustar\s+(?:o\s+)?clone|refa[cç]a\s+(?:o\s+)?clone|ajuste\s+(?:o\s+)?clone)\b",
            r"(?i)\b(?:rea\s+inspecionar|rea\s+inspecione|rea\s+inspeciona|inspecionar\s+com\s+rea|analisar\s+com\s+rea)\b",
            r"(?i)\b(?:fazer|fa[cç]a|faca|faz|criar|cria|crie|montar|monte|gerar|gere)\s+(?:para\s+mim\s+|pra\s+mim\s+)?(?:um\s+|uma\s+)?(?:app|aplicativo|site|sistema|plataforma)\s+(?:igual|id[eê]ntic[oa]|parecid[oa]|estilo|tipo)\b",
            r"(?i)\b(?:criar|cria|crie|fazer|fa[cç]a|faca|faz|gerar|gere)\s+(?:para\s+mim\s+|pra\s+mim\s+)?(?:um\s+)?clone\b",
            r"(?i)\b(?:fazer|fa[cç]a|faca|faz)\s+engenharia\s+reversa\b",
            r"(?i)\b(?:engenharia\s+reversa|reverse\s+engineer|reverse)\b",
            r"(?i)\b(?:clonar|clona|clone|clocar|recriar|recria|recrie)\b",
            r"(?i)\b(?:abrir|abre|abra|acessar|acesse|acessa|entrar\s+no|entrar\s+na|entrar\s+em|entra\s+no|entra\s+na|entra\s+em|entre\s+no|entre\s+na|entre\s+em|ir\s+para|vai\s+para|v[aá]\s+para|lan[cç]ar|lance|lanca)\b",
            r"(?i)\b(?:para\s+mim|pra\s+mim|para\s+o\s+senhor|pro\s+senhor|agora|por\s+favor)\b",
            r"(?i)^\s*(?:o|a|os|as|um|uma|do|da|dos|das|no|na|nos|nas|de|em|ao|à|pro|pra|para)\s+",
            r"(?i)^\s*(?:app|aplicativo|site|website|sistema|plataforma|projeto|clone|staging)\s+",
            r"(?i)^\s*(?:o|a|os|as|um|uma|do|da|dos|das|no|na|nos|nas|de|em|ao|à|pro|pra|para)\s+",
        ]

        changed = True
        while changed:
            changed = False
            for pat in strip_patterns:
                new_t = re.sub(pat, " ", t).strip(" ,.?!:-")
                new_t = re.sub(r"\s+", " ", new_t).strip()
                if new_t != t:
                    t = new_t
                    changed = True

        clean_entity = t.strip(" ,.?!:-") or "App Custom"
        slug = cls._slugify(clean_entity)
        display_name = clean_entity.title() if clean_entity.islower() else clean_entity
        guessed_url = f"https://www.{slug.replace('_', '')}.com"
        return (
            display_name,
            slug,
            guessed_url,
            {
                "project_type": "rea_app_clone",
                "brand_color": "#00F0FF",
                "bg_color": "#090B10",
                "catalog_matched": False,
                "adjustment_notes": adjustment_notes,
            },
        )

    @classmethod
    def _check_module_control(cls, raw_prompt: str) -> Optional[IntentDecision]:
        """
        Precedência #3: Controle explícito de módulos sob demanda
        (Olho de Deus, Microfone, Reverse).
        """
        lower = (raw_prompt or "").strip().lower()
        norm = cls._strip_accents(lower)

        start_verbs = (
            "abrir", "abre", "abra", "ligar", "liga", "ligue",
            "ativar", "ativa", "ative", "iniciar", "inicia", "inicie",
            "desmutar", "reativar", "reativa",
        )
        stop_verbs = (
            "fechar", "fecha", "feche", "desligar", "desliga", "desligue",
            "desativar", "desativa", "desative", "parar", "para", "pare",
            "encerrar", "encerra", "mutar", "silenciar", "abortar",
        )

        # 1. Olho de Deus
        if re.search(r"\b(?:olho\s+de\s+deus|gods?\s*eye)\b", norm):
            for v in stop_verbs:
                if re.search(rf"\b{re.escape(v)}\b", norm):
                    return IntentDecision(
                        intent=IntentType.MODULE_CONTROL,
                        raw_prompt=raw_prompt,
                        action_verb=v,
                        target_name="Olho de Deus",
                        target_slug="gods_eye",
                        open_browser_allowed=False,
                        module_name="gods_eye",
                        module_action="stop",
                    )
            for v in start_verbs:
                if re.search(rf"\b{re.escape(v)}\b", norm):
                    return IntentDecision(
                        intent=IntentType.MODULE_CONTROL,
                        raw_prompt=raw_prompt,
                        action_verb=v,
                        target_name="Olho de Deus",
                        target_slug="gods_eye",
                        open_browser_allowed=False,
                        module_name="gods_eye",
                        module_action="start",
                    )

        # 2. Microfone / Escuta Contínua
        if re.search(r"\b(?:microfone|escuta\s+continua|modo\s+escuta)\b", norm):
            for v in stop_verbs:
                if re.search(rf"\b{re.escape(v)}\b", norm):
                    return IntentDecision(
                        intent=IntentType.MODULE_CONTROL,
                        raw_prompt=raw_prompt,
                        action_verb=v,
                        target_name="Microfone",
                        target_slug="microphone",
                        open_browser_allowed=False,
                        module_name="microphone",
                        module_action="stop",
                    )
            for v in start_verbs:
                if re.search(rf"\b{re.escape(v)}\b", norm):
                    return IntentDecision(
                        intent=IntentType.MODULE_CONTROL,
                        raw_prompt=raw_prompt,
                        action_verb=v,
                        target_name="Microfone",
                        target_slug="microphone",
                        open_browser_allowed=False,
                        module_name="microphone",
                        module_action="start",
                    )

        # 3. Abrir / Ligar / Parar / Desligar módulo Reverse
        if re.search(r"\b(?:modulo\s+reverse|ferramenta\s+reverse|motor\s+reverse|pipeline\s+reverse|processos?\s+reverse|reverse)\b", norm):
            for v in stop_verbs:
                if re.search(rf"\b{re.escape(v)}\b", norm):
                    return IntentDecision(
                        intent=IntentType.MODULE_CONTROL,
                        raw_prompt=raw_prompt,
                        action_verb=v,
                        target_name="Reverse Engine",
                        target_slug="reverse",
                        open_browser_allowed=False,
                        module_name="reverse",
                        module_action="stop",
                    )
            for v in start_verbs:
                if re.search(rf"\b{re.escape(v)}\b", norm):
                    return IntentDecision(
                        intent=IntentType.MODULE_CONTROL,
                        raw_prompt=raw_prompt,
                        action_verb=v,
                        target_name="Reverse Engine",
                        target_slug="reverse",
                        open_browser_allowed=False,
                        module_name="reverse",
                        module_action="start",
                    )

        return None

    @classmethod
    def classify(cls, prompt: str) -> IntentDecision:
        """
        Classifica qualquer frase seguindo a ordem estrita de precedência global:
        1) APPROVE_EXPORT
        2) CLONE_REVERSE (open_browser_allowed = False SEMPRE)
        3) MODULE_CONTROL
        4) OPEN_TARGET (somente com verbo explícito + longest-match-first)
        5) GENERAL_CHAT
        """
        raw = (prompt or "").strip()
        if not raw:
            return IntentDecision(
                intent=IntentType.GENERAL_CHAT,
                raw_prompt="",
                action_verb="",
                open_browser_allowed=False,
            )

        # ─────────────────────────────────────────────────────────────────────
        # 1) APPROVE_EXPORT
        # ─────────────────────────────────────────────────────────────────────
        for pat in cls._APPROVE_PATTERNS:
            m = pat.search(raw)
            if m:
                verb = (m.group("verb") or "aprovar").strip().lower()
                target_tail = (m.groupdict().get("target") or "").strip()
                target_name, target_slug, _, meta = cls._extract_generic_target_entity(
                    target_tail if target_tail else raw
                )
                return IntentDecision(
                    intent=IntentType.APPROVE_EXPORT,
                    raw_prompt=raw,
                    action_verb=verb,
                    target_name=target_name,
                    target_slug=target_slug,
                    target_url_or_cmd=None,
                    open_browser_allowed=False,
                    metadata=meta,
                )

        # ─────────────────────────────────────────────────────────────────────
        # 2) ALVO LOCAL EXPLÍCITO — SEPARAÇÃO ESTRITA: INSPEÇÃO vs RECONSTRUÇÃO
        #    (P0.3: inspeção nunca aciona SwarmSiteBuilder; reconstrução exige
        #     verbo explícito; casos ambíguos escolhem ação segura = inspeção)
        # ─────────────────────────────────────────────────────────────────────
        local_target_path = cls.extract_local_target_path(raw)
        if local_target_path:
            base_label = Path(local_target_path).stem if Path(local_target_path).suffix else Path(local_target_path).name
            target_name = base_label or "Local Target"
            target_slug = cls._slugify(target_name)

            reconstruct_match = None
            for pat in cls._EXPLICIT_RECONSTRUCT_PATTERNS:
                m = pat.search(raw)
                if m:
                    reconstruct_match = m
                    break

            inspect_match = None
            for pat in cls._EXPLICIT_INSPECT_PATTERNS:
                m = pat.search(raw)
                if m:
                    inspect_match = m
                    break

            ambiguous_match = cls._AMBIGUOUS_REVERSE_PATTERN.search(raw)

            if reconstruct_match:
                verb = (reconstruct_match.group("verb") or "reconstruir").strip().lower()
                return IntentDecision(
                    intent=IntentType.CLONE_REVERSE,
                    raw_prompt=raw,
                    action_verb=verb,
                    target_name=target_name,
                    target_slug=target_slug,
                    target_url_or_cmd=None,
                    open_browser_allowed=False,
                    metadata={
                        "intent_type": "rea_app_clone",
                        "local_target_path": local_target_path,
                        "route_decision": "local_reconstruction_pipeline",
                        "triggers_builder": True,
                        "ambiguous": False,
                        "project_type": "rea_local_reconstruction",
                        "catalog_matched": False,
                    },
                )

            if inspect_match or raw.lower().startswith("rea "):
                verb = (inspect_match.group("verb") if inspect_match else "rea").strip().lower()
                return IntentDecision(
                    intent=IntentType.INSPECT_LOCAL,
                    raw_prompt=raw,
                    action_verb=verb,
                    target_name=target_name,
                    target_slug=target_slug,
                    target_url_or_cmd=None,
                    open_browser_allowed=False,
                    metadata={
                        "intent_type": "rea_local_inspection",
                        "local_target_path": local_target_path,
                        "route_decision": "rea_local_inspection",
                        "triggers_builder": False,
                        "ambiguous": False,
                        "catalog_matched": False,
                    },
                )

            if ambiguous_match:
                verb = (ambiguous_match.group("verb") or "reverse").strip().lower()
                return IntentDecision(
                    intent=IntentType.INSPECT_LOCAL,
                    raw_prompt=raw,
                    action_verb=verb,
                    target_name=target_name,
                    target_slug=target_slug,
                    target_url_or_cmd=None,
                    open_browser_allowed=False,
                    metadata={
                        "intent_type": "rea_local_inspection",
                        "local_target_path": local_target_path,
                        "route_decision": "rea_local_inspection_safe_default",
                        "triggers_builder": False,
                        "ambiguous": True,
                        "clarification_hint": (
                            "Pedido ambíguo para alvo local: executando inspeção REA somente leitura (ação segura). "
                            "Para reconstruir/clonar em staging, peça explicitamente 'clonar' ou 'reconstruir' o caminho."
                        ),
                        "catalog_matched": False,
                    },
                )

        # ─────────────────────────────────────────────────────────────────────
        # 2b) CLONE_REVERSE (REGRA ABSOLUTA: open_browser_allowed = False)
        # ─────────────────────────────────────────────────────────────────────
        for pat in cls._CLONE_PATTERNS:
            m = pat.search(raw)
            if m:
                verb = (m.group("verb") or "clonar").strip().lower()
                # Ignora caso seja comando de abrir/ligar/parar/desligar o módulo reverse
                if verb == "reverse" and re.search(
                    r"(?i)\b(?:abrir|abre|abra|ligar|liga|ligue|ativar|ativa|ative|iniciar|inicia|inicie|parar|para|pare|desligar|desliga|desligue|encerrar|encerra|fechar|fecha|feche)\s+(?:o\s+|a\s+)?(?:(?:m[oó]dulo|ferramenta|motor|pipeline)\s+)?reverse\b",
                    raw,
                ):
                    break
                target_name, target_slug, _, meta = cls._extract_generic_target_entity(raw)
                meta["intent_type"] = "rea_app_clone"
                meta["route_decision"] = "remote_or_named_clone_pipeline"
                meta["triggers_builder"] = True
                return IntentDecision(
                    intent=IntentType.CLONE_REVERSE,
                    raw_prompt=raw,
                    action_verb=verb,
                    target_name=target_name,
                    target_slug=target_slug,
                    target_url_or_cmd=None,
                    open_browser_allowed=False,
                    metadata=meta,
                )

        # ─────────────────────────────────────────────────────────────────────
        # 3) MODULE_CONTROL (Módulos sob demanda: Olho de Deus, Microfone, Reverse)
        # ─────────────────────────────────────────────────────────────────────
        mod_decision = cls._check_module_control(raw)
        if mod_decision is not None:
            return mod_decision

        # ─────────────────────────────────────────────────────────────────────
        # 4) OPEN_TARGET (SOMENTE com verbo explícito de abertura + longest-match-first)
        # ─────────────────────────────────────────────────────────────────────
        m_open = cls._OPEN_VERB_PATTERN.search(raw)
        if m_open and not cls._OPEN_EXCLUSIONS_PATTERN.search(raw):
            verb = m_open.group("verb").strip().lower()
            # Verifica primeiro no catálogo global via longest-match-first com limites de palavra
            catalog_hit = cls.match_catalog_target_longest_first(raw)
            if catalog_hit:
                matched_alias, entry = catalog_hit
                return IntentDecision(
                    intent=IntentType.OPEN_TARGET,
                    raw_prompt=raw,
                    action_verb=verb,
                    target_name=entry.canonical_name,
                    target_slug=entry.slug,
                    target_url_or_cmd=entry.open_url_or_cmd,
                    open_browser_allowed=True,
                    metadata={
                        "matched_alias": matched_alias,
                        "project_type": entry.project_type,
                        "brand_color": entry.brand_color,
                        "bg_color": entry.bg_color,
                        "catalog_matched": True,
                    },
                )

            # Verifica se há URL ou domínio explícito após o verbo de abertura
            tail_after_verb = raw[m_open.end() :].strip()
            m_url = re.search(
                r"(https?://[^\s,;\"'<>]+|[a-zA-Z0-9\-]+\.(?:com|com\.br|org|net|io|app|dev|edu\.br|gov\.br)(?:/[^\s]*)?)",
                tail_after_verb,
                re.IGNORECASE,
            )
            if m_url:
                raw_url = m_url.group(1).rstrip(".,;)")
                full_url = raw_url if raw_url.lower().startswith(("http://", "https://")) else f"https://{raw_url}"
                host = re.sub(r"^https?://(?:www\.)?", "", full_url, flags=re.IGNORECASE).split("/")[0]
                target_name = host.split(".")[0].replace("-", " ").title() or host
                target_slug = cls._slugify(target_name)
                return IntentDecision(
                    intent=IntentType.OPEN_TARGET,
                    raw_prompt=raw,
                    action_verb=verb,
                    target_name=target_name,
                    target_slug=target_slug,
                    target_url_or_cmd=full_url,
                    open_browser_allowed=True,
                    metadata={"catalog_matched": False, "explicit_url": True},
                )

        # ─────────────────────────────────────────────────────────────────────
        # 5) GENERAL_CHAT
        # ─────────────────────────────────────────────────────────────────────
        return IntentDecision(
            intent=IntentType.GENERAL_CHAT,
            raw_prompt=raw,
            action_verb="",
            open_browser_allowed=False,
        )

    @classmethod
    def execute_open_target(
        cls,
        decision: IntentDecision,
        allow_process_spawn: bool = True,
    ) -> Tuple[str, List[Dict[str, str]]]:
        """
        Executa a abertura física de um alvo classificado como OPEN_TARGET.
        Bloqueia com erro de segurança caso decision.intent == CLONE_REVERSE ou
        decision.open_browser_allowed is False.
        """
        import subprocess
        import sys

        if decision.intent != IntentType.OPEN_TARGET or not decision.open_browser_allowed:
            raise PermissionError(
                f"Proibido abrir navegador/site para intenção '{decision.intent.value}' (open_browser_allowed={decision.open_browser_allowed})."
            )

        target_cmd = (decision.target_url_or_cmd or "").strip()
        target_title = decision.target_name or "Aplicativo"
        if allow_process_spawn and target_cmd and sys.platform == "win32":
            if target_cmd.lower().endswith(".exe"):
                subprocess.Popen(target_cmd, shell=True)
            else:
                subprocess.Popen(f'cmd /c start "" "{target_cmd}"', shell=True)

        spoken = f"Iniciando {target_title} na sua estação de trabalho, Senhor Lukas."
        cards = [
            {
                "badge": "🚀 ROTEADOR DE INTENÇÕES // OPEN_TARGET",
                "title": target_title,
                "desc": f"Destino resolvido (longest-match-first): {target_cmd}",
            }
        ]
        return spoken, cards

