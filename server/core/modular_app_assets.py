"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // MODULAR APP ASSETS, REAL MEDIA GENERATOR & MULTIFILE PARSER (FASE 5)
═══════════════════════════════════════════════════════════════════════════════════════════
Fornece:
  1. Geração de arte de capa vetorial SVG real (`assets/cover_01.svg` .. `cover_08.svg`)
     com identidade visual do domínio (garante `naturalWidth > 0` em 100% das imagens, zero
     hotlinks externos quebrados).
  2. Geração de faixas de áudio PCM WAV 100% reais e reproduzíveis (`assets/audio/track_01.wav`
     .. `track_08.wav`) quando o domínio exige player de mídia (ex.: YouTube Music, Spotify),
     permitindo reprodução real via HTML5 `<audio>` com duração > 8s, seek e volume.
  3. Parser robusto de saída multi-arquivo (`===FILE: path===` ou JSON) produzida pelo tier
     `coding_heavy` e validação sintática real via `node --check` em todos os módulos `.js`.
"""
from __future__ import annotations

import html
import json
import math
import re
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class RouteGraphValidationError(ValueError):
    """Erro explícito disparado quando o grafo de rotas contém entradas inválidas ou perigosas."""

    def __init__(self, errors: List[str]):
        self.errors = list(errors)
        super().__init__("Falha na validação do grafo de rotas: " + "; ".join(self.errors))


_SAFE_ROUTE_ID_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_-]{0,47}$")
_SAFE_ROUTE_PATH_RE = re.compile(r"^/[a-zA-Z0-9/_-]*$")
_DANGEROUS_ROUTE_TOKENS = ("..", "<", ">", '"', "'", ";", "javascript:", "data:", "\\", "\n", "\r", "\x00")


def _get_legacy_default_routes() -> List[Dict[str, Any]]:
    """Camada isolada de compatibilidade retroativa (usada somente quando o chamador não fornece routes_graph)."""
    return [
        {"id": "home", "label": "Início", "path": "/home", "source": "legacy_fallback", "component": "page_home"},
        {"id": "explore", "label": "Explorar", "path": "/explore", "source": "legacy_fallback", "component": "page_explore"},
        {"id": "library", "label": "Biblioteca", "path": "/library", "source": "legacy_fallback", "component": "page_library"},
        {"id": "queue", "label": "Fila", "path": "/queue", "source": "legacy_fallback", "component": "page_queue"},
    ]


def validate_routes_graph(
    routes_graph: Any,
    *,
    components_inventory: Optional[List[Dict[str, Any]]] = None,
    nav_links: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Valida rigorosamente o grafo de rotas antes de gerar o Runtime Kernel (P0.2):
      - IDs duplicados ou malformados
      - Paths vazios, duplicados, malformados ou com caracteres perigosos
      - Colisões de navegação (mesmo rótulo normalizado em rotas distintas)
      - Rotas sem componente associado
      - Links de navegação sem destino válido
    """
    errors: List[str] = []
    if not isinstance(routes_graph, list) or len(routes_graph) == 0:
        raise RouteGraphValidationError(["routes_graph deve ser uma lista não vazia de rotas."])

    available_components: Optional[set[str]] = None
    if components_inventory is not None:
        available_components = {
            str(c.get("id") or "").strip()
            for c in components_inventory
            if isinstance(c, dict) and str(c.get("id") or "").strip()
        }

    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    seen_labels: set[str] = set()
    normalized: List[Dict[str, Any]] = []

    for idx, raw in enumerate(routes_graph):
        if not isinstance(raw, dict):
            errors.append(f"route[{idx}]: entrada deve ser dict.")
            continue
        rid = str(raw.get("id") or "").strip()
        label = str(raw.get("label") or "").strip()
        path = str(raw.get("path") or "").strip()
        comp = str(raw.get("component") or "").strip()

        if not rid:
            errors.append(f"route[{idx}]: id ausente ou vazio.")
        elif any(tok in rid.lower() for tok in _DANGEROUS_ROUTE_TOKENS) or not _SAFE_ROUTE_ID_RE.match(rid):
            errors.append(f"route[{idx}]: id inválido ou perigoso ({rid!r}).")
        elif rid in seen_ids:
            errors.append(f"route[{idx}]: id duplicado ({rid!r}).")
        else:
            seen_ids.add(rid)

        if not path:
            errors.append(f"route[{idx}] ({rid or '?'}): path vazio.")
        elif any(tok in path.lower() for tok in _DANGEROUS_ROUTE_TOKENS) or not _SAFE_ROUTE_PATH_RE.match(path) or "//" in path:
            errors.append(f"route[{idx}] ({rid or '?'}): path malformado ou perigoso ({path!r}).")
        elif path in seen_paths:
            errors.append(f"route[{idx}] ({rid or '?'}): path duplicado ({path!r}).")
        else:
            seen_paths.add(path)

        if not label:
            errors.append(f"route[{idx}] ({rid or '?'}): label ausente.")
        elif any(tok in label.lower() for tok in ("<", ">", "javascript:", "\x00")):
            errors.append(f"route[{idx}] ({rid or '?'}): label contém caracteres perigosos ({label!r}).")
        else:
            norm_lbl = re.sub(r"\s+", " ", label.lower())
            if norm_lbl in seen_labels:
                errors.append(f"route[{idx}] ({rid or '?'}): colisão de navegação para label {label!r}.")
            else:
                seen_labels.add(norm_lbl)

        if not comp:
            errors.append(f"route[{idx}] ({rid or '?'}): rota sem componente associado ('component' ausente).")
        elif available_components is not None and comp not in available_components:
            errors.append(f"route[{idx}] ({rid or '?'}): componente associado {comp!r} não encontrado em components_inventory.")

        normalized.append(
            {
                "id": rid,
                "label": label,
                "path": path,
                "component": comp,
                "source": str(raw.get("source") or "specialist"),
            }
        )

    if nav_links is not None:
        for l_idx, link in enumerate(nav_links):
            if not isinstance(link, dict):
                errors.append(f"nav_links[{l_idx}]: entrada inválida.")
                continue
            target_id = str(link.get("route_id") or link.get("to") or "").strip()
            target_path = str(link.get("path") or "").strip()
            if not target_id and not target_path:
                errors.append(f"nav_links[{l_idx}]: link sem destino.")
            elif target_id and target_id not in seen_ids and target_id not in seen_paths:
                errors.append(f"nav_links[{l_idx}]: destino inexistente ({target_id!r}).")
            elif target_path and target_path not in seen_paths:
                errors.append(f"nav_links[{l_idx}]: path de destino inexistente ({target_path!r}).")

    if errors:
        raise RouteGraphValidationError(errors)

    return normalized


FORBIDDEN_GENERIC_COPY = (
    "neuroacoustic",
    "deep cognitive flow state",
    "lorem ipsum",
    "jarvisextendedcatalog",
)


def _pick_domain_badge(domain: str, idx: int) -> str:
    d = (domain or "").lower()
    if "music" in d:
        return f"MIX • FAIXA {idx:02d}"
    if "video" in d:
        return f"HD STREAM • EP {idx:02d}"
    if "delivery" in d or "food" in d:
        return f"DESTAQUE • MENU {idx:02d}"
    if "finance" in d or "fintech" in d:
        return f"ATIVO • CARTEIRA {idx:02d}"
    if "ecommerce" in d:
        return f"CATÁLOGO • ITEM {idx:02d}"
    if "social" in d:
        return f"FEED • POST {idx:02d}"
    return f"COLEÇÃO • {idx:02d}"


def _build_domain_center_art(domain: str, i: int, c1: str, c2: str) -> str:
    d = (domain or "").lower()
    cx = 240
    cy = 195
    if "music" in d:
        # Vinil minimalista + ondas de áudio editoriais
        bars = "".join(
            f'<rect x="{156 + b * 22}" y="{195 - h // 2}" width="12" height="{h}" rx="6" fill="#FFFFFF" fill-opacity="{0.45 + (b % 3) * 0.2:.2f}"/>'
            for b, h in enumerate([34, 64, 96, 124, 88, 112, 72, 42])
        )
        return (
            f'<circle cx="{cx}" cy="{cy}" r="112" fill="none" stroke="{c2}" stroke-width="2" stroke-opacity="0.32"/>'
            f'<circle cx="{cx}" cy="{cy}" r="86" fill="rgba(5,5,10,0.42)" stroke="{c1}" stroke-width="3" stroke-opacity="0.72"/>'
            f'{bars}'
        )
    if "video" in d:
        return (
            f'<rect x="116" y="122" width="248" height="148" rx="18" fill="rgba(5,5,10,0.48)" stroke="{c2}" stroke-width="2.5" stroke-opacity="0.65"/>'
            f'<circle cx="{cx}" cy="{cy}" r="38" fill="{c1}" fill-opacity="0.92"/>'
            f'<polygon points="230,178 230,212 260,195" fill="#FFFFFF"/>'
        )
    if "finance" in d or "fintech" in d:
        return (
            f'<rect x="108" y="120" width="264" height="152" rx="18" fill="rgba(8,10,18,0.55)" stroke="{c2}" stroke-width="2" stroke-opacity="0.5"/>'
            f'<polyline points="134,238 182,210 228,224 278,168 342,146" fill="none" stroke="{c2}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="342" cy="146" r="8" fill="#FFFFFF"/>'
        )
    if "delivery" in d or "food" in d:
        return (
            f'<circle cx="{cx}" cy="{cy}" r="94" fill="rgba(10,10,14,0.42)" stroke="{c2}" stroke-width="3" stroke-opacity="0.7"/>'
            f'<circle cx="{cx}" cy="{cy}" r="62" fill="{c1}" fill-opacity="0.82"/>'
            f'<circle cx="{cx}" cy="{cy}" r="26" fill="#FFFFFF" fill-opacity="0.92"/>'
        )
    # Genérico editorial limpo (E-commerce, Social, SaaS, Produtividade)
    return (
        f'<rect x="128" y="114" width="224" height="164" rx="22" fill="rgba(8,10,18,0.42)" stroke="{c2}" stroke-width="2.5" stroke-opacity="0.6"/>'
        f'<circle cx="{184 + (i * 19) % 112}" cy="{180 + (i * 13) % 36}" r="42" fill="{c1}" fill-opacity="0.86"/>'
        f'<rect x="156" y="232" width="168" height="14" rx="7" fill="#FFFFFF" fill-opacity="0.32"/>'
    )


def generate_domain_cover_svgs(
    assets_dir: Path,
    count: int = 8,
    primary_hex: str = "#FF0033",
    bg_hex: str = "#0B0B0F",
    accent_hex: str = "#FF6B6B",
    labels: List[str] | None = None,
    subtitles: List[str] | None = None,
    domain: str = "generic_web_app",
) -> List[str]:
    """Gera `count` capas SVG locais válidas com estética editorial distinta e títulos reais do catálogo."""
    assets_dir = Path(assets_dir)
    assets_dir.mkdir(parents=True, exist_ok=True)
    palettes = [
        (primary_hex, "#14141F", accent_hex),
        ("#E11D48", "#181018", "#FB7185"),
        ("#F97316", "#1A120B", "#FDBA74"),
        ("#0EA5E9", "#0B1622", "#7DD3FC"),
        ("#10B981", "#091A15", "#6EE7B7"),
        ("#A855F7", "#160E22", "#D8B4FE"),
        ("#EAB308", "#1C1709", "#FDE047"),
        ("#EC4899", "#1E0D17", "#F9A8D4"),
        ("#06B6D4", "#081A20", "#67E8F9"),
        ("#F43F5E", "#1C0D12", "#FDA4AF"),
        ("#8B5CF6", "#140F24", "#C4B5FD"),
        ("#22C55E", "#0A1B12", "#86EFAC"),
        ("#F59E0B", "#1E1609", "#FCD34D"),
        ("#3B82F6", "#0B1526", "#93C5FD"),
        ("#EF4444", "#1F0D0D", "#FCA5A5"),
        ("#14B8A6", "#091B1A", "#5EEAD4"),
    ]
    created: List[str] = []
    for i in range(1, count + 1):
        c1, c_bg, c2 = palettes[(i - 1) % len(palettes)]
        raw_lbl = (labels[i - 1] if labels and i - 1 < len(labels) and str(labels[i - 1]).strip() else f"DESTAQUE {i:02d}").strip()
        if len(raw_lbl) > 25:
            raw_lbl = raw_lbl[:24].rstrip() + "…"
        lbl = html.escape(raw_lbl)

        raw_sub = (
            subtitles[i - 1]
            if subtitles and i - 1 < len(subtitles) and str(subtitles[i - 1]).strip()
            else _pick_domain_badge(domain, i)
        ).strip()
        if len(raw_sub) > 34:
            raw_sub = raw_sub[:33].rstrip() + "…"
        sub = html.escape(raw_sub)

        center_art = _build_domain_center_art(domain, i, c1, c2)
        title_font = 22 if len(raw_lbl) <= 18 else 18

        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="480" height="480" viewBox="0 0 480 480">
  <defs>
    <linearGradient id="g{i}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{c_bg}"/>
      <stop offset="52%" stop-color="{c1}" stop-opacity="0.52"/>
      <stop offset="100%" stop-color="{bg_hex}"/>
    </linearGradient>
    <radialGradient id="r{i}" cx="{26 + (i * 9) % 48}%" cy="{24 + (i * 11) % 38}%" r="60%">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0.62"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="fade{i}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{bg_hex}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{bg_hex}" stop-opacity="0.92"/>
    </linearGradient>
  </defs>
  <rect width="480" height="480" rx="20" fill="url(#g{i})"/>
  <rect width="480" height="480" rx="20" fill="url(#r{i})"/>
  {center_art}
  <rect x="0" y="300" width="480" height="180" rx="20" fill="url(#fade{i})"/>
  <rect x="28" y="352" width="424" height="96" rx="14" fill="rgba(8,8,14,0.78)" stroke="rgba(255,255,255,0.14)"/>
  <text x="48" y="394" fill="#FFFFFF" font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="{title_font}" font-weight="800">{lbl}</text>
  <text x="48" y="424" fill="{c2}" font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="14" font-weight="600">{sub}</text>
</svg>
"""
        rel = f"assets/cover_{i:02d}.svg"
        (assets_dir / f"cover_{i:02d}.svg").write_text(svg, encoding="utf-8")
        created.append(rel)
    return created


def extract_catalog_items_from_data_js(
    data_js_code: str,
    fallback_entity: str = "App",
    count: int = 12,
) -> Tuple[List[str], List[str]]:
    """Extrai pares reais (title, subtitle/artist) do src/data.js gerado para personalizar capas SVG."""
    titles: List[str] = []
    subtitles: List[str] = []
    if data_js_code:
        # Localiza o array CATALOG se existir para não capturar títulos de COLLECTIONS/ROUTES
        cat_match = re.search(r"export\s+const\s+CATALOG\s*=\s*\[([\s\S]*?)\];", data_js_code)
        scope = cat_match.group(1) if cat_match else data_js_code
        # Quebra aproximadamente por objetos `{ ... }`
        obj_blocks = re.findall(r"\{[^{}]+\}", scope)
        for blk in obj_blocks:
            t_m = re.search(r"""\btitle\s*:\s*(['"`])((?:\\.|(?!\1).)+)\1""", blk)
            if not t_m:
                continue
            title_val = t_m.group(2).strip()
            s_m = re.search(r"""\b(?:artist|subtitle|author|brand|store|category|album)\s*:\s*(['"`])((?:\\.|(?!\1).)+)\1""", blk)
            sub_val = s_m.group(2).strip() if s_m else ""
            if title_val:
                titles.append(title_val)
                subtitles.append(sub_val)
            if len(titles) >= count:
                break

    while len(titles) < count:
        idx = len(titles) + 1
        titles.append(f"{fallback_entity} • Vol. {idx:02d}")
        subtitles.append("")
    return titles[:count], subtitles[:count]


def extract_dom_classes_from_sources(files_map: Dict[str, str]) -> List[str]:
    """
    Extrai todas as classes CSS estáticas presentes em index.html, src/components.js,
    src/pages.js e src/main.js para garantir paridade 100% entre DOM e styles/app.css.
    """
    classes: set[str] = set()
    target_keys = ("index.html", "src/components.js", "src/pages.js", "src/main.js")
    class_attr_re = re.compile(r"""class\s*=\s*(?:"([^"]+)"|'([^']+)'|`([^`]+)`)""")
    classlist_re = re.compile(r"""classList\.(?:add|toggle|remove|contains)\(\s*['"]([a-zA-Z0-9_-]+)['"]""")
    expr_re = re.compile(r"\$\{[^}]*\}")
    valid_cls_re = re.compile(r"^[a-zA-Z_-][a-zA-Z0-9_-]*$")

    for key in target_keys:
        src = files_map.get(key) or ""
        if not src:
            continue
        for m in class_attr_re.finditer(src):
            raw = m.group(1) or m.group(2) or m.group(3) or ""
            # Também extrai literais de classes dentro de ternários `${cond ? 'is-active' : ''}`
            for inner_lit in re.findall(r"""['"]([a-zA-Z_-][a-zA-Z0-9_\s-]*)['"]""", raw):
                for tok in inner_lit.split():
                    if valid_cls_re.match(tok):
                        classes.add(tok)
            cleaned = expr_re.sub(" ", raw)
            for tok in cleaned.split():
                if valid_cls_re.match(tok):
                    classes.add(tok)
        for m in classlist_re.finditer(src):
            tok = m.group(1).strip()
            if valid_cls_re.match(tok):
                classes.add(tok)

    return sorted(classes)


def generate_playable_wav_tracks(audio_dir: Path, count: int = 8, duration_sec: float = 10.0) -> List[str]:
    """
    Gera arquivos WAV PCM 16-bit reais (`assets/audio/track_01.wav` .. `track_08.wav`) com
    progressões harmônicas distintas e envelope suave, reproduzíveis nativamente em `<audio>`.
    """
    audio_dir = Path(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)
    sample_rate = 16000
    n_samples = int(sample_rate * duration_sec)

    # Progressões de acordes reais (Hz) distintas por faixa
    chord_sets = [
        [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66), (164.81, 196.0, 246.94)],
        [(261.63, 329.63, 392.0), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)],
        [(293.66, 349.23, 440.0), (233.08, 293.66, 349.23), (261.63, 329.63, 392.0), (220.0, 277.18, 329.63)],
        [(196.0, 246.94, 293.66), (146.83, 185.0, 220.0), (164.81, 196.0, 246.94), (130.81, 164.81, 196.0)],
        [(246.94, 293.66, 369.99), (196.0, 246.94, 293.66), (220.0, 277.18, 329.63), (185.0, 220.0, 277.18)],
        [(174.61, 220.0, 261.63), (130.81, 164.81, 196.0), (146.83, 174.61, 220.0), (116.54, 146.83, 174.61)],
        [(329.63, 392.0, 493.88), (261.63, 329.63, 392.0), (293.66, 369.99, 440.0), (246.94, 293.66, 369.99)],
        [(207.65, 261.63, 311.13), (155.56, 196.0, 233.08), (174.61, 207.65, 261.63), (138.59, 174.61, 207.65)],
    ]

    created: List[str] = []
    for i in range(1, count + 1):
        chords = chord_sets[(i - 1) % len(chord_sets)]
        beat_len = sample_rate * 2.5
        frames = bytearray()
        for n in range(n_samples):
            t = n / sample_rate
            c_idx = int((n // beat_len) % len(chords))
            f1, f2, f3 = chords[c_idx]
            local_t = (n % int(beat_len)) / beat_len
            env = math.sin(math.pi * min(1.0, local_t * 1.05)) * 0.85 + 0.15
            # Pulso rítmico suave + tríade harmônica
            pulse = 0.75 + 0.25 * math.sin(2.0 * math.pi * 2.0 * t)
            sample_val = (
                0.34 * math.sin(2.0 * math.pi * f1 * t)
                + 0.24 * math.sin(2.0 * math.pi * f2 * t)
                + 0.18 * math.sin(2.0 * math.pi * f3 * t)
                + 0.10 * math.sin(2.0 * math.pi * (f1 * 0.5) * t)
            ) * env * pulse
            clamped = max(-0.92, min(0.92, sample_val))
            frames.extend(struct.pack("<h", int(clamped * 28000)))

        out_path = audio_dir / f"track_{i:02d}.wav"
        with wave.open(str(out_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(bytes(frames))
        created.append(f"assets/audio/track_{i:02d}.wav")
    return created


def parse_multifile_llm_output(raw_text: str) -> Dict[str, str]:
    """
    Extrai múltiplos arquivos gerados pelo LLM em formato:
      ===FILE: styles/tokens.css===
      ...código...
      ===END_FILE===
    ou formato JSON `{"files": {"path": "content"}}`.
    """
    files: Dict[str, str] = {}
    if not raw_text:
        return files

    # 1. Padrão ===FILE: path=== ... ===END_FILE===
    pattern = re.compile(
        r"===FILE:\s*([^\r\n=]+?)\s*===\s*\r?\n([\s\S]*?)(?====END_FILE===|===FILE:|\Z)",
        re.IGNORECASE,
    )
    for m in pattern.finditer(raw_text):
        rel = m.group(1).strip().lstrip("./").replace("\\", "/")
        body = m.group(2).strip()
        # Remove cercas markdown mesmo se faltou o ``` de fechamento ou se houve texto pós-cerca
        body = re.sub(r"^\s*```[a-zA-Z0-9_\-]*\s*\r?\n", "", body)
        body = re.sub(r"\r?\n```\s*$", "", body).strip()
        if rel and len(body) >= 20:
            files[rel] = body

    if files:
        return files

    # 2. Tenta extração JSON caso o modelo retorne JSON estruturado
    try:
        j_start = raw_text.find("{")
        j_end = raw_text.rfind("}")
        if j_start != -1 and j_end > j_start:
            parsed = json.loads(raw_text[j_start : j_end + 1])
            candidate_map = parsed.get("files") if isinstance(parsed.get("files"), dict) else parsed
            if isinstance(candidate_map, dict):
                for k, v in candidate_map.items():
                    if isinstance(v, str) and len(v.strip()) >= 20:
                        rel = str(k).strip().lstrip("./").replace("\\", "/")
                        files[rel] = v.strip()
    except Exception:
        pass

    return files


def extract_js_exports(js_code: str) -> List[str]:
    """Extrai todos os símbolos exportados de um módulo ES (inline e multi-linha `export { ... }`)."""
    names: List[str] = []
    if not js_code:
        return names
    for m in re.finditer(
        r"^\s*export\s+(?:async\s+)?(?:function|const|let|var|class)\s+([A-Za-z_$][A-Za-z0-9_$]*)",
        js_code,
        re.MULTILINE,
    ):
        if m.group(1) not in names:
            names.append(m.group(1))
    for blk in re.finditer(r"export\s*\{([\s\S]*?)\}", js_code):
        for part in blk.group(1).split(","):
            tok = part.strip()
            if not tok:
                continue
            # Suporta `foo as bar`
            if " as " in tok:
                tok = tok.split(" as ")[-1].strip()
            if re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", tok) and tok not in names:
                names.append(tok)
    return names


def validate_js_modules_syntax(staging_dir: Path) -> Tuple[bool, List[str]]:
    """Valida sintaxe (`node --check`) e paridade de imports/exports ES entre módulos em `staging_dir/src/`."""
    errors: List[str] = []
    src_dir = Path(staging_dir) / "src"
    if not src_dir.exists():
        return False, ["Diretório src/ ausente"]

    exports_by_file: Dict[str, List[str]] = {}
    sources_by_file: Dict[str, str] = {}

    for js_file in sorted(src_dir.glob("*.js")):
        raw_js = js_file.read_text(encoding="utf-8", errors="ignore")
        sources_by_file[js_file.name] = raw_js
        exports_by_file[js_file.name] = extract_js_exports(raw_js)
        if re.search(r"""^\s*import\s+['"][^'"]+\.css['"]""", raw_js, re.MULTILINE):
            errors.append(f"{js_file.name}: import de .css proibido em ES Module nativo de navegador (use <link> no index.html)")
        # Verifica sintaxe ES module usando temp .mjs para suportar import/export sem package.json
        tmp_mjs = js_file.with_suffix(".check.mjs")
        try:
            tmp_mjs.write_text(raw_js, encoding="utf-8")
            proc = subprocess.run(
                ["node", "--check", str(tmp_mjs)],
                capture_output=True,
                text=True,
                timeout=6.0,
            )
            if proc.returncode != 0:
                errors.append(f"{js_file.name}: {(proc.stderr or 'SyntaxError').strip()[:200]}")
        except Exception as exc:
            errors.append(f"{js_file.name}: {exc}")
        finally:
            tmp_mjs.unlink(missing_ok=True)

    # Validação cruzada de named imports locais (`import { a, b } from './store.js'`)
    import_re = re.compile(r"""import\s*\{([\s\S]*?)\}\s*from\s*['"]\.\/([A-Za-z0-9_.-]+\.js)['"]""")
    for fname, raw_js in sources_by_file.items():
        for m in import_re.finditer(raw_js):
            target_file = m.group(2)
            avail = exports_by_file.get(target_file)
            if avail is None:
                errors.append(f"{fname}: importa módulo inexistente './{target_file}'")
                continue
            for part in m.group(1).split(","):
                tok = part.strip()
                if not tok:
                    continue
                if " as " in tok:
                    tok = tok.split(" as ")[0].strip()
                if tok and tok not in avail:
                    errors.append(
                        f"{fname}: importa '{tok}' de './{target_file}', mas exports disponíveis são {avail}"
                    )

    # Validação de símbolos exportados usados sem import + assets inexistentes + contrato pure-HTML-string
    symbol_origin: Dict[str, str] = {}
    for mod_name in ("data.js", "store.js", "components.js", "pages.js"):
        for sym in exports_by_file.get(mod_name) or []:
            symbol_origin[sym] = mod_name

    for fname in ("store.js", "components.js", "pages.js", "main.js"):
        raw_js = sources_by_file.get(fname)
        if not raw_js:
            continue
        imported_names: set[str] = set()
        for m in re.finditer(r"""import\s*\{([\s\S]*?)\}\s*from\s*['"][^'"]+['"]""", raw_js):
            for part in m.group(1).split(","):
                tok = part.strip()
                if " as " in tok:
                    tok = tok.split(" as ")[-1].strip()
                if tok:
                    imported_names.add(tok)
        local_exports = set(exports_by_file.get(fname) or [])
        for sym, origin_mod in symbol_origin.items():
            if origin_mod == fname or sym in imported_names or sym in local_exports:
                continue
            # Verifica uso real como identificador/chamada (ignora propriedades após ponto `.sym`)
            if re.search(rf"(?<![.\w$]){re.escape(sym)}\b", raw_js) and not re.search(
                rf"\b(?:const|let|var|function|class)\s+{re.escape(sym)}\b", raw_js
            ):
                # Para funções (ex.: renderNav), exige chamada `sym(` para evitar falsos positivos em strings/comentários
                if origin_mod == "data.js" or re.search(rf"(?<![.\w$]){re.escape(sym)}\s*\(", raw_js):
                    errors.append(f"{fname}: usa '{sym}' sem importar de './{origin_mod}'")
        # Verifica referências a arquivos locais em ./assets/... que não existem no staging
        for asset_m in re.finditer(r"""['"]\.\/(assets\/[A-Za-z0-9_./-]+\.(?:svg|png|jpg|jpeg|webp|wav|mp3))['"]""", raw_js):
            asset_rel = asset_m.group(1)
            if not (Path(staging_dir) / asset_rel).exists():
                errors.append(f"{fname}: referencia asset inexistente './{asset_rel}' (use <svg> inline para logo ou ./assets/cover_01..12.svg)")
        if fname in ("components.js", "pages.js") and "document.createElement(" in raw_js:
            errors.append(f"{fname}: usa document.createElement() em vez de retornar template literal HTML string pura")
        if fname == "store.js":
            req_store_exports = (
                "getState", "subscribe", "setRoute", "setSearchQuery", "setCategory",
                "setCollection", "setModal", "setLiveItems", "toggleFavorite",
                "addToQueue", "removeFromQueue", "playItem", "setPlaying",
                "getActiveCatalog", "getFilteredCatalog", "getItemById",
            )
            missing_se = [s for s in req_store_exports if s not in (exports_by_file.get("store.js") or [])]
            if missing_se:
                errors.append(f"store.js: faltam exports nomeados de topo (NÃO use factory createStore): {missing_se}")
            if "searchQuery" not in raw_js or "toLowerCase" not in raw_js:
                errors.append("store.js: getFilteredCatalog() deve filtrar por state.searchQuery (case-insensitive com toLowerCase())")
            if "listeners" not in raw_js or ("forEach" not in raw_js and "for (" not in raw_js and "for(" not in raw_js):
                errors.append("store.js: mutadores (setRoute, setSearchQuery, toggleFavorite, addToQueue) devem notificar todos os listeners de subscribe()")
        if fname == "components.js":
            has_audio = "audioPlayer" in (sources_by_file.get("main.js") or "")
            req_attrs = ('data-action="favorite"', 'data-action="queue"', "data-id=") + (('data-action="play"',) if has_audio else ())
            for req_attr in req_attrs:
                if req_attr not in raw_js:
                    errors.append(f"components.js: falta atributo obrigatório {req_attr} nos botões de ação do card")
        if fname == "pages.js":
            if re.search(r"renderItemCard\s*\(\s*[A-Za-z0-9_$.]+\s*\)", raw_js):
                errors.append("pages.js: chame renderItemCard(item, state) passando os 2 argumentos (item, state)")
        if fname == "main.js":
            if "./pages.js" not in raw_js:
                errors.append("main.js: deve importar renderPage de './pages.js'")
            if "data-nav" not in raw_js:
                errors.append("main.js: delegação de clique deve escutar '[data-nav]' (e não apenas '[data-route]')")
            if "data-action" not in raw_js:
                errors.append("main.js: delegação de clique deve escutar '[data-action]' + 'data-id' (favorite, queue, remove-queue, play)")
            if "audioUrl" in (sources_by_file.get("data.js") or "") and "audioPlayer" in raw_js and "audioUrl" not in raw_js:
                errors.append("main.js: use `item.audioUrl` (e não `item.audio`) para carregar o áudio real")

    return len(errors) == 0, errors


def ensure_data_js_required_exports(
    staging_dir: Path,
    *,
    app_name: str = "App",
    slug: str = "app",
    domain: str = "general_web",
    requires_media: bool = False,
    routes_graph: Optional[List[Dict[str, Any]]] = None,
) -> List[str]:
    """
    Garante que `src/data.js` exporta todos os símbolos obrigatórios consumidos pelo
    Runtime Kernel e módulos UI (`APP_CONFIG`, `ROUTES`, `CATEGORIES`, `CATALOG`, `COLLECTIONS`).
    Evita falha fatal de boot ES Module (`does not provide an export named 'COLLECTIONS'`).
    """
    notes: List[str] = []
    data_path = Path(staging_dir) / "src" / "data.js"
    if not data_path.is_file():
        return notes

    raw = data_path.read_text(encoding="utf-8", errors="ignore")
    exps = set(extract_js_exports(raw))
    required = ("APP_CONFIG", "ROUTES", "CATEGORIES", "CATALOG", "COLLECTIONS")
    if all(sym in exps for sym in required):
        return notes

    # Extrai IDs e categorias reais já presentes em CATALOG
    item_ids = re.findall(r"""\bid\s*:\s*['"](item_\d+)['"]""", raw)
    if not item_ids:
        item_ids = [f"item_{i:02d}" for i in range(1, 13)]
    cats_found = list(dict.fromkeys(re.findall(r"""\bcategory\s*:\s*['"]([^'"]{2,32})['"]""", raw)))
    if not cats_found:
        cats_found = ["Destaques", "Populares", "Recentes", "Curadoria"]

    appends: List[str] = []
    if "APP_CONFIG" not in exps:
        appends.append(
            "export const APP_CONFIG = "
            + json.dumps(
                {
                    "name": app_name,
                    "slug": slug,
                    "tagline": f"{app_name} — Plataforma interativa",
                    "domain": domain,
                    "liveConnector": "music_charts" if domain == "music_streaming" else "none",
                    "requiresMedia": bool(requires_media),
                    "heroHeadline": app_name,
                    "heroSubtitle": f"Experiência modular completa para {app_name}.",
                    "liveEndpoints": {},
                },
                ensure_ascii=False,
                indent=2,
            )
            + ";"
        )
        notes.append("data.js: sintetizado export ausente APP_CONFIG")

    if "ROUTES" not in exps:
        r_list = []
        for idx, r in enumerate(routes_graph or []):
            if isinstance(r, dict) and r.get("id"):
                r_list.append({
                    "id": str(r["id"]),
                    "label": str(r.get("label") or r["id"]).strip(),
                    "path": str(r.get("path") or f"/{r['id']}"),
                    "icon": ["◆", "◎", "▣", "≡", "✦", "◈"][idx % 6],
                    "description": f"Visão {r.get('label') or r['id']}",
                })
        if not r_list:
            r_list = [
                {"id": "home", "label": "Início", "path": "/home", "icon": "◆", "description": "Visão principal"},
                {"id": "explore", "label": "Explorar", "path": "/explore", "icon": "◎", "description": "Catálogo completo"},
                {"id": "library", "label": "Biblioteca", "path": "/library", "icon": "▣", "description": "Itens salvos"},
                {"id": "queue", "label": "Fila", "path": "/queue", "icon": "≡", "description": "Lista ativa"},
            ]
        appends.append("export const ROUTES = " + json.dumps(r_list, ensure_ascii=False, indent=2) + ";")
        notes.append("data.js: sintetizado export ausente ROUTES")

    if "CATEGORIES" not in exps:
        full_cats = ["Todos"] + [c for c in cats_found if c.lower() != "todos"][:6]
        appends.append("export const CATEGORIES = " + json.dumps(full_cats, ensure_ascii=False) + ";")
        notes.append("data.js: sintetizado export ausente CATEGORIES")

    if "CATALOG" not in exps:
        fallback_items = [
            {
                "id": f"item_{i:02d}",
                "title": f"{app_name} Destaque {i:02d}",
                "artist": f"Seleção {cats_found[(i - 1) % len(cats_found)]}",
                "album": f"Coleção {((i - 1) // 3) + 1}",
                "category": cats_found[(i - 1) % len(cats_found)],
                "duration": f"{3 + (i % 2)}:{15 + (i * 3) % 40:02d}",
                "plays": f"{120 + i * 37} mil",
                "badge": "Em Alta" if i <= 4 else "Curadoria",
                "year": 2026,
                "description": f"Item curado {i:02d} do catálogo {app_name}.",
                "cover": f"./assets/cover_{i:02d}.svg",
                "audioUrl": f"./assets/audio/track_{i:02d}.wav" if requires_media else "",
            }
            for i in range(1, 13)
        ]
        appends.append("export const CATALOG = " + json.dumps(fallback_items, ensure_ascii=False, indent=2) + ";")
        notes.append("data.js: sintetizado export ausente CATALOG")

    if "COLLECTIONS" not in exps:
        col_specs = [
            ("col_01", "Destaques em Alta", "Seleção principal atualizada do catálogo", item_ids[:4], "./assets/cover_01.svg"),
            ("col_02", "Descobertas da Semana", "Novidades e faixas recomendadas", item_ids[3:7] or item_ids[:4], "./assets/cover_02.svg"),
            ("col_03", "Essenciais Curados", "Clássicos e escolhas dos editores", item_ids[6:10] or item_ids[:4], "./assets/cover_03.svg"),
            ("col_04", "Sessão Contínua", "Sequência pronta para reproduzir sem pausas", item_ids[-4:] or item_ids[:4], "./assets/cover_04.svg"),
        ]
        cols_payload = [
            {"id": cid, "title": title, "subtitle": sub, "itemIds": ids, "cover": cov}
            for cid, title, sub, ids, cov in col_specs
        ]
        appends.append("export const COLLECTIONS = " + json.dumps(cols_payload, ensure_ascii=False, indent=2) + ";")
        notes.append("data.js: sintetizado export ausente COLLECTIONS")

    if appends:
        updated = raw.rstrip() + "\n\n" + "\n\n".join(appends) + "\n"
        data_path.write_text(updated, encoding="utf-8")
    return notes


def reconcile_local_es_imports(staging_dir: Path) -> List[str]:
    """
    Linker estático cirúrgico de ES Modules locais em `staging_dir/src/`:
      0. Garante exports obrigatórios em `src/data.js` (`APP_CONFIG`, `ROUTES`, `CATEGORIES`, `CATALOG`, `COLLECTIONS`).
      1. Remove `loading="lazy"` de `<img>` locais (assets SVG de 1-2KB devem decodificar imediatamente).
      2. Se `components.js`, `pages.js` ou `main.js` referencia um símbolo exportado de `./data.js`,
         `./store.js`, `./components.js` ou `./pages.js` sem importá-lo, adiciona o símbolo ao
         `import { ... }` correspondente (evita ReferenceError bobo por import esquecido pelo LLM).
      3. Se `main.js` importa `renderPage` de `./components.js` quando ele pertence a `./pages.js`,
         redireciona para `./pages.js`.
    """
    notes: List[str] = ensure_data_js_required_exports(staging_dir)
    src_dir = Path(staging_dir) / "src"
    if not src_dir.exists():
        return notes

    mod_order = ("data.js", "store.js", "components.js", "pages.js", "main.js")
    sources: Dict[str, str] = {}
    exports_map: Dict[str, List[str]] = {}
    for fname in mod_order:
        p = src_dir / fname
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="ignore")
            if fname in ("components.js", "pages.js") and 'loading="lazy"' in txt:
                txt = txt.replace(' loading="lazy"', "").replace('loading="lazy"', "")
                p.write_text(txt, encoding="utf-8")
                notes.append(f"{fname}: removido loading='lazy' de SVGs locais")
            sources[fname] = txt
            exports_map[fname] = extract_js_exports(txt)

    symbol_origin: Dict[str, str] = {}
    for origin in ("data.js", "store.js", "components.js", "pages.js"):
        for sym in exports_map.get(origin) or []:
            # Prioriza pages.js para renderPage se ambos definirem
            if sym == "renderPage" and "renderPage" in (exports_map.get("pages.js") or []):
                symbol_origin[sym] = "pages.js"
            elif sym not in symbol_origin:
                symbol_origin[sym] = origin

    for fname in ("store.js", "components.js", "pages.js", "main.js"):
        raw = sources.get(fname)
        if not raw:
            continue
        changed = False
        local_exports = set(exports_map.get(fname) or [])

        # Coleta todos os imports atuais
        imported_all: set[str] = set()
        for m in re.finditer(r"""import\s*\{([\s\S]*?)\}\s*from\s*['"]\.\/([A-Za-z0-9_.-]+\.js)['"]""", raw):
            for part in m.group(1).split(","):
                tok = part.strip()
                if " as " in tok:
                    tok = tok.split(" as ")[-1].strip()
                if tok:
                    imported_all.add(tok)

        # Descobre símbolos usados sem import
        missing_by_origin: Dict[str, List[str]] = {}
        for sym, origin in symbol_origin.items():
            if origin == fname or sym in imported_all or sym in local_exports:
                continue
            # Evita dependência circular (ex.: components.js importando pages.js)
            if mod_order.index(origin) >= mod_order.index(fname):
                continue
            if re.search(rf"\b(?:const|let|var|function|class)\s+{re.escape(sym)}\b", raw):
                continue
            used = (
                bool(re.search(rf"(?<![.\w$]){re.escape(sym)}\b", raw))
                if origin == "data.js"
                else bool(re.search(rf"(?<![.\w$]){re.escape(sym)}\s*\(", raw))
            )
            if used:
                missing_by_origin.setdefault(origin, []).append(sym)

        for origin, syms in missing_by_origin.items():
            existing_re = re.compile(
                rf"""(import\s*\{{)([\s\S]*?)(\}}\s*from\s*['"]\.\/{re.escape(origin)}['"];?)"""
            )
            if existing_re.search(raw):
                def _add_syms(match: re.Match[str]) -> str:
                    cur = match.group(2).strip().rstrip(",")
                    added = ", ".join(syms)
                    new_inner = f" {cur}, {added} " if cur else f" {added} "
                    return f"{match.group(1)}{new_inner}{match.group(3)}"
                raw = existing_re.sub(_add_syms, raw, count=1)
            else:
                raw = f"import {{ {', '.join(syms)} }} from './{origin}';\n" + raw
            changed = True
            notes.append(f"{fname}: auto-import {syms} de './{origin}'")

        if changed:
            (src_dir / fname).write_text(raw, encoding="utf-8")
            sources[fname] = raw

    return notes


def build_modular_runtime_kernel(
    slug: str,
    requires_media: bool = False,
    domain: str = "general_web",
    routes_graph: Optional[List[Dict[str, Any]]] = None,
    live_connector: Optional[str] = None,
    allowed_modals: Optional[List[str]] = None,
    components_inventory: Optional[List[Dict[str, Any]]] = None,
    nav_links: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, str]:
    """
    Gera o Runtime Kernel modular DINÂMICO (`index.html`, `src/store.js`, `src/main.js`) orientado ao
    `ReverseIR.routes_graph` (P0.2):
      - Elimina o molde fixo de 4 rotas quando `routes_graph` é fornecido.
      - Isola o fallback legado em `_get_legacy_default_routes()` quando nenhum `routes_graph` é passado.
      - Valida rigorosamente o grafo de rotas (duplicatas, paths malformados, colisões, componente ausente, link órfão).
      - Implementa página 404 real para paths/rotas desconhecidos (nunca converte URL desconhecida em página válida).
      - Protege conectores: `loadLiveCharts()` só roda se `live_connector === "music_charts"`.
      - Não injeta modais (`profile`, `settings`, `lyrics`) quando não constarem em `allowed_modals`.
    """
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "_", slug or "app")
    if routes_graph is not None:
        validated_routes = validate_routes_graph(
            routes_graph,
            components_inventory=components_inventory,
            nav_links=nav_links,
        )
        legacy_fallback_used = False
    else:
        validated_routes = _get_legacy_default_routes()
        legacy_fallback_used = True

    eff_live_connector = (
        live_connector
        if live_connector is not None
        else ("music_charts" if str(domain or "").lower() == "music_streaming" else "none")
    )
    if eff_live_connector != "music_charts":
        eff_live_connector = "none"

    if allowed_modals is not None:
        eff_allowed_modals = [str(m).strip() for m in allowed_modals if str(m).strip()]
    elif legacy_fallback_used:
        eff_allowed_modals = ["profile", "settings", "lyrics"] if eff_live_connector == "music_charts" else ["profile", "settings"]
    else:
        eff_allowed_modals = ["lyrics"] if eff_live_connector == "music_charts" else []

    route_ids = [r["id"] for r in validated_routes]
    default_route = route_ids[0]
    default_route_label = validated_routes[0]["label"]
    route_paths_map = {r["path"]: r["id"] for r in validated_routes}
    route_id_to_path = {r["id"]: r["path"] for r in validated_routes}
    kernel_routes_json = json.dumps(validated_routes, ensure_ascii=False)
    valid_routes_json = json.dumps(route_ids, ensure_ascii=False)
    route_paths_json = json.dumps(route_paths_map, ensure_ascii=False)
    route_id_to_path_json = json.dumps(route_id_to_path, ensure_ascii=False)
    allowed_modals_json = json.dumps(eff_allowed_modals, ensure_ascii=False)
    legacy_flag_js = "true" if legacy_fallback_used else "false"
    is_music_connector = eff_live_connector == "music_charts"

    audio_tag = '  <audio id="audioPlayer" preload="metadata"></audio>\n' if requires_media else ""
    index_html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(safe_slug.replace('_', ' ').title())} — J.A.R.V.I.S. OS</title>
  <link rel="stylesheet" href="./styles/tokens.css" />
  <link rel="stylesheet" href="./styles/app.css" />
</head>
<body>
  <div id="app"></div>
{audio_tag}  <script type="module" src="./src/main.js"></script>
</body>
</html>
"""

    store_js = f"""import {{ CATALOG, COLLECTIONS }} from './data.js';

const STORAGE_KEY = 'jarvis_app_{safe_slug}_v1';
export const KERNEL_ROUTES = {kernel_routes_json};
export const VALID_ROUTES = {valid_routes_json};
export const ROUTE_PATH_TO_ID = {route_paths_json};
export const ROUTE_ID_TO_PATH = {route_id_to_path_json};
export const DEFAULT_ROUTE = {json.dumps(default_route, ensure_ascii=False)};
export const ALLOWED_MODALS = {allowed_modals_json};
export const LIVE_CONNECTOR = {json.dumps(eff_live_connector, ensure_ascii=False)};
export const LEGACY_FALLBACK_USED = {legacy_flag_js};
export const NOT_FOUND_ROUTE = '__404__';

export function resolveRouteTarget(rawTarget) {{
  const raw = String(rawTarget || '').trim();
  if (!raw || raw === '/' || raw === '#/' || raw === '#') {{
    return {{ route: DEFAULT_ROUTE, notFoundPath: null }};
  }}
  const stripped = raw.replace(/^#/, '').split('?')[0].trim();
  if (VALID_ROUTES.includes(stripped)) {{
    return {{ route: stripped, notFoundPath: null }};
  }}
  const normalizedPath = stripped.startsWith('/') ? stripped : '/' + stripped;
  if (ROUTE_PATH_TO_ID[normalizedPath]) {{
    return {{ route: ROUTE_PATH_TO_ID[normalizedPath], notFoundPath: null }};
  }}
  const idFromPath = normalizedPath.replace(/^\\/+|\\/+$/g, '');
  if (VALID_ROUTES.includes(idFromPath)) {{
    return {{ route: idFromPath, notFoundPath: null }};
  }}
  return {{ route: NOT_FOUND_ROUTE, notFoundPath: normalizedPath }};
}}

function getDefaultState() {{
  return {{
    route: DEFAULT_ROUTE,
    notFoundPath: null,
    searchQuery: '',
    activeCategory: 'Todos',
    activeCollectionId: null,
    activeModal: null,
    modalContent: '',
    liveItems: [],
    liveSource: 'app_catalog',
    loadingLive: false,
    favorites: [],
    queue: [],
    history: [],
    currentId: (CATALOG[0] && CATALOG[0].id) || 'item_01',
    isPlaying: false
  }};
}}

function loadState() {{
  const defaults = getDefaultState();
  try {{
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaults;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object') return defaults;
    return {{
      ...defaults,
      route: VALID_ROUTES.includes(parsed.route) ? parsed.route : defaults.route,
      favorites: Array.isArray(parsed.favorites) ? parsed.favorites.filter((x) => typeof x === 'string') : [],
      queue: Array.isArray(parsed.queue) ? parsed.queue.filter((x) => typeof x === 'string') : [],
      history: Array.isArray(parsed.history) ? parsed.history.filter((x) => typeof x === 'string') : [],
      currentId: typeof parsed.currentId === 'string' && parsed.currentId ? parsed.currentId : defaults.currentId
    }};
  }} catch {{
    return defaults;
  }}
}}

const state = loadState();
const listeners = new Set();

function save() {{
  try {{
    const persisted = {{
      route: VALID_ROUTES.includes(state.route) ? state.route : DEFAULT_ROUTE,
      favorites: state.favorites,
      queue: state.queue,
      history: state.history,
      currentId: state.currentId
    }};
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(persisted));
  }} catch {{
    // Ignore storage quota errors
  }}
}}

function notify() {{
  const snap = getState();
  listeners.forEach((fn) => {{
    try {{
      fn(snap);
    }} catch (err) {{
      console.error('Store subscriber error:', err);
    }}
  }});
}}

export function getState() {{
  return {{
    ...state,
    favorites: [...state.favorites],
    queue: [...state.queue],
    history: [...state.history],
    liveItems: [...state.liveItems]
  }};
}}

export function subscribe(listener) {{
  listeners.add(listener);
  return () => listeners.delete(listener);
}}

export function setRoute(routeOrPath) {{
  const resolved = resolveRouteTarget(routeOrPath);
  state.route = resolved.route;
  state.notFoundPath = resolved.notFoundPath;
  state.activeCollectionId = null;
  state.activeModal = null;
  if (resolved.route !== NOT_FOUND_ROUTE) {{
    save();
  }}
  notify();
}}

export function setSearchQuery(query) {{
  state.searchQuery = String(query || '');
  notify();
}}

export function setCategory(category) {{
  state.activeCategory = String(category || 'Todos');
  state.activeCollectionId = null;
  notify();
}}

export function setCollection(colId) {{
  state.activeCollectionId = colId || null;
  state.route = DEFAULT_ROUTE;
  state.notFoundPath = null;
  state.activeCategory = 'Todos';
  state.searchQuery = '';
  notify();
}}

export function setModal(modalName, content = '') {{
  if (modalName && !ALLOWED_MODALS.includes(String(modalName))) {{
    return;
  }}
  state.activeModal = modalName || null;
  state.modalContent = String(content || '');
  notify();
}}

export function setLiveItems(items, source = 'live') {{
  if (LIVE_CONNECTOR !== 'music_charts') {{
    state.loadingLive = false;
    notify();
    return;
  }}
  if (Array.isArray(items) && items.length > 0) {{
    state.liveItems = items;
    state.liveSource = source || 'live';
    if (!getItemById(state.currentId)) {{
      state.currentId = items[0].id;
    }}
  }} else {{
    state.liveItems = [];
    state.liveSource = 'app_catalog';
  }}
  state.loadingLive = false;
  notify();
}}

export function setLoadingLive(flag) {{
  state.loadingLive = Boolean(flag);
  notify();
}}

export function toggleFavorite(id) {{
  if (!id) return;
  const idx = state.favorites.indexOf(id);
  if (idx === -1) state.favorites.push(id);
  else state.favorites.splice(idx, 1);
  save();
  notify();
}}

export function addToQueue(id) {{
  if (!id) return;
  if (!state.queue.includes(id)) {{
    state.queue.push(id);
    save();
    notify();
  }}
}}

export function removeFromQueue(id) {{
  if (!id) return;
  const idx = state.queue.indexOf(id);
  if (idx !== -1) {{
    state.queue.splice(idx, 1);
    save();
    notify();
  }}
}}

export function playItem(id) {{
  if (!id) return;
  state.currentId = id;
  state.isPlaying = true;
  state.history = [id, ...state.history.filter((x) => x !== id)].slice(0, 24);
  save();
  notify();
}}

export function setPlaying(flag) {{
  state.isPlaying = Boolean(flag);
  notify();
}}

export function getActiveCatalog() {{
  return (LIVE_CONNECTOR === 'music_charts' && state.liveItems.length > 0) ? state.liveItems : CATALOG;
}}

export function getItemById(id) {{
  if (!id) return getActiveCatalog()[0] || CATALOG[0] || null;
  return state.liveItems.find((x) => x.id === id) || CATALOG.find((x) => x.id === id) || null;
}}

export function getFilteredCatalog() {{
  let list = getActiveCatalog();
  if (state.activeCollectionId && Array.isArray(COLLECTIONS)) {{
    const col = COLLECTIONS.find((c) => c.id === state.activeCollectionId);
    if (col && Array.isArray(col.itemIds) && col.itemIds.length > 0) {{
      const colSet = new Set(col.itemIds);
      const matched = [...state.liveItems, ...CATALOG].filter((it) => colSet.has(it.id));
      if (matched.length > 0) list = matched;
    }}
  }}
  if (state.activeCategory && state.activeCategory !== 'Todos') {{
    const catLow = state.activeCategory.toLowerCase();
    list = list.filter((it) => String(it.category || '').toLowerCase() === catLow);
  }}
  const q = (state.searchQuery || '').trim().toLowerCase();
  if (q) {{
    list = list.filter((it) =>
      `${{it.title || ''}} ${{it.artist || ''}} ${{it.album || ''}} ${{it.category || ''}} ${{it.description || ''}}`
        .toLowerCase()
        .includes(q)
    );
  }}
  return list;
}}
"""

    player_shell_part = '<div id="playerRoot" class="player-root"></div>' if requires_media else ""
    components_imports = (
        "import { renderNav, renderHeader, renderPlayerBar, renderModal } from './components.js';"
        if requires_media
        else "import { renderNav, renderHeader, renderModal } from './components.js';"
    )
    player_render_block = """
  const currentItem = getItemById(state.currentId) || getActiveCatalog()[0] || CATALOG[0];
  const playerRoot = document.getElementById('playerRoot');
  if (playerRoot && typeof renderPlayerBar === 'function') {
    playerRoot.innerHTML = renderPlayerBar(currentItem, state);
  }
""" if requires_media else ""
    audio_setup_block = """const audio = document.getElementById('audioPlayer');""" if requires_media else "const audio = null;"
    handle_play_block = """function handlePlay(id) {
  playItem(id);
  const item = getItemById(id) || getActiveCatalog()[0] || CATALOG[0];
  if (!item || !audio) return;

  let targetSrc = item.audioUrl || './assets/audio/track_01.wav';
  if (IS_LIVE_BACKEND && LIVE_CONNECTOR === 'music_charts') {
    if (item.audioUrl && item.audioUrl.startsWith('/api/music_stream')) {
      targetSrc = item.audioUrl;
    } else {
      targetSrc = '/api/music_stream?q=' + encodeURIComponent(`${item.title || ''} ${item.artist || ''}`.trim());
    }
  }

  audio.onerror = () => {
    if (!audio.src.includes('track_01.wav')) {
      audio.src = './assets/audio/track_01.wav';
      audio.load();
      audio.play().catch(() => {});
    }
  };
  audio.src = targetSrc;
  audio.load();
  audio.play().catch(() => {});
  setPlaying(true);
}""" if requires_media else """function handlePlay(id) {
  playItem(id);
}"""
    main_js = f"""import {{ APP_CONFIG, CATALOG }} from './data.js';
import {{
  ALLOWED_MODALS,
  DEFAULT_ROUTE,
  LIVE_CONNECTOR,
  NOT_FOUND_ROUTE,
  ROUTE_ID_TO_PATH,
  getState,
  subscribe,
  setRoute,
  setSearchQuery,
  setCategory,
  setCollection,
  setModal,
  setLiveItems,
  setLoadingLive,
  toggleFavorite,
  addToQueue,
  removeFromQueue,
  playItem,
  setPlaying,
  getActiveCatalog,
  getItemById
}} from './store.js';
{components_imports}
import {{ renderPage }} from './pages.js';

const APP_SLUG = {json.dumps(safe_slug, ensure_ascii=False)};
const DEFAULT_ROUTE_LABEL = {json.dumps(default_route_label, ensure_ascii=False)};
const IS_LIVE_BACKEND =
  window.location.port === '8080' ||
  (window.location.hostname !== '127.0.0.1' && window.location.protocol.startsWith('http'));

{audio_setup_block}
let searchTimer = null;

function formatTime(sec) {{
  const s = Math.max(0, Math.floor(Number(sec) || 0));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${{m}}:${{String(r).padStart(2, '0')}}`;
}}

function escapeHtml(text) {{
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}}

function renderNotFoundPage(notFoundPath) {{
  const safePath = escapeHtml(notFoundPath || '/unknown');
  return `
    <section class="page-section page-404" data-page-404="true" role="alert">
      <h1>404 — Página não encontrada</h1>
      <p class="section-sub">A rota <code>${{safePath}}</code> não existe em ${{escapeHtml((APP_CONFIG && APP_CONFIG.name) || APP_SLUG)}}.</p>
      <button type="button" class="btn-primary" data-nav="${{DEFAULT_ROUTE}}">Voltar para ${{escapeHtml(DEFAULT_ROUTE_LABEL)}}</button>
    </section>
  `;
}}

function mountShell() {{
  const app = document.getElementById('app');
  if (!app) return;
  const state = getState();
  app.innerHTML =
    `<div class="app-shell">${{renderNav(state)}}` +
    `<div class="app-workspace">${{renderHeader(state)}}<main id="mainView" class="app-main"></main></div>` +
    `{player_shell_part}<div id="modalRoot"></div></div>`;
  document.title = `${{(APP_CONFIG && APP_CONFIG.name) || APP_SLUG}} — J.A.R.V.I.S. OS`;
}}

function render() {{
  const state = getState();
  document.body.setAttribute('data-route', state.route);
  document.body.setAttribute('data-live-connector', LIVE_CONNECTOR);

  const mainView = document.getElementById('mainView');
  if (mainView) {{
    mainView.innerHTML = state.route === NOT_FOUND_ROUTE
      ? renderNotFoundPage(state.notFoundPath)
      : renderPage(state);
  }}
{player_render_block}
  const modalRoot = document.getElementById('modalRoot');
  if (modalRoot && typeof renderModal === 'function') {{
    modalRoot.innerHTML = ALLOWED_MODALS.length > 0 ? renderModal(state) : '';
  }}

  document.querySelectorAll('[data-queue-count]').forEach((el) => {{
    el.textContent = String(state.queue.length);
  }});

  document.querySelectorAll('[data-nav]').forEach((el) => {{
    const active = el.getAttribute('data-nav') === state.route;
    el.classList.toggle('active', active);
    el.setAttribute('aria-current', active ? 'page' : 'false');
  }});

  document.querySelectorAll('[data-live-badge]').forEach((el) => {{
    if (LIVE_CONNECTOR !== 'music_charts') {{
      el.textContent = `Catálogo Próprio • ${{CATALOG.length}} itens`;
    }} else if (state.loadingLive) {{
      el.textContent = 'Buscando ao vivo...';
    }} else if (state.liveItems.length > 0) {{
      el.textContent = `Ao Vivo • ${{state.liveItems.length}} itens`;
    }} else {{
      el.textContent = IS_LIVE_BACKEND ? 'Conectando...' : 'Catálogo Local';
    }}
  }});
}}

{handle_play_block}

async function handleLyrics() {{
  if (!ALLOWED_MODALS.includes('lyrics')) return;
  const state = getState();
  const cur = getItemById(state.currentId) || getActiveCatalog()[0] || CATALOG[0];
  if (!cur) return;
  const fallbackTxt = `${{cur.title}} — ${{cur.artist}}\\nÁlbum: ${{cur.album || 'Single'}}\\n\\n${{cur.description || 'Letra sincronizada disponível ao vivo via /api/lyrics na porta 8080.'}}`;
  if (!IS_LIVE_BACKEND || LIVE_CONNECTOR !== 'music_charts') {{
    setModal('lyrics', fallbackTxt);
    return;
  }}
  setModal('lyrics', `Buscando letra oficial de "${{cur.title}}" (${{cur.artist}})...`);
  try {{
    const r = await fetch('/api/lyrics?q=' + encodeURIComponent(`${{cur.title}} ${{cur.artist}}`));
    if (r.ok) {{
      const d = await r.json();
      const txt = d.plainLyrics || d.syncedLyrics || '';
      if (txt) {{
        setModal('lyrics', `${{cur.title}} — ${{cur.artist}}\\n\\n${{txt}}`);
        return;
      }}
    }}
  }} catch {{}}
  setModal('lyrics', fallbackTxt);
}}

async function loadLiveCharts() {{
  if (LIVE_CONNECTOR !== 'music_charts') return;
  const chartsUrl = APP_CONFIG && APP_CONFIG.liveEndpoints && APP_CONFIG.liveEndpoints.charts;
  if (!IS_LIVE_BACKEND || !chartsUrl) return;
  const sep = chartsUrl.includes('?') ? '&' : '?';
  const authorizedUrl = `${{chartsUrl}}${{sep}}app_slug=${{encodeURIComponent(APP_SLUG)}}`;
  setLoadingLive(true);
  try {{
    const r = await fetch(authorizedUrl);
    if (r.ok) {{
      const d = await r.json();
      if (d && d.ok && Array.isArray(d.items) && d.items.length > 0) {{
        setLiveItems(d.items, d.source || 'live_charts');
        return;
      }}
    }}
  }} catch {{}}
  setLoadingLive(false);
}}

async function runLiveSearch(query) {{
  if (LIVE_CONNECTOR !== 'music_charts') return;
  const searchTpl = APP_CONFIG && APP_CONFIG.liveEndpoints && APP_CONFIG.liveEndpoints.search;
  if (!IS_LIVE_BACKEND || !searchTpl) return;
  const trimmed = String(query || '').trim();
  if (!trimmed) {{
    loadLiveCharts();
    return;
  }}
  if (trimmed.length < 2) return;
  setLoadingLive(true);
  try {{
    const baseUrl = searchTpl.replace('{{query}}', encodeURIComponent(trimmed));
    const sep = baseUrl.includes('?') ? '&' : '?';
    const r = await fetch(`${{baseUrl}}${{sep}}app_slug=${{encodeURIComponent(APP_SLUG)}}`);
    if (r.ok) {{
      const d = await r.json();
      if (d && d.ok && Array.isArray(d.items) && d.items.length > 0) {{
        setLiveItems(d.items, d.source || 'live_search');
        return;
      }}
    }}
  }} catch {{}}
  setLoadingLive(false);
}}

if (audio) {{
  audio.addEventListener('timeupdate', () => {{
    const seekEl = document.querySelector('[data-player-seek]');
    const timeEl = document.querySelector('[data-player-time]');
    if (seekEl && Number.isFinite(audio.duration) && audio.duration > 0) {{
      seekEl.value = String(Math.round((audio.currentTime / audio.duration) * 100));
    }}
    if (timeEl) {{
      const durStr = Number.isFinite(audio.duration) && audio.duration > 0 ? ` / ${{formatTime(audio.duration)}}` : '';
      timeEl.textContent = `${{formatTime(audio.currentTime)}}${{durStr}}`;
    }}
  }});
  audio.addEventListener('ended', () => {{
    const list = getActiveCatalog();
    const idx = list.findIndex((x) => x.id === getState().currentId);
    const next = list[(idx + 1) % list.length];
    if (next) handlePlay(next.id);
  }});
}}

function syncRouteFromHash() {{
  if (window.location.hash) {{
    setRoute(window.location.hash);
  }}
}}

window.addEventListener('hashchange', syncRouteFromHash);

document.addEventListener('click', (e) => {{
  const navBtn = e.target.closest('[data-nav]');
  if (navBtn) {{
    const targetRoute = navBtn.getAttribute('data-nav');
    setRoute(targetRoute);
    const knownPath = ROUTE_ID_TO_PATH[targetRoute];
    if (knownPath && window.history && window.history.replaceState) {{
      window.history.replaceState(null, '', '#' + knownPath);
    }}
    return;
  }}
  const catBtn = e.target.closest('[data-category]');
  if (catBtn) {{
    setCategory(catBtn.getAttribute('data-category'));
    return;
  }}
  const colBtn = e.target.closest('[data-collection]');
  if (colBtn) {{
    setCollection(colBtn.getAttribute('data-collection'));
    return;
  }}
  const playerBtn = e.target.closest('[data-player-action]');
  if (playerBtn) {{
    const pAct = playerBtn.getAttribute('data-player-action');
    const list = getActiveCatalog();
    const curIdx = Math.max(0, list.findIndex((x) => x.id === getState().currentId));
    if (pAct === 'toggle') {{
      if (audio) {{
        if (!audio.src) {{
          const cur = list[curIdx] || CATALOG[0];
          if (cur) handlePlay(cur.id);
        }} else if (audio.paused) {{
          audio.play().catch(() => {{}});
          setPlaying(true);
        }} else {{
          audio.pause();
          setPlaying(false);
        }}
      }}
    }} else if (pAct === 'next' && list.length) {{
      handlePlay(list[(curIdx + 1) % list.length].id);
    }} else if (pAct === 'prev' && list.length) {{
      handlePlay(list[(curIdx - 1 + list.length) % list.length].id);
    }}
    return;
  }}
  const actionBtn = e.target.closest('[data-action]');
  if (actionBtn) {{
    const act = actionBtn.getAttribute('data-action');
    const id = actionBtn.getAttribute('data-id');
    if (act === 'favorite' && id) toggleFavorite(id);
    else if ((act === 'queue' || act === 'add-queue') && id) addToQueue(id);
    else if (act === 'remove-queue' && id) removeFromQueue(id);
    else if (act === 'play' && id) handlePlay(id);
    else if (act === 'clear-collection') setCollection(null);
    else if (act === 'profile' && ALLOWED_MODALS.includes('profile')) setModal('profile');
    else if (act === 'settings' && ALLOWED_MODALS.includes('settings')) setModal('settings');
    else if (act === 'lyrics' && ALLOWED_MODALS.includes('lyrics')) handleLyrics();
    else if (act === 'close-modal') setModal(null);
    return;
  }}
}});

document.addEventListener('input', (e) => {{
  const searchInput = e.target.closest('[data-search-input]');
  if (searchInput) {{
    const val = searchInput.value;
    setSearchQuery(val);
    if (IS_LIVE_BACKEND && LIVE_CONNECTOR === 'music_charts') {{
      if (searchTimer) clearTimeout(searchTimer);
      searchTimer = setTimeout(() => runLiveSearch(val), 380);
    }}
    return;
  }}
  const seekInput = e.target.closest('[data-player-seek]');
  if (seekInput && audio && Number.isFinite(audio.duration) && audio.duration > 0) {{
    audio.currentTime = (Number(seekInput.value) / 100) * audio.duration;
    return;
  }}
  const volInput = e.target.closest('[data-player-volume]');
  if (volInput && audio) {{
    audio.volume = Math.max(0, Math.min(1, Number(volInput.value)));
  }}
}});

subscribe(render);
mountShell();
if (window.location.hash) {{
  syncRouteFromHash();
}} else {{
  render();
}}
if (LIVE_CONNECTOR === 'music_charts') {{
  loadLiveCharts();
}}
"""
    return {
        "index.html": index_html,
        "src/store.js": store_js,
        "src/main.js": main_js,
    }


def build_verified_components_fallback(
    clean_entity: str,
    domain: str,
    requires_media: bool,
    routes_graph: Optional[List[Dict[str, Any]]] = None,
    allowed_modals: Optional[List[str]] = None,
) -> str:
    """
    Safety-net determinístico para `src/components.js` usado APENAS se todas as tentativas
    de síntese LLM truncarem ou falharem no `node --check` / contrato de exports.
    Respeita rotas dinâmicas e `allowed_modals` sem injetar modais/rotas não solicitados.
    """
    is_music = str(domain or "").lower() == "music_streaming"
    eff_modals = list(allowed_modals) if allowed_modals is not None else (["profile", "settings", "lyrics"] if is_music else [])
    lyrics_btn = (
        '<button type="button" class="icon-btn" data-action="lyrics" title="Ver Letra">🎤 Letra</button>'
        if "lyrics" in eff_modals
        else ""
    )
    topbar_modal_btns = ""
    if "profile" in eff_modals:
        topbar_modal_btns += '\n        <button type="button" class="icon-btn" data-action="profile" aria-label="Perfil">Perfil</button>'
    if "settings" in eff_modals:
        topbar_modal_btns += '\n        <button type="button" class="icon-btn" data-action="settings" aria-label="Configurações">Config</button>'
    player_fn = """
export function renderPlayerBar(currentItem, state = {}) {
  const item = currentItem || {};
  const isPlaying = Boolean(state && state.isPlaying);
  const queueLen = Array.isArray(state && state.queue) ? state.queue.length : 0;
  return `
    <section class="player-bar" aria-label="Player de Mídia">
      <div class="player-meta">
        <img class="player-cover" src="${item.cover || './assets/cover_01.svg'}" alt="${item.title || 'Faixa'}" width="48" height="48" onerror="this.src='./assets/cover_01.svg'" />
        <div class="player-info">
          <strong class="player-title">${item.title || 'Selecione uma faixa'}</strong>
          <span class="player-artist">${item.artist || ''}</span>
        </div>
      </div>
      <div class="player-controls">
        <div class="player-buttons">
          <button type="button" class="icon-btn" data-player-action="prev" aria-label="Anterior">⏮</button>
          <button type="button" class="player-play-btn" data-player-action="toggle" aria-label="Play ou Pausar">${isPlaying ? '⏸' : '▶'}</button>
          <button type="button" class="icon-btn" data-player-action="next" aria-label="Próxima">⏭</button>
        </div>
        <div class="player-progress">
          <span data-player-time>0:00</span>
          <input type="range" data-player-seek min="0" max="100" value="0" aria-label="Progresso" />
        </div>
      </div>
      <div class="player-extra">
        """ + lyrics_btn + """
        <input type="range" data-player-volume min="0" max="1" step="0.05" value="0.85" aria-label="Volume" />
        <span class="nav-badge" data-queue-count>${queueLen}</span>
      </div>
    </section>
  `;
}
""" if requires_media else """
export function renderPlayerBar() {
  return '';
}
"""
    default_r_id = (routes_graph[0]["id"] if routes_graph else "home")
    return f"""import {{ APP_CONFIG, ROUTES, CATEGORIES, COLLECTIONS }} from './data.js';

export function renderNav(state = {{}}) {{
  const curRoute = state.route || {json.dumps(default_r_id)};
  const queueLen = Array.isArray(state.queue) ? state.queue.length : 0;
  const navHtml = (ROUTES || []).map((r, idx) => `
    <button type="button" class="nav-item ${{curRoute === r.id ? 'active' : ''}}" data-nav="${{r.id}}">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="8"></circle></svg>
      <span>${{r.label}}</span>
      ${{(r.id === 'queue' || idx === (ROUTES || []).length - 1) ? `<span class="nav-badge" data-queue-count>${{queueLen}}</span>` : ''}}
    </button>
  `).join('');

  const colsHtml = (COLLECTIONS || []).map((col) => `
    <button type="button" class="nav-collection ${{state.activeCollectionId === col.id ? 'active' : ''}}" data-collection="${{col.id}}">
      ${{col.title || col.id}}
    </button>
  `).join('');

  return `
    <aside class="app-sidebar">
      <div class="sidebar-brand">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><polygon points="10 8 16 12 10 16 10 8" fill="currentColor"></polygon></svg>
        <span class="brand-name">${{(APP_CONFIG && APP_CONFIG.name) || {json.dumps(clean_entity)}}}</span>
      </div>
      <nav class="sidebar-nav" aria-label="Navegação Principal">${{navHtml}}</nav>
      <div class="sidebar-collections">
        <div class="sidebar-section-title">Coleções</div>
        ${{colsHtml}}
      </div>
    </aside>
  `;
}}

export function renderHeader(state = {{}}) {{
  const q = String(state.searchQuery || '').replace(/"/g, '&quot;');
  return `
    <header class="app-topbar">
      <div class="search-shell">
        <input type="search" class="search-input" data-search-input value="${{q}}" placeholder="Buscar no catálogo..." aria-label="Buscar no catálogo" />
      </div>
      <div class="topbar-actions">
        <span class="live-pill" data-live-badge>Catálogo</span>{topbar_modal_btns}
      </div>
    </header>
  `;
}}

export function renderItemCard(item, state = {{}}) {{
  const isFav = Boolean(state && Array.isArray(state.favorites) && state.favorites.includes(item.id));
  const title = item.title || 'Item';
  const artist = item.artist || item.category || '';
  return `
    <article class="item-card" data-item-id="${{item.id}}" data-item-title="${{title}}">
      <div class="card-media">
        <img class="card-cover" src="${{item.cover || './assets/cover_01.svg'}}" alt="${{title}}" width="200" height="200" onerror="this.src='./assets/cover_01.svg'" />
        <button type="button" class="card-play-fab" data-action="play" data-id="${{item.id}}" aria-label="Abrir ${{title}}">▶</button>
      </div>
      <div class="card-body">
        <h3 class="card-title">${{title}}</h3>
        <p class="card-subtitle">${{artist}}</p>
      </div>
      <div class="card-actions">
        <button type="button" class="icon-btn" data-action="favorite" data-id="${{item.id}}" aria-pressed="${{isFav ? 'true' : 'false'}}" title="Favoritar">${{isFav ? '♥' : '♡'}}</button>
        <button type="button" class="icon-btn" data-action="queue" data-id="${{item.id}}" title="Adicionar à lista">+ Lista</button>
      </div>
    </article>
  `;
}}
{player_fn}
export function renderModal(state = {{}}) {{
  if (!state || !state.activeModal) return '';
  const favCount = Array.isArray(state.favorites) ? state.favorites.length : 0;
  const qCount = Array.isArray(state.queue) ? state.queue.length : 0;
  const hCount = Array.isArray(state.history) ? state.history.length : 0;
  let title = 'Informações';
  let body = '';
  if (state.activeModal === 'profile') {{
    title = 'Perfil & Estatísticas';
    body = `<p>Favoritos salvos: <strong>${{favCount}}</strong> • Selecionados: <strong>${{qCount}}</strong> • Histórico: <strong>${{hCount}}</strong></p>`;
  }} else if (state.activeModal === 'settings') {{
    title = 'Configurações';
    body = `<p>Preferências salvas localmente em localStorage.</p>`;
  }} else if (state.activeModal === 'lyrics') {{
    title = 'Letra Sincronizada';
    body = `<pre class="lyrics-pre">${{String(state.modalContent || 'Selecione uma faixa para visualizar a letra.')}}</pre>`;
  }} else {{
    return '';
  }}
  return `
    <div class="app-modal-backdrop" data-modal="${{state.activeModal}}" role="dialog" aria-modal="true">
      <div class="app-modal">
        <div class="app-modal-head">
          <h2>${{title}}</h2>
          <button type="button" class="btn-primary" data-action="close-modal">Fechar</button>
        </div>
        <div class="app-modal-body">${{body}}</div>
      </div>
    </div>
  `;
}}
"""


def build_verified_pages_fallback(
    clean_entity: str,
    routes_graph: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Safety-net determinístico dinâmico para `src/pages.js` respeitando qualquer conjunto de rotas."""
    first_route_id = (routes_graph[0]["id"] if routes_graph else "home")
    return f"""import {{ APP_CONFIG, ROUTES, CATEGORIES, CATALOG, COLLECTIONS }} from './data.js';
import {{ getActiveCatalog, getFilteredCatalog, getItemById }} from './store.js';
import {{ renderItemCard }} from './components.js';

export function renderPage(state = {{}}) {{
  const query = String(state.searchQuery || '').trim();
  const filtered = getFilteredCatalog();

  if (query.length > 0) {{
    const cards = filtered.map((item) => renderItemCard(item, state)).join('');
    return `
      <section class="page-section">
        <h1>Resultados para "${{query}}"</h1>
        ${{cards ? `<div class="items-grid">${{cards}}</div>` : '<p class="empty-state">Nenhum item encontrado para essa busca no catálogo atual.</p>'}}
      </section>
    `;
  }}

  if (state.activeCollectionId) {{
    const col = (COLLECTIONS || []).find((c) => c.id === state.activeCollectionId);
    const cards = filtered.map((item) => renderItemCard(item, state)).join('');
    return `
      <section class="page-section">
        <button type="button" class="chip" data-action="clear-collection">← Voltar para todos</button>
        <h1>${{(col && col.title) || 'Coleção'}}</h1>
        <p class="section-sub">${{(col && col.subtitle) || 'Seleção curada da coleção.'}}</p>
        <div class="items-grid">${{cards}}</div>
      </section>
    `;
  }}

  const route = state.route || {json.dumps(first_route_id)};
  const routeObj = (ROUTES || []).find((r) => r.id === route) || (ROUTES || [])[0] || {{ id: route, label: route }};
  const chipsHtml = (CATEGORIES || ['Todos']).map((cat) => `
    <button type="button" class="chip ${{state.activeCategory === cat ? 'active' : ''}}" data-category="${{cat}}" aria-pressed="${{state.activeCategory === cat ? 'true' : 'false'}}">${{cat}}</button>
  `).join('');

  if (route === {json.dumps(first_route_id)}) {{
    const heroItem = getActiveCatalog()[0] || CATALOG[0] || {{ id: 'item_01', title: {json.dumps(clean_entity)}, artist: 'Destaque' }};
    const cards = filtered.map((item) => renderItemCard(item, state)).join('');
    const cols = (COLLECTIONS || []).map((col) => `
      <button type="button" class="collection-card" data-collection="${{col.id}}">
        <h3>${{col.title}}</h3>
        <p>${{col.subtitle || 'Seleção especial'}}</p>
      </button>
    `).join('');
    return `
      <section class="hero-banner">
        <div class="hero-copy">
          <span class="hero-eyebrow">${{(APP_CONFIG && APP_CONFIG.tagline) || routeObj.label}}</span>
          <h1>${{(APP_CONFIG && APP_CONFIG.name) || heroItem.title}}</h1>
          <p>${{heroItem.description || 'Painel operacional dinâmico orientado ao domínio.'}}</p>
          <button type="button" class="hero-cta" data-action="play" data-id="${{heroItem.id}}">Explorar destaque</button>
        </div>
      </section>
      <div class="chips-bar">${{chipsHtml}}</div>
      <section class="page-section">
        <h2>${{routeObj.label}}</h2>
        <div class="items-grid">${{cards}}</div>
      </section>
      <section class="page-section">
        <h2>Coleções</h2>
        <div class="collections-grid">${{cols}}</div>
      </section>
    `;
  }}

  if (route === 'library' || route === 'saved') {{
    const favItems = (state.favorites || []).map((id) => getItemById(id)).filter(Boolean);
    const cards = favItems.map((item) => renderItemCard(item, state)).join('');
    return `
      <section class="page-section">
        <h1>${{routeObj.label}}</h1>
        <p class="section-sub">Você possui ${{favItems.length}} favorito(s) salvo(s) e ${{(state.history || []).length}} itens no histórico recente.</p>
        ${{cards ? `<div class="items-grid">${{cards}}</div>` : '<p class="empty-state">Favorite itens clicando no ícone de coração para montar sua coleção.</p>'}}
      </section>
    `;
  }}

  if (route === 'queue') {{
    const qItems = (state.queue || []).map((id) => getItemById(id)).filter(Boolean);
    const listHtml = qItems.map((item, idx) => `
      <div class="queue-row">
        <span>0${{idx + 1}} • <strong>${{item.title}}</strong> — ${{item.artist || ''}}</span>
        <button type="button" class="icon-btn" data-action="remove-queue" data-id="${{item.id}}">Remover</button>
      </div>
    `).join('');
    return `
      <section class="page-section">
        <h1>${{routeObj.label}}</h1>
        <p class="section-sub">Gerencie os itens selecionados na lista ativa em tempo real.</p>
        ${{listHtml || '<p class="empty-state">Sua lista está vazia no momento. Clique em "+ Lista" em qualquer item.</p>'}}
      </section>
    `;
  }}

  const cards = filtered.map((item) => renderItemCard(item, state)).join('');
  return `
    <section class="page-section" data-view="${{routeObj.id}}">
      <h1>${{routeObj.label}}</h1>
      <p class="section-sub">${{routeObj.description || ('Visão dedicada para ' + routeObj.label + ' em ' + ((APP_CONFIG && APP_CONFIG.name) || {json.dumps(clean_entity)}))}}</p>
      <div class="chips-bar">${{chipsHtml}}</div>
      <div class="items-grid">${{cards}}</div>
    </section>
  `;
}}
"""


def check_forbidden_copy(staging_dir: Path) -> List[str]:
    """Garante ausência de copy genérica proibida e padding sintético."""
    hits: List[str] = []
    for rel in ("index.html", "src/data.js", "src/components.js", "src/pages.js", "src/main.js"):
        p = Path(staging_dir) / rel
        if p.exists():
            low = p.read_text(encoding="utf-8", errors="ignore").lower()
            for bad in FORBIDDEN_GENERIC_COPY:
                if bad in low:
                    hits.append(f"{rel}: contém termo proibido '{bad}'")
    return hits
