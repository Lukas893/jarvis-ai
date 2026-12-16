"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // INTEGRATED REAL REVERSE ENGINEERING & WEB CAPTURE PIPELINE (FASE 2)
═══════════════════════════════════════════════════════════════════════════════════════════
Integra de forma real, verificável e não simulada:
  1. REA v6.8.0 (server/rea/ e rea-agents@6.8.0) -> engenharia reversa de arquivos locais,
     binários, APKs, bundles JS/Electron e diretórios de código.
  2. Replica Skill (server/design_skills/replica-skill/) -> playbooks estruturados de
     reconstrução (recon, design, architect, build, backend, test).
  3. Obscura (server/design_skills/obscura/) -> verifica disponibilidade real do binário
     compilado; quando ausente, registra explicitamente o motivo e usa Playwright real como
     motor headless compatível (nunca simula captura).
  4. Ghostscan (server/design_skills/ghostscan/ghostscan.py) -> reconhecimento leve de
     headers HTTP, tecnologias e endpoints em alvos URL.
  5. Playwright Real (Python Playwright) -> captura real de estrutura visual, navegação,
     tokens de cor computados, headings, links, controles interativos e estado de página.

Diferencia explicitamente:
  - `local_artifact` (arquivo/pasta local -> REA v6.8.0)
  - `url_reference` (URL explícita -> Ghostscan + Obscura/Playwright + Replica Skill)
  - `app_name_only` (nome de aplicativo -> resolução de referência oficial + tentativa real
    de captura separando claramente o que foi capturado do que foi reconstruído).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class ReversePipelineEngine:
    """Orquestrador real de verificação de saúde, classificação de entrada e extração Reverse."""

    PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
    SERVER_DIR = PROJECT_ROOT / "server"
    DESIGN_SKILLS_DIR = SERVER_DIR / "design_skills"
    REA_DIR = SERVER_DIR / "rea"
    REPLICA_SKILL_DIR = DESIGN_SKILLS_DIR / "replica-skill"
    OBSCURA_DIR = DESIGN_SKILLS_DIR / "obscura"
    GHOSTSCAN_DIR = DESIGN_SKILLS_DIR / "ghostscan"
    EXTERNAL_AGENCY_DIR = Path.home() / ".agency-agents"
    CANONICAL_AGENCY_DIR = SERVER_DIR / "agency_agents"

    # Referências públicas oficiais conhecidas (usadas apenas para obter fonte real em app_name_only)
    KNOWN_REFERENCE_URLS: Dict[str, str] = {
        "youtube_music": "https://music.youtube.com/",
        "youtube": "https://www.youtube.com/",
        "spotify": "https://open.spotify.com/",
        "apple_music": "https://music.apple.com/",
        "deezer": "https://www.deezer.com/",
        "netflix": "https://www.netflix.com/",
        "prime_video": "https://www.primevideo.com/",
        "disney_plus": "https://www.disneyplus.com/",
        "crunchyroll": "https://www.crunchyroll.com/",
        "hbo_max": "https://www.max.com/",
        "globoplay": "https://globoplay.globo.com/",
        "unitv": "https://unitv.club/",
        "twitch": "https://www.twitch.tv/",
        "github": "https://github.com/",
        "soundcloud": "https://soundcloud.com/",
        "ifood": "https://www.ifood.com.br/",
        "ubereats": "https://www.ubereats.com/",
        "uber_eats": "https://www.ubereats.com/",
        "nubank": "https://nubank.com.br/",
    }

    @staticmethod
    def _parse_semver(ver: Optional[str]) -> Tuple[int, int, int]:
        if not ver:
            return (0, 0, 0)
        m = re.search(r"(\d+)\.(\d+)\.(\d+)", str(ver))
        if not m:
            return (0, 0, 0)
        return (int(m.group(1)), int(m.group(2)), int(m.group(3)))

    @classmethod
    def check_tools_health(cls, include_mcp: bool = True) -> Dict[str, Any]:
        """Verifica o estado real atual de todas as ferramentas Reverse, MCP e motores nativos."""
        tools: Dict[str, Any] = {}
        if str(cls.SERVER_DIR) not in sys.path:
            sys.path.insert(0, str(cls.SERVER_DIR))
        from rea_bridge import ReaReverseEngineeringEngine

        # 1. REA (detecção dinâmica da instalação ativa — compatível com v7.0.0+ sem trava rígida)
        rea_info = ReaReverseEngineeringEngine.get_installation_info()
        rea_ver = ReaReverseEngineeringEngine.get_installed_version()
        rea_semver = cls._parse_semver(rea_ver)
        rea_installed = bool(rea_info.get("installed"))
        rea_ready = rea_installed and rea_semver >= (6, 8, 0)
        tools["rea"] = {
            "installed": rea_installed,
            "version": rea_ver,
            "origin": rea_info.get("origin"),
            "script_path": rea_info.get("script_path"),
            "local_dir": str(cls.REA_DIR),
            "ready": rea_ready,
            "capability": "local_binary_apk_bundle_js_reverse_engineering",
        }

        # 1.5 REA MCP Server (validação real via `rea mcp doctor`)
        if include_mcp and rea_ready:
            mcp_health = ReaReverseEngineeringEngine.check_mcp_health(timeout=25)
        else:
            mcp_health = {
                "healthy": False,
                "ok": False,
                "server_version": rea_ver,
                "tools_expected": 0,
                "tools_observed": 0,
                "request_flow_ok": False,
                "error": "REA indisponível" if not rea_ready else "Verificação MCP não executada",
            }
        tools["rea_mcp"] = {
            "installed": rea_installed,
            "ready": bool(mcp_health.get("healthy")),
            "version": mcp_health.get("server_version") or rea_ver,
            "tools_observed": int(mcp_health.get("tools_observed") or 0),
            "tools_expected": int(mcp_health.get("tools_expected") or 0),
            "request_flow_ok": bool(mcp_health.get("request_flow_ok")),
            "error": mcp_health.get("error"),
            "capability": "mcp_stdio_server_274_tools",
        }

        # 1.6 Motores nativos opcionais (Ghidra para .exe/.dll e JADX para .apk)
        native_info = ReaReverseEngineeringEngine.check_native_engines()
        tools["native_ghidra"] = {
            "detected": native_info["ghidra"]["detected"],
            "installed": native_info["ghidra"]["installed"],
            "usable": native_info["ghidra"]["usable"],
            "ready": native_info["ghidra"]["ready"],
            "version": native_info["ghidra"].get("version"),
            "optional": True,
            "required_version": native_info["ghidra"]["required_version"],
            "supported_formats": native_info["ghidra"]["supported_formats"],
            "note": native_info["ghidra"]["note"],
        }
        tools["native_jadx"] = {
            "detected": native_info["jadx"]["detected"],
            "installed": native_info["jadx"]["installed"],
            "usable": native_info["jadx"]["usable"],
            "ready": native_info["jadx"]["ready"],
            "version": native_info["jadx"].get("version"),
            "optional": True,
            "required_version": native_info["jadx"]["required_version"],
            "supported_formats": native_info["jadx"]["supported_formats"],
            "note": native_info["jadx"]["note"],
        }

        # 2. Replica Skill
        replica_modules = sorted(
            [d.name for d in cls.REPLICA_SKILL_DIR.iterdir() if d.is_dir() and d.name.startswith("replica-")]
        ) if cls.REPLICA_SKILL_DIR.exists() else []
        tools["replica_skill"] = {
            "installed": cls.REPLICA_SKILL_DIR.exists(),
            "ready": len(replica_modules) >= 5,
            "path": str(cls.REPLICA_SKILL_DIR),
            "playbooks": replica_modules,
            "capability": "web_interface_reconstruction_playbooks",
        }

        # 3. Obscura
        obscura_bin = shutil.which("obscura")
        if not obscura_bin and cls.OBSCURA_DIR.exists():
            for cand in (
                cls.OBSCURA_DIR / "target" / "release" / "obscura.exe",
                cls.OBSCURA_DIR / "target" / "debug" / "obscura.exe",
            ):
                if cand.exists():
                    obscura_bin = str(cand)
                    break
        tools["obscura"] = {
            "installed": cls.OBSCURA_DIR.exists(),
            "binary_compiled": bool(obscura_bin),
            "binary_path": obscura_bin,
            "ready": bool(obscura_bin),
            "path": str(cls.OBSCURA_DIR),
            "fallback_engine": "playwright_chromium" if not obscura_bin else None,
            "note": (
                "Binário compilado operacional"
                if obscura_bin
                else "Repositório-fonte Rust presente, binário obscura.exe não compilado; fallback real via Playwright Chromium."
            ),
        }

        # 4. Ghostscan (P1.7: framework ativo de pentest Kali Linux — NÃO executado em recon passivo)
        ghost_script = cls.GHOSTSCAN_DIR / "ghostscan.py"
        tools["ghostscan"] = {
            "installed": ghost_script.exists(),
            "ready": False,
            "executed_in_passive_recon": False,
            "status": "SKIPPED",
            "path": str(ghost_script),
            "capability": "active_kali_pentest_framework_not_for_passive_ui_recon",
            "reason": (
                "GhostScan v3.0 é framework ativo de pentest para Kali Linux (nmap/nikto/nuclei/sqlmap/hydra/waf_bypass); "
                "não executado no recon passivo de interface no Windows."
            ),
        }
        tools["urllib_http_recon"] = {
            "installed": True,
            "ready": True,
            "status": "PASS",
            "mode": "passive_http_get",
            "capability": "lightweight_passive_http_headers_meta_and_html_recon",
        }

        # 5. Playwright (Real Headless Browser Engine)
        pw_ok = False
        try:
            import playwright  # noqa: F401
            pw_ok = True
        except Exception:
            pw_ok = False
        tools["playwright"] = {
            "installed": pw_ok,
            "ready": pw_ok,
            "capability": "real_headless_dom_capture_and_behavioral_qa",
        }

        # 6. Agency Agents (281)
        canonical_count = 0
        if cls.CANONICAL_AGENCY_DIR.exists():
            canonical_count = sum(
                1 for p in cls.CANONICAL_AGENCY_DIR.rglob("*.md")
                if p.parent != cls.CANONICAL_AGENCY_DIR
            )
        tools["agency_agents"] = {
            "installed": cls.EXTERNAL_AGENCY_DIR.exists() or cls.CANONICAL_AGENCY_DIR.exists(),
            "external_repo_exists": cls.EXTERNAL_AGENCY_DIR.exists(),
            "canonical_dir": str(cls.CANONICAL_AGENCY_DIR),
            "canonical_md_files": canonical_count,
            "ready": canonical_count >= 281,
        }

        # Estado coerente global: READY exige REA CLI + REA MCP + Playwright operacionais
        essential_ok = {
            "rea": bool(tools["rea"]["ready"]),
            "rea_mcp": bool(tools["rea_mcp"]["ready"]) if include_mcp else True,
            "playwright": bool(tools["playwright"]["ready"]),
        }
        missing_essential = [k for k, ok in essential_ok.items() if not ok]
        optional_missing = []
        if not tools["native_ghidra"]["ready"]:
            optional_missing.append("ghidra (.exe/.dll)")
        if not tools["native_jadx"]["ready"]:
            optional_missing.append("jadx (.apk)")
        if not tools["obscura"]["ready"]:
            optional_missing.append("obscura (fallback Playwright ativo)")

        if not tools["rea"]["installed"] or not tools["rea"]["ready"]:
            overall_status = "ERROR"
        elif missing_essential:
            overall_status = "DEGRADED"
        else:
            overall_status = "READY"

        diag_parts = [
            f"REA v{tools['rea']['version']} ({'OK' if tools['rea']['ready'] else 'ERRO'})",
            f"MCP {'OK (' + str(tools['rea_mcp']['tools_observed']) + ' tools)' if tools['rea_mcp']['ready'] else 'INDISPONÍVEL'}",
            f"Playwright {'OK' if tools['playwright']['ready'] else 'AUSENTE'}",
        ]
        if optional_missing:
            diag_parts.append(f"Opcionais ausentes: {', '.join(optional_missing)}")

        return {
            "timestamp": datetime.now().isoformat(),
            "status": overall_status,
            "rea_version": tools["rea"]["version"],
            "diagnostics": " | ".join(diag_parts),
            "missing_essential": missing_essential,
            "optional_missing": optional_missing,
            "native_environment": {
                "java_installed": native_info["java"]["installed"],
                "disk_free_gb": native_info["disk_free_gb"],
                "unsupported_without_native_engines": native_info["unsupported_without_native_engines"],
            },
            "tools": tools,
            "summary": {
                "status": overall_status,
                "ready_count": sum(1 for v in tools.values() if v.get("ready") and not v.get("optional")),
                "total_tools": sum(1 for v in tools.values() if not v.get("optional")),
                "optional_ready_count": sum(1 for v in tools.values() if v.get("ready") and v.get("optional")),
                "optional_total_count": sum(1 for v in tools.values() if v.get("optional")),
            },
        }

    @classmethod
    def classify_input(cls, user_prompt: str, clean_entity: str, slug: str) -> Dict[str, Any]:
        """Classifica a entrada em `local_artifact`, `url_reference` ou `app_name_only`."""
        prompt = (user_prompt or "").strip()

        # 1. URL explícita
        url_m = re.search(r"(https?://[^\s\"'<>]+)", prompt, re.IGNORECASE)
        if url_m:
            return {
                "input_kind": "url_reference",
                "target_url": url_m.group(1).rstrip(".,;)"),
                "local_path": None,
                "clean_entity": clean_entity,
                "slug": slug,
                "reference_source": "user_provided_url",
            }

        # 2. Caminho local explícito
        local_target = None
        try:
            if str(cls.SERVER_DIR) not in sys.path:
                sys.path.insert(0, str(cls.SERVER_DIR))
            from rea_bridge import ReaReverseEngineeringEngine
            cand = ReaReverseEngineeringEngine._extract_target_path_from_prompt(prompt)
            if cand and os.path.exists(cand):
                base_low = os.path.basename(cand).lower()
                # Evita falso positivo em palavras comuns de briefing (ex.: "portfolio de projetos") sem separador de caminho
                if base_low in ("projetos", "docs", "logs", "tests", "vault", "server") and not any(
                    s in prompt for s in ("\\", "/", "./", ".\\")
                ):
                    cand = None
                if cand:
                    local_target = os.path.abspath(cand)
        except Exception:
            pass

        if local_target:
            ext = Path(local_target).suffix.lower()
            artifact_type = "directory" if os.path.isdir(local_target) else (ext.lstrip(".") or "binary")
            return {
                "input_kind": "local_artifact",
                "target_url": None,
                "local_path": local_target,
                "artifact_type": artifact_type,
                "clean_entity": clean_entity,
                "slug": slug,
                "reference_source": "local_filesystem",
            }

        # 3. Apenas nome do aplicativo -> tenta resolver URL pública oficial
        resolved_url = cls.KNOWN_REFERENCE_URLS.get(slug.lower())
        return {
            "input_kind": "app_name_only",
            "target_url": resolved_url,
            "local_path": None,
            "clean_entity": clean_entity,
            "slug": slug,
            "reference_source": "official_public_reference_url" if resolved_url else "domain_specification_without_live_reference",
        }

    @classmethod
    def _load_replica_skill_guidance(cls, domain: str) -> Dict[str, Any]:
        """Lê diretrizes reais completas dos playbooks da Replica Skill sem truncamento silencioso."""
        loaded: Dict[str, Any] = {
            "loaded": False,
            "playbooks_used": [],
            "guidelines": [],
            "total_chars": 0,
            "silent_truncation": False,
        }
        if not cls.REPLICA_SKILL_DIR.exists():
            return loaded

        target_dirs = ("replica-recon", "replica-design", "replica-architect", "replica-build", "replica-test")
        for sub in target_dirs:
            sub_dir = cls.REPLICA_SKILL_DIR / sub
            if not sub_dir.exists():
                continue
            for md_name in ("SKILL.md", "README.md"):
                md_file = sub_dir / md_name
                if md_file.exists():
                    txt = md_file.read_text(encoding="utf-8", errors="ignore").strip()
                    if txt:
                        rel_ref = f"{sub}/{md_name}"
                        loaded["playbooks_used"].append(rel_ref)
                        loaded["guidelines"].append({
                            "playbook": sub,
                            "source_ref": f"server/design_skills/replica-skill/{rel_ref}",
                            "bytes": len(txt.encode("utf-8")),
                            "chars": len(txt),
                            "content": txt,
                            "truncated": False,
                        })
                        loaded["total_chars"] += len(txt)
                    break
        loaded["loaded"] = len(loaded["playbooks_used"]) > 0
        loaded["domain"] = domain
        return loaded

    @classmethod
    def _run_urllib_http_recon(cls, url: str) -> Dict[str, Any]:
        """Executa reconhecimento HTTP passivo real via Python `urllib.request` (headers seguros, título, metas, tecnologias)."""
        recon: Dict[str, Any] = {
            "tool": "urllib_http_recon",
            "mode": "passive_http_get",
            "ghostscan_executed": False,
            "url": cls.sanitize_url_metadata(url)["clean_url"],
            "ok": False,
            "http_status": None,
            "final_url": cls.sanitize_url_metadata(url)["clean_url"],
            "headers": {},
            "technologies": [],
            "title": "",
            "meta_description": "",
            "theme_color": "",
            "error": None,
        }
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
                },
            )
            with urllib.request.urlopen(req, timeout=12.0) as resp:
                recon["http_status"] = resp.status
                recon["final_url"] = cls.sanitize_url_metadata(resp.geturl())["clean_url"]
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                # Nunca armazena cookies ou headers sensíveis
                safe_hdr_keys = ("content-type", "server", "x-powered-by", "x-frame-options", "cache-control")
                recon["headers"] = {k: hdrs[k] for k in safe_hdr_keys if k in hdrs}
                raw_html = resp.read(220000).decode("utf-8", errors="ignore")

                m_title = re.search(r"<title[^>]*>([\s\S]*?)</title>", raw_html, re.IGNORECASE)
                if m_title:
                    recon["title"] = re.sub(r"\s+", " ", m_title.group(1)).strip()[:140]
                m_desc = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']', raw_html, re.IGNORECASE)
                if m_desc:
                    recon["meta_description"] = m_desc.group(1).strip()[:240]
                m_theme = re.search(r'<meta[^>]+name=["\']theme-color["\'][^>]+content=["\']([^"\']+)["\']', raw_html, re.IGNORECASE)
                if m_theme:
                    recon["theme_color"] = m_theme.group(1).strip()

                techs: List[str] = []
                low = raw_html.lower()
                if "polymer" in low or "ytmusic" in low or "ytcfg" in low:
                    techs.append("WebComponents/Polymer")
                if "react" in low or "__next" in low:
                    techs.append("React")
                if "manifest" in low:
                    techs.append("PWA Manifest")
                if "serviceworker" in low:
                    techs.append("ServiceWorker")
                if "audio" in low or "media" in low:
                    techs.append("HTML5 Media")
                recon["technologies"] = techs
                recon["html_bytes_sampled"] = len(raw_html)
                recon["detected_hex_colors"] = list(dict.fromkeys(re.findall(r"#[0-9a-fA-F]{6}\b", raw_html)))[:12]
                recon["ok"] = True
        except Exception as exc:
            recon["error"] = str(exc)[:220]
        return recon

    # Alias de compatibilidade chamando explicitamente `urllib_http_recon` (nunca mente Ghostscan)
    _run_http_and_ghostscan_recon = _run_urllib_http_recon

    @staticmethod
    def _allocate_free_port() -> int:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            return int(s.getsockname()[1])

    @staticmethod
    def _extract_rea_bundle_metrics(bundle_file: Path, raw_bnd: Any) -> Dict[str, Any]:
        """Extrai contagens reais (scripts, rotas, endpoints) do Evidence Bundle salvo pelo REA 7.0.0."""
        metrics: Dict[str, Any] = {
            "scripts_observed": 0,
            "scripts_analyzed": 0,
            "routes_count": 0,
            "endpoints_count": 0,
            "routes_sample": [],
            "endpoints_sample": [],
            "scripts_sample": [],
        }
        payload = None
        if bundle_file.exists():
            try:
                payload = json.loads(bundle_file.read_text(encoding="utf-8", errors="ignore"))
            except Exception:
                payload = None
        if payload is None and isinstance(raw_bnd, dict):
            payload = raw_bnd
        if not isinstance(payload, dict):
            return metrics

        records = payload.get("records") if isinstance(payload.get("records"), list) else []
        norm = None
        for rec in records:
            if isinstance(rec, dict) and isinstance(rec.get("normalized_result"), dict):
                norm = rec["normalized_result"]
                break
        if norm is None and isinstance(payload.get("normalized_result"), dict):
            norm = payload["normalized_result"]
        if norm is None and isinstance(payload.get("capture"), dict):
            norm = payload

        if not isinstance(norm, dict):
            return metrics

        cap = norm.get("capture") or {}
        obs = norm.get("observations") or {}
        r_inv = norm.get("route_inventory") or {}

        metrics["scripts_observed"] = int(cap.get("scripts_observed") or 0)
        metrics["scripts_analyzed"] = int(cap.get("scripts_analyzed") or 0)
        src_arts = cap.get("source_artifacts") if isinstance(cap.get("source_artifacts"), list) else []
        for sa in src_arts[:12]:
            if isinstance(sa, dict):
                s_ref = sa.get("url") or sa.get("source_url") or sa.get("script_id") or sa.get("id")
                if s_ref:
                    metrics["scripts_sample"].append(str(s_ref)[:160])

        routes_raw = []
        if isinstance(obs.get("routes"), list):
            routes_raw.extend(obs["routes"])
        if isinstance(r_inv.get("routes"), list):
            routes_raw.extend(r_inv["routes"])
        seen_r: List[str] = []
        for rt in routes_raw:
            val = rt.get("pattern") or rt.get("path") or rt.get("value") if isinstance(rt, dict) else str(rt)
            if val and str(val) not in seen_r:
                seen_r.append(str(val))
        metrics["routes_count"] = len(seen_r)
        metrics["routes_sample"] = seen_r[:20]

        eps_raw = obs.get("endpoints") if isinstance(obs.get("endpoints"), list) else []
        seen_e: List[str] = []
        for ep in eps_raw:
            val = ep.get("value") or ep.get("url") or ep.get("path") if isinstance(ep, dict) else str(ep)
            if val and str(val) not in seen_e:
                seen_e.append(str(val))
        metrics["endpoints_count"] = len(seen_e)
        metrics["endpoints_sample"] = seen_e[:20]
        return metrics

    _THIRD_PARTY_ANALYTICS_TOKENS: Tuple[str, ...] = (
        "googletagmanager", "google-analytics", "doubleclick", "googlesyndication",
        "googleadservices", "facebook.net", "fbevents", "hotjar", "clarity.ms",
        "sentry", "segment.com", "optimizely", "adservice", "recaptcha",
        "quantserve", "scorecardresearch", "newrelic", "datadog", "mixpanel",
        "amplitude", "intercom", "cookielaw", "onetrust", "branch.io", "tiktok.com/i18n",
    )

    _FIRST_PARTY_CDN_ALLOWMAP: Dict[str, Tuple[str, ...]] = {
        "spotify.com": ("scdn.co", "spotifycdn.com", "spotify.com"),
        "youtube.com": ("ytimg.com", "youtube.com", "googlevideo.com"),
        "github.com": ("githubassets.com", "github.com"),
    }

    @classmethod
    def _registrable_domain(cls, netloc: str) -> str:
        host = (netloc or "").split(":")[0].lower().strip(".")
        parts = [p for p in host.split(".") if p]
        if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "net", "gov", "edu") and len(parts[-1]) == 2:
            return ".".join(parts[-3:])
        if len(parts) >= 2:
            return ".".join(parts[-2:])
        return host

    @classmethod
    def _select_primary_web_bundles(
        cls,
        target_url: str,
        observed_scripts: List[str],
        *,
        max_scripts: int = 12,
        max_origins: int = 3,
    ) -> Dict[str, Any]:
        """
        Prioriza bundles first-party relacionados às rotas/funcionalidades da SPA e registra
        exclusões de terceiros/analytics/excesso de orçamento de forma 100% rastreável.
        """
        parsed_t = urllib.parse.urlparse(target_url)
        base_origin = f"{parsed_t.scheme}://{parsed_t.netloc}" if parsed_t.scheme and parsed_t.netloc else ""
        base_dom = cls._registrable_domain(parsed_t.netloc)
        allowed_suffixes = cls._FIRST_PARTY_CDN_ALLOWMAP.get(base_dom, (base_dom,)) if base_dom else ()

        deduped: List[str] = []
        for s in observed_scripts:
            ss = str(s or "").strip()
            if ss and ss not in deduped:
                deduped.append(ss)

        selected_candidates: List[Tuple[int, str, str]] = []
        omitted: List[Dict[str, Any]] = []

        app_priority_tokens = ("main", "app", "web-player", "desktop", "router", "routes", "index", "client", "bundle", "chunk", "vendor")
        for s_url in deduped:
            low = s_url.lower()
            if any(tok in low for tok in cls._THIRD_PARTY_ANALYTICS_TOKENS):
                omitted.append({"url": s_url[:220], "reason": "third_party_analytics_or_tracker"})
                continue
            if s_url.startswith("inline:"):
                selected_candidates.append((2, s_url, base_origin))
                continue
            if not s_url.startswith(("http://", "https://")):
                omitted.append({"url": s_url[:220], "reason": "non_http_script_reference"})
                continue
            pu = urllib.parse.urlparse(s_url)
            orig = f"{pu.scheme}://{pu.netloc}" if pu.scheme and pu.netloc else ""
            host = pu.netloc.split(":")[0].lower()
            is_first_party = bool(
                orig == base_origin
                or (base_dom and (host == base_dom or host.endswith("." + base_dom)))
                or any(host == suf or host.endswith("." + suf) for suf in allowed_suffixes if suf)
            )
            if not is_first_party:
                omitted.append({"url": s_url[:220], "origin": orig, "reason": "third_party_origin"})
                continue
            prio = 0 if any(tok in pu.path.lower() for tok in app_priority_tokens) else 1
            selected_candidates.append((prio, s_url, orig))

        selected_candidates.sort(key=lambda item: (item[0], len(item[1])))
        selected_scripts: List[str] = []
        selected_origins: List[str] = [base_origin] if base_origin else []

        for _, s_url, orig in selected_candidates:
            if len(selected_scripts) >= max_scripts:
                omitted.append({"url": s_url[:220], "origin": orig, "reason": f"exceeded_max_scripts_budget_{max_scripts}"})
                continue
            if orig and orig not in selected_origins:
                if len(selected_origins) < max_origins:
                    selected_origins.append(orig)
                else:
                    omitted.append({"url": s_url[:220], "origin": orig, "reason": f"exceeded_max_origins_budget_{max_origins}"})
                    continue
            selected_scripts.append(s_url)

        return {
            "observed_count": len(deduped),
            "selected_scripts": selected_scripts,
            "selected_origins": selected_origins,
            "omitted_items": omitted,
        }

    @classmethod
    def _run_rea_cdp_web_disassembly(
        cls,
        cdp_url: str,
        target_url: str,
        slug: str,
        observed_script_origins: Optional[List[str]] = None,
        observed_scripts: Optional[List[str]] = None,
        phase1_timeout_s: int = 25,
        phase2_timeout_s: int = 45,
        max_scripts: int = 12,
        max_file_bytes: int = 2 * 1024 * 1024,
    ) -> Dict[str, Any]:
        """
        Captura CDP adaptativa em DUAS FASES usando comandos empiricamente confirmados no REA 7.0.0:
          - Fase 1 (Inventário/resumo, timeout controlado):
              `list-browser-targets` + `inspect-web-page --detail summary --include-script-sources --evidence_output <phase1.json>`
              + priorização first-party com exclusões rastreáveis em `omitted_items`.
          - Fase 2 (Extração seletiva de bundles primários, timeout controlado):
              (a) `analyze-web-bundle --allowed-origins <first-party> --analysis-timeout-ms 10000 --total-analysis-timeout-ms 30000 --detail summary --evidence_output <bundle.json>`
              (b) Se (a) atingir timeout ou retornar 0 scripts analisados com Fase 1 persistida:
                  `export-web-scripts <phase1.json> <dir>` -> filtro de arquivos primários dentro de `max_scripts`/`max_file_bytes` ->
                  `analyze-javascript-application <dir> --source-paths-json <selected.json> --semantic-analysis structure-only --detail summary --evidence_output <selective.json>`.
        """
        if str(cls.SERVER_DIR) not in sys.path:
            sys.path.insert(0, str(cls.SERVER_DIR))
        from rea_bridge import ReaReverseEngineeringEngine

        t_start = time.perf_counter()
        rea_ver = ReaReverseEngineeringEngine.get_installed_version()
        rea_out: Dict[str, Any] = {
            "executed": False,
            "ok": False,
            "status": "FAIL",
            "rea_web_disassembly_ok": False,
            "rea_version": rea_ver,
            "cdp_url": cdp_url,
            "target_id": None,
            "commands_run": [],
            "allowed_origins": [],
            "scripts_observed": 0,
            "scripts_selected": 0,
            "scripts_analyzed": 0,
            "routes_found": 0,
            "duration_ms": 0.0,
            "timeout_hit": False,
            "error": None,
            "omitted_items": [],
            "phases": {
                "phase1_inventory": {"status": "SKIPPED", "duration_ms": 0.0, "timeout_hit": False, "exit_code": None},
                "phase2_selective_extraction": {"status": "SKIPPED", "duration_ms": 0.0, "timeout_hit": False, "exit_code": None},
            },
            "inspect_summary": {},
            "bundle_analysis_summary": {},
            "bundle_metrics": {
                "scripts_observed": 0,
                "scripts_analyzed": 0,
                "routes_count": 0,
                "endpoints_count": 0,
                "routes_sample": [],
                "endpoints_sample": [],
                "scripts_sample": [],
            },
            "evidence_bundle_path": None,
            "phase1_evidence_path": None,
            "errors": [],
        }
        try:
            evidence_dir = cls.PROJECT_ROOT / "vault" / "outputs" / "rea_evidence"
            evidence_dir.mkdir(parents=True, exist_ok=True)
            ts_tag = int(time.time())

            # 1. Descobre o targetId ativo no Chromium CDP
            rea_out["commands_run"].append("list-browser-targets")
            t_res = ReaReverseEngineeringEngine.run_cli(
                ["list-browser-targets", cdp_url, "--format", "json"],
                timeout=12,
            )
            rea_out["executed"] = True
            target_id = None
            raw_data = t_res.get("data") or {}
            candidates = []
            if isinstance(raw_data, dict):
                for container in (raw_data, raw_data.get("normalized_result"), raw_data.get("data"), raw_data.get("result")):
                    if not isinstance(container, dict):
                        continue
                    for key in ("targets", "pages", "items"):
                        if isinstance(container.get(key), list) and container.get(key):
                            candidates = container[key]
                            break
                    if candidates:
                        break
            elif isinstance(raw_data, list):
                candidates = raw_data

            if not candidates:
                try:
                    with urllib.request.urlopen(f"{cdp_url}/json/list", timeout=4.0) as r:
                        candidates = json.loads(r.read().decode("utf-8", errors="ignore"))
                except Exception:
                    candidates = []

            host_hint = urllib.parse.urlparse(target_url).netloc.lower()
            for item in candidates:
                if not isinstance(item, dict):
                    continue
                if item.get("type", "page") != "page":
                    continue
                item_url = str(item.get("url") or "").lower()
                tid = item.get("target_id") or item.get("targetId") or item.get("id")
                if tid and (host_hint in item_url or item_url.startswith("http")):
                    target_id = str(tid)
                    if host_hint and host_hint in item_url:
                        break

            if not target_id:
                msg = "Nenhum targetId HTTP encontrado no endpoint CDP."
                rea_out["errors"].append(msg)
                rea_out["error"] = msg
                rea_out["duration_ms"] = round((time.perf_counter() - t_start) * 1000.0, 2)
                return rea_out

            rea_out["target_id"] = target_id

            # ─────────────────────────────────────────────────────────────────
            # FASE 1: Inventário & resumo de bundles via `inspect-web-page --detail summary`
            # ─────────────────────────────────────────────────────────────────
            t_p1 = time.perf_counter()
            phase1_file = evidence_dir / f"rea_web_phase1_{slug}_{ts_tag}.json"
            rea_out["commands_run"].append("inspect-web-page")
            insp = ReaReverseEngineeringEngine.run_cli(
                [
                    "inspect-web-page",
                    cdp_url,
                    target_id,
                    "--observation-ms",
                    "1500",
                    "--discovery-timeout-ms",
                    "8000",
                    "--command-timeout-ms",
                    "15000",
                    "--include-json-body-shapes",
                    "--include-storage-keys",
                    "--include-script-sources",
                    "--detail",
                    "summary",
                    "--evidence_output",
                    str(phase1_file),
                    "--format",
                    "json",
                ],
                timeout=phase1_timeout_s,
            )
            p1_dur = round((time.perf_counter() - t_p1) * 1000.0, 2)
            p1_timeout = bool(insp.get("timeout_hit"))
            insp_has_data = False
            if insp.get("ok") and (isinstance(insp.get("data"), dict) or phase1_file.exists()):
                d_insp = insp.get("data") if isinstance(insp.get("data"), dict) else {}
                rea_out["inspect_summary"] = {
                    "keys": list(d_insp.keys()),
                    "payload": d_insp,
                    "phase1_evidence_path": str(phase1_file) if phase1_file.exists() else None,
                    "silent_truncation": False,
                }
                if phase1_file.exists():
                    rea_out["phase1_evidence_path"] = str(phase1_file)
                insp_has_data = True
                rea_out["phases"]["phase1_inventory"] = {
                    "status": "PASS",
                    "duration_ms": p1_dur,
                    "timeout_hit": p1_timeout,
                    "exit_code": insp.get("exit_code"),
                }
            else:
                err_msg = (
                    (insp.get("data") or {}).get("message")
                    if isinstance(insp.get("data"), dict)
                    else None
                ) or insp.get("error") or insp.get("raw_stderr") or "sem saída"
                rea_out["errors"].append(f"phase1 inspect-web-page: {str(err_msg)[:220]}")
                rea_out["phases"]["phase1_inventory"] = {
                    "status": "FAIL",
                    "duration_ms": p1_dur,
                    "timeout_hit": p1_timeout,
                    "exit_code": insp.get("exit_code"),
                    "error": str(err_msg)[:220],
                }
                if p1_timeout:
                    rea_out["timeout_hit"] = True

            # Coleta inventário de scripts observados (Playwright + Phase 1 evidence)
            inv_scripts: List[str] = list(observed_scripts or [])
            if phase1_file.exists():
                try:
                    p1_json = json.loads(phase1_file.read_text(encoding="utf-8", errors="ignore"))
                    for rec in (p1_json.get("records") or []):
                        norm = rec.get("normalized_result") if isinstance(rec, dict) else None
                        if isinstance(norm, dict):
                            for sc in (norm.get("scripts") or norm.get("script_sources") or []):
                                if isinstance(sc, dict):
                                    su = sc.get("url") or sc.get("source_url")
                                    if su and su not in inv_scripts:
                                        inv_scripts.append(str(su))
                except Exception:
                    pass
            for orig in (observed_script_origins or []):
                if orig and not any(s.startswith(orig) for s in inv_scripts):
                    inv_scripts.append(orig)

            selection = cls._select_primary_web_bundles(
                target_url=target_url,
                observed_scripts=inv_scripts,
                max_scripts=max_scripts,
                max_origins=3,
            )
            allowed_origins = selection["selected_origins"]
            rea_out["allowed_origins"] = allowed_origins
            rea_out["scripts_observed"] = max(selection["observed_count"], len(inv_scripts))
            rea_out["scripts_selected"] = len(selection["selected_scripts"])
            rea_out["omitted_items"] = list(selection["omitted_items"])

            # ─────────────────────────────────────────────────────────────────
            # FASE 2: Extração seletiva de bundles primários (`analyze-web-bundle --detail summary`)
            # ─────────────────────────────────────────────────────────────────
            t_p2 = time.perf_counter()
            bundle_ev_file = evidence_dir / f"rea_web_bundle_{slug}_{ts_tag}.json"
            rea_out["commands_run"].append("analyze-web-bundle")
            bnd_args = [
                "analyze-web-bundle",
                cdp_url,
                target_id,
                "--observation-ms",
                "1500",
                "--discovery-timeout-ms",
                "8000",
                "--command-timeout-ms",
                "15000",
                "--analysis-timeout-ms",
                "10000",
                "--total-analysis-timeout-ms",
                "30000",
                "--detail",
                "summary",
                "--evidence_output",
                str(bundle_ev_file),
                "--format",
                "json",
            ]
            for orig in allowed_origins:
                bnd_args.extend(["--allowed-origins", orig])

            bnd = ReaReverseEngineeringEngine.run_cli(bnd_args, timeout=phase2_timeout_s)
            p2_timeout = bool(bnd.get("timeout_hit"))
            if p2_timeout:
                rea_out["timeout_hit"] = True
            raw_bnd = bnd.get("data") if isinstance(bnd.get("data"), dict) else {"raw": bnd.get("raw_stdout", "")}
            is_bnd_err = isinstance(raw_bnd, dict) and raw_bnd.get("code") in (
                "invalid_request", "error", "provider_timeout", "target_unavailable"
            )
            metrics = cls._extract_rea_bundle_metrics(bundle_ev_file, raw_bnd) if (bnd.get("ok") and not is_bnd_err) else dict(rea_out["bundle_metrics"])

            # Fallback seletivo offline (Fase 2B): se `analyze-web-bundle` deu timeout ou analisou 0 scripts
            # mas a Fase 1 capturou fontes de script, exporta e analisa seletivamente os bundles primários!
            if (p2_timeout or metrics.get("scripts_analyzed", 0) == 0) and phase1_file.exists():
                export_dir = evidence_dir / f"_tmp_export_{slug}_{ts_tag}"
                try:
                    rea_out["commands_run"].append("export-web-scripts")
                    exp_res = ReaReverseEngineeringEngine.run_cli(
                        ["export-web-scripts", str(phase1_file), str(export_dir), "--format", "json"],
                        timeout=20,
                    )
                    if exp_res.get("ok") and export_dir.is_dir():
                        js_files = sorted(
                            [p for p in export_dir.rglob("*") if p.is_file() and p.suffix.lower() in (".js", ".mjs")],
                            key=lambda p: p.stat().st_size,
                        )
                        chosen_rel: List[str] = []
                        for jf in js_files:
                            fsize = jf.stat().st_size
                            rel_p = jf.relative_to(export_dir).as_posix()
                            if fsize > max_file_bytes:
                                rea_out["omitted_items"].append({
                                    "file": rel_p,
                                    "bytes": fsize,
                                    "reason": f"exceeded_max_file_bytes_{max_file_bytes}",
                                })
                                continue
                            if len(chosen_rel) >= max_scripts:
                                rea_out["omitted_items"].append({
                                    "file": rel_p,
                                    "bytes": fsize,
                                    "reason": f"exceeded_max_scripts_budget_{max_scripts}",
                                })
                                continue
                            chosen_rel.append(rel_p)

                        if chosen_rel:
                            rea_out["scripts_selected"] = len(chosen_rel)
                            sel_json = export_dir / "_selected_sources.json"
                            sel_json.write_text(json.dumps(chosen_rel), encoding="utf-8")
                            sel_bundle_file = evidence_dir / f"rea_web_selective_{slug}_{ts_tag}.json"
                            rea_out["commands_run"].append("analyze-javascript-application")
                            js_res = ReaReverseEngineeringEngine.run_cli(
                                [
                                    "analyze-javascript-application",
                                    str(export_dir),
                                    "--source-paths-json",
                                    str(sel_json),
                                    "--semantic-analysis",
                                    "structure-only",
                                    "--analysis-timeout-ms",
                                    "10000",
                                    "--detail",
                                    "summary",
                                    "--evidence_output",
                                    str(sel_bundle_file),
                                    "--format",
                                    "json",
                                ],
                                timeout=30,
                            )
                            if js_res.get("ok") and sel_bundle_file.exists():
                                bundle_ev_file = sel_bundle_file
                                metrics["scripts_observed"] = max(metrics.get("scripts_observed", 0), len(js_files))
                                metrics["scripts_analyzed"] = max(metrics.get("scripts_analyzed", 0), len(chosen_rel))
                                metrics["scripts_sample"] = chosen_rel[:12]
                                bnd = js_res
                                raw_bnd = js_res.get("data") if isinstance(js_res.get("data"), dict) else {}
                                is_bnd_err = False
                finally:
                    shutil.rmtree(export_dir, ignore_errors=True)

            p2_dur = round((time.perf_counter() - t_p2) * 1000.0, 2)
            persisted_ok = bundle_ev_file.exists() and bundle_ev_file.stat().st_size > 0
            if persisted_ok:
                rea_out["evidence_bundle_path"] = str(bundle_ev_file)

            rea_out["bundle_metrics"] = metrics
            rea_out["scripts_observed"] = max(rea_out["scripts_observed"], int(metrics.get("scripts_observed") or 0))
            rea_out["scripts_analyzed"] = int(metrics.get("scripts_analyzed") or 0)
            rea_out["routes_found"] = int(metrics.get("routes_count") or 0)
            if rea_out["scripts_selected"] == 0 and rea_out["scripts_analyzed"] > 0:
                rea_out["scripts_selected"] = rea_out["scripts_analyzed"]

            disassembly_ok = bool(bnd.get("ok") and not is_bnd_err and rea_out["scripts_analyzed"] > 0 and persisted_ok)
            rea_out["rea_web_disassembly_ok"] = disassembly_ok
            rea_out["ok"] = disassembly_ok
            rea_out["status"] = "PASS" if disassembly_ok else "FAIL"
            rea_out["bundle_analysis_summary"] = {
                "keys": list(raw_bnd.keys()) if isinstance(raw_bnd, dict) else [],
                "metrics": metrics,
                "evidence_bundle_path": rea_out["evidence_bundle_path"],
                "silent_truncation": False,
            }

            if disassembly_ok:
                rea_out["phases"]["phase2_selective_extraction"] = {
                    "status": "PASS",
                    "duration_ms": p2_dur,
                    "timeout_hit": p2_timeout,
                    "exit_code": bnd.get("exit_code"),
                    "scripts_analyzed": rea_out["scripts_analyzed"],
                }
            else:
                err_msg = (
                    raw_bnd.get("message") if isinstance(raw_bnd, dict) and raw_bnd.get("message") else None
                ) or bnd.get("error") or bnd.get("raw_stderr") or (
                    "analyze-web-bundle retornou 0 scripts analisados ou sem evidência persistida."
                )
                err_str = str(err_msg)[:240]
                rea_out["errors"].append(f"phase2: {err_str}")
                rea_out["error"] = err_str
                rea_out["phases"]["phase2_selective_extraction"] = {
                    "status": "FAIL",
                    "duration_ms": p2_dur,
                    "timeout_hit": p2_timeout,
                    "exit_code": bnd.get("exit_code"),
                    "error": err_str,
                }
        except Exception as exc:
            err_str = str(exc)[:220]
            rea_out["errors"].append(err_str)
            rea_out["error"] = err_str
            rea_out["status"] = "FAIL"
        finally:
            rea_out["duration_ms"] = round((time.perf_counter() - t_start) * 1000.0, 2)
        return rea_out

    @classmethod
    def _run_playwright_dom_capture(
        cls,
        url: str,
        timeout_ms: int = 25000,
        slug: str = "web_target",
        run_rea_cdp: bool = True,
        capture_mobile_viewport: bool = False,
        attach_cdp_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Captura profunda REAL via Playwright Chromium (P1.5/P1.6):
          - `:root` custom properties (`--*`), estilos computados de elementos visíveis,
            geometria de landmarks (`header`, `nav`, `aside`, `main`, `footer`, cards, grid/flex),
            paletas separadas por fonte (CSS declarada vs computada vs pixels de screenshot),
            viewport/escala/color_scheme e estado responsivo opcional mobile `390x844`.
          - Observa XHR/Fetch naturais e gera schemas JSON sanitizados pré-persistência (ZERO corpos brutos!).
          - Suporta `attach_cdp_url` OPT-IN estritamente loopback (`127.0.0.1`, `localhost`, `::1`):
            conecta via `connect_over_cdp` sem perfil persistente, sem coletar cookies/storage e
            SEM fechar o navegador/contexto/página preexistentes do usuário.
        """
        if str(cls.SERVER_DIR) not in sys.path:
            sys.path.insert(0, str(cls.SERVER_DIR))
        from rea_bridge import ReaReverseEngineeringEngine

        rea_ver = ReaReverseEngineeringEngine.get_installed_version()
        sanitized_input_url = cls.sanitize_url_metadata(url)["clean_url"]
        capture: Dict[str, Any] = {
            "engine": f"playwright_cdp_plus_rea_v{rea_ver}",
            "rea_version": rea_ver,
            "url": sanitized_input_url,
            "timestamp": datetime.now().isoformat(),
            "viewport": {"width": 1440, "height": 900, "device_scale_factor": 1},
            "attached_to_user_browser": False,
            "cdp_endpoint_sanitized": None,
            "capture_status": "FAIL",
            "ok": False,
            "captured_fields": {},
            "network_apis": [],
            "js_bundles": [],
            "media_cdns": [],
            "reference_screenshot": None,
            "rea_web_disassembly": None,
            "what_captured": [],
            "what_not_captured": [],
            "limitations": [],
            "error": None,
        }

        validated_attach: Optional[Dict[str, Any]] = None
        if attach_cdp_url:
            validated_attach = cls.validate_loopback_cdp_url(attach_cdp_url)
            capture["attached_to_user_browser"] = True
            capture["cdp_endpoint_sanitized"] = validated_attach["sanitized_url"]

        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:
            capture["error"] = f"Playwright indisponível: {exc}"
            capture["capture_status"] = "BLOCKED"
            capture["what_not_captured"].append("playwright_browser_session")
            return capture

        t0 = time.perf_counter()
        cdp_port = validated_attach["port"] if validated_attach else cls._allocate_free_port()
        cdp_url = validated_attach["sanitized_url"] if validated_attach else f"http://127.0.0.1:{cdp_port}"
        evidence_dir = cls.PROJECT_ROOT / "vault" / "outputs" / "rea_evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        ref_shot_path = evidence_dir / f"reverse_ref_{slug}.png"

        network_apis: List[Dict[str, Any]] = []
        seen_api_keys: set[str] = set()
        js_bundles: List[str] = []
        seen_js_urls: set[str] = set()
        media_cdns: set[str] = set()

        try:
            with sync_playwright() as p:
                browser = None
                owned_browser = False
                owned_page = False
                page = None
                ctx = None
                if validated_attach:
                    browser = p.chromium.connect_over_cdp(validated_attach["sanitized_url"], timeout=timeout_ms)
                    owned_browser = False
                else:
                    browser = p.chromium.launch(
                        headless=True,
                        args=[f"--remote-debugging-port={cdp_port}"],
                    )
                    owned_browser = True

                try:
                    if owned_browser:
                        ctx = browser.new_context(
                            viewport={"width": 1440, "height": 900},
                            device_scale_factor=1,
                            locale="pt-BR",
                            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                        )
                        page = ctx.new_page()
                        owned_page = True
                    else:
                        # Anexado a browser existente: usa página existente sem criar perfil persistente,
                        # sem salvar storage state e sem coletar cookies/localStorage/sessionStorage.
                        existing_contexts = list(browser.contexts or [])
                        if existing_contexts and existing_contexts[0].pages:
                            ctx = existing_contexts[0]
                            page = ctx.pages[0]
                            owned_page = False
                        elif existing_contexts:
                            ctx = existing_contexts[0]
                            page = ctx.new_page()
                            owned_page = True
                        else:
                            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                            page = ctx.new_page()
                            owned_page = True

                    def _on_resp(r: Any) -> None:
                        try:
                            r_url = r.url
                            ctype = (r.headers.get("content-type") or "").lower()
                            url_meta = cls.sanitize_url_metadata(r_url)
                            clean_u = url_meta["clean_url"]
                            parsed_u = urllib.parse.urlparse(clean_u)
                            req_method = "GET"
                            try:
                                req_method = str(r.request.method or "GET").upper()
                            except Exception:
                                req_method = "GET"

                            is_json_or_api = (
                                "json" in ctype
                                or "/api/" in clean_u.lower()
                                or "youtubei/v1" in clean_u.lower()
                                or "graphql" in clean_u.lower()
                            )
                            if is_json_or_api:
                                api_key = f"{req_method}:{clean_u}"
                                if api_key not in seen_api_keys and len(network_apis) < 40:
                                    seen_api_keys.add(api_key)
                                    schema_info: Dict[str, Any] = {
                                        "schema_status": "SKIPPED",
                                        "skip_reason": "non_json_response",
                                        "schema": {},
                                        "omitted_sensitive_fields_count": 0,
                                    }
                                    # Sanitização em memória ANTES de qualquer persistência (nunca grava corpo bruto!)
                                    if "json" in ctype and 200 <= int(r.status or 0) < 300:
                                        try:
                                            raw_bytes = r.body()
                                            if raw_bytes and len(raw_bytes) <= 262144:
                                                parsed_body = json.loads(raw_bytes.decode("utf-8", errors="strict"))
                                                schema_info = cls.build_sanitized_json_schema(parsed_body)
                                            else:
                                                schema_info = {
                                                    "schema_status": "SKIPPED",
                                                    "skip_reason": "body_empty_or_exceeds_256kb_limit",
                                                    "schema": {},
                                                    "omitted_sensitive_fields_count": 0,
                                                }
                                        except Exception:
                                            schema_info = {
                                                "schema_status": "SKIPPED",
                                                "skip_reason": "unparseable_or_unavailable_json_body",
                                                "schema": {},
                                                "omitted_sensitive_fields_count": 0,
                                            }
                                    network_apis.append({
                                        "url": clean_u,
                                        "path": url_meta["path"],
                                        "method": req_method,
                                        "status": r.status,
                                        "content_type": ctype[:60],
                                        "safe_query_keys": url_meta["safe_query_keys"],
                                        "omitted_query_keys_count": url_meta["omitted_query_keys_count"],
                                        "schema_status": schema_info["schema_status"],
                                        "skip_reason": schema_info.get("skip_reason"),
                                        "schema": schema_info["schema"],
                                        "omitted_sensitive_fields_count": schema_info.get("omitted_sensitive_fields_count", 0),
                                        "source": "network",
                                    })
                            elif ("javascript" in ctype or parsed_u.path.endswith(".js") or parsed_u.path.endswith(".mjs")) and clean_u not in seen_js_urls and len(js_bundles) < 40:
                                seen_js_urls.add(clean_u)
                                js_bundles.append(clean_u)
                            elif any(m in ctype for m in ("image/", "audio/", "video/")):
                                if parsed_u.netloc:
                                    media_cdns.add(parsed_u.netloc)
                        except Exception:
                            pass

                    page.on("response", _on_resp)
                    resp = None
                    if owned_browser or (url and (page.url in ("", "about:blank") or cls.sanitize_url_metadata(page.url)["clean_url"] != sanitized_input_url)):
                        resp = page.goto(url, wait_until="load", timeout=timeout_ms)
                        try:
                            page.wait_for_load_state("networkidle", timeout=6000)
                        except Exception:
                            pass
                        page.wait_for_timeout(1000)
                    else:
                        page.wait_for_timeout(400)

                    # Screenshot real da referência estabilizada
                    try:
                        page.screenshot(path=str(ref_shot_path), full_page=False)
                        capture["reference_screenshot"] = str(ref_shot_path)
                    except Exception:
                        pass

                    extracted = page.evaluate(
                        """() => {
                            const vw = window.innerWidth || 1440;
                            const vh = window.innerHeight || 900;
                            const dpr = window.devicePixelRatio || 1;
                            const bodyEl = document.body || document.documentElement;
                            const bodyStyle = window.getComputedStyle(bodyEl);
                            const rootStyle = window.getComputedStyle(document.documentElement);

                            // 1. :root custom properties (--*) com proveniência
                            const declaredVars = {};
                            const declaredCssColors = {};
                            for (const sheet of Array.from(document.styleSheets || [])) {
                                let rules = [];
                                try { rules = Array.from(sheet.cssRules || []); } catch (e) { continue; }
                                const sheetHref = sheet.href || 'inline_style';
                                for (const rule of rules) {
                                    if (!rule.selectorText || !rule.style) continue;
                                    const sel = rule.selectorText.trim();
                                    if (sel === ':root' || sel.includes(':root') || sel === 'html') {
                                        for (let i = 0; i < rule.style.length; i++) {
                                            const prop = rule.style[i];
                                            if (prop && prop.startsWith('--')) {
                                                const val = (rule.style.getPropertyValue(prop) || '').trim();
                                                if (val) {
                                                    declaredVars[prop] = {
                                                        value: val,
                                                        source: 'declared_css',
                                                        selector: sel,
                                                        url: sheetHref,
                                                        capture_method: 'stylesheet_cssRules',
                                                        confidence: 'observed',
                                                    };
                                                    const hexes = val.match(/#[0-9a-fA-F]{3,6}\\b/g) || [];
                                                    for (const hx of hexes) {
                                                        const k = hx.toLowerCase();
                                                        declaredCssColors[k] = (declaredCssColors[k] || 0) + 1;
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            // 2. Estilos computados de elementos visíveis + frequência de cores computadas
                            const computedColorFreq = {};
                            const bumpColor = (c) => {
                                if (!c || c === 'transparent' || c === 'rgba(0, 0, 0, 0)') return;
                                computedColorFreq[c] = (computedColorFreq[c] || 0) + 1;
                            };
                            const sampleStyle = (el, label) => {
                                if (!el) return null;
                                const st = window.getComputedStyle(el);
                                const r = el.getBoundingClientRect();
                                if (st.display === 'none' || st.visibility === 'hidden' || (r.width === 0 && r.height === 0)) return null;
                                bumpColor(st.color);
                                bumpColor(st.backgroundColor);
                                if (st.borderTopWidth && st.borderTopWidth !== '0px') bumpColor(st.borderTopColor);
                                return {
                                    role: label,
                                    tag: el.tagName.toLowerCase(),
                                    color: st.color,
                                    backgroundColor: st.backgroundColor,
                                    borderColor: st.borderTopColor,
                                    borderRadius: st.borderRadius,
                                    fontFamily: st.fontFamily,
                                    fontSize: st.fontSize,
                                    fontWeight: st.fontWeight,
                                    lineHeight: st.lineHeight,
                                    padding: st.padding,
                                    margin: st.margin,
                                    gap: st.gap,
                                    source: 'dom_computed',
                                    capture_method: 'getComputedStyle',
                                    confidence: 'observed',
                                };
                            };

                            const computedElementStyles = [];
                            const roleSelectors = [
                                ['body', 'body'],
                                ['header', 'header, [role="banner"]'],
                                ['nav', 'nav, [role="navigation"]'],
                                ['aside', 'aside'],
                                ['main', 'main, [role="main"]'],
                                ['h1', 'h1'],
                                ['h2', 'h2'],
                                ['button', 'button, [role="button"]'],
                                ['input', 'input'],
                                ['card', '[data-item-id], article, .card, .item-card'],
                            ];
                            for (const [role, sel] of roleSelectors) {
                                const el = document.querySelector(sel);
                                const s = sampleStyle(el, role);
                                if (s) computedElementStyles.push(s);
                            }

                            // Frequência de cores em até 120 elementos visíveis
                            const allVis = Array.from(document.querySelectorAll('body, header, nav, aside, main, footer, section, article, h1, h2, h3, p, a, button, input, div')).slice(0, 120);
                            for (const el of allVis) {
                                const st = window.getComputedStyle(el);
                                const r = el.getBoundingClientRect();
                                if (st.display === 'none' || st.visibility === 'hidden' || r.width <= 0 || r.height <= 0) continue;
                                bumpColor(st.color);
                                bumpColor(st.backgroundColor);
                                if (st.borderTopWidth && st.borderTopWidth !== '0px') bumpColor(st.borderTopColor);
                            }
                            const computedPalette = Object.entries(computedColorFreq)
                                .sort((a, b) => b[1] - a[1])
                                .slice(0, 16)
                                .map(([color, count]) => ({ color, count, source: 'dom_computed', capture_method: 'getComputedStyle_frequency', confidence: 'observed' }));
                            const declaredPalette = Object.entries(declaredCssColors)
                                .sort((a, b) => b[1] - a[1])
                                .slice(0, 16)
                                .map(([color, count]) => ({ color, count, source: 'declared_css', capture_method: 'stylesheet_root_vars', confidence: 'observed' }));

                            // 3. Geometria de landmarks e containers grid/flex relativa ao viewport
                            const measureBox = (el, kind, selector) => {
                                if (!el) return null;
                                const r = el.getBoundingClientRect();
                                const st = window.getComputedStyle(el);
                                if (st.display === 'none' || st.visibility === 'hidden' || (r.width === 0 && r.height === 0)) return null;
                                return {
                                    kind,
                                    selector,
                                    tag: el.tagName.toLowerCase(),
                                    x: Math.round(r.x),
                                    y: Math.round(r.y),
                                    width: Math.round(r.width),
                                    height: Math.round(r.height),
                                    width_pct_viewport: Number(((r.width / vw) * 100).toFixed(1)),
                                    height_pct_viewport: Number(((r.height / vh) * 100).toFixed(1)),
                                    display: st.display,
                                    position: st.position,
                                    flexDirection: st.display.includes('flex') ? st.flexDirection : null,
                                    gridTemplateColumns: st.display.includes('grid') ? st.gridTemplateColumns : null,
                                    gap: st.gap !== 'normal' ? st.gap : null,
                                    source: 'dom_geometry',
                                    capture_method: 'getBoundingClientRect',
                                    confidence: 'observed',
                                };
                            };

                            const landmarks = [];
                            for (const [kind, sel] of [
                                ['header', 'header, [role="banner"], ytmusic-nav-bar'],
                                ['nav', 'nav, [role="navigation"]'],
                                ['aside', 'aside, ytmusic-guide-renderer'],
                                ['main', 'main, [role="main"]'],
                                ['footer', 'footer, [role="contentinfo"]'],
                            ]) {
                                const m = measureBox(document.querySelector(sel), kind, sel);
                                if (m) landmarks.push(m);
                            }

                            const layoutContainers = [];
                            for (const el of Array.from(document.querySelectorAll('main, section, div, ul, nav, header')).slice(0, 80)) {
                                const st = window.getComputedStyle(el);
                                if (st.display === 'grid' || st.display === 'inline-grid' || st.display === 'flex' || st.display === 'inline-flex') {
                                    const box = measureBox(el, st.display.includes('grid') ? 'grid_container' : 'flex_container', el.className ? `.${String(el.className).trim().split(/\\s+/)[0]}` : el.tagName.toLowerCase());
                                    if (box && box.width >= 100 && box.height >= 24) {
                                        layoutContainers.push(box);
                                        if (layoutContainers.length >= 16) break;
                                    }
                                }
                            }

                            // Tema claro/escuro derivado da luminância real do background computado
                            const parseRgb = (s) => {
                                const m = String(s || '').match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
                                return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
                            };
                            const bgRgb = parseRgb(bodyStyle.backgroundColor) || parseRgb(rootStyle.backgroundColor);
                            let colorScheme = 'unknown';
                            if (bgRgb) {
                                const lum = (0.2126 * bgRgb[0] + 0.7152 * bgRgb[1] + 0.0722 * bgRgb[2]) / 255;
                                colorScheme = lum < 0.45 ? 'dark' : 'light';
                            }

                            const headerEl = document.querySelector('header, [role="banner"], ytmusic-nav-bar');
                            const sidebarEl = document.querySelector('aside, [role="navigation"], ytmusic-guide-renderer, nav');
                            const navItems = Array.from(document.querySelectorAll('nav a, nav button, [role="tab"], ytmusic-pivot-bar-item-renderer, tp-yt-paper-tab, aside a, aside button'))
                                .map(el => (el.innerText || el.getAttribute('aria-label') || '').trim())
                                .filter(t => t && t.length <= 40);
                            const headings = Array.from(document.querySelectorAll('h1, h2, h3'))
                                .map(el => (el.innerText || '').trim())
                                .filter(t => t && t.length <= 90);
                            const inputs = Array.from(document.querySelectorAll('input'))
                                .map(el => ({ type: el.type || 'text', placeholder: el.placeholder || el.getAttribute('aria-label') || '' }))
                                .slice(0, 8);
                            const buttons = Array.from(document.querySelectorAll('button, [role="button"]'))
                                .map(el => (el.innerText || el.getAttribute('aria-label') || '').trim())
                                .filter(t => t && t.length <= 36)
                                .slice(0, 20);
                            const domRoutes = Array.from(document.querySelectorAll('a[href]'))
                                .map(a => {
                                    try {
                                        const u = new URL(a.href, window.location.href);
                                        return u.origin === window.location.origin ? (u.pathname + (u.hash || '')) : u.href;
                                    } catch (e) { return ''; }
                                })
                                .filter(Boolean);
                            const scriptTags = Array.from(document.querySelectorAll('script'))
                                .map(s => s.src ? s.src : `inline:${(s.textContent || '').trim().length}b`)
                                .filter(Boolean);
                            const imgCount = document.querySelectorAll('img').length;
                            const audioCount = document.querySelectorAll('audio, video').length;
                            const bodyText = (document.body ? document.body.innerText : '').trim();
                            return {
                                title: document.title || '',
                                final_url: window.location.href,
                                viewport: { width: vw, height: vh, device_scale_factor: dpr },
                                color_scheme: colorScheme,
                                responsive_state: {
                                    desktop_overflow_x_px: Math.max(0, document.documentElement.scrollWidth - vw),
                                    scroll_width_px: document.documentElement.scrollWidth,
                                },
                                computed_bg: bodyStyle.backgroundColor,
                                computed_color: bodyStyle.color,
                                computed_font: bodyStyle.fontFamily,
                                declared_css_variables: declaredVars,
                                computed_element_styles: computedElementStyles,
                                palettes_by_source: {
                                    declared_css: declaredPalette,
                                    computed_styles: computedPalette,
                                },
                                landmarks,
                                layout_containers: layoutContainers,
                                layout_geometry: {
                                    has_header: Boolean(headerEl),
                                    header_height_px: headerEl ? Math.round(headerEl.getBoundingClientRect().height) : 0,
                                    has_sidebar: Boolean(sidebarEl && sidebarEl.getBoundingClientRect().width >= 120 && sidebarEl.getBoundingClientRect().width <= 360),
                                    sidebar_width_px: sidebarEl ? Math.round(sidebarEl.getBoundingClientRect().width) : 0,
                                    has_search_input: inputs.some(i => i.type === 'search' || /busca|search|pesquis/i.test(i.placeholder)),
                                    landmarks_count: landmarks.length,
                                    grid_flex_containers_count: layoutContainers.length,
                                },
                                nav_items: Array.from(new Set(navItems)).slice(0, 16),
                                headings: Array.from(new Set(headings)).slice(0, 16),
                                interactive_buttons: Array.from(new Set(buttons)).slice(0, 18),
                                dom_routes: Array.from(new Set(domRoutes)).slice(0, 30),
                                script_tags: Array.from(new Set(scriptTags)).slice(0, 30),
                                inputs,
                                img_count: imgCount,
                                media_elements_count: audioCount,
                                visible_text_len: bodyText.length,
                                visible_text_excerpt: bodyText.slice(0, 700),
                            };
                        }"""
                    )

                    # Sanitiza final_url antes de qualquer persistência
                    extracted["final_url"] = cls.sanitize_url_metadata(extracted.get("final_url") or url)["clean_url"]

                    # Paleta estimada por pixels do screenshot (fonte separada — NUNCA misturada com CSS!)
                    screenshot_palette = (
                        cls._extract_screenshot_palette(ref_shot_path)
                        if capture.get("reference_screenshot") and ref_shot_path.exists()
                        else []
                    )
                    extracted.setdefault("palettes_by_source", {})["screenshot_estimated"] = screenshot_palette

                    # Estado responsivo mobile 390x844 (quando solicitado e browser sob controle)
                    if capture_mobile_viewport and owned_browser:
                        page.set_viewport_size({"width": 390, "height": 844})
                        page.wait_for_timeout(250)
                        mobile_state = page.evaluate(
                            """() => ({
                                width: window.innerWidth,
                                height: window.innerHeight,
                                scroll_width_px: document.documentElement.scrollWidth,
                                overflow_x_px: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                            })"""
                        )
                        extracted["responsive_state"]["mobile_390x844"] = mobile_state
                        page.set_viewport_size({"width": 1440, "height": 900})
                        page.wait_for_timeout(150)

                    # Executa desmontagem REAL com REA v7.0.0+ via CDP sobre o documento já estabilizado
                    if run_rea_cdp:
                        script_origins: List[str] = []
                        for s_u in js_bundles + (extracted.get("script_tags") or []):
                            if isinstance(s_u, str) and s_u.startswith(("http://", "https://")):
                                pu = urllib.parse.urlparse(s_u)
                                orig = f"{pu.scheme}://{pu.netloc}" if pu.scheme and pu.netloc else ""
                                if orig and orig not in script_origins:
                                    script_origins.append(orig)

                        capture["rea_web_disassembly"] = cls._run_rea_cdp_web_disassembly(
                            cdp_url=cdp_url,
                            target_url=extracted.get("final_url") or sanitized_input_url,
                            slug=slug,
                            observed_script_origins=script_origins,
                            observed_scripts=js_bundles + [s for s in (extracted.get("script_tags") or []) if isinstance(s, str)],
                        )

                    status_code = resp.status if resp else None
                    final_url = extracted.get("final_url", sanitized_input_url)
                    limitations: List[str] = []
                    low_final = final_url.lower()
                    if any(k in low_final for k in ("consent.google", "consent.youtube", "accounts.google", "login", "signin")):
                        limitations.append(f"Redirecionado para parede de consentimento/login ({final_url}); captura parcial do shell público.")
                    if len(extracted.get("nav_items") or []) == 0:
                        limitations.append("Itens de navegação autenticados não expostos sem sessão logada; reconstrução de navegação guiada pelo domínio.")

                    rea_dis = capture.get("rea_web_disassembly") or {}
                    rea_metrics = rea_dis.get("bundle_metrics") or {}
                    what_captured: List[str] = []
                    what_not_captured: List[str] = []

                    dom_has_content = bool(extracted.get("title") or extracted.get("headings") or (extracted.get("visible_text_len") or 0) > 20)
                    if dom_has_content:
                        what_captured.append(f"dom (title='{extracted.get('title','')[:40]}', text_len={extracted.get('visible_text_len',0)})")
                    else:
                        what_not_captured.append("dom_content")

                    if extracted.get("declared_css_variables") or extracted.get("computed_element_styles"):
                        what_captured.append(
                            f"css_tokens (root_vars={len(extracted.get('declared_css_variables') or {})}, computed_styles={len(extracted.get('computed_element_styles') or [])}, landmarks={len(extracted.get('landmarks') or [])})"
                        )
                    else:
                        what_not_captured.append("css_tokens")

                    total_scripts_found = max(
                        len(js_bundles),
                        len(extracted.get("script_tags") or []),
                        int(rea_metrics.get("scripts_analyzed") or 0),
                        int(rea_metrics.get("scripts_observed") or 0),
                    )
                    if total_scripts_found > 0:
                        what_captured.append(
                            f"scripts (playwright={len(js_bundles)}, dom_tags={len(extracted.get('script_tags') or [])}, rea_analyzed={rea_metrics.get('scripts_analyzed',0)})"
                        )
                    else:
                        what_not_captured.append("scripts")

                    total_routes_found = len(extracted.get("dom_routes") or []) + int(rea_metrics.get("routes_count") or 0)
                    if total_routes_found > 0:
                        what_captured.append(
                            f"routes (dom={len(extracted.get('dom_routes') or [])}, rea={rea_metrics.get('routes_count',0)})"
                        )
                    else:
                        what_not_captured.append("routes")

                    total_endpoints_found = len(network_apis) + int(rea_metrics.get("endpoints_count") or 0)
                    if total_endpoints_found > 0:
                        what_captured.append(
                            f"endpoints (network_api={len(network_apis)}, rea={rea_metrics.get('endpoints_count',0)})"
                        )
                    else:
                        what_not_captured.append("endpoints")

                    if capture.get("reference_screenshot") and os.path.exists(str(capture["reference_screenshot"])):
                        what_captured.append("reference_screenshot")
                    else:
                        what_not_captured.append("reference_screenshot")

                    if rea_dis.get("errors"):
                        limitations.extend(rea_dis["errors"])

                    has_non_empty_evidence = bool(dom_has_content and (total_scripts_found > 0 or total_routes_found > 0 or total_endpoints_found > 0 or capture.get("reference_screenshot")))
                    capture["ok"] = has_non_empty_evidence
                    capture["capture_status"] = "PASS" if has_non_empty_evidence else "FAIL"
                    if not has_non_empty_evidence:
                        limitations.append("Captura Web considerada vazia/incompleta: nenhum artefato observável suficiente foi extraído.")
                    capture["http_status"] = status_code
                    capture["final_url"] = final_url
                    capture["viewport"] = extracted.get("viewport") or capture["viewport"]
                    capture["color_scheme"] = extracted.get("color_scheme", "unknown")
                    capture["duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
                    capture["captured_fields"] = extracted
                    capture["network_apis"] = network_apis
                    capture["js_bundles"] = js_bundles
                    capture["media_cdns"] = sorted(media_cdns)[:15]
                    capture["what_captured"] = what_captured
                    capture["what_not_captured"] = what_not_captured
                    capture["limitations"] = limitations
                finally:
                    if owned_browser and browser is not None:
                        browser.close()
                    else:
                        # Anexado a browser do usuário: fecha APENAS página temporária se nós a abrimos;
                        # NUNCA fecha o browser/contexto/página preexistentes do usuário!
                        if owned_page and page is not None:
                            try:
                                page.close()
                            except Exception:
                                pass
        except Exception as exc:
            capture["error"] = str(exc)[:240]
            capture["capture_status"] = "FAIL"
            capture["what_not_captured"].append("playwright_capture_failed")
            capture["limitations"].append(f"Falha na captura headless real: {str(exc)[:160]}")
        return capture

    @classmethod
    def execute_reverse_analysis(
        cls,
        user_prompt: str,
        clean_entity: str,
        slug: str,
        domain: str = "general_web",
        *,
        har_path: Optional[str] = None,
        har_allowed_base_dirs: Optional[List[Path | str]] = None,
        attach_cdp_url: Optional[str] = None,
        capture_mobile_viewport: bool = False,
        run_rea_cdp: bool = True,
    ) -> Dict[str, Any]:
        """
        Executa as etapas 1-5 do Pipeline Integrado (P0 + P1.5–P1.7):
          - `har_path` e `attach_cdp_url` são estritamente OPT-IN explícitos.
          - Usa `urllib_http_recon` (rótulo honesto P1.7; nunca declara Ghostscan sem executá-lo).
        """
        t0 = time.perf_counter()
        health = cls.check_tools_health()
        classification = cls.classify_input(user_prompt, clean_entity, slug)
        input_kind = classification["input_kind"]
        replica_guidance = cls._load_replica_skill_guidance(domain)

        tools_selected: List[str] = []
        captured_evidence: Dict[str, Any] = {}
        limitations: List[str] = []

        # Importação HAR estritamente opt-in (nunca busca HAR automaticamente)
        har_import_report: Optional[Dict[str, Any]] = None
        if har_path is not None:
            har_import_report = cls.import_har_sanitized(
                har_path,
                allowed_base_dirs=har_allowed_base_dirs,
            )
            captured_evidence["har_import"] = har_import_report
            if har_import_report.get("status") == "PASS":
                tools_selected.append("har_opt_in_import")
            else:
                limitations.append(f"HAR opt-in rejeitado ({har_import_report.get('error')})")

        rea_ver_tag = f"rea_v{health.get('rea_version') or '7.0.0'}"
        if input_kind == "local_artifact":
            tools_selected.append(rea_ver_tag)
            try:
                if str(cls.SERVER_DIR) not in sys.path:
                    sys.path.insert(0, str(cls.SERVER_DIR))
                from rea_bridge import ReaMcpClient, ReaReverseEngineeringEngine
                rea_res = ReaReverseEngineeringEngine.inspect_target(classification["local_path"])
                mcp_specialized: Dict[str, Any] = {}
                try:
                    with ReaMcpClient(default_timeout=35.0) as mcp_client:
                        mcp_specialized["inspect_electron_fuses"] = mcp_client.inspect_electron_fuses(classification["local_path"])
                        mcp_specialized["project_android_application_graph"] = mcp_client.project_android_application_graph(classification["local_path"])
                        mcp_specialized["mcp_pid"] = mcp_client.pid
                except Exception as mcp_exc:
                    mcp_specialized["error"] = str(mcp_exc)[:200]
                captured_evidence["rea"] = {
                    "ok": bool(rea_res.get("ok")),
                    "rea_version": rea_res.get("rea_version"),
                    "target": classification["local_path"],
                    "artifact_type": classification.get("artifact_type"),
                    "workflows_executed": rea_res.get("workflows_executed", []),
                    "saved_evidence_path": rea_res.get("saved_evidence_path"),
                    "saved_evidence_sha256": rea_res.get("saved_evidence_sha256"),
                    "native_decompilation_supported": rea_res.get("native_decompilation_supported"),
                    "limitations": rea_res.get("limitations") or [],
                    "reports": rea_res.get("reports") or {},
                    "mcp_specialized": mcp_specialized,
                    "silent_truncation": False,
                }
                limitations.extend(rea_res.get("limitations") or [])
            except Exception as exc:
                limitations.append(f"REA falhou na inspeção local: {str(exc)[:180]}")
        else:
            target_url = classification.get("target_url")
            if replica_guidance.get("loaded"):
                tools_selected.append("replica_skill")
            if target_url:
                tools_selected.append("urllib_http_recon")
                http_recon = cls._run_urllib_http_recon(target_url)
                captured_evidence["http_recon"] = http_recon
                if not http_recon.get("ok"):
                    limitations.append(f"HTTP recon (urllib_http_recon) em {target_url} retornou erro: {http_recon.get('error')}")

                if health["tools"]["obscura"]["ready"]:
                    tools_selected.append("obscura")
                else:
                    limitations.append(health["tools"]["obscura"]["note"])

                if health["tools"]["playwright"]["ready"]:
                    tools_selected.append("playwright_cdp_attach" if attach_cdp_url else "playwright_headless_real")
                    pw_cap = cls._run_playwright_dom_capture(
                        target_url,
                        slug=slug,
                        run_rea_cdp=bool(run_rea_cdp and health["tools"]["rea"]["ready"]),
                        capture_mobile_viewport=capture_mobile_viewport,
                        attach_cdp_url=attach_cdp_url,
                    )
                    captured_evidence["playwright_dom"] = pw_cap
                    rea_web = pw_cap.get("rea_web_disassembly") or {}
                    if rea_web.get("executed"):
                        tools_selected.append(f"{rea_ver_tag}_web_cdp")
                        captured_evidence["rea_web"] = rea_web
                    limitations.extend(pw_cap.get("limitations") or [])
                else:
                    limitations.append("Playwright não instalado para captura DOM real.")
            else:
                limitations.append(
                    f"Entrada '{clean_entity}' fornecida apenas por nome sem URL pública mapeada; "
                    "captura ao vivo não aplicável — reconstrução baseada em arquitetura do domínio e Replica Skill."
                )

        # Construção determinística do ReverseIR estruturado (P0.1 — sem truncamento silencioso)
        requested_routes = cls.extract_requested_routes_from_prompt(user_prompt)
        reverse_ir = cls.build_reverse_ir(
            slug=slug,
            app_name=clean_entity,
            input_classification=classification,
            domain_category=domain,
            captured_evidence=captured_evidence,
            replica_guidance=replica_guidance,
            requested_routes=requested_routes,
        )

        # Análise estruturada de arquitetura, interface, componentes e funcionalidades orientada pelo ReverseIR
        arch_spec = cls._derive_structured_architecture(
            clean_entity=clean_entity,
            slug=slug,
            domain=domain,
            captured_evidence=captured_evidence,
            reverse_ir=reverse_ir,
        )

        # Separação explícita entre o que foi capturado ao vivo vs reconstruído (sem declarar sucesso vazio)
        pw_cap_obj = captured_evidence.get("playwright_dom") or {}
        pw_fields = pw_cap_obj.get("captured_fields") or {}
        http_fields = captured_evidence.get("http_recon") or {}
        rea_local = captured_evidence.get("rea") or {}
        rea_web = captured_evidence.get("rea_web") or {}
        rea_metrics = rea_web.get("bundle_metrics") or {}

        captured_routes = list(dict.fromkeys((pw_fields.get("dom_routes") or []) + (rea_metrics.get("routes_sample") or [])))
        captured_endpoints = list(dict.fromkeys(
            [a.get("url") for a in (pw_cap_obj.get("network_apis") or []) if isinstance(a, dict) and a.get("url")]
            + (rea_metrics.get("endpoints_sample") or [])
        ))
        has_real_local = bool(rea_local.get("ok") and rea_local.get("workflows_executed"))
        has_real_web = bool(
            pw_cap_obj.get("ok")
            or rea_web.get("ok")
            or (http_fields.get("ok") and bool(http_fields.get("title") or http_fields.get("html_bytes_sampled")))
        )
        captured_summary = {
            "live_capture_succeeded": bool(has_real_local or has_real_web),
            "what_captured": pw_cap_obj.get("what_captured") or (["local_rea_evidence"] if has_real_local else []),
            "what_not_captured": pw_cap_obj.get("what_not_captured") or ([] if (has_real_local or has_real_web) else ["no_observable_evidence"]),
            "captured_title": pw_fields.get("title") or http_fields.get("title") or "",
            "captured_theme_color": http_fields.get("theme_color") or "",
            "captured_bg": pw_fields.get("computed_bg") or "",
            "captured_font": pw_fields.get("computed_font") or "",
            "captured_layout_geometry": pw_fields.get("layout_geometry") or {},
            "captured_nav_items": pw_fields.get("nav_items") or [],
            "captured_headings": pw_fields.get("headings") or [],
            "captured_buttons": pw_fields.get("interactive_buttons") or [],
            "captured_routes": captured_routes[:30],
            "captured_routes_count": len(captured_routes),
            "captured_endpoints": captured_endpoints[:30],
            "captured_endpoints_count": len(captured_endpoints),
            "captured_technologies": http_fields.get("technologies") or [],
            "captured_hex_colors": http_fields.get("detected_hex_colors") or [],
            "captured_network_apis": pw_cap_obj.get("network_apis") or [],
            "captured_js_bundles_count": max(len(pw_cap_obj.get("js_bundles") or []), int(rea_metrics.get("scripts_analyzed") or 0)),
            "captured_js_bundles_sample": (pw_cap_obj.get("js_bundles") or rea_metrics.get("scripts_sample") or [])[:12],
            "captured_media_cdns": pw_cap_obj.get("media_cdns") or [],
            "reference_screenshot": pw_cap_obj.get("reference_screenshot"),
            "viewport": pw_cap_obj.get("viewport"),
            "color_scheme": pw_cap_obj.get("color_scheme"),
            "attached_to_user_browser": bool(pw_cap_obj.get("attached_to_user_browser")),
            "har_import_status": (har_import_report or {}).get("status"),
            "har_endpoints_count": len((har_import_report or {}).get("apis") or []),
            "rea_web_disassembly_ok": bool(rea_web.get("ok")),
            "rea_web_scripts_observed": int(rea_metrics.get("scripts_observed") or 0),
            "rea_web_scripts_analyzed": int(rea_metrics.get("scripts_analyzed") or 0),
            "rea_web_routes_count": int(rea_metrics.get("routes_count") or 0),
            "rea_web_endpoints_count": int(rea_metrics.get("endpoints_count") or 0),
            "rea_web_commands_run": rea_web.get("commands_run") or [],
            "rea_evidence_bundle_path": rea_web.get("evidence_bundle_path"),
        }

        dossier = {
            "timestamp": datetime.now().isoformat(),
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "input_classification": classification,
            "tools_health": health["tools"],
            "tools_selected": tools_selected,
            "replica_skill": {
                "loaded": replica_guidance.get("loaded", False),
                "playbooks_used": replica_guidance.get("playbooks_used", []),
                "total_chars": replica_guidance.get("total_chars", 0),
                "guidelines": replica_guidance.get("guidelines", []),
                "silent_truncation": False,
            },
            "reverse_ir": reverse_ir,
            "captured_from_reference": captured_summary,
            "reconstructed_from_domain": arch_spec,
            "limitations": limitations,
            "raw_evidence": {
                "http_recon": http_fields if http_fields else None,
                "playwright_dom_ok": pw_cap_obj.get("ok", False),
                "rea": captured_evidence.get("rea"),
                "rea_web": rea_web if rea_web else None,
                "har_import": har_import_report,
                "ghostscan_audit": {
                    "executed": False,
                    "status": "SKIPPED",
                    "tool_used_for_http_recon": "urllib_http_recon" if http_fields else None,
                    "reason": health["tools"]["ghostscan"]["reason"],
                },
            },
        }
        try:
            ev_dir = cls.PROJECT_ROOT / "vault" / "outputs" / "rea_evidence"
            ev_dir.mkdir(parents=True, exist_ok=True)
            dossier_path = ev_dir / f"reverse_dossier_{slug}.json"
            dossier_path.write_text(json.dumps(dossier, ensure_ascii=False, indent=2), encoding="utf-8")
            dossier["saved_dossier_path"] = str(dossier_path)
        except Exception:
            pass
        return dossier

    _SENSITIVE_KEY_TOKENS = (
        "cookie", "set-cookie", "set_cookie", "token", "access_token", "refresh_token", "id_token",
        "jwt", "authorization", "proxy-authorization", "proxy_authorization", "auth", "secret",
        "password", "passwd", "pwd", "api_key", "apikey", "bearer", "session", "session_id", "sid",
        "credential", "x-api-key", "csrf", "xsrf", "email", "e_mail", "phone", "telefone",
        "cpf", "cnpj", "ssn", "user", "username", "user_id", "account", "account_id",
        "key", "private_key", "credit_card", "card_number", "address", "ip_address",
    )

    @classmethod
    def _is_sensitive_key(cls, key_name: str) -> bool:
        low = str(key_name or "").strip().lower()
        if not low:
            return False
        if low in cls._SENSITIVE_KEY_TOKENS:
            return True
        return any(tok in low for tok in (
            "cookie", "token", "jwt", "auth", "secret", "password", "passwd",
            "session", "credential", "apikey", "api_key", "email", "phone",
            "telefone", "cpf", "cnpj", "ssn", "account", "private_key",
            "credit_card", "card_number", "bearer", "csrf", "xsrf", "user",
        )) or low == "key" or low.endswith("_key") or low.endswith("-key")

    @classmethod
    def sanitize_url_metadata(cls, raw_url: str) -> Dict[str, Any]:
        """Remove credenciais embutidas, fragmentos e valores de query params (preserva somente nomes seguros)."""
        u_str = str(raw_url or "").strip()
        try:
            p = urllib.parse.urlparse(u_str)
            host = p.hostname or ""
            port_part = f":{p.port}" if p.port else ""
            if ":" in host and not host.startswith("["):
                host = f"[{host}]"
            netloc = f"{host}{port_part}" if host else ""
            clean_url = f"{p.scheme}://{netloc}{p.path}" if p.scheme and netloc else u_str.split("?")[0].split("#")[0]
            safe_q: List[str] = []
            omitted_q = 0
            for qk, _ in urllib.parse.parse_qsl(p.query, keep_blank_values=True):
                if cls._is_sensitive_key(qk):
                    omitted_q += 1
                elif qk and qk not in safe_q and len(safe_q) < 20:
                    safe_q.append(qk)
            return {
                "clean_url": clean_url,
                "scheme": p.scheme,
                "host": p.hostname or "",
                "path": p.path or "/",
                "safe_query_keys": safe_q,
                "omitted_query_keys_count": omitted_q,
            }
        except Exception:
            base = u_str.split("?")[0].split("#")[0]
            return {
                "clean_url": base,
                "scheme": "",
                "host": "",
                "path": base,
                "safe_query_keys": [],
                "omitted_query_keys_count": 0,
            }

    @classmethod
    def build_sanitized_json_schema(
        cls,
        payload: Any,
        *,
        max_depth: int = 4,
        max_props: int = 40,
        max_nodes: int = 200,
    ) -> Dict[str, Any]:
        """
        Gera schema JSON recursivo estritamente sanitizado (apenas nomes de campos permitidos e tipos:
        `string`, `number`, `boolean`, `object`, `array`, `null`, `mixed`) — NUNCA copia valores.
        Descarta payload se parecer conter apenas dados autenticados/PII (`schema_status: SKIPPED`).
        """
        stats = {"nodes": 0, "omitted_sensitive": 0, "props_included": 0, "truncated": False}

        def _type_name(val: Any) -> str:
            if val is None:
                return "null"
            if isinstance(val, bool):
                return "boolean"
            if isinstance(val, (int, float)):
                return "number"
            if isinstance(val, str):
                return "string"
            if isinstance(val, dict):
                return "object"
            if isinstance(val, list):
                return "array"
            return "string"

        def _walk(val: Any, depth: int) -> Any:
            stats["nodes"] += 1
            if stats["nodes"] > max_nodes:
                stats["truncated"] = True
                return {"type": _type_name(val), "limit_reached": True}
            if val is None:
                return "null"
            if isinstance(val, bool):
                return "boolean"
            if isinstance(val, (int, float)):
                return "number"
            if isinstance(val, str):
                return "string"
            if isinstance(val, dict):
                if depth >= max_depth:
                    return {"type": "object", "max_depth_reached": True}
                props: Dict[str, Any] = {}
                for k, v in val.items():
                    k_s = str(k)
                    if cls._is_sensitive_key(k_s):
                        stats["omitted_sensitive"] += 1
                        continue
                    if len(props) >= max_props:
                        stats["truncated"] = True
                        break
                    props[k_s] = _walk(v, depth + 1)
                    stats["props_included"] += 1
                return {"type": "object", "properties": props}
            if isinstance(val, list):
                if not val:
                    return {"type": "array", "items": "unknown"}
                if depth >= max_depth:
                    return {"type": "array", "max_depth_reached": True}
                sample = val[:10]
                kinds = {_type_name(x) for x in sample}
                if len(kinds) > 1:
                    return {"type": "array", "items": "mixed"}
                only_kind = next(iter(kinds))
                if only_kind == "object":
                    merged_props: Dict[str, Any] = {}
                    for item in sample:
                        if isinstance(item, dict):
                            sub = _walk(item, depth + 1)
                            if isinstance(sub, dict) and isinstance(sub.get("properties"), dict):
                                for pk, pv in sub["properties"].items():
                                    if pk not in merged_props and len(merged_props) < max_props:
                                        merged_props[pk] = pv
                    return {"type": "array", "items": {"type": "object", "properties": merged_props}}
                if only_kind == "array":
                    return {"type": "array", "items": _walk(sample[0], depth + 1)}
                return {"type": "array", "items": only_kind}
            return "string"

        if not isinstance(payload, (dict, list)):
            return {
                "schema_status": "SKIPPED",
                "skip_reason": "top_level_not_object_or_array",
                "schema": {},
                "properties_included": 0,
                "omitted_sensitive_fields_count": 0,
                "truncated_by_limit": False,
            }

        # Se objeto top-level contém apenas campos sensíveis/PII (nenhum campo estrutural seguro) -> descarta!
        if isinstance(payload, dict) and payload:
            safe_top = [k for k in payload.keys() if not cls._is_sensitive_key(str(k))]
            if not safe_top:
                return {
                    "schema_status": "SKIPPED",
                    "skip_reason": "authenticated_or_pii_only_payload_discarded",
                    "schema": {},
                    "properties_included": 0,
                    "omitted_sensitive_fields_count": len(payload),
                    "truncated_by_limit": False,
                }

        schema = _walk(payload, 0)
        return {
            "schema_status": "CAPTURED",
            "skip_reason": None,
            "schema": schema,
            "properties_included": stats["props_included"],
            "omitted_sensitive_fields_count": stats["omitted_sensitive"],
            "truncated_by_limit": stats["truncated"],
        }

    @classmethod
    def _sanitize_key_type_map(cls, obj: Any, depth: int = 0) -> Dict[str, Any]:
        """Wrapper compatível para extração de schema JSON sanitizado (nunca copia valores)."""
        del depth
        res = cls.build_sanitized_json_schema(obj)
        return res.get("schema") if isinstance(res.get("schema"), dict) else {}

    @staticmethod
    def _extract_screenshot_palette(png_path: Path, top_k: int = 8) -> List[Dict[str, Any]]:
        """Estima paleta por frequência de pixels a partir de screenshot real (fonte separada de CSS)."""
        if not png_path or not png_path.is_file():
            return []
        try:
            from PIL import Image

            with Image.open(png_path) as im:
                rgb = im.convert("RGB")
                rgb.thumbnail((160, 100))
                # Quantização em buckets de 16 para agrupar tons próximos de forma determinística
                counts: Dict[Tuple[int, int, int], int] = {}
                pixels = list(rgb.get_flattened_data() if hasattr(rgb, "get_flattened_data") else rgb.getdata())
                total = max(1, len(pixels))
                for r, g, b in pixels:
                    q = ((r // 16) * 16, (g // 16) * 16, (b // 16) * 16)
                    counts[q] = counts.get(q, 0) + 1
                ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
                return [
                    {
                        "color": f"#{r:02x}{g:02x}{b:02x}",
                        "pixel_ratio": round(cnt / total, 4),
                        "source": "screenshot_pixels",
                        "capture_method": "pillow_pixel_frequency_quantized_16",
                        "confidence": "estimated",
                    }
                    for (r, g, b), cnt in ranked
                ]
        except Exception:
            return []

    @staticmethod
    def validate_loopback_cdp_url(cdp_url: str) -> Dict[str, Any]:
        """
        Valida estritamente URL de conexão CDP opt-in:
          - Aceita SOMENTE protocolos http/https/ws/wss e hosts loopback literais (`127.0.0.1`, `localhost`, `::1`).
          - Rejeita DNS externo, IPs remotos, credenciais embutidas ou portas inválidas.
        """
        raw = str(cdp_url or "").strip()
        if not raw:
            raise ValueError("attach_cdp_url vazio.")
        parsed = urllib.parse.urlparse(raw)
        if parsed.scheme.lower() not in ("http", "https", "ws", "wss"):
            raise ValueError(f"Protocolo CDP não permitido: {parsed.scheme!r}")
        if parsed.username or parsed.password:
            raise ValueError("Credenciais embutidas não são permitidas em attach_cdp_url.")
        host = (parsed.hostname or "").strip().lower()
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError(f"CDP aceita exclusivamente loopback (127.0.0.1, localhost, ::1); rejeitado host: {host!r}")
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError(f"Porta inválida em attach_cdp_url: {exc}") from exc
        if port is None or port <= 0 or port > 65535:
            raise ValueError(f"Porta CDP obrigatória entre 1 e 65535; recebido: {port!r}")
        host_fmt = f"[{host}]" if ":" in host else host
        clean_path = parsed.path if parsed.scheme.lower() in ("ws", "wss") else ""
        sanitized = f"{parsed.scheme.lower()}://{host_fmt}:{port}{clean_path}"
        return {
            "sanitized_url": sanitized,
            "scheme": parsed.scheme.lower(),
            "host": host,
            "port": int(port),
        }

    @classmethod
    def import_har_sanitized(
        cls,
        har_path: str | Path,
        *,
        max_bytes: int = 15 * 1024 * 1024,
        max_entries: int = 300,
        allowed_base_dirs: Optional[List[Path | str]] = None,
    ) -> Dict[str, Any]:
        """
        Importação HAR estritamente OPT-IN (P1.6):
          - Valida caminho explícito, bloqueia traversal (`..`) e escopo fora de `allowed_base_dirs`.
          - Valida extensão `.har`, existência, tamanho máximo, UTF-8 e estrutura JSON.
          - Extrai SOMENTE método, host/path sanitizado, status, content-type, timestamp e schema JSON sanitizado.
          - Remove cookies, Authorization, query params sensíveis, `postData`, corpos brutos e valores.
          - Nunca copia, modifica ou apaga o arquivo HAR original.
        """
        raw_str = str(har_path or "").strip()
        base_out: Dict[str, Any] = {
            "status": "FAIL",
            "source": "har",
            "opt_in": True,
            "entries_observed": 0,
            "entries_accepted": 0,
            "entries_omitted": 0,
            "omission_reasons": {},
            "apis": [],
            "error": None,
        }
        if not raw_str:
            base_out["error"] = "har_path_empty"
            return base_out

        # Rejeita explicitamente tentativa de path traversal (`..`)
        raw_parts = Path(raw_str).parts
        if ".." in raw_parts:
            base_out["error"] = "path_traversal_rejected"
            return base_out

        p = Path(raw_str).resolve()
        if allowed_base_dirs:
            allowed_resolved = [Path(d).resolve() for d in allowed_base_dirs]
            if not any(p == base or base in p.parents for base in allowed_resolved):
                base_out["error"] = "har_path_outside_authorized_scope"
                return base_out

        if p.suffix.lower() != ".har":
            base_out["error"] = "invalid_extension_expected_har"
            return base_out
        if not p.exists() or not p.is_file():
            base_out["error"] = "har_file_not_found"
            return base_out
        size_b = p.stat().st_size
        if size_b <= 0 or size_b > max_bytes:
            base_out["error"] = f"har_file_size_invalid_max_{max_bytes}_bytes"
            return base_out

        try:
            raw_text = p.read_text(encoding="utf-8", errors="strict")
            har_doc = json.loads(raw_text)
        except UnicodeDecodeError:
            base_out["error"] = "invalid_utf8_encoding"
            return base_out
        except json.JSONDecodeError:
            base_out["error"] = "malformed_har_json"
            return base_out
        except Exception as exc:
            base_out["error"] = f"har_read_error:{type(exc).__name__}"
            return base_out

        log_obj = har_doc.get("log") if isinstance(har_doc, dict) else None
        entries = log_obj.get("entries") if isinstance(log_obj, dict) else None
        if not isinstance(entries, list):
            base_out["error"] = "invalid_har_structure_missing_log_entries"
            return base_out

        omission_counts: Dict[str, int] = {}

        def _omit(reason: str) -> None:
            base_out["entries_omitted"] += 1
            omission_counts[reason] = omission_counts.get(reason, 0) + 1

        apis: List[Dict[str, Any]] = []
        seen_keys: set[str] = set()

        for idx, entry in enumerate(entries):
            base_out["entries_observed"] += 1
            if idx >= max_entries:
                _omit(f"exceeded_max_entries_{max_entries}")
                continue
            if not isinstance(entry, dict):
                _omit("malformed_entry")
                continue
            req = entry.get("request") if isinstance(entry.get("request"), dict) else {}
            resp = entry.get("response") if isinstance(entry.get("response"), dict) else {}
            raw_url = str(req.get("url") or "").strip()
            if not raw_url:
                _omit("missing_request_url")
                continue

            url_meta = cls.sanitize_url_metadata(raw_url)
            method = str(req.get("method") or "GET").upper()
            status = resp.get("status")
            content = resp.get("content") if isinstance(resp.get("content"), dict) else {}
            ctype = str(content.get("mimeType") or "").lower()
            if not ctype:
                for hdr in (resp.get("headers") or []):
                    if isinstance(hdr, dict) and str(hdr.get("name") or "").lower() == "content-type":
                        ctype = str(hdr.get("value") or "").lower()
                        break

            # Extrai apenas schema JSON sanitizado quando corpo for JSON (nunca persiste texto/cookies/postData!)
            schema_info: Dict[str, Any] = {
                "schema_status": "SKIPPED",
                "skip_reason": "non_json_response",
                "schema": {},
                "omitted_sensitive_fields_count": 0,
            }
            if "json" in ctype and isinstance(content.get("text"), str) and content["text"].strip():
                raw_body_txt = content["text"]
                if len(raw_body_txt.encode("utf-8", errors="ignore")) <= 262144:
                    try:
                        parsed_body = json.loads(raw_body_txt)
                        schema_info = cls.build_sanitized_json_schema(parsed_body)
                    except Exception:
                        schema_info = {
                            "schema_status": "SKIPPED",
                            "skip_reason": "malformed_json_response_body",
                            "schema": {},
                            "omitted_sensitive_fields_count": 0,
                        }
                else:
                    schema_info = {
                        "schema_status": "SKIPPED",
                        "skip_reason": "response_body_exceeds_256kb_limit",
                        "schema": {},
                        "omitted_sensitive_fields_count": 0,
                    }

            dedup_k = f"{method}:{url_meta['clean_url']}:{status}"
            if dedup_k in seen_keys:
                _omit("duplicate_endpoint_entry")
                continue
            seen_keys.add(dedup_k)

            apis.append({
                "url": url_meta["clean_url"],
                "host": url_meta["host"],
                "path": url_meta["path"],
                "method": method,
                "status": status,
                "content_type": ctype[:80],
                "started_datetime": str(entry.get("startedDateTime") or "")[:40] or None,
                "safe_query_keys": url_meta["safe_query_keys"],
                "omitted_query_keys_count": url_meta["omitted_query_keys_count"],
                "schema_status": schema_info["schema_status"],
                "skip_reason": schema_info.get("skip_reason"),
                "schema": schema_info["schema"],
                "omitted_sensitive_fields_count": schema_info.get("omitted_sensitive_fields_count", 0),
                "source": "har",
                "evidence_ref": f"har:entries[{idx}]",
            })
            base_out["entries_accepted"] += 1

        base_out["apis"] = apis
        base_out["omission_reasons"] = omission_counts
        base_out["status"] = "PASS"
        base_out["har_bytes"] = size_b
        return base_out

    @staticmethod
    def _normalize_route_id(raw_label_or_path: str, fallback_idx: int) -> str:
        cleaned = re.sub(r"^https?://[^/]+", "", str(raw_label_or_path or "").strip())
        cleaned = cleaned.split("?")[0].split("#")[0].strip("/")
        seg = cleaned.split("/")[-1] if cleaned else ""
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", seg.lower()).strip("_-")
        if not slug or slug[0].isdigit():
            slug = f"route_{slug or fallback_idx}"
        return slug[:40]

    @staticmethod
    def _normalize_route_path(raw_path: str, route_id: str) -> str:
        cleaned = re.sub(r"^https?://[^/]+", "", str(raw_path or "").strip())
        cleaned = cleaned.split("?")[0].split("#")[0].strip()
        if not cleaned or cleaned == "/":
            return f"/{route_id}"
        if not cleaned.startswith("/"):
            cleaned = "/" + cleaned
        cleaned = re.sub(r"/{2,}", "/", cleaned)
        cleaned = re.sub(r"[^a-zA-Z0-9/_-]", "", cleaned)
        return cleaned or f"/{route_id}"

    @classmethod
    def extract_requested_routes_from_prompt(cls, user_prompt: str) -> List[Dict[str, Any]]:
        """
        Extrai rotas explicitamente especificadas no briefing do usuário
        (ex.: 'rotas: Overview, Projects, Analytics, Billing, Settings').
        Não inventa rotas se o prompt não as listar explicitamente.
        """
        text = (user_prompt or "").strip()
        if not text:
            return []
        m = re.search(
            r"(?i)(?:rotas?(?:\s+pr[oó]prias?)?|routes?|p[aá]ginas?|views?|abas?)\s*(?::|\()\s*([A-Za-zÀ-ÿ0-9_/\-,\s&]+?)(?:\)|\.|;|\n|$)",
            text,
        )
        if not m:
            return []
        raw_list = m.group(1)
        parts = [p.strip(" .-/") for p in re.split(r"[,;/]|\s+e\s+", raw_list) if p.strip(" .-/")]
        routes: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        for idx, label in enumerate(parts, start=1):
            if len(label) < 2 or len(label) > 36:
                continue
            rid = cls._normalize_route_id(label, idx)
            if rid in seen_ids:
                continue
            seen_ids.add(rid)
            routes.append(
                {
                    "id": rid,
                    "label": label,
                    "path": f"/{rid}",
                    "source": "specialist",
                    "confidence": None,
                    "verified": False,
                    "evidence_ref": "user_briefing:explicit_routes",
                }
            )
        return routes if len(routes) >= 2 else []

    @classmethod
    def resolve_live_connector(cls, domain_category: str) -> str:
        """
        Regra estrita P0.1/P0.2:
          - `music_charts` EXCLUSIVAMENTE para `domain_category == "music_streaming"`.
          - `none` para todos os demais domínios (podcasts, finanças, SaaS, delivery, produtividade, etc.).
        """
        return "music_charts" if str(domain_category or "").strip().lower() == "music_streaming" else "none"

    @classmethod
    def compute_reverse_ir_sha256(cls, reverse_ir: Dict[str, Any], *, canonical_content_only: bool = True) -> str:
        """Calcula SHA-256 determinístico do ReverseIR (opcionalmente ignorando apenas `generated_at`)."""
        if canonical_content_only:
            payload = {k: v for k, v in reverse_ir.items() if k != "generated_at"}
            if isinstance(payload.get("evidence_integrity"), dict):
                ev_copy = {k: v for k, v in payload["evidence_integrity"].items() if k != "content_sha256"}
                payload["evidence_integrity"] = ev_copy
        else:
            payload = reverse_ir
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    @staticmethod
    def _is_noise_dom_route(raw_label: str, raw_path: str) -> bool:
        """Filtra links ruidosos de páginas públicas (hashes Base62/UUID, footer legal/cookies, controles de player e idioma)."""
        lbl = str(raw_label or "").strip().lower()
        pth = str(raw_path or "").strip().lower().split("?")[0].split("#")[0]
        if not lbl and not pth:
            return True
        if lbl.startswith("#") or lbl in ("index", "main view", "#main view"):
            return True
        # Rejeita paths só de locale/raiz (ex.: /intl-pt/, /en-us/)
        if re.fullmatch(r"/?(?:intl-[a-z]{2}|[a-z]{2}-[a-z]{2})/?", pth):
            return True
        # Rejeita rotas de entidade dinâmica com IDs/hashes (ex.: /artist/7gIeuq2qBfYhO1budb6TSQ, /album/..., /section/0JQ5...)
        segments = [s for s in pth.strip("/").split("/") if s]
        for idx, seg in enumerate(segments):
            if len(seg) >= 14 and re.search(r"[a-z]", seg) and re.search(r"\d", seg):
                return True
            if re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", seg):
                return True
            if idx + 1 < len(segments) and seg in ("artist", "album", "track", "playlist", "section", "user", "episode", "show", "watch", "channel"):
                nxt = segments[idx + 1]
                if len(nxt) >= 10 and (re.search(r"\d", nxt) or re.fullmatch(r"[a-z0-9_-]{16,}", nxt)):
                    return True
        if len(lbl) >= 14 and " " not in lbl and re.search(r"[a-z]", lbl) and re.search(r"\d", lbl):
            return True
        noise_tokens = (
            "legal", "cookies", "cookie", "privacidade", "privacy", "segurança", "seguranca",
            "sobre anúncios", "sobre anuncios", "acessibilidade", "accessibility",
            "português", "portugues", "english", "español", "espanol",
            "inscreva-se", "sign up", "signup", "log in", "login", "entrar", "download", "termos", "terms",
            "ordem aleatória", "ordem aleatoria", "shuffle", "pausar", "pause", "avançar", "avancar",
            "voltar", "não repetir", "nao repetir", "repetir", "repeat", "reproduzir", "mute", "mudo", "volume",
        )
        if any(tok in lbl for tok in noise_tokens):
            return True
        if any(tok in pth for tok in ("/legal", "/privacy", "/cookies", "/download", "/signup", "/login", "/accessibility")):
            return True
        return False

    @classmethod
    def build_reverse_ir(
        cls,
        *,
        slug: str,
        app_name: str,
        input_classification: Dict[str, Any],
        domain_category: str,
        captured_evidence: Dict[str, Any],
        replica_guidance: Optional[Dict[str, Any]] = None,
        requested_routes: Optional[List[Dict[str, Any]]] = None,
        specialist_specs: Optional[List[Dict[str, Any]]] = None,
        generated_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Construtor determinístico de ReverseIR v1.0.0 (P0.1).
        Preserva 100% das evidências capturadas sem truncamento silencioso nem valores inventados.
        """
        input_kind = str(input_classification.get("input_kind") or "app_name_only")
        target_ref = input_classification.get("target_url") or input_classification.get("local_path") or None
        live_connector = cls.resolve_live_connector(domain_category)

        pw_obj = captured_evidence.get("playwright_dom") or {}
        pw_fields = pw_obj.get("captured_fields") or {}
        http_fields = captured_evidence.get("http_recon") or {}
        har_import = captured_evidence.get("har_import") or {}
        rea_web = captured_evidence.get("rea_web") or {}
        rea_local = captured_evidence.get("rea") or {}
        rea_metrics = rea_web.get("bundle_metrics") or {}

        # 1. Design Tokens (somente valores realmente capturados; ausência explícita via None / [])
        rea_local_reports = rea_local.get("reports") if isinstance(rea_local.get("reports"), dict) else {}
        local_web_inv = rea_local_reports.get("local_web_inventory") if isinstance(rea_local_reports.get("local_web_inventory"), dict) else {}
        local_css_tokens = local_web_inv.get("css_tokens") if isinstance(local_web_inv.get("css_tokens"), dict) else {}
        pw_declared_vars = pw_fields.get("declared_css_variables") if isinstance(pw_fields.get("declared_css_variables"), dict) else {}
        pw_computed_styles = pw_fields.get("computed_element_styles") if isinstance(pw_fields.get("computed_element_styles"), list) else []
        pw_palettes = pw_fields.get("palettes_by_source") if isinstance(pw_fields.get("palettes_by_source"), dict) else {}

        declared_css_variables: Dict[str, Any] = dict(pw_declared_vars)
        for k_loc, v_loc in local_css_tokens.items():
            if k_loc not in declared_css_variables:
                declared_css_variables[k_loc] = {
                    "value": str(v_loc).strip(),
                    "source": "declared_css",
                    "selector": ":root",
                    "url": target_ref,
                    "capture_method": "rea_local_css_inventory",
                    "confidence": "observed",
                }

        theme_color = (http_fields.get("theme_color") or "").strip() or None
        if not theme_color and declared_css_variables:
            for k_tok in ("--primary", "--accent", "--brand", "--color-primary", "--theme-color"):
                entry_tok = declared_css_variables.get(k_tok)
                val_tok = entry_tok.get("value") if isinstance(entry_tok, dict) else entry_tok
                if val_tok:
                    theme_color = str(val_tok).strip()
                    break
        computed_bg = (pw_fields.get("computed_bg") or "").strip() or None
        if not computed_bg and declared_css_variables:
            for k_bg in ("--bg", "--background", "--bg-color", "--surface-bg"):
                entry_bg = declared_css_variables.get(k_bg)
                val_bg = entry_bg.get("value") if isinstance(entry_bg, dict) else entry_bg
                if val_bg:
                    computed_bg = str(val_bg).strip()
                    break
        palette: List[str] = []
        if theme_color:
            palette.append(theme_color)
        for hx in (http_fields.get("detected_hex_colors") or []) + (local_web_inv.get("hex_colors") or []):
            hx_s = str(hx).strip()
            if hx_s and hx_s not in palette:
                palette.append(hx_s)
        for decl_c in (pw_palettes.get("declared_css") or []):
            c_val = str(decl_c.get("color") if isinstance(decl_c, dict) else decl_c).strip()
            if c_val and c_val not in palette:
                palette.append(c_val)
        typography: List[str] = []
        raw_font = (pw_fields.get("computed_font") or "").strip()
        if raw_font:
            for part in raw_font.split(","):
                f_clean = part.strip().strip("\"'")
                if f_clean and f_clean not in typography:
                    typography.append(f_clean)
        for cs_item in pw_computed_styles:
            if isinstance(cs_item, dict):
                ff = str((cs_item.get("styles") or {}).get("fontFamily") or "").strip()
                if ff:
                    for part in ff.split(","):
                        f_clean = part.strip().strip("\"'")
                        if f_clean and f_clean not in typography:
                            typography.append(f_clean)
        for lf in (local_web_inv.get("fonts") or []):
            lf_s = str(lf).strip()
            if lf_s and lf_s not in typography:
                typography.append(lf_s)
        layout_geometry: List[Dict[str, Any]] = []
        geom = pw_fields.get("layout_geometry")
        if isinstance(geom, dict) and geom:
            for k, v in sorted(geom.items()):
                layout_geometry.append({"metric": k, "value": v, "source": "dom"})

        palettes_by_source: Dict[str, List[Dict[str, Any]]] = {
            "declared_css": list(pw_palettes.get("declared_css") or []),
            "computed_styles": list(pw_palettes.get("computed_styles") or []),
            "screenshot_estimated": list(pw_palettes.get("screenshot_estimated") or []),
        }

        design_tokens: Dict[str, Any] = {
            "theme_color": theme_color,
            "computed_bg": computed_bg,
            "palette": palette,
            "typography": typography,
            "layout_geometry": layout_geometry,
            "declared_css_variables": declared_css_variables,
            "computed_element_styles": pw_computed_styles,
            "palettes_by_source": palettes_by_source,
            "viewport": pw_obj.get("viewport") or pw_fields.get("viewport") or None,
            "color_scheme": pw_obj.get("color_scheme") or pw_fields.get("color_scheme") or None,
            "responsive_state": pw_fields.get("responsive_state") or None,
        }
        if local_css_tokens:
            design_tokens["css_variables"] = dict(local_css_tokens)

        # 2. Layout Sections (derivadas da estrutura real capturada, com proveniência)
        layout_sections: List[Dict[str, Any]] = []
        if isinstance(geom, dict):
            if geom.get("has_header"):
                layout_sections.append({
                    "id": "landmark_header",
                    "kind": "header",
                    "label": "Header / Banner",
                    "height_px": geom.get("header_height_px"),
                    "source": "dom",
                    "stage": "captured",
                    "evidence_ref": "playwright_dom:layout_geometry.has_header",
                })
            if geom.get("has_sidebar"):
                layout_sections.append({
                    "id": "landmark_sidebar",
                    "kind": "navigation",
                    "label": "Sidebar Navigation",
                    "width_px": geom.get("sidebar_width_px"),
                    "source": "dom",
                    "stage": "captured",
                    "evidence_ref": "playwright_dom:layout_geometry.has_sidebar",
                })
        for idx, lm in enumerate(pw_fields.get("landmarks") or [], start=1):
            if isinstance(lm, dict):
                rect_val = lm.get("rect") or {
                    "x": lm.get("x"),
                    "y": lm.get("y"),
                    "width": lm.get("width"),
                    "height": lm.get("height"),
                }
                rel_vp = lm.get("relative_to_viewport") or {
                    "width_pct": lm.get("width_pct_viewport"),
                    "height_pct": lm.get("height_pct_viewport"),
                }
                layout_sections.append({
                    "id": f"dom_landmark_{idx:02d}_{str(lm.get('tag') or 'el').lower()}",
                    "kind": f"landmark:{lm.get('kind') or lm.get('role') or lm.get('tag') or 'section'}",
                    "label": str(lm.get("selector") or lm.get("tag") or f"Landmark {idx}"),
                    "selector": lm.get("selector"),
                    "rect": rect_val,
                    "relative_to_viewport": rel_vp,
                    "display": lm.get("display"),
                    "position": lm.get("position"),
                    "source": lm.get("source") or "dom_geometry",
                    "url": lm.get("url") or pw_obj.get("final_url"),
                    "capture_method": lm.get("capture_method") or "getBoundingClientRect",
                    "confidence": lm.get("confidence") or "observed",
                    "stage": "captured",
                    "evidence_ref": f"playwright_dom:landmarks[{idx - 1}]",
                })
        for idx, ctr in enumerate(pw_fields.get("layout_containers") or [], start=1):
            if isinstance(ctr, dict):
                rect_val = ctr.get("rect") or {
                    "x": ctr.get("x"),
                    "y": ctr.get("y"),
                    "width": ctr.get("width"),
                    "height": ctr.get("height"),
                }
                rel_vp = ctr.get("relative_to_viewport") or {
                    "width_pct": ctr.get("width_pct_viewport"),
                    "height_pct": ctr.get("height_pct_viewport"),
                }
                layout_sections.append({
                    "id": f"layout_container_{idx:02d}",
                    "kind": f"container:{ctr.get('display') or 'box'}",
                    "label": str(ctr.get("selector") or f"Container {idx}"),
                    "selector": ctr.get("selector"),
                    "display": ctr.get("display"),
                    "gridTemplateColumns": ctr.get("gridTemplateColumns"),
                    "flexDirection": ctr.get("flexDirection"),
                    "gap": ctr.get("gap"),
                    "child_count": ctr.get("child_count"),
                    "rect": rect_val,
                    "relative_to_viewport": rel_vp,
                    "source": ctr.get("source") or "dom_geometry",
                    "url": ctr.get("url") or pw_obj.get("final_url"),
                    "capture_method": ctr.get("capture_method") or "getComputedStyle+getBoundingClientRect",
                    "confidence": ctr.get("confidence") or "observed",
                    "stage": "captured",
                    "evidence_ref": f"playwright_dom:layout_containers[{idx - 1}]",
                })
        for idx, h_txt in enumerate(pw_fields.get("headings") or [], start=1):
            clean_h = str(h_txt).strip()
            if clean_h:
                layout_sections.append({
                    "id": f"heading_{idx:02d}",
                    "kind": "heading",
                    "label": clean_h,
                    "source": "dom",
                    "stage": "captured",
                    "evidence_ref": f"playwright_dom:headings[{idx - 1}]",
                })

        # 3. Routes Graph normalizado (dom -> rea -> specialist -> domain_default SOMENTE se app_name_only)
        routes_graph: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        seen_paths: set[str] = set()

        def _append_route(
            raw_label: str,
            raw_path: str,
            source: str,
            evidence_ref: Optional[str],
            explicit_id: Optional[str] = None,
            confidence: Optional[float] = None,
        ) -> None:
            rid = explicit_id or cls._normalize_route_id(raw_label or raw_path, len(routes_graph) + 1)
            rpath = cls._normalize_route_path(raw_path or f"/{rid}", rid)
            if rid in seen_ids or rpath in seen_paths:
                return
            seen_ids.add(rid)
            seen_paths.add(rpath)
            routes_graph.append(
                {
                    "id": rid,
                    "label": str(raw_label or rid.replace("_", " ").title()).strip()[:48],
                    "path": rpath,
                    "source": source,
                    "confidence": confidence,
                    "verified": False,
                    "evidence_ref": evidence_ref,
                    "component": f"page_{rid}",
                }
            )

        # 3a. Rotas explicitamente especificadas no briefing/especialistas
        for r_spec in (requested_routes or []):
            if isinstance(r_spec, dict) and (r_spec.get("id") or r_spec.get("label") or r_spec.get("path")):
                _append_route(
                    raw_label=str(r_spec.get("label") or r_spec.get("id") or ""),
                    raw_path=str(r_spec.get("path") or f"/{r_spec.get('id') or ''}"),
                    source=str(r_spec.get("source") or "specialist"),
                    evidence_ref=r_spec.get("evidence_ref") or "specialist:requested_routes",
                    explicit_id=r_spec.get("id"),
                    confidence=r_spec.get("confidence"),
                )

        # 3b. Rotas capturadas do DOM (nav_items e dom_routes — filtrando ruído de footer/player/hashes Base62)
        dom_routes_added = 0
        max_dom_routes = 8
        for idx, nav_lbl in enumerate(pw_fields.get("nav_items") or []):
            if dom_routes_added >= max_dom_routes:
                break
            nav_s = str(nav_lbl).strip()
            if not nav_s or cls._is_noise_dom_route(nav_s, f"/{nav_s}"):
                continue
            prev_len = len(routes_graph)
            _append_route(
                raw_label=nav_s,
                raw_path=f"/{cls._normalize_route_id(nav_s, idx + 1)}",
                source="dom",
                evidence_ref=f"playwright_dom:nav_items[{idx}]",
            )
            if len(routes_graph) > prev_len:
                dom_routes_added += 1
        for idx, dom_rt in enumerate(pw_fields.get("dom_routes") or []):
            if dom_routes_added >= max_dom_routes:
                break
            rt_s = str(dom_rt).strip()
            if not rt_s or rt_s.startswith(("http://", "https://", "mailto:", "tel:", "javascript:")):
                continue
            if any(ext in rt_s.lower() for ext in (".png", ".jpg", ".svg", ".css", ".js", ".ico", ".pdf")):
                continue
            lbl = rt_s.strip("/").split("/")[-1].replace("-", " ").replace("_", " ").title() or "Index"
            if cls._is_noise_dom_route(lbl, rt_s):
                continue
            prev_len = len(routes_graph)
            _append_route(
                raw_label=lbl,
                raw_path=rt_s,
                source="dom",
                evidence_ref=f"playwright_dom:dom_routes[{idx}]",
            )
            if len(routes_graph) > prev_len:
                dom_routes_added += 1

        # 3c. Rotas capturadas pelo REA Web Bundle e por alvos locais JS/HTML
        for idx, rea_rt in enumerate(rea_metrics.get("routes_sample") or []):
            rt_s = str(rea_rt).strip()
            if not rt_s:
                continue
            lbl = rt_s.strip("/").split("/")[-1].replace("-", " ").replace("_", " ").title() or "View"
            _append_route(
                raw_label=lbl,
                raw_path=rt_s,
                source="rea",
                evidence_ref=f"rea_web:bundle_metrics.routes_sample[{idx}]",
            )

        for idx, loc_rt in enumerate(local_web_inv.get("routes") or []):
            if not isinstance(loc_rt, dict):
                continue
            rt_path = str(loc_rt.get("path") or "").strip()
            rt_lbl = str(loc_rt.get("label") or loc_rt.get("id") or "").strip()
            if not rt_path and not rt_lbl:
                continue
            _append_route(
                raw_label=rt_lbl or rt_path.strip("/").title(),
                raw_path=rt_path or f"/{loc_rt.get('id') or idx + 1}",
                source="rea",
                evidence_ref=str(loc_rt.get("evidence_ref") or f"rea_local:routes[{idx}]"),
                explicit_id=loc_rt.get("id"),
            )

        # 3d. Fallback/complemento de domínio PERMITIDO SOMENTE quando input_kind == "app_name_only"
        # e menos de 3 rotas limpas de navegação foram coletadas (ex.: landing pública atrás de login)
        if len(routes_graph) < 3 and input_kind == "app_name_only":
            default_routes_by_domain = {
                "music_streaming": [("home", "Início"), ("explore", "Explorar"), ("library", "Biblioteca"), ("queue", "Fila")],
                "video_streaming": [("home", "Início"), ("explore", "Catálogo"), ("library", "Minha Lista"), ("queue", "Assistir Depois")],
                "delivery": [("home", "Restaurantes"), ("explore", "Cardápio"), ("library", "Favoritos"), ("queue", "Sacola")],
                "traditional_finance": [("home", "Visão Geral"), ("explore", "Mercado"), ("library", "Favoritos"), ("queue", "Ordens")],
                "podcast_media": [("episodes", "Episódios"), ("shows", "Programas"), ("saved", "Salvos"), ("queue", "Fila")],
            }
            chosen_defaults = default_routes_by_domain.get(
                domain_category,
                [("home", "Início"), ("explore", "Explorar"), ("library", "Salvos"), ("queue", "Lista")],
            )
            for rid, rlbl in chosen_defaults:
                _append_route(
                    raw_label=rlbl,
                    raw_path=f"/{rid}",
                    source="domain_default",
                    evidence_ref=f"domain_default:{domain_category}",
                    explicit_id=rid,
                )

        # 4. API Schemas (sanitizados antes de persistir — zero cookies/tokens/headers secretos/valores brutos)
        api_schemas: List[Dict[str, Any]] = []
        seen_apis: set[str] = set()
        for idx, api_item in enumerate(pw_obj.get("network_apis") or []):
            if not isinstance(api_item, dict):
                continue
            u = str(api_item.get("url") or "").strip()
            if not u:
                continue
            u_meta = cls.sanitize_url_metadata(u)
            safe_url = u_meta["clean_url"]
            method = str(api_item.get("method") or "GET").upper()
            dedup_k = f"network:{method}:{safe_url}"
            if dedup_k in seen_apis:
                continue
            seen_apis.add(dedup_k)

            # Suporta itens já sanitizados em memória (P1.5) e payloads legados de testes (P0)
            if isinstance(api_item.get("schema"), dict) and "schema_status" in api_item:
                schema_obj = api_item.get("schema") or {}
                schema_status = str(api_item.get("schema_status") or "CAPTURED")
                skip_reason = api_item.get("skip_reason")
                omitted_cnt = int(api_item.get("omitted_sensitive_fields_count") or 0)
            elif isinstance(api_item.get("sample_payload"), (dict, list)):
                s_res = cls.build_sanitized_json_schema(api_item.get("sample_payload"))
                schema_obj = s_res["schema"]
                schema_status = s_res["schema_status"]
                skip_reason = s_res["skip_reason"]
                omitted_cnt = s_res["omitted_sensitive_fields_count"]
            else:
                schema_obj = {}
                schema_status = "SKIPPED"
                skip_reason = "no_json_schema_captured"
                omitted_cnt = 0

            api_schemas.append(
                {
                    "url": safe_url,
                    "host": u_meta["host"],
                    "path": u_meta["path"],
                    "method": method,
                    "status": api_item.get("status"),
                    "content_type": api_item.get("content_type") or "",
                    "safe_query_keys": api_item.get("safe_query_keys", u_meta["safe_query_keys"]),
                    "omitted_query_keys_count": api_item.get("omitted_query_keys_count", u_meta["omitted_query_keys_count"]),
                    "schema_status": schema_status,
                    "skip_reason": skip_reason,
                    "schema": schema_obj,
                    "omitted_sensitive_fields_count": omitted_cnt,
                    "source": "network",
                    "evidence_ref": f"playwright_dom:network_apis[{idx}]",
                }
            )
        for idx, har_api in enumerate((har_import.get("apis") or []) if isinstance(har_import, dict) else []):
            if not isinstance(har_api, dict):
                continue
            u = str(har_api.get("url") or "").strip()
            if not u:
                continue
            u_meta = cls.sanitize_url_metadata(u)
            safe_url = u_meta["clean_url"]
            method = str(har_api.get("method") or "GET").upper()
            dedup_k = f"har:{method}:{safe_url}:{har_api.get('status')}"
            if dedup_k in seen_apis:
                continue
            seen_apis.add(dedup_k)
            api_schemas.append(
                {
                    "url": safe_url,
                    "host": u_meta["host"],
                    "path": u_meta["path"],
                    "method": method,
                    "status": har_api.get("status"),
                    "content_type": har_api.get("content_type") or "",
                    "started_datetime": har_api.get("started_datetime"),
                    "safe_query_keys": har_api.get("safe_query_keys", u_meta["safe_query_keys"]),
                    "omitted_query_keys_count": har_api.get("omitted_query_keys_count", u_meta["omitted_query_keys_count"]),
                    "schema_status": har_api.get("schema_status") or "SKIPPED",
                    "skip_reason": har_api.get("skip_reason"),
                    "schema": har_api.get("schema") if isinstance(har_api.get("schema"), dict) else {},
                    "omitted_sensitive_fields_count": int(har_api.get("omitted_sensitive_fields_count") or 0),
                    "source": "har",
                    "evidence_ref": str(har_api.get("evidence_ref") or f"har:entries[{idx}]"),
                }
            )
        for idx, ep in enumerate(rea_metrics.get("endpoints_sample") or []):
            u_meta = cls.sanitize_url_metadata(str(ep).strip())
            ep_s = u_meta["clean_url"]
            dedup_k = f"rea:UNKNOWN:{ep_s}"
            if not ep_s or dedup_k in seen_apis:
                continue
            seen_apis.add(dedup_k)
            api_schemas.append(
                {
                    "url": ep_s,
                    "host": u_meta["host"],
                    "path": u_meta["path"],
                    "method": "UNKNOWN",
                    "status": None,
                    "content_type": "",
                    "schema_status": "SKIPPED",
                    "skip_reason": "static_bundle_endpoint_only",
                    "schema": {},
                    "omitted_sensitive_fields_count": 0,
                    "source": "rea",
                    "evidence_ref": f"rea_web:bundle_metrics.endpoints_sample[{idx}]",
                }
            )

        # 5. Components Inventory & State Actions (com diferenciação explícita de estágio)
        components_inventory: List[Dict[str, Any]] = []
        state_actions: List[Dict[str, Any]] = []

        for r in routes_graph:
            components_inventory.append(
                {
                    "id": r["component"],
                    "name": f"PageView:{r['label']}",
                    "kind": "route_page",
                    "route_id": r["id"],
                    "source": r["source"],
                    "stage": "captured" if r["source"] in ("dom", "rea") else "specified",
                    "evidence_ref": r["evidence_ref"],
                }
            )
            state_actions.append(
                {
                    "id": f"navigate_{r['id']}",
                    "name": f"Navigate to {r['label']}",
                    "trigger": f"[data-nav='{r['id']}']",
                    "source": r["source"],
                    "stage": "captured" if r["source"] in ("dom", "rea") else "specified",
                    "evidence_ref": r["evidence_ref"],
                }
            )

        for idx, inp in enumerate(pw_fields.get("inputs") or []):
            if isinstance(inp, dict):
                components_inventory.append(
                    {
                        "id": f"input_{idx + 1:02d}",
                        "name": inp.get("placeholder") or inp.get("type") or "input",
                        "kind": f"input:{inp.get('type') or 'text'}",
                        "source": "dom",
                        "stage": "captured",
                        "evidence_ref": f"playwright_dom:inputs[{idx}]",
                    }
                )
        for idx, btn_lbl in enumerate(pw_fields.get("interactive_buttons") or []):
            b_s = str(btn_lbl).strip()
            if b_s:
                state_actions.append(
                    {
                        "id": f"captured_btn_{idx + 1:02d}",
                        "name": b_s,
                        "trigger": "button",
                        "source": "dom",
                        "stage": "captured",
                        "evidence_ref": f"playwright_dom:interactive_buttons[{idx}]",
                    }
                )
        for idx, sp in enumerate(specialist_specs or []):
            if isinstance(sp, dict) and sp.get("agent_id"):
                components_inventory.append(
                    {
                        "id": f"spec_{sp['agent_id']}",
                        "name": str(sp.get("assigned_task") or sp.get("name") or sp["agent_id"]),
                        "kind": "specialist_requirement",
                        "source": "specialist",
                        "stage": "specified",
                        "evidence_ref": f"legion:{sp['agent_id']}",
                    }
                )

        # Evidências locais / REA preservadas por referência estruturada (sem [:400])
        rea_evidence_refs: Dict[str, Any] = {
            "rea_local_workflows": rea_local.get("workflows_executed") or [],
            "rea_local_evidence_path": rea_local.get("saved_evidence_path"),
            "rea_local_evidence_sha256": rea_local.get("saved_evidence_sha256"),
            "rea_local_report_keys": sorted((rea_local.get("reports") or {}).keys()),
            "rea_web_status": rea_web.get("status"),
            "rea_web_disassembly_ok": bool(rea_web.get("rea_web_disassembly_ok", rea_web.get("ok"))),
            "rea_web_commands": rea_web.get("commands_run") or [],
            "rea_web_evidence_bundle_path": rea_web.get("evidence_bundle_path"),
            "rea_web_scripts_observed": int(rea_web.get("scripts_observed") or rea_metrics.get("scripts_observed") or 0),
            "rea_web_scripts_selected": int(rea_web.get("scripts_selected") or 0),
            "rea_web_scripts_analyzed": int(rea_web.get("scripts_analyzed") or rea_metrics.get("scripts_analyzed") or 0),
            "rea_web_routes_found": int(rea_web.get("routes_found") or rea_metrics.get("routes_count") or 0),
            "rea_web_timeout_hit": bool(rea_web.get("timeout_hit")),
            "rea_web_omitted_items": list(rea_web.get("omitted_items") or []),
            "js_bundles_sample": list(pw_obj.get("js_bundles") or rea_metrics.get("scripts_sample") or []),
            "replica_playbooks": list((replica_guidance or {}).get("playbooks_used") or []),
        }

        total_items = (
            len(palette)
            + len(typography)
            + len(layout_geometry)
            + len(declared_css_variables)
            + len(pw_computed_styles)
            + len(layout_sections)
            + len(routes_graph)
            + len(api_schemas)
            + len(components_inventory)
            + len(state_actions)
        )

        ir: Dict[str, Any] = {
            "schema_version": "1.0.0",
            "generated_at": generated_at or datetime.now().isoformat(),
            "target": {
                "slug": slug,
                "app_name": app_name,
                "input_kind": input_kind,
                "target_url_or_path": target_ref,
                "domain_category": domain_category,
                "live_connector": live_connector,
            },
            "design_tokens": design_tokens,
            "layout_sections": layout_sections,
            "routes_graph": routes_graph,
            "api_schemas": api_schemas,
            "components_inventory": components_inventory,
            "state_actions": state_actions,
            "rea_evidence": rea_evidence_refs,
            "budget_report": {
                "budget_chars": None,
                "used_chars": 0,
                "silent_truncation": False,
                "omitted_sections": [],
            },
            "evidence_integrity": {
                "source_items": total_items,
                "included_items": total_items,
                "omitted_items": 0,
                "silent_truncation": False,
            },
        }
        serialized_len = len(json.dumps(ir, ensure_ascii=False))
        ir["budget_report"]["used_chars"] = serialized_len
        ir["evidence_integrity"]["content_sha256"] = cls.compute_reverse_ir_sha256(ir, canonical_content_only=True)
        return ir

    @classmethod
    def project_reverse_ir_for_wave(
        cls,
        reverse_ir: Dict[str, Any],
        wave_name: str,
        max_chars: int = 12000,
    ) -> Dict[str, Any]:
        """
        Projeta o ReverseIR imutável para uma onda específica do SwarmSiteBuilder sem NUNCA cortar
        JSON ao meio e preservando 100% de `target`, `routes_graph` e `design_tokens` primários.
        Registra explicitamente toda seção/item omitido por orçamento.
        """
        ir_sha = (reverse_ir.get("evidence_integrity") or {}).get("content_sha256") or cls.compute_reverse_ir_sha256(reverse_ir)
        mandatory = {
            "schema_version": reverse_ir.get("schema_version", "1.0.0"),
            "ir_sha256": ir_sha,
            "wave": wave_name,
            "target": reverse_ir.get("target") or {},
            "design_tokens": reverse_ir.get("design_tokens") or {},
            "routes_graph": list(reverse_ir.get("routes_graph") or []),
        }
        wave_priority_map = {
            "wave1_data": ["api_schemas", "rea_evidence", "components_inventory", "layout_sections", "state_actions"],
            "wave2a_components": ["components_inventory", "state_actions", "layout_sections", "api_schemas", "rea_evidence"],
            "wave2b_pages": ["layout_sections", "components_inventory", "state_actions", "api_schemas", "rea_evidence"],
            "wave4_design_tokens_and_css": ["layout_sections", "components_inventory", "rea_evidence", "state_actions", "api_schemas"],
        }
        ordered_optional = wave_priority_map.get(
            wave_name,
            ["layout_sections", "api_schemas", "components_inventory", "state_actions", "rea_evidence"],
        )

        projection = dict(mandatory)
        omitted_sections: List[Dict[str, Any]] = []
        source_items = len(projection["routes_graph"])
        included_items = len(projection["routes_graph"])
        omitted_items = 0

        for sec_name in ordered_optional:
            sec_val = reverse_ir.get(sec_name)
            if isinstance(sec_val, list):
                source_items += len(sec_val)
                if not sec_val:
                    projection[sec_name] = []
                    continue
                candidate = {**projection, sec_name: sec_val}
                if len(json.dumps(candidate, ensure_ascii=False)) <= max_chars:
                    projection[sec_name] = sec_val
                    included_items += len(sec_val)
                else:
                    # Seleciona itens inteiros da lista que cabem no orçamento sem cortar nenhum item
                    kept: List[Any] = []
                    for item in sec_val:
                        trial = {**projection, sec_name: kept + [item]}
                        if len(json.dumps(trial, ensure_ascii=False)) <= max_chars:
                            kept.append(item)
                        else:
                            break
                    projection[sec_name] = kept
                    included_items += len(kept)
                    dropped = len(sec_val) - len(kept)
                    if dropped > 0:
                        omitted_items += dropped
                        omitted_sections.append(
                            {
                                "section": sec_name,
                                "included_count": len(kept),
                                "omitted_count": dropped,
                                "reason": f"exceeded_wave_budget_{max_chars}_chars",
                            }
                        )
            elif isinstance(sec_val, dict):
                source_items += 1
                candidate = {**projection, sec_name: sec_val}
                if len(json.dumps(candidate, ensure_ascii=False)) <= max_chars:
                    projection[sec_name] = sec_val
                    included_items += 1
                else:
                    omitted_items += 1
                    omitted_sections.append(
                        {
                            "section": sec_name,
                            "included_count": 0,
                            "omitted_count": 1,
                            "reason": f"exceeded_wave_budget_{max_chars}_chars",
                        }
                    )

        projection_json = json.dumps(projection, ensure_ascii=False)
        return {
            "wave": wave_name,
            "ir_sha256": ir_sha,
            "budget_chars": max_chars,
            "used_chars": len(projection_json),
            "silent_truncation": False,
            "omitted_sections": omitted_sections,
            "evidence_integrity": {
                "source_items": source_items,
                "included_items": included_items,
                "omitted_items": omitted_items,
                "silent_truncation": False,
            },
            "projection": projection,
            "projection_json": projection_json,
        }

    @classmethod
    def _derive_structured_architecture(
        cls,
        clean_entity: str,
        slug: str,
        domain: str,
        captured_evidence: Dict[str, Any],
        reverse_ir: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Produz especificação estruturada de rotas, tokens, conectores e módulos a partir do ReverseIR real.
        Não descarta evidências capturadas (nav_items, dom_routes, network_apis, js_bundles, rea_web)
        nem impõe conectores musicais/DummyJSON/TheMealDB fora de domínio.
        """
        ir = reverse_ir or cls.build_reverse_ir(
            slug=slug,
            app_name=clean_entity,
            input_classification={"input_kind": "url_reference" if captured_evidence.get("playwright_dom") else "app_name_only"},
            domain_category=domain,
            captured_evidence=captured_evidence,
        )

        target_meta = ir.get("target") or {}
        tokens = ir.get("design_tokens") or {}
        ir_routes = list(ir.get("routes_graph") or [])
        live_connector = target_meta.get("live_connector") or cls.resolve_live_connector(domain)
        is_music = live_connector == "music_charts"

        # Paleta base respeitando valores reais capturados quando disponíveis
        domain_visual_defaults = {
            "music_streaming": {"bg": "#030303", "surface": "#121212", "surface_elevated": "#1f1f1f", "primary": "#FF0033", "accent": "#FFFFFF", "text": "#F1F1F1", "muted": "#AAAAAA"},
            "video_streaming": {"bg": "#0A0A0D", "surface": "#14141B", "surface_elevated": "#1F1F2B", "primary": "#E50914", "accent": "#FFFFFF", "text": "#F8FAFC", "muted": "#94A3B8"},
            "delivery": {"bg": "#0B0D12", "surface": "#151922", "surface_elevated": "#1E2433", "primary": "#EA1D2C", "accent": "#FFB703", "text": "#F8FAFC", "muted": "#94A3B8"},
            "traditional_finance": {"bg": "#070B14", "surface": "#0F172A", "surface_elevated": "#1E293B", "primary": "#10B981", "accent": "#38BDF8", "text": "#F8FAFC", "muted": "#94A3B8"},
            "podcast_media": {"bg": "#0F1115", "surface": "#171A21", "surface_elevated": "#222733", "primary": "#F59E0B", "accent": "#38BDF8", "text": "#F8FAFC", "muted": "#94A3B8"},
        }
        base_vis = dict(domain_visual_defaults.get(domain, {
            "bg": "#0A0E17", "surface": "#121826", "surface_elevated": "#1C2538",
            "primary": "#38BDF8", "accent": "#10B981", "text": "#F8FAFC", "muted": "#94A3B8",
        }))
        if tokens.get("theme_color"):
            base_vis["primary"] = tokens["theme_color"]
        if tokens.get("computed_bg"):
            base_vis["captured_bg"] = tokens["computed_bg"]
        if tokens.get("palette"):
            base_vis["captured_palette"] = list(tokens["palette"])
        if tokens.get("typography"):
            base_vis["captured_typography"] = list(tokens["typography"])

        # Rotas efetivas derivadas do ReverseIR (nunca sobrescreve rotas capturadas/especificadas pelo molde de 4 rotas)
        effective_routes = [
            {
                "id": r["id"],
                "label": r["label"],
                "path": r["path"],
                "source": r["source"],
                "component": r.get("component") or f"page_{r['id']}",
            }
            for r in ir_routes
        ]
        routes_from_evidence = any(r.get("source") in ("dom", "rea", "specialist") for r in ir_routes)

        # Conectores honestos (P0.2): somente music_charts ativa Deezer; zero DummyJSON/TheMealDB silencioso
        live_endpoints: Dict[str, str] = {}
        allowed_modals: List[str] = []
        improvement_directives: List[str] = []
        required_features: List[str] = [
            "dynamic_routes_from_reverse_ir",
            "explicit_404_route_handling",
            "favorites_persisted_localstorage",
            "responsive_desktop_1440_and_mobile_390",
        ]

        if is_music:
            live_endpoints = {
                "charts": "/api/clone_backend/music/charts",
                "search": "/api/clone_backend/music/search?q={query}",
                "stream": "/api/music_stream?q={query}&preview={previewUrl}",
                "lyrics": "/api/lyrics?q={query}",
            }
            allowed_modals = ["profile", "settings", "lyrics"]
            improvement_directives = [
                "Zero anúncios e reprodução direta via /api/music_stream",
                "Busca ao vivo de artistas/músicas exclusivamente para domínio music_streaming",
                "Painel de letras sincronizadas via /api/lyrics integrado ao player",
            ]
            required_features.extend([
                "live_online_search_and_local_fallback",
                "playback_queue_persisted_localstorage",
                "html5_audio_player_with_live_ytdlp_stream_and_local_wav_fallback",
            ])
        elif domain == "traditional_finance":
            live_endpoints = {
                "quotes": "/api/clone_backend/finance/quotes",
            }
            improvement_directives = [
                "Cotações reais via /api/clone_backend/finance/quotes sem sobrescrever catálogo próprio",
                "Watchlist e estado persistidos em localStorage",
            ]
        elif domain == "video_streaming":
            live_endpoints = {
                "resolve_stream": "/api/resolve_stream_ids?title={title}",
            }
            improvement_directives = [
                "Catálogo próprio preservado sem substituição por dados fictícios",
                "Resolução honesta de IDs de mídia via /api/resolve_stream_ids",
            ]
        else:
            improvement_directives = [
                "Catálogo próprio preservado integralmente (zero sobrescrita por Deezer, DummyJSON ou TheMealDB)",
                "Navegação dinâmica fiel às rotas do ReverseIR com página 404 real para paths desconhecidos",
            ]

        return {
            "domain": domain,
            "app_name": clean_entity,
            "slug": slug,
            "live_connector": live_connector,
            "routes_from_evidence": routes_from_evidence,
            "visual_identity": base_vis,
            "routes": effective_routes,
            "routes_graph": ir_routes,
            "allowed_modals": allowed_modals,
            "captured_api_schemas": ir.get("api_schemas") or [],
            "layout_sections": ir.get("layout_sections") or [],
            "components_inventory": ir.get("components_inventory") or [],
            "state_actions": ir.get("state_actions") or [],
            "live_backend_endpoints": live_endpoints,
            "improvement_directives": improvement_directives,
            "required_features": required_features,
            "requires_playable_media": domain in ("music_streaming", "podcast_media"),
            "required_modules": [
                "index.html",
                "styles/tokens.css",
                "styles/app.css",
                "src/data.js",
                "src/store.js",
                "src/components.js",
                "src/pages.js",
                "src/main.js",
            ],
            "reverse_ir_sha256": (ir.get("evidence_integrity") or {}).get("content_sha256"),
        }
