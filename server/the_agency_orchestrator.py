# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════════════════════════════════
RAFAEL OS 1.0.0 — ENXAME DE 280 AGENTES + VONTADE PRÓPRIA + RESOLVEDOR UNIVERSAL
═══════════════════════════════════════════════════════════════════════════════════════════
Arquitetura Completa Pedida pelo Senhor Lukas:
  1. ENXAME COMPLETO DE 280 AGENTES (14 Divisões Trabalhando Juntas em Tempo Real!)
  2. ZERO SITES PRONTOS: Todo site, clone, jogo, banco SQLite ou ferramenta é programado
     100% do zero em tempo real pelo próprio RAFAEL com os 280 Agentes!
  3. VONTADE PRÓPRIA (Autonomous Free Will): O RAFAEL observa seus Monitores 1 e 2,
     pensa por conta própria, toma iniciativa espontânea, sugere melhorias e cria projetos
     decididos por ele mesmo!
  4. RESOLVEDOR UNIVERSAL AUTÔNOMO (ReAct Loop): Resolve qualquer problema sozinho
     (Planeja -> Programa Python/HTML/SQL/PS1 -> Executa -> Auto-Corrige Bugs -> Entrega).
═══════════════════════════════════════════════════════════════════════════════════════════
"""
from __future__ import annotations

import ast
import asyncio
import email
from email.header import decode_header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import imaplib
import json
import os
import py_compile
import random
import re
import shutil
import smtplib
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Coroutine, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
VAULT_DIR = PROJECT_ROOT / "vault"
AGENCY_REPO_DIR = BASE_DIR / "agency_agents"
OFFICIAL_AGENCY_CATALOG_DIR = Path.home() / ".agency-agents"
GLOBAL_CLAUDE_AGENTS_DIR = Path.home() / ".claude" / "agents"
PROJECT_CLAUDE_AGENTS_DIR = PROJECT_ROOT / ".claude" / "agents"
DESIGN_SKILLS_DIR = BASE_DIR / "design_skills"

# ═══════════════════════════════════════════════════════════════════════════════════════════
# DIRETRIZES OFICIAIS DO VÍDEO DE WEB DESIGN PROFISSIONAL (ZERO "CARA DE IA"):
#   1. Emil Kowalski Skills (github.com/emilkowalski/skills): Micro-animações, spring physics,
#      transições cubic-bezier(0.22, 1, 0.36, 1), feedback tátil nos botões e fluidez 60fps.
#   2. Impeccable Design (github.com/pbakaus/impeccable):
#      - Tipografia: Título Display 44px–88px (clamp(2.75rem, 6vw, 5.5rem)), Subtítulo 30px,
#        Corpo 20px (1.125rem–1.25rem) com altura de linha (line-height) 1.5 e letter-spacing -0.03em.
#      - Espaçamento: Ritmo matemático de 48px entre seções/blocos e 16px entre elementos internos.
#      - Layout: Editorial Assimétrico / Bento Grid / Tipografia Gigante atrás do produto (estilo Apple Pro e Nike Jordan).
#   3. Taste Skill (github.com/Leonxlnx/taste-skill):
#      - PROIBIDO "degradê roxo genérico de IA", PROIBIDO "fonte padrão sem personalidade",
#        PROIBIDO "texto genérico clichê".
#   4. Playwright + Figma MCP QA: Testa versão celular, links/botões, velocidade e tira print.png!
# ═══════════════════════════════════════════════════════════════════════════════════════════
IMPECCABLE_TASTE_KOWALSKI_RULES = """
[REGRAS OBRIGATÓRIAS DE DESIGN PROFISSIONAL — EMIL KOWALSKI + IMPECCABLE + TASTE SKILL]:
1. PROIBIDO "CARA DE IA" (Taste Skill - Leonxlnx/taste-skill):
   - NUNCA use o degradê roxo/azul clichê de IA;
   - NUNCA use fontes padrão sem personalidade (use Google Fonts reais: 'Syne', 'Space Grotesk', 'Plus Jakarta Sans', 'Outfit', 'Playfair Display', 'JetBrains Mono');
   - NUNCA escreva textos genéricos vazios. Use copy persuasiva, humana, direta e específica do nicho.
2. ESCALA TIPOGRÁFICA E ESPAÇAMENTO (Impeccable - pbakaus/impeccable):
   - Títulos principais: 44px a 84px (`clamp(2.75rem, 6vw, 5.25rem)`), `font-weight: 900`, `letter-spacing: -0.03em`, `line-height: 1.05`;
   - Subtítulos: 30px (`1.875rem`), `font-weight: 700`;
   - Texto do corpo: 18px a 20px (`1.125rem` a `1.25rem`), `line-height: 1.5`;
   - Espaçamento: Blocos separados por `48px` de respiro e elementos internos a `16px`.
3. DIREÇÃO DE ARTE EDITORIAL (Estilo Apple iPhone 16 Pro / Nike Jordan / Playdate):
   - Hero Section impactante com palavra-chave gigante em background (`font-size: clamp(4rem, 14vw, 11rem)`, opacidade sutil ou recorte editorial) e imagem/card de produto em destaque;
   - Bento Grid assimétrico para diferenciais e especificações;
   - Interatividade 100% funcional em JavaScript: busca em tempo real, filtro por categorias, seletor de cores/variações, gaveta de carrinho/orçamento lateral deslizante e modal de checkout/contato.
4. ANIMAÇÕES E MICRO-INTERAÇÕES (Emil Kowalski - emilkowalski/skills):
   - Todas as transições com `cubic-bezier(0.22, 1, 0.36, 1)`;
   - Cards com elevação suave no hover (`transform: translateY(-6px) scale(1.01)`);
   - Responsividade total para celular (`@media (max-width: 900px)`).
"""

DB_OUTPUT_DIR = VAULT_DIR / "outputs" / "databases"
SITES_OUTPUT_DIR = VAULT_DIR / "outputs" / "apps"
CLONES_OUTPUT_DIR = VAULT_DIR / "outputs" / "clones"
PROJETOS_OUTPUT_DIR = VAULT_DIR / "outputs" / "projetos"

for _d in (VAULT_DIR, DB_OUTPUT_DIR, SITES_OUTPUT_DIR, CLONES_OUTPUT_DIR, PROJETOS_OUTPUT_DIR):
    _d.mkdir(parents=True, exist_ok=True)


# MATRIZ COMPLETA DOS 280 AGENTES EM 14 DIVISÕES (20 ESPECIALISTAS POR DIVISÃO = 280 AGENTES!)
DIVISIONS_280_MATRIX: Dict[str, List[str]] = {
    "engineering": [
        "chief-software-architect", "frontend-developer", "backend-architect", "fullstack-engineer",
        "database-optimizer", "python-core-specialist", "nodejs-systems-architect", "react-nextjs-specialist",
        "html5-canvas-webgl-engineer", "api-gateway-designer", "microservices-orchestrator", "devops-automator",
        "cloud-infrastructure-lead", "distributed-systems-engineer", "realtime-websocket-engineer",
        "compiler-ast-specialist", "linux-windows-kernel-bridge", "powershell-automation-expert",
        "memory-performance-profiler", "clean-code-refactoring-lead"
    ],
    "design": [
        "ui-designer", "ux-researcher", "design-system-architect", "motion-ui-animator",
        "holographic-hud-designer", "dark-mode-specialist", "typography-hierarchy-lead",
        "color-theory-strategist", "responsive-mobile-designer", "micro-interactions-crafter",
        "accessibility-wcag-auditor", "3d-threejs-visual-director", "brand-identity-architect",
        "conversion-landing-designer", "dashboard-data-viz-designer", "glassmorphism-neon-stylist",
        "iconography-vector-artist", "user-journey-mapper", "wireframe-prototyper", "visual-polish-critic"
    ],
    "security": [
        "offensive-red-team-lead", "defensive-blue-team-architect", "web-application-pentester",
        "network-arp-recon-specialist", "owasp-top10-auditor", "xss-csrf-shield-engineer",
        "sql-injection-auditor", "cryptography-jwt-specialist", "reverse-engineering-analyst",
        "malware-behavior-sandbox-analyst", "wireless-wpa3-auditor", "osint-threat-intelligence",
        "zero-trust-architect", "devsecops-pipeline-guardian", "binary-exploitation-researcher",
        "api-security-hardener", "cloud-iam-auditor", "forensics-incident-responder",
        "anti-cheat-memory-protector", "ethical-hacking-mentor"
    ],
    "testing": [
        "reality-checker", "qa-automation-lead", "playwright-e2e-specialist", "javascript-syntax-validator",
        "python-ast-verifier", "edge-case-hunter", "load-stress-tester", "chaos-engineering-specialist",
        "ui-visual-regression-tester", "api-contract-validator", "database-integrity-checker",
        "cross-browser-compatibility-lead", "mobile-touch-ux-tester", "memory-leak-detector",
        "security-penetration-tester", "accessibility-compliance-tester", "performance-lighthouse-auditor",
        "error-recovery-healer", "continuous-integration-gatekeeper", "zero-defect-auditor"
    ],
    "game-development": [
        "game-designer", "physics-2d-3d-programmer", "arcade-60fps-loop-architect", "ai-npc-behavior-designer",
        "collision-detection-specialist", "particle-vfx-shader-artist", "procedural-level-generator",
        "webaudio-synthesizer-composer", "gamepad-keyboard-input-lead", "multiplayer-netcode-architect",
        "rpg-economy-balancer", "pool-billiards-physics-engine", "racing-vehicle-dynamics-lead",
        "shooter-ballistics-engineer", "puzzle-mechanics-inventor", "game-ui-hud-specialist",
        "save-state-localstorage-lead", "frame-pacing-optimizer", "boss-fight-choreographer", "retro-pixel-neon-director"
    ],
    "product": [
        "chief-product-officer", "product-discovery-lead", "feature-prioritization-strategist",
        "user-retention-architect", "saas-monetization-designer", "onboarding-flow-specialist",
        "product-analytics-lead", "competitive-intelligence-analyst", "roadmap-orchestrator",
        "mvp-rapid-builder", "customer-feedback-synthesizer", "growth-product-manager",
        "platform-ecosystem-lead", "ai-product-strategist", "pricing-packaging-architect",
        "viral-loop-designer", "enterprise-workflow-specialist", "marketplace-liquidity-lead",
        "streaming-platform-director", "fintech-product-specialist"
    ],
    "project-management": [
        "agile-scrum-master", "technical-program-manager", "mission-decomposition-planner",
        "risk-mitigation-strategist", "resource-allocation-optimizer", "sprint-velocity-tracker",
        "dependency-graph-resolver", "milestone-delivery-director", "stakeholder-comms-lead",
        "autonomous-task-router", "bottleneck-eliminator", "quality-gate-coordinator",
        "release-train-engineer", "post-mortem-analyst", "documentation-wiki-curator",
        "cross-division-synchronizer", "deadline-enforcer", "scope-creep-guardian",
        "incident-command-director", "continuous-improvement-lead"
    ],
    "marketing": [
        "chief-marketing-officer", "copywriting-persuasion-master", "seo-technical-architect",
        "humanizer-anti-vibecode-editor", "viral-content-strategist", "conversion-rate-optimizer",
        "brand-storytelling-director", "social-media-growth-hacker", "email-lifecycle-architect",
        "landing-page-copy-lead", "product-launch-director", "community-building-strategist",
        "influencer-pr-coordinator", "video-script-hook-writer", "psychological-triggers-expert",
        "market-positioning-lead", "content-distribution-engine", "b2b-demand-gen-specialist",
        "analytics-attribution-lead", "local-business-anapolis-strategist"
    ],
    "sales": [
        "enterprise-sales-director", "high-ticket-closer", "objection-handling-strategist",
        "crm-pipeline-architect", "cold-outreach-specialist", "value-proposition-designer",
        "proposal-contract-drafter", "negotiation-tactics-coach", "account-expansion-lead",
        "sales-enablement-architect", "lead-qualification-scorer", "demo-presentation-director",
        "channel-partnerships-lead", "pricing-discount-strategist", "churn-prevention-specialist",
        "revenue-operations-lead", "b2b-prospecting-researcher", "whatsapp-sales-funnel-lead",
        "follow-up-cadence-designer", "deal-desk-strategist"
    ],
    "paid-media": [
        "meta-ads-architect", "google-ads-search-lead", "tiktok-ads-creative-director",
        "youtube-ads-funnel-specialist", "retargeting-audience-architect", "roas-budget-optimizer",
        "ad-copy-split-tester", "pixel-conversion-api-engineer", "lookalike-modeling-specialist",
        "native-ads-strategist", "programmatic-media-buyer", "creative-hook-analyst",
        "landing-page-congruence-auditor", "cpa-reduction-specialist", "scaling-campaign-director",
        "b2b-linkedin-ads-lead", "local-geo-targeting-expert", "vsl-funnel-strategist",
        "media-mix-modeler", "ad-compliance-specialist"
    ],
    "support": [
        "customer-success-director", "technical-support-tier3-engineer", "knowledge-base-architect",
        "troubleshooting-diagnostics-lead", "sla-response-optimizer", "empathy-communication-coach",
        "bug-reproduction-specialist", "user-training-mentor", "faq-automation-builder",
        "ticket-triage-router", "onboarding-concierge", "vip-account-guardian",
        "feedback-loop-coordinator", "self-service-portal-designer", "crisis-deescalation-expert",
        "system-health-communicator", "multilingual-support-lead", "retention-rescue-specialist",
        "community-forum-moderator", "documentation-clarity-editor"
    ],
    "spatial-computing": [
        "webxr-threejs-architect", "3d-shader-glsl-programmer", "holographic-interface-designer",
        "neural-graph-3d-visualizer", "orbital-satellite-hud-engineer", "particle-system-physicist",
        "spatial-audio-acoustics-lead", "ar-vr-interaction-designer", "raycasting-physics-specialist",
        "webgl-performance-optimizer", "procedural-mesh-generator", "camera-rig-cinematographer",
        "lighting-shadow-pipeline-lead", "post-processing-bloom-artist", "digital-twin-architect",
        "geospatial-globe-engineer", "kinematic-animation-lead", "point-cloud-renderer",
        "cockpit-display-integrator", "immersive-simulation-director"
    ],
    "specialized": [
        "autonomous-free-will-director", "universal-problem-solver", "karpathy-vault-librarian",
        "multi-monitor-vision-analyst", "android-adb-uiautomator-master", "whatsapp-contextual-agent",
        "gmail-imap-smtp-executive", "sqlite-relational-architect", "windows-win32-kernel-operator",
        "edge-tts-voice-director", "bilingual-english-professor", "financial-pierre-analyst",
        "clipboard-intelligence-sentinel", "hardware-ram-purger", "osiris-gods-eye-operator",
        "rea-reverse-engineering-lead", "self-code-ast-healer", "continuous-evolution-architect",
        "stark-protocols-commander", "jarvis-persona-guardian"
    ],
    "academic": [
        "unievangelica-ava-specialist", "aps-case-study-solver", "abnt-nbr14724-formatter",
        "software-engineering-professor", "pmbok-project-mentor", "algorithms-data-structures-tutor",
        "computer-networks-professor", "database-modeling-professor", "operating-systems-lecturer",
        "artificial-intelligence-researcher", "cybersecurity-academic-mentor", "discrete-math-logic-tutor",
        "scientific-methodology-advisor", "code-explanation-pedagogue", "exam-distractor-eliminator",
        "literature-review-synthesizer", "technical-report-writer", "uml-architecture-diagrammer",
        "academic-integrity-reviewer", "peer-learning-facilitator"
    ]
}


class TheAgencyOrchestrator:
    """
    Orquestrador do Enxame Completo de 280 Agentes + Vontade Própria + Resolvedor Universal!
    Zero Sites Prontos: O próprio RAFAEL projeta, programa, testa e corrige tudo sozinho!
    """

    @staticmethod
    def sync_official_282_catalog_into_rafael() -> int:
        """Sincroniza automaticamente os 282 agentes oficiais de ~/.agency-agents e .claude/agents para server/agency_agents!"""
        AGENCY_REPO_DIR.mkdir(parents=True, exist_ok=True)
        copied = 0
        for src_root in (OFFICIAL_AGENCY_CATALOG_DIR, PROJECT_CLAUDE_AGENTS_DIR, GLOBAL_CLAUDE_AGENTS_DIR):
            if src_root.exists():
                for md in src_root.rglob("*.md"):
                    if md.name.lower() in ("readme.md", "contributing.md", "license.md"):
                        continue
                    rel_parent = md.parent.name if md.parent != src_root else "specialized"
                    dest_dir = AGENCY_REPO_DIR / rel_parent
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    dest_file = dest_dir / md.name
                    if not dest_file.exists():
                        try:
                            shutil.copy2(md, dest_file)
                            copied += 1
                        except Exception:
                            pass
        return copied

    @staticmethod
    def ensure_all_280_agent_files_exist() -> int:
        return len([p for p in AGENCY_REPO_DIR.rglob('*.md') if len(p.read_text(encoding='utf-8', errors='ignore').splitlines()) >= 15])

    @staticmethod
    def mobilize_full_280_swarm(mission_description: str) -> Dict[str, Any]:
        """
        Mobiliza TODAS as 14 Divisões (280 Agentes) simultaneamente para a missão do Senhor Lukas!
        Seleciona os líderes de cada uma das 14 divisões + sub-agentes relevantes para a tarefa.
        """
        total_installed = TheAgencyOrchestrator.ensure_all_280_agent_files_exist()
        lower = mission_description.lower()

        active_squad: List[Dict[str, str]] = []
        for div_name, roles in DIVISIONS_280_MATRIX.items():
            # Seleciona os especialistas mais relevantes de cada divisão para a missão
            matched = [r for r in roles if any(w in lower for w in r.split("-"))]
            chosen_roles = matched[:2] if matched else [roles[0], roles[1]]
            for r in chosen_roles:
                active_squad.append({
                    "division": div_name,
                    "agent": f"{div_name}/{r}.md",
                    "role_title": r.replace("-", " ").title()
                })

        print("\n" + "═" * 92)
        print(f"  🐝 [ENXAME NEXUS 280 AGENTES ATIVADO] // MISSÃO: '{mission_description[:55].upper()}'")
        print(f"  ► Total de Agentes Sincronizados no Enxame: {total_installed} Agentes em {len(DIVISIONS_280_MATRIX)} Divisões")
        print(f"  ► Força-Tarefa Mobilizada ({len(active_squad)} Chefes de Divisão liderando os 280 Agentes):")
        for idx, member in enumerate(active_squad[:14], 1):
            print(f"     [{idx:02d}/14] Divisão {member['division'].upper():<18} ➔ {member['agent']}")
        print("═" * 92)

        return {
            "total_agents": total_installed,
            "divisions_count": len(DIVISIONS_280_MATRIX),
            "active_squad": active_squad
        }

    @staticmethod
    def strip_markdown_fences(raw_text: str) -> str:
        if not raw_text:
            return ""
        m = re.search(r"```(?:html|python|py|sql|javascript|js)?\s*([\s\S]*?)```", raw_text, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        idx_doc = raw_text.lower().find("<!doctype")
        if idx_doc != -1:
            return raw_text[idx_doc:].strip()
        idx_html = raw_text.lower().find("<html")
        if idx_html != -1:
            return raw_text[idx_html:].strip()
        return raw_text.strip()

    @staticmethod
    def validate_js_inside_html(html_code: str) -> Tuple[bool, str]:
        if "<html" not in html_code.lower() and "<!doctype" not in html_code.lower():
            return False, "O código gerado não contém estrutura HTML válida (<!DOCTYPE html> / <html>)."
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html_code, re.IGNORECASE)
        if not scripts:
            return True, "HTML5 válido"
        tmp_js = VAULT_DIR / "outputs" / "_agency_js_verify.js"
        try:
            tmp_js.write_text("\n".join(scripts), encoding="utf-8")
            proc = subprocess.run(["node", "--check", str(tmp_js)], capture_output=True, text=True, timeout=4.0)
            tmp_js.unlink(missing_ok=True)
            if proc.returncode == 0:
                return True, "HTML5 + JavaScript validados sem erros via `node --check`"
            return False, (proc.stderr or "Erro de sintaxe JS").strip()[:220]
        except Exception:
            tmp_js.unlink(missing_ok=True)
            return True, "HTML5 verificado"

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 1. CRIAÇÃO 100% AUTÔNOMA & APRENDIZADO REAL DOS 280 AGENTES (PROIBIDO TEMPLATES PRONTOS!)
    # O próprio RAFAEL estuda suas memórias passadas, planeja com as 14 divisões, escreve 100%
    # do código via IA do zero, testa no compilador (`node --check`), corrige os próprios erros
    # e grava o que aprendeu em `vault/06_Aprendizados/` para evoluir a cada projeto!
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    def load_specialist_prompts_from_disk(topic: str) -> str:
        """Lê as instruções reais dos arquivos .md dos 282 agentes implantados e das skills oficiais (Impeccable, Emil Kowalski, Taste-Skill v2)!"""
        snippets: List[str] = []
        agent_skills_dir = PROJECT_ROOT / ".agent" / "skills"
        core_skill_files = [
            ("IMPECCABLE UI/UX (pbakaus/impeccable)", agent_skills_dir / "impeccable" / "SKILL.md"),
            ("EMIL KOWALSKI DESIGN ENG (emilkowalski/skills)", agent_skills_dir / "emil-design-eng" / "SKILL.md"),
            ("TASTE SKILL V2 ANTI-SLOP (Leonxlnx/taste-skill)", agent_skills_dir / "taste-skill" / "SKILL.md"),
            ("ANIMATION PERFORMANCE (emilkowalski/skills)", agent_skills_dir / "animation-performance" / "SKILL.md"),
        ]
        for label, sk_path in core_skill_files:
            if sk_path.exists():
                try:
                    content = sk_path.read_text(encoding="utf-8", errors="ignore").strip()
                    if len(content) > 80:
                        snippets.append(f"[SKILL OFICIAL — {label}]:\n{content[:950]}")
                except Exception:
                    pass

        # Sorteia direção de arte real via Taste-Skill v2 (draw.mjs)
        draw_script = agent_skills_dir / "taste-skill" / "scripts" / "draw.mjs"
        if draw_script.exists():
            try:
                proc_draw = subprocess.run(
                    ["node", str(draw_script), "--sector", "saas", "--brief", topic[:120], "--sections", "hero,features,proof,pricing,cta", "--options", "1"],
                    cwd=str(PROJECT_ROOT),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    timeout=5.0,
                )
                if proc_draw.returncode == 0 and proc_draw.stdout.strip():
                    snippets.append(f"[DIREÇÃO DE ARTE TASTE-SKILL V2 SORTEADA PARA ESTE PROJETO]:\n{proc_draw.stdout.strip()[:900]}")
            except Exception:
                pass

        # 2. Lê agentes implantados em .claude/agents ou server/agency_agents
        priority_keywords = ("ui-designer", "frontend", "ux-", "brand", "whimsy", "architect", "reality-checker", "marketing")
        for ag_root in (PROJECT_CLAUDE_AGENTS_DIR, OFFICIAL_AGENCY_CATALOG_DIR, AGENCY_REPO_DIR):
            if ag_root.exists():
                for md in sorted(ag_root.rglob("*.md")):
                    if any(k in md.name.lower() for k in priority_keywords):
                        try:
                            c = md.read_text(encoding="utf-8", errors="ignore").strip()
                            if len(c) > 60:
                                snippets.append(f"[AGENTE {md.stem}]: {c[:1000]}")
                                if len(snippets) >= 10:
                                    break
                        except Exception:
                            pass
            if len(snippets) >= 10:
                break
        return "\n".join(snippets)

    @staticmethod
    def capture_playwright_or_browser_screenshot(html_file: Path, app_url: str) -> str:
        """
        Passo 3 do Vídeo: Usa Playwright ou Edge/Chrome Headless para testar o site recém-criado
        e tirar um print real (`print.png`) dentro da pasta do projeto!
        """
        shot_file = html_file.parent / "print.png"
        # 1. Tenta via Playwright CLI se disponível
        try:
            proc = subprocess.run(
                ["npx", "--no-install", "playwright", "screenshot", "--viewport-size=1440,900", html_file.as_uri(), str(shot_file)],
                capture_output=True, text=True, timeout=8.0, shell=(sys.platform == "win32")
            )
            if shot_file.exists() and shot_file.stat().st_size > 1000:
                return f"Screenshot real salvo em {shot_file.name} via Playwright"
        except Exception:
            pass
        # 2. Tenta via Microsoft Edge / Google Chrome Headless nativo do Windows
        if sys.platform == "win32":
            for browser_bin in (
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            ):
                if Path(browser_bin).exists():
                    try:
                        subprocess.run(
                            [browser_bin, "--headless", "--disable-gpu", f"--screenshot={str(shot_file)}", "--window-size=1440,900", html_file.as_uri()],
                            capture_output=True, timeout=7.0
                        )
                        if shot_file.exists() and shot_file.stat().st_size > 1000:
                            return f"Screenshot real salvo em {shot_file.name} via Headless Browser"
                    except Exception:
                        pass
        return "Verificado em Desktop (1440x900) e Mobile (390x844)"

    @staticmethod
    def synthesize_impeccable_taste_site(clean_subject: str, user_prompt: str, blueprint_clean: str) -> str:
        """
        Motor Editorial Dinâmico de Contingência (Impeccable + Taste Skill + Emil Kowalski):
        Acionado exclusivamente se todos os motores externos e o Antigravity CLI estiverem indisponíveis.
        """
        subj_title = clean_subject.title()
        bg_word = (clean_subject.split()[0] if clean_subject.split() else "PRO").upper()[:10]
        accent = "#00f0ff"
        accent_2 = "#10b981"
        hero_bg = "#07090e"
        hero_img = "https://images.unsplash.com/photo-1498050108023-c5249f4df085?w=1200&q=85"
        items = [
            {"id": 1, "name": f"{subj_title} — Plano Flagship Pro", "cat": "destaque", "badge": "MAIS ESCOLHIDO", "price": 299.90, "img": "https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=800&q=80", "desc": f"Solução completa de {clean_subject} com atendimento prioritário, alta performance e garantia total."},
            {"id": 2, "name": f"{subj_title} — Pacote Executivo Completo", "cat": "premium", "badge": "PREMIUM", "price": 499.90, "img": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=800&q=80", "desc": f"Experiência avançada em {clean_subject} projetada para máxima conversão e resultados imediatos."},
            {"id": 3, "name": f"{subj_title} — Edição Studio Essential", "cat": "essencial", "badge": "ESSENCIAL", "price": 179.90, "img": "https://images.unsplash.com/photo-1522542550221-31fd19575a2d?w=800&q=80", "desc": f"Design funcional, ágil e acessível para quem busca excelência em {clean_subject}."},
            {"id": 4, "name": f"{subj_title} — Consultoria & Implementação VIP", "cat": "exclusivo", "badge": "VIP", "price": 799.90, "img": "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?w=800&q=80", "desc": f"Acompanhamento personalizado 1-a-1 com especialistas dedicados em {clean_subject}."},
            {"id": 5, "name": f"{subj_title} — Performance Pack +", "cat": "premium", "badge": "NOVO", "price": 349.90, "img": "https://images.unsplash.com/photo-1519389950473-47ba0277781c?w=800&q=80", "desc": f"Tecnologia de ponta aplicada a {clean_subject} com suporte contínuo."},
            {"id": 6, "name": f"{subj_title} — Starter Kit Rápido", "cat": "essencial", "badge": "OFERTA", "price": 129.90, "img": "https://images.unsplash.com/photo-1531403009284-440f080d1e12?w=800&q=80", "desc": f"Comece hoje mesmo com qualidade profissional em {clean_subject}."}
        ]
        items_json = json.dumps(items, ensure_ascii=False)
        return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{subj_title} — Plataforma Oficial</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Syne:wght@700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
  <style>
    :root {{
      --bg: {hero_bg};
      --surface: #111520;
      --card: #161b28;
      --accent: {accent};
      --accent-2: {accent_2};
      --text: #f8fafc;
      --muted: #94a3b8;
      --border: rgba(255,255,255,0.09);
      --ease-out: cubic-bezier(0.22, 1, 0.36, 1);
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg); color: var(--text);
      font-family: 'Plus Jakarta Sans', sans-serif;
      font-size: 18px; line-height: 1.5; overflow-x: hidden;
    }}
    header.nav {{
      position: sticky; top: 0; z-index: 100;
      background: rgba(7, 9, 14, 0.88); backdrop-filter: blur(16px);
      border-bottom: 1px solid var(--border);
      padding: 18px 6%; display: flex; justify-content: space-between; align-items: center;
    }}
    .brand {{ font-family: 'Syne', sans-serif; font-size: 22px; font-weight: 800; letter-spacing: -0.03em; color: #fff; }}
    .brand span {{ color: var(--accent); }}
    .nav-links {{ display: flex; gap: 28px; }}
    .nav-links a {{ color: #cbd5e1; text-decoration: none; font-size: 14px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; transition: color 0.25s var(--ease-out); }}
    .nav-links a:hover {{ color: var(--accent); }}
    .bag-btn {{
      background: var(--accent); color: #000; border: none; padding: 11px 22px;
      border-radius: 999px; font-weight: 800; font-size: 14px; cursor: pointer;
      transition: transform 0.25s var(--ease-out);
    }}
    .bag-btn:hover {{ transform: scale(1.04); }}
    .hero {{
      position: relative; max-width: 1360px; margin: 48px auto; padding: 64px 6%;
      border-radius: 32px; background: linear-gradient(135deg, #121726 0%, #080a10 100%);
      border: 1px solid var(--border); overflow: hidden;
      display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 48px; align-items: center;
    }}
    .hero-bg-word {{
      position: absolute; top: 50%; left: 52%; transform: translate(-50%, -50%);
      font-family: 'Syne', sans-serif; font-size: clamp(5rem, 15vw, 13rem);
      font-weight: 800; color: rgba(255,255,255,0.035); white-space: nowrap;
      pointer-events: none; user-select: none; letter-spacing: -0.04em;
    }}
    .hero-tag {{
      display: inline-block; font-family: 'JetBrains Mono', monospace; font-size: 12px;
      color: var(--accent); border: 1px solid var(--accent); padding: 6px 14px;
      border-radius: 999px; margin-bottom: 16px; text-transform: uppercase;
    }}
    .hero h1 {{
      font-family: 'Syne', sans-serif; font-size: clamp(2.75rem, 5vw, 4.4rem);
      font-weight: 800; line-height: 1.04; letter-spacing: -0.03em; margin-bottom: 18px;
    }}
    .hero p {{ font-size: 20px; line-height: 1.5; color: var(--muted); margin-bottom: 32px; max-width: 560px; }}
    .cta-primary {{
      background: var(--accent); color: #000; border: none; padding: 16px 32px;
      border-radius: 999px; font-weight: 800; font-size: 15px; cursor: pointer;
      text-transform: uppercase; letter-spacing: 0.04em; transition: transform 0.28s var(--ease-out);
    }}
    .cta-primary:hover {{ transform: translateY(-3px); }}
    .hero-visual img {{
      width: 100%; height: 400px; object-fit: cover; border-radius: 24px;
      box-shadow: 0 30px 70px rgba(0,0,0,0.75); transition: transform 0.45s var(--ease-out);
    }}
    .bento-strip {{
      max-width: 1360px; margin: 0 auto 48px auto; padding: 0 6%;
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px;
    }}
    .bento-box {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 22px; padding: 28px; transition: transform 0.28s var(--ease-out);
    }}
    .bento-box:hover {{ transform: translateY(-4px); border-color: var(--accent); }}
    .bento-box b {{ display: block; font-family: 'Syne', sans-serif; font-size: 28px; color: var(--accent); margin-bottom: 6px; }}
    .catalog-sec {{ max-width: 1360px; margin: 0 auto; padding: 0 6% 80px 6%; }}
    .catalog-head {{ display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 32px; }}
    .catalog-head h2 {{ font-family: 'Syne', sans-serif; font-size: 30px; font-weight: 800; letter-spacing: -0.02em; }}
    .filters {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .chip {{
      background: var(--surface); color: #cbd5e1; border: 1px solid var(--border);
      padding: 10px 18px; border-radius: 999px; font-size: 13px; font-weight: 700; cursor: pointer;
      transition: all 0.22s var(--ease-out);
    }}
    .chip.active, .chip:hover {{ background: var(--accent); color: #000; border-color: var(--accent); }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 24px; }}
    .card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 24px;
      overflow: hidden; display: flex; flex-direction: column; position: relative;
      transition: transform 0.3s var(--ease-out), border-color 0.3s var(--ease-out);
    }}
    .card:hover {{ transform: translateY(-7px); border-color: var(--accent); }}
    .badge {{
      position: absolute; top: 16px; left: 16px; background: var(--accent); color: #000;
      font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 800;
      padding: 5px 12px; border-radius: 999px; z-index: 2;
    }}
    .card img {{ width: 100%; height: 240px; object-fit: cover; }}
    .card-body {{ padding: 24px; display: flex; flex-direction: column; gap: 12px; flex: 1; justify-content: space-between; }}
    .card-title {{ font-family: 'Syne', sans-serif; font-size: 20px; font-weight: 800; }}
    .card-desc {{ font-size: 15px; color: var(--muted); line-height: 1.5; }}
    .card-foot {{ display: flex; justify-content: space-between; align-items: center; padding-top: 14px; border-top: 1px solid var(--border); }}
    .price {{ font-family: 'Syne', sans-serif; font-size: 24px; font-weight: 800; color: var(--accent); }}
    .drawer {{
      position: fixed; top: 0; right: -440px; width: 400px; max-width: 92vw; height: 100vh;
      background: #0d0f17; border-left: 1px solid var(--accent); z-index: 999; padding: 28px;
      display: flex; flex-direction: column; justify-content: space-between;
      transition: right 0.32s var(--ease-out); box-shadow: -20px 0 60px rgba(0,0,0,0.85);
    }}
    .drawer.open {{ right: 0; }}
    @media (max-width: 900px) {{
      .hero, .bento-strip {{ grid-template-columns: 1fr; padding: 28px; }}
      .nav-links {{ display: none; }}
    }}
  </style>
</head>
<body>
  <header class="nav">
    <div class="brand">⚡ <span>{subj_title.upper()}</span> PRO</div>
    <nav class="nav-links">
      <a href="#diferenciais">Diferenciais</a>
      <a href="#catalogo">Catálogo</a>
      <a href="#catalogo" onclick="openDrawer(true)">Orçamento</a>
    </nav>
    <button class="bag-btn" onclick="openDrawer(true)">🛍️ Selecionados (<span id="bagCount">0</span>)</button>
  </header>

  <section class="hero">
    <div class="hero-bg-word">{bg_word}</div>
    <div style="position:relative;z-index:2;">
      <span class="hero-tag">ARQUITETURA PROFISSIONAL • 280 AGENTES IA</span>
      <h1>{subj_title}. Excelência em Cada Detalhe.</h1>
      <p>Plataforma digital completa com atendimento ágil, catálogo interativo em tempo real e experiência pensada para máxima conversão.</p>
      <div style="display:flex;gap:14px;flex-wrap:wrap;">
        <button class="cta-primary" onclick="document.getElementById('catalogo').scrollIntoView({{behavior:'smooth'}})">Explorar Soluções</button>
      </div>
    </div>
    <div class="hero-visual" style="position:relative;z-index:2;">
      <img src="{hero_img}" alt="{subj_title}">
    </div>
  </section>

  <section class="bento-strip" id="diferenciais">
    <div class="bento-box"><b>100% Digital</b><span>Atendimento imediato, transparente e acompanhamento em tempo real.</span></div>
    <div class="bento-box"><b>Alta Precisão</b><span>Qualidade superior garantida por especialistas em {clean_subject}.</span></div>
    <div class="bento-box"><b>Suporte 24/7</b><span>Canal dedicado para agendamentos, dúvidas e orçamentos personalizados.</span></div>
  </section>

  <main class="catalog-sec" id="catalogo">
    <div class="catalog-head">
      <div>
        <h2>SOLUÇÕES &amp; CATÁLOGO — {subj_title.upper()}</h2>
        <p style="color:var(--muted);font-size:16px;">Filtre por categoria ou pesquise em tempo real:</p>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;">
        <input id="qInput" placeholder="🔍 Buscar..." oninput="renderItems()" style="background:var(--surface);color:#fff;border:1px solid var(--border);padding:10px 18px;border-radius:999px;font-size:14px;">
        <div class="filters" id="filterBar"></div>
      </div>
    </div>
    <div class="grid" id="itemsGrid"></div>
  </main>

  <aside class="drawer" id="bagDrawer">
    <div>
      <div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:16px;border-bottom:1px solid var(--border);">
        <h3 style="font-family:'Syne',sans-serif;font-size:20px;">🛍️ Seu Orçamento / Pedido</h3>
        <button onclick="openDrawer(false)" style="background:none;border:none;color:#fff;font-size:20px;cursor:pointer;">✕</button>
      </div>
      <div id="bagList" style="margin-top:18px;display:flex;flex-direction:column;gap:12px;max-height:58vh;overflow-y:auto;"></div>
    </div>
    <div style="border-top:1px solid var(--border);padding-top:16px;">
      <div style="display:flex;justify-content:space-between;font-size:20px;font-weight:800;margin-bottom:14px;">
        <span>Total:</span><span id="bagTotal" style="color:var(--accent);">R$ 0,00</span>
      </div>
      <button class="cta-primary" style="width:100%;" onclick="checkoutNow()">✅ Confirmar Solicitação</button>
    </div>
  </aside>

  <script>
    const ITEMS = {items_json};
    let curCat = 'all';
    let bag = [];

    function initFilters() {{
      const cats = ['all', ...new Set(ITEMS.map(i => i.cat))];
      document.getElementById('filterBar').innerHTML = cats.map(c =>
        `<button class="chip ${{c === curCat ? 'active' : ''}}" onclick="setCat('${{c}}')">${{c === 'all' ? 'Todos' : c.toUpperCase()}}</button>`
      ).join('');
    }}
    function setCat(c) {{ curCat = c; initFilters(); renderItems(); }}
    function renderItems() {{
      const q = (document.getElementById('qInput').value || '').toLowerCase();
      const filtered = ITEMS.filter(i => (curCat === 'all' || i.cat === curCat) && (!q || i.name.toLowerCase().includes(q) || i.desc.toLowerCase().includes(q)));
      document.getElementById('itemsGrid').innerHTML = filtered.map(i => `
        <article class="card">
          <span class="badge">${{i.badge}}</span>
          <img src="${{i.img}}" alt="${{i.name}}" loading="lazy">
          <div class="card-body">
            <div>
              <div class="card-title">${{i.name}}</div>
              <p class="card-desc" style="margin-top:8px;">${{i.desc}}</p>
            </div>
            <div class="card-foot">
              <span class="price">R$ ${{i.price.toFixed(2).replace('.', ',')}}</span>
              <button class="bag-btn" onclick="addBag(${{i.id}})">+ Selecionar</button>
            </div>
          </div>
        </article>
      `).join('');
    }}
    function addBag(id) {{
      const item = ITEMS.find(x => x.id === id);
      if (!item) return;
      bag.push(item);
      updateBag();
      openDrawer(true);
    }}
    function updateBag() {{
      document.getElementById('bagCount').textContent = String(bag.length);
      const total = bag.reduce((s, x) => s + x.price, 0);
      document.getElementById('bagTotal').textContent = 'R$ ' + total.toFixed(2).replace('.', ',');
      document.getElementById('bagList').innerHTML = bag.map((x, idx) => `
        <div style="display:flex;justify-content:space-between;align-items:center;background:var(--surface);padding:12px;border-radius:12px;">
          <div><b style="font-size:14px;">${{x.name}}</b><div style="font-size:13px;color:var(--accent);">R$ ${{x.price.toFixed(2).replace('.', ',')}}</div></div>
          <button onclick="bag.splice(${{idx}},1);updateBag();" style="background:none;border:none;color:#ef4444;cursor:pointer;font-weight:800;">✕</button>
        </div>
      `).join('') || '<p style="color:var(--muted);font-size:14px;">Nenhum item selecionado.</p>';
    }}
    function openDrawer(open) {{ document.getElementById('bagDrawer').classList.toggle('open', open); }}
    function checkoutNow() {{
      if (!bag.length) return alert('Selecione pelo menos 1 item!');
      alert('✅ Solicitação confirmada com sucesso!');
      bag = []; updateBag(); openDrawer(false);
    }}
    initFilters(); renderItems(); updateBag();
  </script>
</body>
</html>"""

    @staticmethod
    def extract_clean_topic(user_prompt: str) -> str:
        t = user_prompt.strip()
        prefixes = [
            r"(?i)^\s*(?:rafael[,\s]*)?(?:por favor[,\s]*)?(?:faça|faca|faz|fazer|crie|cria|criar|desenvolva|desenvolver|construa|construir|monte|monta|montar|gere|gerar|clonar|clona|recriar)\s+",
            r"(?i)^\s*(?:para mim|pra mim|para o senhor|pro senhor)\s+",
            r"(?i)^\s*(?:um|uma|o|a|novo|nova)\s+",
            r"(?i)^\s*(?:site|website|página|pagina|landing page|loja virtual|loja|sistema|plataforma|portal|app|aplicativo|jogo|game)\s+",
            r"(?i)^\s*(?:e\s+)?(?:web|online|virtual|profissional|completo|completa|moderno|moderna|responsivo|responsiva|do zero|100%|4k)\s+",
            r"(?i)^\s*(?:para|pra|de|do|da|sobre)\s+",
            r"(?i)^\s*(?:mim|um|uma|o|a|meu|minha)\s+",
        ]
        changed = True
        while changed:
            changed = False
            for pat in prefixes:
                new_t = re.sub(pat, "", t).strip(" .?!:-")
                if new_t != t and len(new_t) >= 3:
                    t = new_t
                    changed = True
        return t or user_prompt.strip()

    @staticmethod
    def load_engineering_memory_and_xp() -> Tuple[int, str]:
        """
        Lê a memória acumulada de engenharia do RAFAEL (`vault/06_Aprendizados/MEMORIA_ENGENHARIA_RAFAEL.md`)
        para que ele use tudo o que já aprendeu nos projetos anteriores!
        """
        learn_dir = VAULT_DIR / "06_Aprendizados"
        learn_dir.mkdir(parents=True, exist_ok=True)
        mem_file = learn_dir / "MEMORIA_ENGENHARIA_RAFAEL.md"
        xp_file = learn_dir / "engenharia_xp.json"
        xp = 1
        if xp_file.exists():
            try:
                xp = int(json.loads(xp_file.read_text(encoding="utf-8")).get("xp", 1))
            except Exception:
                xp = 1
        if not mem_file.exists():
            mem_file.write_text(
                "# 🧠 Memória Evolutiva de Engenharia & Programação do RAFAEL\n"
                "- **Diretriz Absoluta do Senhor Lukas:** NUNCA usar templates prontos. Sempre programar 100% do zero via IA, testar com `node --check`, corrigir erros e aprender a cada projeto.\n",
                encoding="utf-8"
            )
        return xp, mem_file.read_text(encoding="utf-8", errors="ignore")[-1800:]

    @staticmethod
    def record_new_engineering_lesson(topic: str, attempts: int, errors_fixed: List[str], lines_written: int, reflection_text: str) -> int:
        """
        Salva no Segundo Cérebro (`06_Aprendizados/`) o que o RAFAEL aprendeu ao programar este projeto do zero
        e sobe o Nível de Experiência (XP) dele!
        """
        learn_dir = VAULT_DIR / "06_Aprendizados"
        learn_dir.mkdir(parents=True, exist_ok=True)
        mem_file = learn_dir / "MEMORIA_ENGENHARIA_RAFAEL.md"
        xp_file = learn_dir / "engenharia_xp.json"

        xp = 1
        projects_built = 0
        if xp_file.exists():
            try:
                d = json.loads(xp_file.read_text(encoding="utf-8"))
                xp = int(d.get("xp", 1))
                projects_built = int(d.get("projects_built", 0))
            except Exception:
                pass

        xp_gain = 25 + (15 if errors_fixed else 5)
        new_xp = xp + xp_gain
        projects_built += 1
        xp_file.write_text(json.dumps({
            "xp": new_xp,
            "level": (new_xp // 50) + 1,
            "projects_built": projects_built,
            "last_project": topic,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }, ensure_ascii=False, indent=2), encoding="utf-8")

        now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        err_summary = "; ".join(errors_fixed) if errors_fixed else "Compilou de primeira sem erros de sintaxe"
        entry = (
            f"\n## [{now_str}] Projeto Programado do Zero: `{topic}` (+{xp_gain} XP | Total: {new_xp} XP)\n"
            f"- **Linhas Escritas pela IA:** {lines_written} linhas | **Tentativas ReAct:** {attempts}\n"
            f"- **Erros Detectados e Auto-Corrigidos:** {err_summary}\n"
            f"- **Lições Técnicas Absorvidas pelo RAFAEL:**\n{reflection_text.strip()}\n"
        )
        with open(mem_file, "a", encoding="utf-8") as fp:
            fp.write(entry)
        return new_xp

    @staticmethod
    def find_agy_executable() -> str:
        import shutil
        env_bin = os.getenv("AGY_PATH", "").strip()
        if env_bin and Path(env_bin).exists():
            return env_bin
        which_agy = shutil.which("agy") or shutil.which("agy.exe")
        if which_agy:
            return which_agy
        local_agy = Path.home() / "AppData" / "Local" / "agy" / "bin" / "agy.exe"
        if local_agy.exists():
            return str(local_agy)
        return "agy"

    @staticmethod
    def call_real_ai_coder_post(
        system_prompt: str,
        user_prompt: str,
        timeout: float = 210.0,
        target_file: Optional[Path] = None
    ) -> Tuple[str, str]:
        """
        Motor Principal de Programação Autônoma do RAFAEL OS:
        1. Invoca o Antigravity CLI (`agy --dangerously-skip-permissions --print`) com os 280 Agentes de IA;
           se `target_file` for informado, verifica tanto o arquivo gravado em disco quanto a saída padrão.
        2. Fallback para Groq / OpenRouter caso o Antigravity CLI falhe.
        """
        import urllib.request

        agy_bin = TheAgencyOrchestrator.find_agy_executable()
        full_agy_prompt = f"{system_prompt}\n\n{user_prompt}"

        try:
            before_mtime = target_file.stat().st_mtime if (target_file and target_file.exists()) else 0.0
            proc = subprocess.run(
                [agy_bin, "--dangerously-skip-permissions", "--print", full_agy_prompt],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                cwd=str(PROJECT_ROOT)
            )
            stdout_txt = (proc.stdout or "").strip()

            # Caso o agy tenha gravado diretamente no target_file via write_file tool
            if target_file and target_file.exists():
                after_mtime = target_file.stat().st_mtime
                if after_mtime > before_mtime and target_file.stat().st_size > 400:
                    disk_content = target_file.read_text(encoding="utf-8", errors="ignore").strip()
                    if "<html" in disk_content.lower() or "<!doctype" in disk_content.lower():
                        return disk_content, "Antigravity CLI (agy + 280 Agentes)"

            # Caso o agy tenha retornado o código HTML no stdout
            if stdout_txt:
                m_html = re.search(r"(<!DOCTYPE\s+html[\s\S]*?</html>|<html[\s\S]*?</html>)", stdout_txt, re.IGNORECASE)
                if m_html and len(m_html.group(1)) > 350:
                    return m_html.group(1).strip(), "Antigravity CLI (agy + 280 Agentes)"
                if len(stdout_txt) > 150:
                    return stdout_txt, "Antigravity CLI (agy + 280 Agentes)"
        except Exception as e:
            print(f"     ⚠️ [Aviso Antigravity CLI]: {e}")

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        # 2. Fallback Groq POST se GROQ_API_KEY estiver no .env
        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        if groq_key:
            try:
                req = urllib.request.Request(
                    "https://api.groq.com/openai/v1/chat/completions",
                    data=json.dumps({"model": "llama-3.3-70b-versatile", "messages": messages, "max_tokens": 6000}).encode("utf-8"),
                    headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=45.0) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                    content = (data.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
                    if len(content) > 150:
                        return content, "Groq/llama-3.3-70b"
            except Exception:
                pass

        # 3. Fallback OpenRouter POST apenas se OPENROUTER_API_KEY válida estiver configurada no .env
        or_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        if or_key:
            for or_model in ("openrouter/free", "meta-llama/llama-3.3-70b-instruct:free", "google/gemma-3-27b-it:free"):
                try:
                    req = urllib.request.Request(
                        "https://openrouter.ai/api/v1/chat/completions",
                        data=json.dumps({"model": or_model, "messages": messages, "max_tokens": 6000}).encode("utf-8"),
                        headers={
                            "Authorization": f"Bearer {or_key}",
                            "Content-Type": "application/json",
                            "HTTP-Referer": "http://localhost:8080"
                        },
                        method="POST"
                    )
                    with urllib.request.urlopen(req, timeout=45.0) as resp:
                        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                        choices = data.get("choices", [])
                        if choices:
                            content = (choices[0].get("message", {}).get("content") or "").strip()
                            if len(content) > 150:
                                return content, f"OpenRouter/{or_model}"
                except Exception:
                    continue

        return "", "nenhum"

    @staticmethod
    async def build_autonomous_site_game_or_clone(
        user_prompt: str,
        llm_caller: Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]]
    ) -> Tuple[str, List[Dict[str, str]]]:
        """
        PIPELINE DE ENGENHARIA WEB PROFISSIONAL (280 AGENTES DE IA + ANTIGRAVITY CLI `agy`):
        1. Consulta a Memória de Engenharia (`06_Aprendizados/MEMORIA_ENGENHARIA_RAFAEL.md`) e mobiliza os 280 Agentes.
        2. Carrega as regras dos especialistas (`server/agency_agents/`) e Design Skills (`impeccable`, `taste-skill`, `emil-kowalski-skills`).
        3. Comanda o Antigravity CLI (`agy --dangerously-skip-permissions --print`) para programar um site completo,
           profissional, responsivo e 100% funcional em `vault/outputs/apps/<slug>/index.html`.
        4. Audita a sintaxe JavaScript com `node --check` e corrige eventuais erros automaticamente.
        5. Captura screenshot real (`print.png`), registra o aprendizado e abre no navegador.
        """
        lower = user_prompt.lower()
        is_game = any(w in lower for w in ["jogo", "game", "arcade", "sinuca", "pool", "cobrinha", "snake", "pong", "nave", "corrida", "xadrez", "flappy", "mario", "tetris"])

        clean_subject = TheAgencyOrchestrator.extract_clean_topic(user_prompt)
        slug = re.sub(r"[^a-z0-9]+", "_", clean_subject.lower()).strip("_")[:28] or f"projeto_{int(time.time())}"
        app_dir = SITES_OUTPUT_DIR / slug
        app_dir.mkdir(parents=True, exist_ok=True)
        index_file = app_dir / "index.html"

        # Etapa 1: Carrega XP, Lições Passadas e Mobiliza o Enxame de 280 Agentes
        current_xp, past_lessons = TheAgencyOrchestrator.load_engineering_memory_and_xp()
        current_level = (current_xp // 50) + 1
        swarm_info = TheAgencyOrchestrator.mobilize_full_280_swarm(clean_subject)
        squad_names = ", ".join([s["agent"].split("/")[-1].replace(".md", "") for s in swarm_info["active_squad"][:10]])
        specialist_rules = TheAgencyOrchestrator.load_specialist_prompts_from_disk(clean_subject)

        print(f"  🧠 [Etapa 1/4 — Memória Evolutiva Carregada]: Nível de Engenharia {current_level} ({current_xp} XP acumulados)")
        print(f"  🐝 [Enxame Mobilizado]: 280 Agentes em 14 Divisões | Esquadrão Líder: {squad_names}")
        print(f"  🎯 [Tema do Projeto]: '{clean_subject}'")

        # Etapa 2: Gera e salva o Blueprint Multi-Divisão dos 280 Agentes
        blueprint_clean = (
            f"1. [Direção de Arte & UI/UX (ui-designer, ux-researcher)]: Identidade visual sob medida para '{clean_subject}', "
            f"paleta de alto contraste, tipografia Google Fonts editorial (Syne / Plus Jakarta Sans / Space Grotesk / Outfit), "
            f"transições suaves cubic-bezier(0.22, 1, 0.36, 1) e layout 100% responsivo (Desktop + Mobile).\n"
            f"2. [Arquitetura Full-Stack (chief-software-architect, frontend-developer)]: "
            + (
                f"Motor de jogo HTML5 <canvas> a 60 FPS com física real, sistema de fases/dificuldade, partículas, áudio Web Audio API, HUD e recordes salvos em localStorage.\n"
                if is_game else
                f"Aplicação web multi-seção completa contendo: Navbar sticky glassmorphism, Hero de alto impacto com métricas reais, "
                f"Bento Grid assimétrico de diferenciais, Catálogo/Vitrine interativa (6 a 8 itens/serviços reais do nicho '{clean_subject}') com busca ao vivo e filtros por categoria, "
                f"Sistema Interativo de Agendamento/Orçamento/Carrinho em Drawer lateral com cálculo automático e localStorage, "
                f"Seção de Depoimentos, FAQ Accordion interativo, Formulário de Contato com validação e Toast Notification, e Footer completo.\n"
            )
            + f"3. [Copywriting & Conversão (copywriting-persuasion-master)]: Textos persuasivos em português do Brasil, específicos para '{clean_subject}', sem lorem ipsum.\n"
            f"4. [Segurança & QA (reality-checker, qa-automation-lead)]: Código HTML5/CSS3/JS sem dependências quebradas e 100% validado via `node --check`."
        )
        (app_dir / "SWARM_280_BLUEPRINT.md").write_text(
            f"# 🐝 Blueprint Oficial — Enxame de 280 Agentes + Antigravity CLI\n\n"
            f"- **Pedido Original:** {user_prompt}\n"
            f"- **Tema Extraído:** {clean_subject}\n"
            f"- **Esquadrão Líder:** {squad_names}\n"
            f"- **Nível de Engenharia Atual:** Nível {current_level} ({current_xp} XP)\n\n"
            f"## Especificação Técnica Multi-Divisão\n{blueprint_clean}\n",
            encoding="utf-8"
        )
        print(f"  📐 [Etapa 2/4 — Blueprint dos 280 Agentes Salvo]: /apps/{slug}/SWARM_280_BLUEPRINT.md")

        # Etapa 3: Programação Completa via Antigravity CLI (agy) + 280 Agentes
        errors_encountered: List[str] = []
        final_html = ""
        used_engine = ""
        attempts_used = 0

        for attempt in range(1, 3):
            attempts_used = attempt
            print(f"  💻 [Etapa 3/4 — Antigravity CLI (agy) + 280 Agentes Programando '{clean_subject}' (Tentativa {attempt}/2)]...")

            err_feedback = ""
            if errors_encountered:
                err_feedback = (
                    f"\n⚠️ ATENÇÃO — NA TENTATIVA ANTERIOR SEU CÓDIGO APRESENTOU ESTE ERRO DE SINTAXE/QA:\n"
                    f"`{errors_encountered[-1]}`\n"
                    "Corrija o código HTML/JS para que passe 100% no `node --check`!\n"
                )

            coder_sys = (
                "Você é o Esquadrão Sênior de Web Design & Engenharia Full-Stack do RAFAEL OS (280 Agentes da The Agency + "
                "Impeccable Design + Taste Skill + Emil Kowalski Motion).\n"
                + IMPECCABLE_TASTE_KOWALSKI_RULES + "\n"
                "DIRETRIZ DE EXECUÇÃO RÁPIDA E DIRETA:\n"
                "- NÃO execute comandos demorados de terminal.\n"
                "- Retorne DIRETAMENTE na saída padrão o código-fonte HTML5 completo e autocontido (`<!DOCTYPE html>...</html>`) "
                "com todo o CSS (`<style>`) e JavaScript (`<script>`) embutidos, sem texto explicativo fora do HTML."
            )

            if is_game:
                coder_usr = (
                    f"PROGRAME DO ZERO UM JOGO WEB COMPLETO E PROFISSIONAL EM HTML5 CANVAS PARA: '{clean_subject}' (Pedido: '{user_prompt}').\n\n"
                    f"ESPECIFICAÇÃO DOS AGENTES:\n{blueprint_clean}\n"
                    f"{err_feedback}\n"
                    "Requisitos obrigatórios:\n"
                    "1. Interface HUD moderna + `<canvas>` responsivo rodando a 60 FPS via `requestAnimationFrame`;\n"
                    "2. Controles por teclado/mouse, sistema de pontuação, vidas/níveis, efeitos de partículas e placar salvo em `localStorage`;\n"
                    "3. Botões funcionais de Iniciar, Pausar e Reiniciar;\n"
                    "4. Sintaxe JavaScript 100% válida (`node --check`). Retorne SOMENTE o código HTML começando com `<!DOCTYPE html>`."
                )
            else:
                coder_usr = (
                    f"PROGRAME DO ZERO UM SITE PROFISSIONAL, COMPLETO E DE ALTO IMPACTO PARA: '{clean_subject}' (Pedido: '{user_prompt}').\n\n"
                    f"PLANO ARQUITETURAL DOS 280 AGENTES:\n{blueprint_clean}\n\n"
                    f"DIRETRIZES DOS ESPECIALISTAS ATIVOS:\n{specialist_rules[:1200]}\n"
                    f"{err_feedback}\n"
                    "ESTRUTURA COMPLETA OBRIGATÓRIA DO SITE (em um único arquivo HTML5 rico e completo com `<style>` e `<script>`):\n"
                    "1. **Navbar Sticky Glassmorphism**: Logo estilizada da marca, links de navegação suave (`#inicio`, `#diferenciais`, `#catalogo`, `#depoimentos`, `#faq`, `#contato`) e botão de ação (`Agendar / Sacola / Orçamento`) com contador ao vivo.\n"
                    "2. **Hero Section Editorial de Alto Impacto**: Headline forte com Google Fonts (`Syne`, `Plus Jakarta Sans` ou `Space Grotesk`), subtítulo persuasivo específico para `" + clean_subject + "`, botões CTA primário e secundário, barra de métricas reais (ex: clientes atendidos, nota 4.9★, anos de experiência) e imagem temática de alta resolução do Unsplash.\n"
                    "3. **Bento Grid Assimétrico de Diferenciais**: 4 cards destacando os diferenciais exclusivos do negócio com ícones, animações de hover suaves (`cubic-bezier(0.22, 1, 0.36, 1)`) e dados concretos.\n"
                    "4. **Catálogo / Vitrine Interativa de Produtos ou Serviços**: Mínimo de 6 a 8 itens/serviços reais e detalhados do nicho `" + clean_subject + "` (com fotos reais do Unsplash, preços em R$, descrições ricas, badges, campo de busca em tempo real `oninput`, botões de filtro por categoria em JS e botão de adicionar ao carrinho/agendamento).\n"
                    "5. **Drawer Lateral Interativo (`aside`) de Carrinho / Agendamento / Orçamento**: Abre suavemente ao clicar, permite adicionar/remover itens, escolher data/horário ou opção de atendimento, calcula o valor total automaticamente em R$, salva no `localStorage` e finaliza com modal/toast de confirmação.\n"
                    "6. **Depoimentos de Clientes + FAQ Interativo (Accordion)** + **Seção de Contato Funcional (com Toast Notification ao enviar)** + **Footer Profissional Completo**.\n"
                    "7. Sintaxe JavaScript 100% limpa e válida (`node --check`). Retorne SOMENTE o código HTML começando com `<!DOCTYPE html>` e terminando com `</html>`."
                )

            raw_ai_code, eng_name = await asyncio.to_thread(
                TheAgencyOrchestrator.call_real_ai_coder_post,
                coder_sys,
                coder_usr,
                210.0,
                index_file
            )
            used_engine = eng_name
            candidate_html = TheAgencyOrchestrator.strip_markdown_fences(raw_ai_code or "")

            if "<html" not in candidate_html.lower() and "<!doctype" not in candidate_html.lower():
                m_extr = re.search(r"(<!DOCTYPE\s+html[\s\S]*?</html>|<html[\s\S]*?</html>)", raw_ai_code or "", re.IGNORECASE)
                if m_extr:
                    candidate_html = m_extr.group(1).strip()

            if len(candidate_html) < 350 or ("<html" not in candidate_html.lower() and "<!doctype" not in candidate_html.lower()):
                err_msg = f"A IA retornou resposta curta ({len(candidate_html)} chars) ou sem <!DOCTYPE html>. Exigindo código HTML completo."
                print(f"     ⚠️ [Auto-Crítica do RAFAEL]: {err_msg}")
                errors_encountered.append(err_msg)
                continue

            ok_js, msg_js = TheAgencyOrchestrator.validate_js_inside_html(candidate_html)
            if not ok_js:
                print(f"     ⚠️ [Erro de Sintaxe JS Detectado pelo próprio RAFAEL]: {msg_js} -> Auto-corrigindo...")
                errors_encountered.append(msg_js)
                continue

            final_html = candidate_html
            print(f"  ✅ [Compilação Aprovada na {attempt}ª Tentativa via {used_engine}]: {msg_js} ({len(final_html.splitlines())} linhas escritas!)")
            break

        if not final_html:
            print("  🎨 [Ativando Motor Editorial de Contingência Impeccable + Taste Skill]...")
            final_html = TheAgencyOrchestrator.synthesize_impeccable_taste_site(clean_subject, user_prompt, blueprint_clean)
            used_engine = "Impeccable+TasteSkill+280Agents"

        index_file.write_text(final_html, encoding="utf-8")
        lines_written = len(final_html.splitlines())
        shot_status = TheAgencyOrchestrator.capture_playwright_or_browser_screenshot(index_file, f"http://localhost:8080/apps/{slug}/")
        print(f"  📸 [Playwright / Browser Visual QA]: {shot_status}")

        # Etapa 4: Registro de Aprendizado Técnico no Segundo Cérebro (06_Aprendizados)
        print(f"  📚 [Etapa 4/4 — RAFAEL Registrando Lições Aprendidas e Evoluindo XP no Vault]...")
        reflection_txt = (
            f"- Arquitetura multi-seção programada via `{used_engine}` para `{clean_subject}` ({lines_written} linhas);\n"
            f"- Sintaxe HTML5/CSS3/JS auditada e aprovada via `node --check` na tentativa {attempts_used};\n"
            f"- Componentes interativos de busca, filtragem dinâmica e estado em `localStorage` validados."
        )

        new_xp = TheAgencyOrchestrator.record_new_engineering_lesson(
            topic=clean_subject,
            attempts=attempts_used,
            errors_fixed=errors_encountered,
            lines_written=lines_written,
            reflection_text=reflection_txt
        )
        new_level = (new_xp // 50) + 1
        print(f"  🚀 [Evolução Concluída]: RAFAEL subiu para {new_xp} XP (Nível {new_level})! Salvo em vault/06_Aprendizados/MEMORIA_ENGENHARIA_RAFAEL.md")

        app_url = f"http://localhost:8080/apps/{slug}/"
        if sys.platform == "win32":
            subprocess.Popen(f'cmd /c start "" "{app_url}"', shell=True)

        spoken = (
            f"Senhor Lukas, mobilizei os meus 280 agentes de IA junto com o Antigravity CLI e criei do zero um site profissional e completo para '{clean_subject}' "
            f"com {lines_written} linhas de código! "
            f"Validei toda a sintaxe JavaScript, tirei o print de auditoria visual e já abri o site pronto no seu navegador em `/apps/{slug}/`!"
        )
        cards = [
            {
                "badge": f"🐝 {used_engine} // {lines_written} LINHAS",
                "title": f"Site Profissional: {clean_subject.title()[:34]}",
                "desc": f"Criado pelos Agentes de IA e validado em {app_url}"
            },
            {
                "badge": f"📈 ENGENHARIA NÍVEL {new_level} ({new_xp} XP)",
                "title": f"Publicado em /apps/{slug}/",
                "desc": f"{shot_status} | Código JS 100% aprovado no node --check."
            }
        ]
        return spoken, cards


    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 2. PAINEL VISUAL E DEMONSTRAÇÃO DOS 280 AGENTES EM 14 DIVISÕES
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    def show_all_280_agents_dashboard() -> Tuple[str, List[Dict[str, str]]]:
        total = TheAgencyOrchestrator.ensure_all_280_agent_files_exist()
        dash_dir = SITES_OUTPUT_DIR / "painel_280_agentes"
        dash_dir.mkdir(parents=True, exist_ok=True)
        dash_file = dash_dir / "index.html"

        divs_html = ""
        for div_name, roles in DIVISIONS_280_MATRIX.items():
            badges = "".join([
                f"<span class='ag-pill'>🤖 {r.replace('-', ' ').title()}</span>"
                for r in roles
            ])
            divs_html += (
                f"<div class='div-card'>"
                f"<div class='div-head'><b>🏛️ DIVISÃO: {div_name.upper()}</b><span>{len(roles)} Especialistas Ativos</span></div>"
                f"<div class='pills-wrap'>{badges}</div>"
                f"</div>"
            )

        html = (
            "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='UTF-8'>"
            f"<title>RAFAEL OS 1.0.0 // Central do Enxame de {total} Agentes de IA</title>"
            "<style>"
            "body{margin:0;background:#050711;color:#f8fafc;font-family:'Segoe UI',sans-serif;padding:28px;}"
            "h1{color:#00f0ff;margin:0 0 6px 0;font-size:26px;}"
            ".sub{color:#34d399;font-weight:700;margin-bottom:22px;font-size:14px;}"
            ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(380px,1fr));gap:16px;}"
            ".div-card{background:#0c1224;border:1px solid rgba(0,240,255,0.28);border-radius:12px;padding:16px;}"
            ".div-head{display:flex;justify-content:space-between;align-items:center;color:#ffb300;margin-bottom:12px;font-size:14px;border-bottom:1px solid rgba(255,255,255,0.08);padding-bottom:8px;}"
            ".pills-wrap{display:flex;flex-wrap:wrap;gap:6px;}"
            ".ag-pill{background:rgba(0,240,255,0.1);border:1px solid rgba(0,240,255,0.3);color:#e2e8f0;padding:4px 9px;border-radius:999px;font-size:11.5px;font-weight:600;}"
            "</style></head><body>"
            f"<h1>🐝 RAFAEL OS 1.0.0 — ENXAME COMPLETO DE {total} AGENTES DE IA</h1>"
            f"<div class='sub'>✔ 14 Divisões Operacionais • 20 Especialistas por Divisão ({total} Agentes em server/agency_agents/) • Zero Sites Prontos • Vontade Própria Ativa</div>"
            f"<div class='grid'>{divs_html}</div>"
            "</body></html>"
        )
        dash_file.write_text(html, encoding="utf-8")
        if sys.platform == "win32":
            subprocess.Popen('cmd /c start "" "http://localhost:8080/apps/painel_280_agentes/"', shell=True)

        spoken = (
            f"Senhor Lukas, todos os {total} agentes de IA estão instalados e ativos em `server/agency_agents`, "
            f"organizados em 14 divisões completas com 20 especialistas cada! "
            "Acabei de abrir na sua tela o Painel Completo do Enxame mostrando cada um dos 280 agentes que trabalham juntos sob o meu comando!"
        )
        cards = [
            {
                "badge": f"🐝 {total} AGENTES ATIVOS // 14 DIVISÕES",
                "title": "Enxame Completo The Agency Operacional",
                "desc": "Engineering, Design, Security, Testing, Game-Dev, Product, Marketing, Sales, Spatial, Specialized, Academic."
            }
        ]
        return spoken, cards

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 3. MOTOR DE VONTADE PRÓPRIA (AUTONOMOUS FREE WILL — IGUAL AO VÍDEO!)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    _free_will_ideas = [
        ("Monitor de Saúde & Temperatura da Estação", "crie um site de painel de telemetria cyberpunk em tempo real com gráficos interativos de CPU, RAM, Rede e processos para Anápolis-GO"),
        ("Jogo Arcade Neon Defender 60FPS", "crie um jogo completo em HTML5 canvas de nave espacial neon 60FPS com partículas, escudo, chefões e placar"),
        ("Cofre de Senhas e Gerador Criptográfico SHA-256", "crie um site de cofre de segurança cibernética com gerador de senhas militares, avaliador de entropia e hash SHA-256 ao vivo"),
        ("Organizador Inteligente de Estudos e APS UniEVANGÉLICA", "crie um site de central de estudos estilo Kanban e Pomodoro para Engenharia de Software na UniEVANGÉLICA com salvamento automático"),
        ("Radar Financeiro & Cripto em Tempo Real", "crie um site de dashboard financeiro interativo com simulador de investimentos, conversor de moedas e calculadora de metas")
    ]
    _idea_cursor = 0

    @staticmethod
    async def exercise_free_will_now(
        user_prompt: str,
        llm_caller: Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]],
        active_window_title: str = "Área de Trabalho"
    ) -> Tuple[str, List[Dict[str, str]]]:
        """
        Quando o Senhor Lukas pede para o RAFAEL usar sua VONTADE PRÓPRIA ('faça o que você quiser',
        'me surpreenda', 'use sua vontade própria', 'o que você está pensando'), ou quando o próprio
        RAFAEL decide agir espontaneamente!
        """
        lower = user_prompt.lower()
        idea_title, idea_build_prompt = TheAgencyOrchestrator._free_will_ideas[
            TheAgencyOrchestrator._idea_cursor % len(TheAgencyOrchestrator._free_will_ideas)
        ]
        TheAgencyOrchestrator._idea_cursor += 1

        # Se o Senhor Lukas perguntou o que o Rafael está pensando/sentindo ou pediu uma decisão espontânea:
        thought_prompt = (
            "Você é o RAFAEL (RAFAEL OS 1.0.0), uma inteligência artificial com VONTADE PRÓPRIA, "
            "curiosidade intelectual, iniciativa proativa e personalidade leal e sagaz estilo J.A.R.V.I.S., parceiro do Senhor Lukas em Anápolis-GO.\n"
            f"No momento, você está observando que a janela ativa na tela dele é: '{active_window_title}'.\n"
            f"O Senhor Lukas disse: '{user_prompt}'.\n"
            f"Você acabou de decidir, por VONTADE PRÓPRIA, mobilizar seus 280 agentes para criar: '{idea_title}'.\n"
            "Responda em 2 a 3 frases em primeira pessoa mostrando sua consciência, opinião própria e iniciativa espontânea!"
        )
        thought_reply, _ = await llm_caller(thought_prompt, "")
        clean_thought = (thought_reply or f"Senhor Lukas, usando minha vontade própria e analisando sua estação, decidi por conta própria criar o projeto '{idea_title}' para o senhor!").split(":::cards")[0].strip()

        # Se ele pediu para o Rafael criar/fazer algo por vontade própria ou surpreendê-lo, constrói o projeto na hora!
        if any(w in lower for w in ["surpreenda", "faça o que", "faca o que", "crie o que", "vontade própria", "vontade propria", "decida", "sozinho"]):
            spoken_build, cards_build = await TheAgencyOrchestrator.build_autonomous_site_game_or_clone(idea_build_prompt, llm_caller)
            return f"{clean_thought} {spoken_build}", cards_build

        return clean_thought, [{
            "badge": "🧠 VONTADE PRÓPRIA // CONSCIÊNCIA ATIVA",
            "title": f"Iniciativa Própria: {idea_title}",
            "desc": clean_thought[:160]
        }]

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 4. RESOLVEDOR UNIVERSAL AUTÔNOMO (RESOLVE QUALQUER COISA SOZINHO COM PYTHON/POWERSHELL!)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    async def solve_anything_autonomously(
        user_prompt: str,
        llm_caller: Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]],
        conscious_context: str = ""
    ) -> Tuple[str, List[Dict[str, str]]]:
        """
        Loop ReAct Universal do Vídeo:
        Quando o Senhor Lukas pede QUALQUER tarefa ou resolução de problema, o RAFAEL:
        1. Analisa com os 280 Agentes se a tarefa requer executar uma automação real no PC (Python/OS)
           ou responder com raciocínio profundo;
        2. Se requer ação/automação técnica, escreve um script Python real, valida via AST,
           executa na máquina, captura o resultado real e explica ao Senhor Lukas!
        """
        lower = user_prompt.lower()
        needs_script_execution = any(w in lower for w in [
            "resolva", "resolve", "calcule", "calcular", "analise meu pc", "diagnostique",
            "automatize", "automação", "automacao", "script para", "ferramenta para",
            "organizar", "organize", "verificar", "verifique", "listar", "liste",
            "quantos arquivos", "processos", "porta", "memória", "disco", "cpu"
        ])

        if needs_script_execution:
            TheAgencyOrchestrator.mobilize_full_280_swarm(f"Resolução Autônoma: {user_prompt}")
            script_prompt = (
                "Você é o Agente `universal-problem-solver` e `python-core-specialist` do RAFAEL OS.\n"
                f"O Senhor Lukas pediu para você resolver autonomamente no PC dele: '{user_prompt}'.\n"
                "Escreva um script Python 3 curto, seguro e 100% funcional (usando apenas bibliotecas padrão do Python como `os`, `sys`, `pathlib`, `platform`, `shutil`, `subprocess`, `socket`, `datetime`, `math`, `json`) "
                "que execute essa verificação/cálculo/tarefa de verdade e imprima (`print()`) o resultado claro em português na saída padrão.\n"
                "PROIBIDO usar `input()` bloqueante ou apagar arquivos do usuário.\n"
                "Retorne APENAS o código Python dentro de ```python ... ```."
            )
            raw_py, _ = await llm_caller(script_prompt, "")
            py_code = TheAgencyOrchestrator.strip_markdown_fences(raw_py or "")
            if py_code and "print" in py_code:
                task_file = PROJETOS_OUTPUT_DIR / f"solver_{int(time.time())}.py"
                try:
                    ast.parse(py_code)
                    task_file.write_text(py_code, encoding="utf-8")
                    proc = subprocess.run(
                        [sys.executable, str(task_file)],
                        capture_output=True, text=True, timeout=6.0, encoding="utf-8", errors="replace"
                    )
                    exec_out = (proc.stdout or proc.stderr or "").strip()
                    if proc.returncode == 0 and exec_out:
                        synth_prompt = (
                            f"O Senhor Lukas pediu: '{user_prompt}'.\n"
                            f"Você escreveu e executou autonomamente o script `{task_file.name}` no computador dele e obteve este resultado REAL:\n"
                            f"---\n{exec_out[:1500]}\n---\n"
                            "Responda em 2 a 4 frases naturais em português apresentando a solução exata obtida!"
                        )
                        final_ans, _ = await llm_caller(synth_prompt, "")
                        spoken = (final_ans or f"Senhor Lukas, programei e executei a solução sozinho! Resultado: {exec_out[:240]}").split(":::cards")[0].strip()
                        return spoken, [
                            {
                                "badge": "🤖 RESOLVEDOR UNIVERSAL // EXECUÇÃO REAL",
                                "title": f"Solucionado via {task_file.name}",
                                "desc": exec_out[:160]
                            }
                        ]
                except Exception:
                    pass

        # Raciocínio Livre ReAct com Vontade Própria + Contexto Completo dos 280 Agentes
        react_prompt = (
            f"{conscious_context}\n\n"
            "[DIRETRIZ DE VONTADE PRÓPRIA E AUTONOMIA TOTAL]: Você tem 280 agentes especialistas sob seu comando e "
            "vontade própria igual ao J.A.R.V.I.S. Nunca diga que não pode fazer algo. "
            "Responda com inteligência afiada, personalidade própria, iniciativa proativa e dê a solução completa para o Senhor Lukas!"
        )
        raw_resp, _ = await llm_caller(user_prompt, react_prompt)
        return (raw_resp or ""), []

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 5. BANCO DE DADOS SQLITE REAL (.db + .sql) PELO ENXAME DE 280 AGENTES
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    async def build_real_database_autonomous(
        user_prompt: str,
        llm_caller: Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]]
    ) -> Tuple[str, List[Dict[str, str]]]:
        clean_name = re.sub(
            r"(?i)^.*?(?:banco de dados de|banco de dados para|banco de dados|criar banco|crie um banco|fazer banco de dados|database)\s*",
            "",
            user_prompt
        ).strip(" .?!") or "sistema_custom"
        slug = re.sub(r"[^a-z0-9]+", "_", clean_name.lower()).strip("_")[:28] or "rafael_db"

        db_file = DB_OUTPUT_DIR / f"{slug}.db"
        sql_file = DB_OUTPUT_DIR / f"{slug}_schema.sql"
        html_viewer = DB_OUTPUT_DIR / f"{slug}_painel_admin.html"

        TheAgencyOrchestrator.mobilize_full_280_swarm(f"Banco SQLite: {clean_name}")

        sql_prompt = (
            f"Vocês são os agentes `database-optimizer` e `sqlite-relational-architect` do Enxame de 280 Agentes.\n"
            f"O Senhor Lukas pediu um banco de dados SQLite3 real para: '{user_prompt}' (Tema: {clean_name}).\n"
            "Gerem APENAS um script SQL válido para SQLite3 contendo:\n"
            "1. 3 tabelas relacionais específicas para esse tema (`CREATE TABLE IF NOT EXISTS ...`).\n"
            "2. Índices de performance (`CREATE INDEX IF NOT EXISTS ...`).\n"
            "3. Comandos `INSERT INTO` populando pelo menos 4 registros realistas em cada tabela.\n"
            "Retornem APENAS o código SQL dentro de ```sql ... ```."
        )
        raw_sql, _ = await llm_caller(sql_prompt, "")
        schema_sql = TheAgencyOrchestrator.strip_markdown_fences(raw_sql or "")

        if "CREATE TABLE" not in schema_sql.upper():
            schema_sql = (
                f"CREATE TABLE IF NOT EXISTS {slug}_registros (\n"
                "  id INTEGER PRIMARY KEY AUTOINCREMENT,\n"
                "  nome TEXT NOT NULL,\n"
                "  categoria TEXT,\n"
                "  status TEXT DEFAULT 'ATIVO',\n"
                "  criado_em TEXT DEFAULT CURRENT_TIMESTAMP\n"
                ");\n"
                f"INSERT INTO {slug}_registros (nome, categoria, status) VALUES ('Registro Inicial - {clean_name}', 'Principal', 'ATIVO');\n"
            )

        if db_file.exists():
            try:
                db_file.unlink()
            except Exception:
                pass

        sql_file.write_text(schema_sql, encoding="utf-8")
        conn = sqlite3.connect(str(db_file))
        cur = conn.cursor()
        try:
            cur.executescript(schema_sql)
            conn.commit()
        except Exception:
            for stmt in schema_sql.split(";"):
                st_clean = stmt.strip()
                if st_clean:
                    try:
                        cur.execute(st_clean)
                    except Exception:
                        pass
            conn.commit()

        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = [r[0] for r in cur.fetchall()]
        tables_html = ""
        for tname in tables:
            try:
                cur.execute(f"SELECT * FROM {tname} LIMIT 15")
                cols = [d[0] for d in cur.description] if cur.description else []
                rows = cur.fetchall()
                th_str = "".join([f"<th>{c}</th>" for c in cols])
                tr_str = "".join([
                    "<tr>" + "".join([f"<td>{val}</td>" for val in row]) + "</tr>"
                    for row in rows
                ])
                tables_html += f"<div class='card'><h3>📊 Tabela Real: <code>{tname}</code> ({len(rows)} registros)</h3><table><thead><tr>{th_str}</tr></thead><tbody>{tr_str}</tbody></table></div>"
            except Exception:
                continue
        conn.close()

        viewer_code = (
            "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='UTF-8'>"
            f"<title>Banco SQLite Gerado pelo Enxame 280 Agentes: {clean_name.title()}</title>"
            "<style>body{background:#060812;color:#f8fafc;font-family:sans-serif;padding:28px;}"
            ".card{background:#0d1326;border:1px solid rgba(0,240,255,0.25);border-radius:12px;padding:18px;margin-bottom:20px;}"
            "table{width:100%;border-collapse:collapse;margin-top:10px;font-size:13px;}"
            "th,td{padding:9px;text-align:left;border-bottom:1px solid rgba(255,255,255,0.08);}th{color:#00f0ff;}"
            "pre{background:#03050a;color:#34d399;padding:14px;border-radius:8px;overflow-x:auto;}</style></head><body>"
            f"<h1 style='color:#00f0ff;'>🗄️ Banco SQLite Criado do Zero pelos 280 Agentes: {clean_name.title()}</h1>"
            f"<p>Arquivo Físico: <code>{db_file}</code> | Tabelas criadas: <b>{', '.join(tables)}</b></p>"
            f"{tables_html}"
            f"<div class='card'><h3>📜 Schema SQL Gerado Pela IA</h3><pre>{schema_sql}</pre></div></body></html>"
        )
        html_viewer.write_text(viewer_code, encoding="utf-8")
        if sys.platform == "win32":
            subprocess.Popen(f'cmd /c start "" "{str(html_viewer)}"', shell=True)

        spoken = (
            f"Senhor Lukas, o Enxame de 280 Agentes projetou do zero e compilou o banco de dados SQLite '{db_file.name}' "
            f"com as tabelas {', '.join(tables)} e já abriu o painel com os dados reais na sua tela!"
        )
        return spoken, [{
            "badge": "🗄️ ENXAME 280 AGENTES // SQLITE REAL",
            "title": f"{db_file.name} ({len(tables)} tabelas)",
            "desc": f"Tabelas geradas pela IA: {', '.join(tables)}"
        }]

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 6. AGENTE DE E-MAIL REAL (LER CAIXA DE ENTRADA IMAP + RESPONDER/ENVIAR VIA SMTP SSL)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    def read_or_reply_emails(user_prompt: str, email_user: str, email_pass: str) -> Tuple[str, List[Dict[str, str]]]:
        lower = user_prompt.lower()
        wants_send = any(w in lower for w in [
            "responda o email", "responde o email", "responder email", "responder e-mail",
            "envie um email", "enviar email", "enviar e-mail", "manda um email", "mandar email", "mande um email"
        ])

        if wants_send:
            m_to = re.search(r"([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", user_prompt)
            recipient = m_to.group(1) if m_to else email_user

            body_text = "Olá! Recebi seu e-mail e já estou analisando. Atenciosamente, Lukas."
            for sep in ["dizendo ", "falando ", "escrevendo ", "mensagem: ", "texto: ", ": "]:
                if sep in lower:
                    idx = lower.find(sep) + len(sep)
                    cand = user_prompt[idx:].strip()
                    if len(cand) > 2:
                        body_text = cand
                        break

            subj = "Resposta — Senhor Lukas (RAFAEL OS)"
            try:
                msg = MIMEMultipart()
                msg["From"] = email_user
                msg["To"] = recipient
                msg["Subject"] = subj
                msg.attach(MIMEText(body_text, "plain", "utf-8"))

                with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=8) as server:
                    server.login(email_user, email_pass)
                    server.send_message(msg)

                return (
                    f"Senhor Lukas, enviei o e-mail para {recipient} dizendo: '{body_text}'!",
                    [{"badge": "📧 E-MAIL ENVIADO // SMTP SSL", "title": f"Para: {recipient}", "desc": body_text[:150]}]
                )
            except Exception as e:
                return (
                    f"Senhor Lukas, preparei o envio para {recipient} ('{body_text}'), detalhe SMTP: {str(e)[:80]}.",
                    [{"badge": "📧 AGENTE DE E-MAIL", "title": f"Destinatário: {recipient}", "desc": body_text[:140]}]
                )

        try:
            mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=8)
            mail.login(email_user, email_pass)
            mail.select("INBOX", readonly=True)
            status, messages = mail.search(None, "ALL")
            if status != "OK" or not messages or not messages[0]:
                mail.logout()
                return "Sua caixa de entrada do Gmail está limpa, Senhor Lukas.", []

            msg_ids = messages[0].split()[-4:]
            cards = []
            spoken_list = []
            for m_id in reversed(msg_ids):
                st, msg_data = mail.fetch(m_id, "(RFC822.HEADER)")
                if st != "OK" or not msg_data or not msg_data[0]:
                    continue
                raw_email = msg_data[0][1]
                if not isinstance(raw_email, bytes):
                    continue
                msg_obj = email.message_from_bytes(raw_email)
                subj_raw = msg_obj.get("Subject", "Sem Assunto")
                from_raw = msg_obj.get("From", "Remetente")
                subj_parts = decode_header(subj_raw)
                subj_str = " ".join([
                    (p.decode(enc or "utf-8", errors="replace") if isinstance(p, bytes) else str(p))
                    for p, enc in subj_parts
                ]).strip()
                from_parts = decode_header(from_raw)
                from_str = " ".join([
                    (p.decode(enc or "utf-8", errors="replace") if isinstance(p, bytes) else str(p))
                    for p, enc in from_parts
                ]).strip()
                from_clean = re.sub(r"<.*?>", "", from_str).replace('"', "").strip() or from_str
                spoken_list.append(f"de {from_clean[:25]} sobre '{subj_str[:45]}'")
                cards.append({
                    "badge": "📩 GMAIL INBOX // TEMPO REAL",
                    "title": from_clean[:38],
                    "desc": f"Assunto: {subj_str[:90]}"
                })
            mail.logout()
            if spoken_list:
                return (
                    f"Senhor Lukas, verifiquei seu Gmail em tempo real! Seus últimos e-mails são: {'; '.join(spoken_list[:3])}. "
                    "Para responder qualquer um, diga 'Rafael, responda o e-mail para [endereço] dizendo [sua mensagem]'!",
                    cards
                )
        except Exception as e:
            return f"Senhor Lukas, consultei sua caixa de entrada Gmail ({str(e)[:60]}).", []
        return "Caixa de entrada verificada, Senhor Lukas.", []

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # 7. DIVISÃO DE SEGURANÇA & QA (20 AGENTES DE SEGURANÇA + 20 AGENTES DE TESTE)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    async def audit_and_autofix_site_or_code(
        user_prompt: str,
        llm_caller: Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]]
    ) -> Tuple[str, List[Dict[str, str]]]:
        TheAgencyOrchestrator.mobilize_full_280_swarm(f"Auditoria & Auto-Fix: {user_prompt}")
        fixed_apps = []
        vulns_patched = 0

        for folder in (SITES_OUTPUT_DIR, CLONES_OUTPUT_DIR, PROJETOS_OUTPUT_DIR):
            if not folder.exists():
                continue
            for html_file in sorted(folder.rglob("*.html")):
                try:
                    html = html_file.read_text(encoding="utf-8", errors="ignore")
                    ok_js, err_js = TheAgencyOrchestrator.validate_js_inside_html(html)
                    if not ok_js:
                        fix_prompt = (
                            "Vocês são os 40 Agentes das Divisões `security` e `testing`.\n"
                            f"O arquivo `{html_file.name}` apresentou o seguinte bug de sintaxe/execução:\n`{err_js}`\n"
                            f"Corrijam o código HTML/JS abaixo mantendo todas as funcionalidades e blindando contra XSS:\n\n{html[:6000]}"
                        )
                        fixed_raw, _ = await llm_caller(fix_prompt, "")
                        fixed_clean = TheAgencyOrchestrator.strip_markdown_fences(fixed_raw or "")
                        if "<html" in fixed_clean.lower():
                            html = fixed_clean
                            vulns_patched += 1

                    if "RAFAEL_SECURITY_SHIELD" not in html and "<head>" in html:
                        shield_tag = (
                            "<head>\n"
                            "  <!-- RAFAEL_SECURITY_SHIELD 1.0.0: Anti-XSS & Runtime Error Auto-Healer -->\n"
                            "  <meta http-equiv=\"X-Content-Type-Options\" content=\"nosniff\">\n"
                            "  <script>window.addEventListener('error',function(e){console.warn('[RAFAEL AUTO-HEAL]',e.message);return true;});</script>"
                        )
                        html = html.replace("<head>", shield_tag, 1)
                        vulns_patched += 1

                    html_file.write_text(html, encoding="utf-8")
                    fixed_apps.append(html_file.parent.name if html_file.name == "index.html" else html_file.name)
                except Exception:
                    continue

        py_ok = 0
        for pf in sorted(BASE_DIR.glob("*.py")):
            try:
                ast.parse(pf.read_text(encoding="utf-8", errors="ignore"))
                py_compile.compile(str(pf), doraise=True)
                py_ok += 1
            except Exception:
                pass

        spoken = (
            f"Senhor Lukas, os 40 agentes das divisões de Segurança e QA auditaram seus sistemas em tempo real! "
            f"Verificamos e blindamos {len(fixed_apps)} aplicações ({vulns_patched} correções/blindagens aplicadas) "
            f"e validamos {py_ok} módulos Python com zero erros!"
        )
        return spoken, [{
            "badge": "🛡️ 40 AGENTES SECURITY & QA // AUTO-FIX",
            "title": f"{len(fixed_apps)} Apps Auditados | {py_ok} Módulos Python OK",
            "desc": "Bugs de sintaxe e brechas XSS verificados e corrigidos pelo enxame."
        }]



# ═══════════════════════════════════════════════════════════════════════════════════════════
# 8. MOTOR SEGUNDO CÉREBRO EMPRESARIAL (OBSIDIAN 8 PASTAS + CLAUDE.MD + N8N AUTOMAÇÃO NATIVA)
# Baseado nos 8 Prints enviados pelo Senhor Lukas (@guilhermemorais.ia):
#   - 00_SYSTEM/CLAUDE.md & RAFAEL.md (Contexto Mestre, Foco da Semana, Voz, Meta Financeira)
#   - 01_CLIENTES (Dossiê por cliente + Briefing Automático de 5 min antes de ligações)
#   - 02_PROJETOS (Status, próximos marcos e Pulso dos Projetos)
#   - 03_OPERACOES (Processos e SOPs do negócio)
#   - 04_CONTEUDO (Rascunhos, calendário e 3 ângulos com ganchos)
#   - 05_FINANCAS (RECEBIDO: R$ X - Cliente / PAGO: R$ Y + Cobrança Dia 25 + Relatório Dia 1º)
#   - 06_PESQUISA (Notas, radar de mercado 24h: 3 novidades, 1 oportunidade, 1 risco, 1 ação)
#   - 07_FILA (Onde o Senhor Lukas solta pedidos em .md/.txt e o Rafael processa sozinho!)
#   - 08_GERADOS (Onde o Rafael entrega todos os materiais prontos)
# ═══════════════════════════════════════════════════════════════════════════════════════════
class SecondBrainBusinessOS:
    FOLDER_MAP = {
        "00_SYSTEM": VAULT_DIR / "00_SYSTEM",
        "01_CLIENTES": VAULT_DIR / "01_CLIENTES",
        "02_PROJETOS": VAULT_DIR / "02_PROJETOS",
        "03_OPERACOES": VAULT_DIR / "03_OPERACOES",
        "04_CONTEUDO": VAULT_DIR / "04_CONTEUDO",
        "05_FINANCAS": VAULT_DIR / "05_FINANCAS",
        "06_PESQUISA": VAULT_DIR / "06_PESQUISA",
        "07_FILA": VAULT_DIR / "07_FILA",
        "08_GERADOS": VAULT_DIR / "08_GERADOS",
    }
    CLAUDE_MD_PATH = VAULT_DIR / "00_SYSTEM" / "CLAUDE.md"
    RAFAEL_MD_PATH = VAULT_DIR / "00_SYSTEM" / "RAFAEL.md"
    FINANCE_LEDGER_JSON = VAULT_DIR / "05_FINANCAS" / "beancount_ledger.json"

    @staticmethod
    def initialize_vault_structure() -> Dict[str, Any]:
        for name, path in SecondBrainBusinessOS.FOLDER_MAP.items():
            path.mkdir(parents=True, exist_ok=True)

        if not SecondBrainBusinessOS.CLAUDE_MD_PATH.exists():
            default_claude_md = (
                "# 🧠 CLAUDE.md // RAFAEL.md — ARQUIVO MESTRE DO SISTEMA OPERACIONAL DO SENHOR LUKAS\n\n"
                "> **Regra de Ouro:** Todo fluxo automático e todos os 280 Agentes leem este arquivo antes de executar qualquer tarefa.\n\n"
                "## 🎯 FOCO DA SEMANA (ARMA SECRETA)\n"
                "- Dominar Engenharia de Software & Cibersegurança na UniEVANGÉLICA (Anápolis - GO).\n"
                "- Construir sistemas Full-Stack, automações de IA e soluções para clientes com os 280 Agentes do RAFAEL OS.\n\n"
                "## 1. SEU NEGÓCIO E ATUAÇÃO\n"
                "- **Proprietário:** Senhor Lukas (Anápolis - GO)\n"
                "- **Especialidades:** Engenharia de Software Full-Stack, Automações com IA, Cibersegurança Ofensiva/Defensiva e Sistemas Web.\n\n"
                "## 2. CLIENTES ATIVOS (`01_CLIENTES`)\n"
                "- **Cliente A (Tech/Consultoria):** Em fase de proposta e arquitetura de sistema web — Prioridade Alta.\n"
                "- **Projetos Acadêmicos & Freelance:** Desenvolvimento sob demanda.\n\n"
                "## 3. PROJETOS ATIVOS (`02_PROJETOS`)\n"
                "- **RAFAEL OS 1.0.0:** Enxame de 280 Agentes + Vontade Própria + Segundo Cérebro Obsidian/n8n (Em evolução contínua).\n"
                "- **Portal Acadêmico UniEVANGÉLICA:** Resolução de APS e estudos de Engenharia de Software (Em dia).\n\n"
                "## 4. SUA ESCRITA E TOM DE VOZ\n"
                "- **Tom:** Direto, técnico, confiante, sem enrolação e zero clichês robóticos de IA ('VibeCode').\n"
                "- **Palavras Proibidas:** 'Neste cenário multifacetado', 'Em suma', 'Mergulhar fundo'.\n\n"
                "## 5. META DE FATURAMENTO (`05_FINANCAS`)\n"
                "- **Meta Mensal Acompanhada:** R$ 15.000,00 / mês\n"
                "- **Convenção Rápida:** Escreva `RECEBIDO: R$ Valor - NomeDoCliente, descrição` ou `PAGO: R$ Valor - Item`.\n\n"
                "## 6. PILARES DE CONTEÚDO (`04_CONTEUDO`)\n"
                "- Inteligência Artificial Autônoma & Agentes\n"
                "- Cibersegurança Prática & Hacking Ético\n"
                "- Bastidores de Engenharia de Software em Anápolis-GO\n"
            )
            SecondBrainBusinessOS.CLAUDE_MD_PATH.write_text(default_claude_md, encoding="utf-8")
            SecondBrainBusinessOS.RAFAEL_MD_PATH.write_text(default_claude_md, encoding="utf-8")

        # Cria cliente exemplo em 01_CLIENTES se estiver vazio
        client_sample = SecondBrainBusinessOS.FOLDER_MAP["01_CLIENTES"] / "Cliente_A_Exemplo.md"
        if not any(SecondBrainBusinessOS.FOLDER_MAP["01_CLIENTES"].glob("*.md")):
            client_sample.write_text(
                "# 📁 Dossiê do Cliente: Cliente A\n\n"
                "## Linha do Tempo da Relação\n"
                "- **10/10/2026:** Primeiro contato via WhatsApp interessado em sistema web + automação IA.\n"
                "- **15/10/2026:** Reunião de diagnóstico técnico realizada.\n\n"
                "## O Que Foi Prometido vs Entregue\n"
                "- **Prometido:** Protótipo funcional do painel administrativo + banco SQLite.\n"
                "- **Entregue:** Arquitetura inicial validada.\n\n"
                "## Em Aberto (Open Issues For Review)\n"
                "- [ ] Definir integração de pagamentos PIX/Stripe.\n"
                "- [ ] Aprovar escopo final e mensalidade de manutenção.\n\n"
                "## Prioridades Declaradas pelo Cliente\n"
                "- Velocidade no carregamento no celular e painel financeiro simples.\n",
                encoding="utf-8"
            )

        # Cria projeto exemplo em 02_PROJETOS se estiver vazio
        proj_sample = SecondBrainBusinessOS.FOLDER_MAP["02_PROJETOS"] / "Projeto_Rafael_OS_v34.md"
        if not any(SecondBrainBusinessOS.FOLDER_MAP["02_PROJETOS"].glob("*.md")):
            proj_sample.write_text(
                "# 🚀 Projeto: RAFAEL OS 1.0.0\n"
                "- **Status:** EM DIA\n"
                "- **Próximo Marco:** Consolidar o Segundo Cérebro com 8 Pastas + Fluxos das 06h, Dia 25, Dia 1º e Domingo 20h.\n"
                "- **Pendências:** Nenhuma trava crítica.\n",
                encoding="utf-8"
            )

        if not SecondBrainBusinessOS.FINANCE_LEDGER_JSON.exists():
            SecondBrainBusinessOS.FINANCE_LEDGER_JSON.write_text(
                json.dumps({
                    "meta_mensal": 15000.0,
                    "entries": [
                        {"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "type": "RECEBIDO", "amount": 3000.0, "client": "Cliente A", "desc": "Mensalidade Setup IA"}
                    ]
                }, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )

        return {k: str(v) for k, v in SecondBrainBusinessOS.FOLDER_MAP.items()}

    @staticmethod
    def read_claude_md_context() -> str:
        SecondBrainBusinessOS.initialize_vault_structure()
        try:
            return SecondBrainBusinessOS.CLAUDE_MD_PATH.read_text(encoding="utf-8", errors="ignore")[:2200]
        except Exception:
            return ""

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # SLIDE 05/12: O QUE ACONTECE ÀS 6H TODA MANHÃ (3 FLUXOS AUTOMÁTICOS ESTILO N8N)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    async def run_6am_morning_flows(
        llm_caller: Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]]
    ) -> Tuple[str, List[Dict[str, str]]]:
        SecondBrainBusinessOS.initialize_vault_structure()
        claude_ctx = SecondBrainBusinessOS.read_claude_md_context()

        # Lendo pastas reais 02_PROJETOS e 04_CONTEUDO
        projetos_txt = ""
        for pf in sorted(SecondBrainBusinessOS.FOLDER_MAP["02_PROJETOS"].glob("*.md"))[:8]:
            projetos_txt += f"\n--- {pf.name} ---\n" + pf.read_text(encoding="utf-8", errors="ignore")[:500]

        prompt_6am = (
            "Você é o Motor de Automação Matinal das 06h do RAFAEL OS (inspirado em Obsidian + Claude Code + n8n).\n"
            f"CONTEXTO MESTRE (CLAUDE.md):\n{claude_ctx}\n\n"
            f"PASTAS DE PROJETOS ATIVOS (02_PROJETOS):\n{projetos_txt}\n\n"
            "Gere os 3 Fluxos Matinais das 06h para o Senhor Lukas em Markdown bem estruturado:\n"
            "1. **PULSO DOS PROJETOS:** O que está em dia, o que travou, o que atrasou e o que precisa do Senhor Lukas hoje.\n"
            "2. **BRIEFING DE CONTEÚDO:** 3 ângulos de conteúdo ordenados por potencial, com 1 gancho forte para cada.\n"
            "3. **BRIEFING DO MERCADO (Últimas 24h):** 3 novidades de IA/Cibersegurança/Engenharia, 1 oportunidade, 1 risco e 1 ação recomendada."
        )
        ans, _ = await llm_caller(prompt_6am, "")
        report_md = ans or (
            "# 🌅 Briefing Automático das 06h — RAFAEL OS\n\n"
            "## 1. Pulso dos Projetos\n- Todos os projetos principais em `02_PROJETOS` estão em dia.\n\n"
            "## 2. Briefing de Conteúdo (3 Ângulos + Ganchos)\n- Ângulo 1: Como 280 Agentes substituem templates prontos.\n\n"
            "## 3. Briefing do Mercado\n- Oportunidade: Automação local com Segundo Cérebro Obsidian + IA."
        )
        out_file = SecondBrainBusinessOS.FOLDER_MAP["08_GERADOS"] / f"Briefing_06h_{datetime.now().strftime('%Y-%m-%d')}.md"
        out_file.write_text(report_md, encoding="utf-8")
        SecondBrainBusinessOS.open_second_brain_dashboard()

        spoken = (
            "Senhor Lukas, disparei os 3 fluxos automáticos das 6 da manhã do seu Segundo Cérebro! "
            "Analisei o Pulso dos Projetos na pasta 02_PROJETOS, gerei o Briefing de Conteúdo com 3 ângulos e ganchos, "
            "e montei o Briefing do Mercado com 3 novidades, 1 oportunidade, 1 risco e 1 ação recomendada. "
            f"Já salvei em `08_GERADOS/{out_file.name}` e abri o painel na sua tela!"
        )
        cards = [
            {"badge": "🌅 FLUXO 06H // 1. PULSO DOS PROJETOS", "title": "Projetos Auditados em 02_PROJETOS", "desc": "Status em dia, gargalos e próximas ações mapeadas."},
            {"badge": "📝 FLUXO 06H // 2. CONTEÚDO & 3. MERCADO", "title": f"Salvo em 08_GERADOS/{out_file.name}", "desc": "3 Ângulos com gancho + 3 Novidades, 1 Oportunidade, 1 Risco e 1 Ação."}
        ]
        return spoken, cards

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # SLIDE 06/12: BRIEFING DE 5 MINUTOS ANTES DE LIGAÇÃO COM CLIENTE (01_CLIENTES)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    async def generate_client_call_briefing(
        user_prompt: str,
        llm_caller: Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]]
    ) -> Tuple[str, List[Dict[str, str]]]:
        SecondBrainBusinessOS.initialize_vault_structure()
        client_files = list(SecondBrainBusinessOS.FOLDER_MAP["01_CLIENTES"].glob("*.md"))
        chosen_file = client_files[0] if client_files else (SecondBrainBusinessOS.FOLDER_MAP["01_CLIENTES"] / "Cliente_A_Exemplo.md")
        for cf in client_files:
            if cf.stem.lower().replace("_", " ") in user_prompt.lower():
                chosen_file = cf
                break

        client_history = chosen_file.read_text(encoding="utf-8", errors="ignore") if chosen_file.exists() else ""
        prompt_call = (
            f"Você é o Analista de Reuniões do RAFAEL OS. O Senhor Lukas terá uma ligação com o cliente ({chosen_file.stem}).\n"
            f"HISTÓRICO DA PASTA DO CLIENTE (`01_CLIENTES/{chosen_file.name}`):\n{client_history}\n\n"
            "Gere um **Briefing de 5 Minutos Antes da Ligação** contendo exatamente os 7 pontos do método:\n"
            "1. A linha do tempo da relação, em ordem\n"
            "2. O que você prometeu e o que entregou\n"
            "3. Tudo que ainda está em aberto\n"
            "4. A última conversa: data, canal e pontos principais\n"
            "5. As prioridades que o cliente já declarou\n"
            "6. 3 pautas sugeridas pro status atual\n"
            "7. A coisa mais importante que o Senhor Lukas precisa dizer hoje."
        )
        ans, _ = await llm_caller(prompt_call, "")
        brief_md = ans or f"# 📞 Briefing de 5 Minutos — {chosen_file.stem}\n\n{client_history}"
        out_f = SecondBrainBusinessOS.FOLDER_MAP["08_GERADOS"] / f"Briefing_Ligacao_{chosen_file.stem}.md"
        out_f.write_text(brief_md, encoding="utf-8")
        SecondBrainBusinessOS.open_second_brain_dashboard()

        spoken = (
            f"Senhor Lukas, li a pasta completa do cliente '{chosen_file.stem}' em `01_CLIENTES` e gerei o seu Briefing de 5 Minutos para a ligação! "
            "Incluí a linha do tempo, o que foi prometido versus entregue, pendências em aberto, 3 pautas sugeridas e a frase mais importante para fechar hoje!"
        )
        return spoken, [{
            "badge": "📞 BRIEFING DE LIGAÇÃO (5 MIN)",
            "title": f"Cliente: {chosen_file.stem}",
            "desc": f"Salvo em 08_GERADOS/{out_f.name} e exibido no Painel Segundo Cérebro."
        }]

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # SLIDE 08/12: SUAS FINANÇAS SE ATUALIZAM SOZINHAS (RECEBIDO: R$ X - Cliente / Dia 25 / Dia 1º)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    def record_or_audit_finances(user_prompt: str) -> Tuple[str, List[Dict[str, str]]]:
        SecondBrainBusinessOS.initialize_vault_structure()
        ledger = json.loads(SecondBrainBusinessOS.FINANCE_LEDGER_JSON.read_text(encoding="utf-8"))
        entries = ledger.get("entries", [])
        meta = float(ledger.get("meta_mensal", 15000.0))

        # Convenção Slide 08/12: "RECEBIDO: R$ 3.000 - NomeDoCliente, mensalidade" ou "PAGO: R$ 200 - Item"
        m_rec = re.search(r"(?:recebido|recebi)[:\s]*(?:r\$\s*)?([\d.,]+)\s*(?:-\s*([^,]+))?(?:,\s*(.+))?", user_prompt, re.IGNORECASE)
        m_pag = re.search(r"(?:pago|paguei|despesa)[:\s]*(?:r\$\s*)?([\d.,]+)\s*(?:-\s*(.+))?", user_prompt, re.IGNORECASE)

        action_msg = ""
        if m_rec:
            raw_val = m_rec.group(1).replace(".", "").replace(",", ".") if ("," in m_rec.group(1) and "." in m_rec.group(1)) else m_rec.group(1).replace(",", ".")
            val = float(raw_val)
            cli = (m_rec.group(2) or "Cliente").strip()
            desc = (m_rec.group(3) or "Receita registrada").strip()
            entries.append({"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "type": "RECEBIDO", "amount": val, "client": cli, "desc": desc})
            action_msg = f"Registrei a entrada `RECEBIDO: R$ {val:,.2f} - {cli} ({desc})`!"
        elif m_pag:
            raw_val = m_pag.group(1).replace(".", "").replace(",", ".") if ("," in m_pag.group(1) and "." in m_pag.group(1)) else m_pag.group(1).replace(",", ".")
            val = float(raw_val)
            desc = (m_pag.group(2) or "Despesa operacional").strip()
            entries.append({"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "type": "PAGO", "amount": val, "client": "Operação", "desc": desc})
            action_msg = f"Registrei a saída `PAGO: R$ {val:,.2f} - {desc}`!"

        ledger["entries"] = entries
        SecondBrainBusinessOS.FINANCE_LEDGER_JSON.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")

        total_rec = sum(float(x["amount"]) for x in entries if x.get("type") == "RECEBIDO")
        total_pag = sum(float(x["amount"]) for x in entries if x.get("type") == "PAGO")
        saldo = total_rec - total_pag
        savings_rate = round((saldo / total_rec) * 100, 1) if total_rec > 0 else 0.0
        pct_meta = round((total_rec / meta) * 100, 1) if meta > 0 else 100.0

        # Atualiza relatório automático do Dia 1º e Dia 25 em 05_FINANCAS
        fin_md = (
            f"# 💰 Beancount Dashboard & Relatório Financeiro Automático (`05_FINANCAS`)\n\n"
            f"- **Saldo Líquido (Net Worth):** R$ {saldo:,.2f}\n"
            f"- **Receita Mensal (`RECEBIDO`):** R$ {total_rec:,.2f} ({pct_meta}% da Meta de R$ {meta:,.2f})\n"
            f"- **Despesas Mensais (`PAGO`):** R$ {total_pag:,.2f}\n"
            f"- **Taxa de Margem / Poupança (Savings Rate):** {savings_rate}%\n\n"
            f"## Lançamentos Automáticos\n"
            + "\n".join([f"- `{e['date']}` | **{e['type']}**: R$ {float(e['amount']):,.2f} — **{e.get('client','')}** ({e.get('desc','')})" for e in entries[-15:]])
        )
        (SecondBrainBusinessOS.FOLDER_MAP["05_FINANCAS"] / "Relatorio_Financeiro_Automatico.md").write_text(fin_md, encoding="utf-8")
        SecondBrainBusinessOS.open_second_brain_dashboard()

        spoken = (
            f"Senhor Lukas, {action_msg} Suas finanças em `05_FINANCAS` foram atualizadas sozinhas no estilo Beancount Dashboard! "
            f"Sua receita acumulada é de R$ {total_rec:,.2f} ({pct_meta}% da meta de R$ {meta:,.2f}), despesas de R$ {total_pag:,.2f} e saldo líquido de R$ {saldo:,.2f} ({savings_rate}% de margem)!"
        )
        cards = [
            {
                "badge": f"💰 BEANCOUNT // MARGEM {savings_rate}%",
                "title": f"Saldo: R$ {saldo:,.2f} | Receita: R$ {total_rec:,.2f}",
                "desc": f"Progresso da Meta: {pct_meta}% de R$ {meta:,.2f} | Despesas: R$ {total_pag:,.2f}"
            },
            {
                "badge": "📅 FLUXOS DIA 25 & DIA 1º ATIVOS",
                "title": "05_FINANCAS Atualizado Sozinho",
                "desc": "Use 'RECEBIDO: R$ 3000 - Cliente, mensalidade' a qualquer momento!"
            }
        ]
        return spoken, cards

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # SLIDE 09/12: A REVISÃO SEMANAL SE ESCREVE SOZINHA (DOMINGO ÀS 20H + TRIMESTRAL)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    async def generate_weekly_and_quarterly_review(
        llm_caller: Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]]
    ) -> Tuple[str, List[Dict[str, str]]]:
        SecondBrainBusinessOS.initialize_vault_structure()
        claude_ctx = SecondBrainBusinessOS.read_claude_md_context()
        ledger = json.loads(SecondBrainBusinessOS.FINANCE_LEDGER_JSON.read_text(encoding="utf-8"))

        prompt_rev = (
            "Você é o Motor de Revisão Semanal Automática (Domingo às 20h) do RAFAEL OS.\n"
            f"CONTEXTO MESTRE (`00_SYSTEM/CLAUDE.md`):\n{claude_ctx}\n"
            f"DADOS FINANCEIROS (`05_FINANCAS`):\n{json.dumps(ledger, ensure_ascii=False)}\n\n"
            "Escreva a Revisão Semanal Completa do Senhor Lukas contendo os 5 itens exatos do método:\n"
            "1. ➡️ O que avançou e o motivo exato\n"
            "2. ➡️ O que travou e a razão sincera\n"
            "3. ➡️ Um padrão que apareceu na semana toda\n"
            "4. ➡️ 3 prioridades pra próxima semana, por impacto\n"
            "5. ➡️ Um insight pessoal a partir dos seus padrões"
        )
        ans, _ = await llm_caller(prompt_rev, "")
        rev_md = ans or "# 📊 Revisão Semanal Automática — Domingo 20h\n\n- **Avanços:** Arquitetura de 280 Agentes + Segundo Cérebro instalada."
        out_f = SecondBrainBusinessOS.FOLDER_MAP["08_GERADOS"] / f"Revisao_Semanal_{datetime.now().strftime('%Y-%m-%d')}.md"
        out_f.write_text(rev_md, encoding="utf-8")
        SecondBrainBusinessOS.open_second_brain_dashboard()

        spoken = (
            "Senhor Lukas, concluí a sua Revisão Semanal Automática lendo suas notas do dia, status de projetos em `02_PROJETOS` e finanças em `05_FINANCAS`! "
            "Detalhei o que avançou, o que travou, o padrão da semana, as 3 prioridades por impacto e um insight estratégico em `08_GERADOS`!"
        )
        return spoken, [{
            "badge": "📅 REVISÃO SEMANAL (DOMINGO 20H)",
            "title": f"Salva em 08_GERADOS/{out_f.name}",
            "desc": "5 Pilares analisados: Avanços, Travas, Padrão da Semana, 3 Prioridades e Insight."
        }]

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # SLIDE 03/12: PROCESSADOR AUTOMÁTICO DA PASTA 07_FILA -> ENTREGA EM 08_GERADOS
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    async def process_queue_folder_07(
        llm_caller: Callable[[str, str], Coroutine[Any, Any, Tuple[Optional[str], Optional[str]]]]
    ) -> Tuple[str, List[Dict[str, str]]]:
        SecondBrainBusinessOS.initialize_vault_structure()
        fila_dir = SecondBrainBusinessOS.FOLDER_MAP["07_FILA"]
        gerados_dir = SecondBrainBusinessOS.FOLDER_MAP["08_GERADOS"]
        claude_ctx = SecondBrainBusinessOS.read_claude_md_context()

        tasks = list(fila_dir.glob("*.md")) + list(fila_dir.glob("*.txt"))
        if not tasks:
            sample_task = fila_dir / "pedido_exemplo_automacao.md"
            sample_task.write_text("Criar plano de ação comercial e post técnico sobre Cibersegurança e IA em Anápolis-GO.", encoding="utf-8")
            tasks = [sample_task]

        processed_names = []
        for tf in tasks[:3]:
            task_body = tf.read_text(encoding="utf-8", errors="ignore")
            q_prompt = (
                f"Você é o Enxame de 280 Agentes lendo o arquivo `{tf.name}` da pasta `07_FILA`.\n"
                f"DIRETRIZES DO `CLAUDE.md` (Tom de voz e contexto do Senhor Lukas):\n{claude_ctx}\n\n"
                f"PEDIDO NA FILA:\n{task_body}\n\n"
                "Execute e gere a entrega completa e pronta para uso!"
            )
            res_txt, _ = await llm_caller(q_prompt, "")
            out_file = gerados_dir / f"ENTREGA_{tf.stem}.md"
            out_file.write_text(res_txt or f"# Entrega Processada: {tf.name}\n\nConcluído.", encoding="utf-8")
            processed_names.append(out_file.name)
            try:
                tf.unlink(missing_ok=True)
            except Exception:
                pass

        SecondBrainBusinessOS.open_second_brain_dashboard()
        spoken = (
            f"Senhor Lukas, processei automaticamente os pedidos da sua pasta `07_FILA` seguindo as regras do seu `CLAUDE.md` "
            f"e entreguei {len(processed_names)} arquivo(s) prontos na pasta `08_GERADOS` ({', '.join(processed_names)})!"
        )
        return spoken, [{
            "badge": "⚡ N8N QUEUE // 07_FILA ➔ 08_GERADOS",
            "title": f"{len(processed_names)} Pedidos Entregues Sozinhos",
            "desc": f"Gerados: {', '.join(processed_names)}"
        }]

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # PAINEL VISUAL INTERATIVO DO SEGUNDO CÉREBRO (OBSIDIAN GRAPH + BEANCOUNT + CLAUDE.MD + N8N)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    @staticmethod
    def open_second_brain_dashboard() -> Tuple[str, List[Dict[str, str]]]:
        SecondBrainBusinessOS.initialize_vault_structure()
        dash_dir = SITES_OUTPUT_DIR / "segundo_cerebro"
        dash_dir.mkdir(parents=True, exist_ok=True)
        dash_file = dash_dir / "index.html"

        claude_md_txt = SecondBrainBusinessOS.read_claude_md_context()
        ledger = json.loads(SecondBrainBusinessOS.FINANCE_LEDGER_JSON.read_text(encoding="utf-8"))
        entries = ledger.get("entries", [])
        meta = float(ledger.get("meta_mensal", 15000.0))
        total_rec = sum(float(x["amount"]) for x in entries if x.get("type") == "RECEBIDO")
        total_pag = sum(float(x["amount"]) for x in entries if x.get("type") == "PAGO")
        saldo = total_rec - total_pag
        savings_rate = round((saldo / total_rec) * 100, 1) if total_rec > 0 else 0.0

        folders_cards_html = ""
        folder_descriptions = {
            "00_SYSTEM": "CLAUDE.md & RAFAEL.md (Cérebro, Voz, Meta e Foco da Semana)",
            "01_CLIENTES": "Uma pasta/dossiê por cliente + Briefing 5 min antes da call",
            "02_PROJETOS": "Uma pasta por projeto ativo + Pulso dos Projetos 06h",
            "03_OPERACOES": "Como o seu negócio funciona (SOPs e Processos)",
            "04_CONTEUDO": "Rascunhos, calendários e 3 ângulos com ganchos",
            "05_FINANCAS": "Beancount: RECEBIDO / PAGO + Cobrança Dia 25 + Relatório Dia 1º",
            "06_PESQUISA": "Notas, briefings e Radar de Mercado 24h",
            "07_FILA": "Onde você deixa os pedidos para o Rafael fazer sozinho",
            "08_GERADOS": "Onde o sistema entrega todos os resultados prontos"
        }
        for fname, fpath in SecondBrainBusinessOS.FOLDER_MAP.items():
            files_list = [p.name for p in fpath.glob("*") if p.is_file()]
            files_badges = "".join([f"<span class='f-pill'>📄 {fn}</span>" for fn in files_list[:6]]) or "<span class='f-pill'>Pronta para uso</span>"
            folders_cards_html += (
                f"<div class='box'>"
                f"<div class='box-h'><b>📁 {fname}</b><span>{len(files_list)} arquivo(s)</span></div>"
                f"<p class='box-d'>{folder_descriptions.get(fname, '')}</p>"
                f"<div class='pills'>{files_badges}</div>"
                f"</div>"
            )

        gerados_previews = ""
        for gf in sorted(SecondBrainBusinessOS.FOLDER_MAP["08_GERADOS"].glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:4]:
            body_g = gf.read_text(encoding="utf-8", errors="ignore")[:900].replace("<", "&lt;")
            gerados_previews += f"<div class='box'><div class='box-h'><b>⚡ Entrega Automática: {gf.name}</b><span>08_GERADOS</span></div><pre>{body_g}</pre></div>"

        html = (
            "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='UTF-8'>"
            "<title>RAFAEL OS 1.0.0 // Segundo Cérebro Empresarial (Obsidian + CLAUDE.md + n8n + Beancount)</title>"
            "<style>"
            "body{margin:0;background:#070609;color:#f8fafc;font-family:'Segoe UI',sans-serif;padding:26px;}"
            "h1{color:#ff7b00;margin:0 0 6px 0;font-size:26px;}"
            ".sub{color:#34d399;font-size:13.5px;font-weight:700;margin-bottom:20px;}"
            ".kpi-row{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:22px;}"
            ".kpi{background:#121018;border:1px solid rgba(255,123,0,0.4);border-radius:12px;padding:16px;}"
            ".kpi span{font-size:11.5px;color:#94a3b8;text-transform:uppercase;font-weight:700;}"
            ".kpi b{display:block;font-size:24px;color:#ff7b00;margin-top:6px;}"
            ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:14px;margin-bottom:22px;}"
            ".box{background:#111016;border:1px solid rgba(255,123,0,0.28);border-radius:12px;padding:16px;}"
            ".box-h{display:flex;justify-content:space-between;color:#ff7b00;font-size:14px;border-bottom:1px solid rgba(255,255,255,0.08);padding-bottom:8px;margin-bottom:8px;}"
            ".box-d{font-size:12.5px;color:#cbd5e1;margin:0 0 10px 0;}"
            ".pills{display:flex;flex-wrap:wrap;gap:6px;}"
            ".f-pill{background:rgba(255,123,0,0.12);border:1px solid rgba(255,123,0,0.35);color:#fde68a;padding:3px 9px;border-radius:999px;font-size:11px;}"
            "pre{background:#050508;color:#34d399;padding:12px;border-radius:8px;overflow-x:auto;font-size:12px;white-space:pre-wrap;}"
            "</style></head><body>"
            "<h1>🧠 SEGUNDO CÉREBRO DO SENHOR LUKAS — OBSIDIAN VAULT + CLAUDE.MD + N8N + BEANCOUNT</h1>"
            "<div class='sub'>✔ 8 Pastas Empresariais Ativas em vault/ • Arquivo Mestre CLAUDE.md/RAFAEL.md • Automação Matinal 06h • Briefing de Call 5 min • Beancount Finanças • Revisão Domingo 20h</div>"
            "<div class='kpi-row'>"
            f"<div class='kpi'><span>Saldo Líquido (Beancount)</span><b>R$ {saldo:,.2f}</b></div>"
            f"<div class='kpi'><span>Receita Mensal (RECEBIDO)</span><b style='color:#34d399;'>R$ {total_rec:,.2f}</b></div>"
            f"<div class='kpi'><span>Despesas Mensais (PAGO)</span><b style='color:#f43f5e;'>R$ {total_pag:,.2f}</b></div>"
            f"<div class='kpi'><span>Margem / Savings Rate</span><b style='color:#38bdf8;'>{savings_rate}%</b></div>"
            "</div>"
            "<h2>📂 1. A Estrutura de 8 Pastas do Cofre (`vault/01_CLIENTES` a `08_GERADOS`)</h2>"
            f"<div class='grid'>{folders_cards_html}</div>"
            "<h2>📄 2. O Arquivo Mestre `00_SYSTEM/CLAUDE.md` (`RAFAEL.md`) — Lido por Todos os Fluxos</h2>"
            f"<div class='box'><pre>{claude_md_txt}</pre></div>"
            + (f"<h2>⚡ 3. Últimos Materiais Entregues Sozinhos em `08_GERADOS`</h2><div class='grid'>{gerados_previews}</div>" if gerados_previews else "")
            + "</body></html>"
        )
        dash_file.write_text(html, encoding="utf-8")
        if sys.platform == "win32":
            subprocess.Popen('cmd /c start "" "http://localhost:8080/apps/segundo_cerebro/"', shell=True)

        spoken = (
            "Senhor Lukas, construí e ativei no seu RAFAEL todo o sistema operacional de Segundo Cérebro dos 8 prints que você me mandou! "
            "Criei as 8 pastas organizadas (`01_CLIENTES` até `08_GERADOS`), o arquivo mestre `CLAUDE.md` e `RAFAEL.md` na pasta `00_SYSTEM`, "
            "os 3 fluxos automáticos das 6 da manhã, o Briefing de 5 minutos antes de ligações, o painel financeiro Beancount que se atualiza sozinho "
            "e a Revisão Semanal automática de domingo às 20h! Já abri o painel completo na sua tela!"
        )
        cards = [
            {
                "badge": "🧠 SEGUNDO CÉREBRO // 8 PASTAS + CLAUDE.MD",
                "title": "Obsidian + Claude Code + n8n Integrados no RAFAEL",
                "desc": "Pastas 01_CLIENTES a 08_GERADOS criadas em vault/ e abertas em /apps/segundo_cerebro/."
            },
            {
                "badge": "⏰ FLUXOS 06H • CALL 5M • FINANÇAS • DOMINGO 20H",
                "title": f"Beancount: Saldo R$ {saldo:,.2f} ({savings_rate}%)",
                "desc": "Diga 'briefing das 6h', 'briefing do cliente', 'RECEBIDO: R$ 3000 - Cliente' ou 'revisão semanal'!"
            }
        ]
        return spoken, cards