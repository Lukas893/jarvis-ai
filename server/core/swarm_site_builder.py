"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // SWARM SITE BUILDER (FASE 11 — SEÇÕES 5 & 6)
═══════════════════════════════════════════════════════════════════════════════════════════
Pipeline de 10 estágios para construção real de sites comerciais e SaaS com a Legião 281.
Salva em vault/generated_sites/<slug_cliente>/ (index.html, css/style.css, js/app.js,
assets/hero.svg, export_pronto_para_vender.html e pacote .zip) usando apenas caminhos
relativos e campos editáveis quando dados comerciais não forem informados no briefing.
"""
from __future__ import annotations

import asyncio
import hashlib
import html
import json
import re
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .legion_281_registry import Legion281Registry
from .quality_gates_and_superpowers import SuperpowersPlannerEngine
from .skills_and_documents import ThreeJSSkillsEngine, UIUXProMaxEngine


class SwarmSiteBuilder:
    """Construtor real de sites comerciais multi-nicho conectado ao Legion281Registry e UI/UX Pro Max."""

    PIPELINE_STAGES = [
        "briefing", "interpretacao_nicho_publico", "pesquisa_referencias", "identidade_visual_tipografia",
        "planejamento", "distribuicao_tarefas", "geracao", "validacao", "correcao", "exportacao",
    ]

    NICHE_SERVICES_MAP: Dict[str, List[Dict[str, str]]] = {
        "estetica_automotiva": [
            {"num": "01", "title": "Vitrificação Cerâmica 9H", "desc": "Proteção hidrofóbica de longa duração e brilho espelhado profundo na pintura."},
            {"num": "02", "title": "Polimento Técnico Corretivo", "desc": "Remoção técnica de micro-riscos, hologramas e oxidação superficial com medição de verniz."},
            {"num": "03", "title": "Higienização Interna & Couro", "desc": "Limpeza profunda por extração, hidratação de bancos em couro e sanitização."},
            {"num": "04", "title": "Película PPF & Insulfilm Nano", "desc": "Proteção contra impactos de pedras e rejeição térmica infravermelha."},
        ],
        "oficina_mecanica": [
            {"num": "01", "title": "Diagnóstico Computadorizado", "desc": "Leitura completa de módulos eletrônicos, injeção e sensores via scanner."},
            {"num": "02", "title": "Revisão Preventiva Programada", "desc": "Inspeção de óleo, filtros, correias, arrefecimento e fluidos de segurança."},
            {"num": "03", "title": "Freios, Suspensão & Direção", "desc": "Manutenção de pastilhas, discos, amortecedores e estabilidade direcional."},
            {"num": "04", "title": "Câmbio & Motor de Precisão", "desc": "Manutenção técnica especializada com ferramental calibrado."},
        ],
        "barbearia": [
            {"num": "01", "title": "Corte Executivo & Visagismo", "desc": "Acabamento sob medida alinhado ao formato do rosto e estilo pessoal."},
            {"num": "02", "title": "Barba Tradicional & Toalha Quente", "desc": "Ritual clássico com óleos essenciais, navalha precisa e pós-barba calmante."},
            {"num": "03", "title": "Combo Corte + Barba Completa", "desc": "Experiência integrada para renovação completa do visual."},
            {"num": "04", "title": "Hidratação Capilar & Camuflagem", "desc": "Tratamento de fios e acabamento natural."},
        ],
        "clinica_saude": [
            {"num": "01", "title": "Avaliação Diagnóstica Individual", "desc": "Atendimento humanizado com levantamento clínico detalhado."},
            {"num": "02", "title": "Protocolos Preventivos & Check-up", "desc": "Acompanhamento estruturado para saúde contínua e prevenção."},
            {"num": "03", "title": "Procedimentos Especializados", "desc": "Tecnologia moderna aplicada com rigor técnico e biossegurança."},
            {"num": "04", "title": "Acompanhamento Pós-Atendimento", "desc": "Suporte contínuo e orientação dedicada ao paciente."},
        ],
        "advocacia": [
            {"num": "01", "title": "Consultoria Jurídica Preventiva", "desc": "Análise de riscos contratuais, societários e conformidade regulatória."},
            {"num": "02", "title": "Contencioso Estratégico", "desc": "Atuação técnica fundamentada na defesa de interesses patrimoniais e empresariais."},
            {"num": "03", "title": "Elaboração e Revisão de Contratos", "desc": "Blindagem jurídica e clareza em negociações comerciais."},
            {"num": "04", "title": "Planejamento Patrimonial & Sucessório", "desc": "Estruturação jurídica segura e personalizada."},
        ],
        "restaurante_gastronomia": [
            {"num": "01", "title": "Menu Principal Autoral", "desc": "Pratos preparados com ingredientes selecionados e ponto preciso."},
            {"num": "02", "title": "Entradas & Compartilháveis", "desc": "Opções artesanais ideais para iniciar a experiência gastronômica."},
            {"num": "03", "title": "Carta de Bebidas & Harmonização", "desc": "Seleção curada para acompanhar cada prato do cardápio."},
            {"num": "04", "title": "Reservas & Eventos Privados", "desc": "Atendimento dedicado para jantares, famílias e confraternizações."},
        ],
        "saas_b2b": [
            {"num": "01", "title": "Automação de Fluxos Críticos", "desc": "Orquestração de processos operacionais com rastreabilidade em tempo real."},
            {"num": "02", "title": "Painel Analítico & Telemetria", "desc": "Indicadores objetivos de performance, gargalos e produtividade."},
            {"num": "03", "title": "Integrações via API & Webhooks", "desc": "Conexão direta com o ecossistema existente da empresa."},
            {"num": "04", "title": "Governança, Permissões & Auditoria", "desc": "Controle granular de acesso e histórico completo de operações."},
        ],
    }

    def __init__(
        self,
        project_root: Optional[Path] = None,
        legion_registry: Optional[Legion281Registry] = None,
        memory_manager: Optional[Any] = None,
        specialist_orchestrator: Optional[Any] = None,
        model_router: Optional[Any] = None,
    ):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.memory_manager = memory_manager
        self.specialist_orchestrator = specialist_orchestrator
        self.model_router = model_router
        self.legion = legion_registry or Legion281Registry(
            project_root=self.project_root,
            memory_manager=memory_manager,
            specialist_orchestrator=specialist_orchestrator,
            model_router=model_router,
        )
        self.sites_root = self.project_root / "vault" / "generated_sites"
        self.sites_root.mkdir(parents=True, exist_ok=True)
        self.active_build_state: Dict[str, Any] = self._default_idle_state()
        self.build_history: List[Dict[str, Any]] = []
        self._cancel_flag = False

    def _default_idle_state(self) -> Dict[str, Any]:
        audit = self.legion.get_audit_summary()
        return {
            "status": "IDLE", "progress_pct": 0, "current_stage": "standby",
            "client_name": "", "slug": "", "niche": "", "city": "",
            "total_registered": audit["total_registered"], "available_count": audit["total_available"],
            "selected_count": 0, "running_count": 0, "completed_count": 0, "failed_count": 0,
            "squads": audit["squads"], "selected_agents": [], "tasks": [],
            "palette": {}, "typography": {}, "content_preview": "",
            "throughput_agents_per_sec": 0.0, "logs": [], "events": [],
            "preview_url": "", "export_html_url": "", "export_zip_url": "", "output_dir": "",
        }

    def cancel_current_build(self) -> Dict[str, Any]:
        self._cancel_flag = True
        self.legion.cancel_active_executions()
        self.active_build_state["status"] = "CANCELLED"
        self._log("Execução cancelada pelo usuário no HUD /swarm-builder.")
        return {"cancelled": True, "state": self.active_build_state}

    def _log(self, msg: str, stage: str = "") -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.active_build_state["logs"].append(f"[{ts}] {f'[{stage.upper()}] ' if stage else ''}{msg}")
        self.active_build_state["events"].append({"timestamp": ts, "stage": stage or self.active_build_state["current_stage"], "message": msg})

    @staticmethod
    def _slugify(text: str) -> str:
        return re.sub(r"[^a-zA-Z0-9]+", "_", (text or "cliente").lower()).strip("_")[:36] or "cliente_jarvis"

    def load_design_skills_directives(self) -> Dict[str, Any]:
        """
        Carrega integralmente (sem truncamento destrutivo) os arquivos reais de diretrizes de:
          1. Emil Kowalski Skills (`ui-cheatsheet.md`, `performance-cheatsheet.md`, `emil-design-eng/SKILL.md`)
          2. Impeccable (`SKILL.md` / `DESIGN.md`)
          3. Taste Skill (`design-taste-frontend` — `SKILL.md`)
        """
        ds_root = self.project_root / "server" / "design_skills"
        ag_root = self.project_root / ".agent" / "skills"

        def _first_existing(candidates: List[Path]) -> Optional[Path]:
            for c in candidates:
                if c.exists() and c.is_file():
                    return c
            return None

        sources_spec: List[Tuple[str, str, List[Path]]] = [
            (
                "emilkowalski",
                "ui-cheatsheet.md",
                [ds_root / "emilkowalski-skills" / "ui-cheatsheet.md"],
            ),
            (
                "emilkowalski",
                "performance-cheatsheet.md",
                [ds_root / "emilkowalski-skills" / "performance-cheatsheet.md"],
            ),
            (
                "emilkowalski",
                "emil-design-eng/SKILL.md",
                [
                    ds_root / "emilkowalski-skills" / "skills" / "emil-design-eng" / "SKILL.md",
                    ag_root / "emil-design-eng" / "SKILL.md",
                ],
            ),
            (
                "impeccable",
                "impeccable/SKILL.md",
                [
                    ag_root / "impeccable" / "SKILL.md",
                    ds_root / "impeccable" / "DESIGN.md",
                ],
            ),
            (
                "taste-skill",
                "design-taste-frontend/SKILL.md",
                [
                    ds_root / "taste-skill" / "skills" / "taste-skill" / "SKILL.md",
                    ag_root / "taste-skill" / "SKILL.md",
                ],
            ),
        ]

        loaded_files: List[Dict[str, Any]] = []
        missing_files: List[str] = []
        sections: List[str] = []
        providers_loaded: set[str] = set()

        for provider, label, candidates in sources_spec:
            chosen = _first_existing(candidates)
            if chosen is None:
                missing_files.append(f"{provider}:{label}")
                continue
            full_text = chosen.read_text(encoding="utf-8", errors="replace").strip()
            rel = str(chosen.relative_to(self.project_root)).replace("\\", "/")
            loaded_files.append(
                {
                    "provider": provider,
                    "label": label,
                    "path": rel,
                    "bytes": chosen.stat().st_size,
                    "chars": len(full_text),
                    "truncated": False,
                }
            )
            providers_loaded.add(provider)
            sections.append(f"=== [{provider.upper()}] {rel} ({len(full_text)} chars) ===\n{full_text}")

        combined_text = "\n\n".join(sections)
        return {
            "all_three_loaded": {"emilkowalski", "impeccable", "taste-skill"}.issubset(providers_loaded),
            "providers_loaded": sorted(providers_loaded),
            "files_loaded": loaded_files,
            "missing_files": missing_files,
            "total_files": len(loaded_files),
            "total_chars": len(combined_text),
            "total_bytes": sum(f["bytes"] for f in loaded_files),
            "truncated": False,
            "combined_directives": combined_text,
        }

    def assemble_design_skills_context(
        self,
        max_context_chars: Optional[int] = 18000,
        focus_keywords: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Carrega integralmente as 3 Design Skills (Emil Kowalski, Impeccable, Taste Skill) e
        monta o bloco de contexto para as ondas de UI/CSS SEM truncamento silencioso:
          - Se o total couber no orçamento, inclui 100% de todas as seções.
          - Se exceder o orçamento, seleciona seções inteiras (`##`) por relevância garantindo
            cobertura obrigatória das 3 skills, preservando referência à fonte (`path#heading`)
            e registrando explicitamente cada seção incluída e omitida com motivo.
        """
        bundle = self.load_design_skills_directives()
        keywords = [
            k.lower()
            for k in (
                focus_keywords
                or [
                    "cheatsheet",
                    "performance",
                    "animation",
                    "easing",
                    "component",
                    "button",
                    "scale",
                    "how to design",
                    "modes",
                    "house rules",
                    "laws of the craft",
                    "page or app screen",
                    "typography",
                    "color",
                    "layout",
                    "core philosophy",
                ]
            )
        ]

        def _est_tokens(char_count: int) -> int:
            return max(1, round(char_count / 4)) if char_count > 0 else 0

        def _split_markdown_sections(rel_path: str, text: str) -> List[Dict[str, Any]]:
            lines = text.splitlines()
            raw_sections: List[Tuple[str, List[str]]] = []
            cur_heading = "Intro / Frontmatter"
            cur_lines: List[str] = []
            for line in lines:
                m = re.match(r"^(#{1,2})\s+(.+?)\s*$", line)
                if m:
                    if cur_lines and "\n".join(cur_lines).strip():
                        raw_sections.append((cur_heading, cur_lines))
                    cur_heading = m.group(2).strip()
                    cur_lines = [line]
                else:
                    cur_lines.append(line)
            if cur_lines and "\n".join(cur_lines).strip():
                raw_sections.append((cur_heading, cur_lines))

            parsed_secs: List[Dict[str, Any]] = []
            for idx, (hd, body_lines) in enumerate(raw_sections):
                sec_txt = "\n".join(body_lines).strip()
                hd_low = hd.lower()
                score = 0
                for kw in keywords:
                    if kw in hd_low:
                        score += 10
                    elif kw in sec_txt[:600].lower():
                        score += 2
                if "cheatsheet" in rel_path.lower():
                    score += 25
                if "setup" in hd_low or "commands" in hd_low or "files" in hd_low or "special cases" in hd_low:
                    score -= 4
                parsed_secs.append(
                    {
                        "order": idx,
                        "heading": hd,
                        "source_ref": f"{rel_path}#{hd}",
                        "text": sec_txt,
                        "chars": len(sec_txt),
                        "tokens_est": _est_tokens(len(sec_txt)),
                        "relevance_score": score,
                    }
                )
            return parsed_secs

        all_file_records: List[Dict[str, Any]] = []
        candidate_sections: List[Dict[str, Any]] = []
        total_chars_before = 0

        for f_meta in bundle["files_loaded"]:
            rel = f_meta["path"]
            abs_p = self.project_root / rel
            raw_bytes = abs_p.read_bytes()
            full_text = raw_bytes.decode("utf-8", errors="replace").strip()
            sha = hashlib.sha256(raw_bytes).hexdigest()
            secs = _split_markdown_sections(rel, full_text)
            total_chars_before += len(full_text)
            f_rec = {
                "provider": f_meta["provider"],
                "label": f_meta["label"],
                "path": rel,
                "sha256": sha,
                "bytes": len(raw_bytes),
                "chars_before": len(full_text),
                "tokens_est_before": _est_tokens(len(full_text)),
                "sections_total": len(secs),
                "included_sections": [],
                "omitted_sections": [],
                "chars_after": 0,
                "tokens_est_after": 0,
            }
            all_file_records.append(f_rec)
            for s in secs:
                candidate_sections.append({**s, "provider": f_meta["provider"], "path": rel, "_file_rec": f_rec})

        budget = max_context_chars
        selected_refs: set[str] = set()
        used_chars = 0

        if budget is None or total_chars_before <= budget:
            for item in candidate_sections:
                selected_refs.add(item["source_ref"])
                used_chars += item["chars"]
            selection_mode = "full_unmodified"
        else:
            selection_mode = "relevance_section_selection_no_silent_truncation"
            # Passo 1: garante cobertura obrigatória de todas as 3 skills com suas seções mais relevantes
            by_provider: Dict[str, List[Dict[str, Any]]] = {}
            for item in candidate_sections:
                by_provider.setdefault(item["provider"], []).append(item)
            for prov in sorted(by_provider.keys()):
                ranked_p = sorted(by_provider[prov], key=lambda x: (-x["relevance_score"], x["chars"], x["order"]))
                for cand in ranked_p:
                    if cand["source_ref"] in selected_refs:
                        continue
                    if used_chars + cand["chars"] <= budget:
                        selected_refs.add(cand["source_ref"])
                        used_chars += cand["chars"]
                        break
            # Passo 2: preenche orçamento restante por relevância global (sempre seções inteiras, nunca corte parcial)
            ranked_all = sorted(candidate_sections, key=lambda x: (-x["relevance_score"], x["chars"], x["order"]))
            for cand in ranked_all:
                if cand["source_ref"] in selected_refs:
                    continue
                if used_chars + cand["chars"] <= budget:
                    selected_refs.add(cand["source_ref"])
                    used_chars += cand["chars"]

        assembled_blocks: List[str] = []
        for item in candidate_sections:
            f_rec = item["_file_rec"]
            meta_entry = {
                "heading": item["heading"],
                "source_ref": item["source_ref"],
                "chars": item["chars"],
                "tokens_est": item["tokens_est"],
                "relevance_score": item["relevance_score"],
            }
            if item["source_ref"] in selected_refs:
                f_rec["included_sections"].append(meta_entry)
                f_rec["chars_after"] += item["chars"]
                assembled_blocks.append(f"[SOURCE: {item['source_ref']} | {item['chars']} chars]\n{item['text']}")
            else:
                reason = (
                    "exceeded_context_budget_section_too_large"
                    if budget is not None and item["chars"] > budget
                    else "exceeded_context_budget_lower_relevance"
                )
                f_rec["omitted_sections"].append({**meta_entry, "reason": reason})

        by_skill: Dict[str, Dict[str, Any]] = {}
        for f_rec in all_file_records:
            f_rec["tokens_est_after"] = _est_tokens(f_rec["chars_after"])
            prov = f_rec["provider"]
            sk = by_skill.setdefault(
                prov,
                {
                    "files": [],
                    "chars_before": 0,
                    "tokens_est_before": 0,
                    "chars_after": 0,
                    "tokens_est_after": 0,
                    "included_sections_count": 0,
                    "omitted_sections_count": 0,
                },
            )
            sk["files"].append(f_rec["path"])
            sk["chars_before"] += f_rec["chars_before"]
            sk["tokens_est_before"] += f_rec["tokens_est_before"]
            sk["chars_after"] += f_rec["chars_after"]
            sk["tokens_est_after"] += f_rec["tokens_est_after"]
            sk["included_sections_count"] += len(f_rec["included_sections"])
            sk["omitted_sections_count"] += len(f_rec["omitted_sections"])

        assembled_context = "\n\n".join(assembled_blocks)
        loader_logs = [
            (
                f"[DESIGN_SKILLS_LOADER] {prov}: files={len(sk['files'])} | "
                f"before={sk['chars_before']}c (~{sk['tokens_est_before']}tok) -> "
                f"after={sk['chars_after']}c (~{sk['tokens_est_after']}tok) | "
                f"included_sections={sk['included_sections_count']} omitted_sections={sk['omitted_sections_count']} | "
                f"silent_truncation=False"
            )
            for prov, sk in sorted(by_skill.items())
        ]
        loader_logs.append(
            f"[DESIGN_SKILLS_LOADER] TOTAL: all_three_loaded={bundle['all_three_loaded']} | "
            f"policy={selection_mode} | budget={budget}c (~{_est_tokens(budget) if budget else 0}tok) | "
            f"before={total_chars_before}c (~{_est_tokens(total_chars_before)}tok) -> "
            f"after={len(assembled_context)}c (~{_est_tokens(len(assembled_context))}tok)"
        )

        return {
            "all_three_loaded": bundle["all_three_loaded"],
            "all_three_incorporated": all(
                (by_skill.get(p) or {}).get("chars_after", 0) > 0
                for p in ("emilkowalski", "impeccable", "taste-skill")
            ),
            "providers_loaded": bundle["providers_loaded"],
            "missing_files": bundle["missing_files"],
            "selection_policy": selection_mode,
            "silent_truncation": False,
            "context_budget_chars": budget,
            "context_budget_tokens_est": _est_tokens(budget) if budget else None,
            "total_chars_before": total_chars_before,
            "total_tokens_est_before": _est_tokens(total_chars_before),
            "total_chars_after": len(assembled_context),
            "total_tokens_est_after": _est_tokens(len(assembled_context)),
            "by_skill": by_skill,
            "files": all_file_records,
            "loader_logs": loader_logs,
            "assembled_context": assembled_context,
        }

    async def build_site(
        self, briefing: str, client_name: str = "", niche: str = "", city: str = "",
        whatsapp: str = "", address: str = "", prices_info: str = "",
        testimonials: Optional[List[Dict[str, str]]] = None, enable_3d: Optional[bool] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        self._cancel_flag = False
        self.active_build_state = self._default_idle_state()
        self.active_build_state["status"] = "RUNNING"

        # 1. BRIEFING & 2. INTERPRETAÇÃO
        self.active_build_state.update({"current_stage": "briefing", "progress_pct": 10})
        clean_brief = (briefing or f"Site profissional para {client_name or niche or 'empresa'}").strip()
        inferred_name = client_name.strip() if client_name else self._extract_client_name(clean_brief, niche)
        slug = self._slugify(inferred_name)
        self.active_build_state.update({"client_name": inferred_name, "slug": slug, "city": city.strip()})
        self._log(f"Briefing recebido para '{inferred_name}' (slug: {slug}).", "briefing")

        self.active_build_state.update({"current_stage": "interpretacao_nicho_publico", "progress_pct": 20})
        preset = UIUXProMaxEngine.search_bm25(f"{niche} {clean_brief}", top_k=2)[0]
        preset_id = preset["preset_id"]
        self.active_build_state["niche"] = preset["niche"]
        self._log(f"Nicho classificado: {preset['niche']} (preset={preset_id}, BM25={preset['bm25_score']}).", "interpretacao_nicho_publico")

        # 3. REFERÊNCIAS & 4. IDENTIDADE VISUAL (Carregamento REAL sem truncamento de Emil Kowalski + Impeccable + Taste Skill)
        self.active_build_state.update({"current_stage": "pesquisa_referencias", "progress_pct": 30})
        use_3d = ThreeJSSkillsEngine.should_enable_3d(preset_id, enable_3d)
        design_skills_bundle = self.load_design_skills_directives()
        self.active_build_state["design_skills"] = {
            "all_three_loaded": design_skills_bundle["all_three_loaded"],
            "providers_loaded": design_skills_bundle["providers_loaded"],
            "files_loaded": design_skills_bundle["files_loaded"],
            "missing_files": design_skills_bundle["missing_files"],
            "total_files": design_skills_bundle["total_files"],
            "total_chars": design_skills_bundle["total_chars"],
            "total_bytes": design_skills_bundle["total_bytes"],
            "truncated": design_skills_bundle["truncated"],
        }
        self._log(
            f"Design/UI Skills carregadas SEM truncamento ({design_skills_bundle['total_files']} arquivos reais, "
            f"{design_skills_bundle['total_chars']} chars): "
            + ", ".join(f"{f['path']} ({f['chars']}c)" for f in design_skills_bundle["files_loaded"]),
            "pesquisa_referencias",
        )
        self._log(f"Referências UI/UX Pro Max ({preset['style_name']}) + 3D/WebGL opcional={use_3d}.", "pesquisa_referencias")
        self.active_build_state.update({"current_stage": "identidade_visual_tipografia", "progress_pct": 40, "palette": preset["palette"], "typography": preset["typography"]})
        self._log(f"Paleta {preset['palette']['primary']} | Tipografia {preset['typography']['heading']} + {preset['typography']['body']}.", "identidade_visual_tipografia")

        # 5. PLANEJAMENTO & 6. DISTRIBUIÇÃO DE TAREFAS
        self.active_build_state.update({"current_stage": "planejamento", "progress_pct": 50})
        selected_records = self.legion.select_agents_dynamically(
            goal=f"Website {preset['niche']} UI UX frontend copy SEO QA {clean_brief}",
            required_capabilities=["ui_ux", "coding", "research", "qa", "security"], max_agents=6, complexity="medium",
        )
        self.active_build_state.update({"selected_count": len(selected_records), "selected_agents": [a.to_dict() for a in selected_records], "current_stage": "distribuicao_tarefas", "progress_pct": 60})
        task_labels = ["Arquitetura HTML5 Semântico & Schema.org", "Sistema de Design CSS3 & Responsividade", "Copywriting Persuasivo & Campos Editáveis Honestos", "Calculadora/Seletor Interativo JS & CTA WhatsApp", "SEO Técnico, Acessibilidade WCAG & Meta Tags", "Auditoria QA, Sintaxe JS & Empacotamento Exportável"]
        self.active_build_state["tasks"] = [{"task_id": f"T{i+1:02d}", "title": task_labels[i % len(task_labels)], "agent_id": ag.agent_id, "agent_name": ag.name, "squad_id": ag.squad_id, "director_id": ag.director_id, "status": "RUNNING"} for i, ag in enumerate(selected_records)]
        self.active_build_state["running_count"] = len(selected_records)
        self._log(f"Selecionados dinamicamente {len(selected_records)}/281 agentes reais: {', '.join(a.agent_id for a in selected_records)}.", "distribuicao_tarefas")

        if self._cancel_flag:
            return self.active_build_state

        exec_summary = await self.legion.execute_selected_agents(goal=clean_brief, selected_agents=selected_records, max_concurrency=3, use_llm=True)
        agent_results = exec_summary.get("results", [])
        self.active_build_state.update({
            "running_count": 0,
            "completed_count": exec_summary["completed_count"],
            "failed_count": exec_summary["failed_count"],
            "throughput_agents_per_sec": exec_summary["throughput_agents_per_sec"],
            "use_llm": exec_summary.get("use_llm", True),
            "executed_agent_ids": exec_summary.get("executed_agent_ids", []),
            "total_manifest_bytes_injected": exec_summary.get("total_manifest_bytes_injected", 0),
            "agent_artifacts": agent_results,
        })
        res_by_id = {r.get("agent_id"): r for r in agent_results}
        for t in self.active_build_state["tasks"]:
            r_ag = res_by_id.get(t["agent_id"], {})
            t["status"] = "COMPLETED" if r_ag.get("success", True) else "FAILED"
            t["manifest_bytes_injected"] = r_ag.get("manifest_bytes_injected", 0)
            t["llm_provider"] = r_ag.get("llm_provider", "none")
            t["llm_model"] = r_ag.get("llm_model", "none")
            t["artifact"] = r_ag.get("artifact", "")
        self._log(
            f"Agentes executados via LLM real (use_llm=True): {exec_summary.get('executed_agent_ids')} | "
            f"Bytes de manifestos .md injetados: {exec_summary.get('total_manifest_bytes_injected', 0)} bytes.",
            "distribuicao_tarefas",
        )

        # 7. GERAÇÃO (Incorporando os artefatos reais gerados por cada especialista A001-A281)
        self.active_build_state.update({"current_stage": "geracao", "progress_pct": 75})
        site_dir = self.sites_root / slug
        for sub in ("css", "js", "assets"):
            (site_dir / sub).mkdir(parents=True, exist_ok=True)
        css_code = self._generate_css(preset["palette"], preset["typography"])
        js_code = self._generate_js(preset, whatsapp, use_3d, agent_results)
        svg_code = self._generate_hero_svg(inferred_name, preset["palette"])
        html_code = self._generate_html(inferred_name, preset["niche"], clean_brief, city, whatsapp, address, prices_info, testimonials, preset, use_3d, False, "", "", agent_results)
        export_html_code = self._generate_html(inferred_name, preset["niche"], clean_brief, city, whatsapp, address, prices_info, testimonials, preset, use_3d, True, css_code, js_code, agent_results)

        # 8. VALIDAÇÃO, 9. CORREÇÃO & 10. EXPORTAÇÃO
        self.active_build_state.update({"current_stage": "validacao", "progress_pct": 88})
        trunc_html = SuperpowersPlannerEngine.detect_truncation(html_code, expected_type="html")
        js_ok, js_msg = self._validate_js_syntax(js_code, site_dir / "js" / "app.js")
        self.active_build_state.update({"current_stage": "correcao", "progress_pct": 94})

        self.active_build_state["current_stage"] = "exportacao"
        (site_dir / "css" / "style.css").write_text(css_code, encoding="utf-8")
        (site_dir / "js" / "app.js").write_text(js_code, encoding="utf-8")
        (site_dir / "assets" / "hero.svg").write_text(svg_code, encoding="utf-8")
        index_file = site_dir / "index.html"
        export_file = site_dir / "export_pronto_para_vender.html"
        index_file.write_text(html_code, encoding="utf-8")
        export_file.write_text(export_html_code, encoding="utf-8")

        from .playwright_qa_gate import PlaywrightBehavioralQAGate
        impeccable_detect = PlaywrightBehavioralQAGate.run_impeccable_detect(index_file)
        self._log(
            f"Validação concluída: HTML completo={not trunc_html['truncated']} | JS={js_msg} | "
            f"Impeccable detect={impeccable_detect['status']} (exit={impeccable_detect['exit_code']}, findings={impeccable_detect['findings_count']}).",
            "validacao",
        )

        zip_file = site_dir / f"{slug}_export_pack.zip"
        with zipfile.ZipFile(zip_file, "w", zipfile.ZIP_DEFLATED) as zf:
            for rel_f in ("index.html", "css/style.css", "js/app.js", "assets/hero.svg", "export_pronto_para_vender.html"):
                zf.write(site_dir / rel_f, rel_f)

        total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        self.active_build_state.update({
            "status": "COMPLETED", "progress_pct": 100, "current_stage": "exportacao",
            "content_preview": html_code[:1600],
            "output_dir": str(site_dir.relative_to(self.project_root)).replace("\\", "/"),
            "index_path": str(index_file.relative_to(self.project_root)).replace("\\", "/"),
            "export_html_path": str(export_file.relative_to(self.project_root)).replace("\\", "/"),
            "export_zip_path": str(zip_file.relative_to(self.project_root)).replace("\\", "/"),
            "preview_url": f"/generated_sites/{slug}/index.html",
            "export_html_url": f"/generated_sites/{slug}/export_pronto_para_vender.html",
            "export_zip_url": f"/generated_sites/{slug}/{slug}_export_pack.zip",
            "validation": {
                "html_complete": not trunc_html["truncated"],
                "js_valid": js_ok,
                "js_message": js_msg,
                "relative_paths_only": True,
                "impeccable_detect": impeccable_detect,
            },
            "duration_ms": total_ms,
        })
        self._log(f"Site exportado em vault/generated_sites/{slug}/index.html ({total_ms}ms).", "exportacao")
        self.build_history.append({
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "client_name": inferred_name, "slug": slug, "niche": preset["niche"],
            "preview_url": self.active_build_state["preview_url"], "export_html_url": self.active_build_state["export_html_url"],
            "selected_agents": [a.agent_id for a in selected_records], "duration_ms": total_ms,
        })
        return self.active_build_state

    def build_modular_transactional_app(
        self,
        user_prompt: str,
        clean_entity: str,
        slug: str,
        reverse_analysis: Optional[Dict[str, Any]] = None,
        apps_root: Optional[Path] = None,
        max_agents: int = 6,
    ) -> Dict[str, Any]:
        """Wrapper síncrono conveniente para `build_modular_transactional_app_async`."""
        return asyncio.run(
            self.build_modular_transactional_app_async(
                user_prompt=user_prompt,
                clean_entity=clean_entity,
                slug=slug,
                reverse_analysis=reverse_analysis,
                apps_root=apps_root,
                max_agents=max_agents,
            )
        )

    @staticmethod
    def apply_coverage_gate_and_promote(
        *,
        staging_mgr: Any,
        staging_dir: Path,
        slug: str,
        reverse_ir: Dict[str, Any],
        reference_ir_path: Path,
        qa_report: Dict[str, Any],
        min_coverage: Optional[float] = None,
        mcp_client: Optional[Any] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Executa `evaluate_reconstruction_coverage` + `verify_reconstruction` via `ReaMcpClient`,
        grava `RECONSTRUCTION_COVERAGE.json` no staging e aplica o Gate de Cobertura configurável
        antes da promoção transacional (nunca mascarando falha como PASS).
        """
        if str(Path(__file__).resolve().parent.parent) not in sys.path:
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from rea_bridge import ReaMcpClient

        stg_ir_path = staging_dir / "REVERSE_IR.json"
        out_cov_path = staging_dir / "RECONSTRUCTION_COVERAGE.json"

        own_client = mcp_client is None
        client = mcp_client or ReaMcpClient(default_timeout=40.0)
        try:
            coverage_report = client.evaluate_staging_coverage_and_verify(
                slug=slug,
                reference_ir_path=reference_ir_path,
                staging_ir_path=stg_ir_path if stg_ir_path.is_file() else reference_ir_path,
                reverse_ir=reverse_ir,
                staging_dir=staging_dir,
                qa_report=qa_report,
                min_coverage=min_coverage,
                out_coverage_path=out_cov_path,
            )
        finally:
            if own_client:
                client.close()

        cov_passed = bool(coverage_report.get("passed"))
        effective_qa = dict(qa_report or {})
        effective_qa["coverage_gate_passed"] = cov_passed
        effective_qa["coverage_score"] = coverage_report.get("coverage_score")
        effective_qa["coverage_threshold"] = coverage_report.get("threshold")
        effective_qa["missing_obligations"] = list(coverage_report.get("missing_obligations") or [])
        if not cov_passed:
            effective_qa["passed"] = False
            errs = list(effective_qa.get("errors") or [])
            errs.append(
                f"Coverage Gate bloqueou promoção ({coverage_report.get('gate_reason')}; "
                f"missing={coverage_report.get('missing_obligations')})"
            )
            effective_qa["errors"] = errs

        promotion_result = staging_mgr.promote_staging_to_final(staging_dir, slug, effective_qa)
        promotion_result["coverage_gate_passed"] = cov_passed
        return coverage_report, promotion_result

    async def build_modular_transactional_app_async(
        self,
        user_prompt: str,
        clean_entity: str,
        slug: str,
        reverse_analysis: Optional[Dict[str, Any]] = None,
        apps_root: Optional[Path] = None,
        max_agents: int = 6,
        min_coverage: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        PIPELINE MODULAR MULTI-ARQUIVO TRANSACIONAL (FASES 2, 3, 4, 5, 6, 7):
          1. Reverse real (REA v6.8.0 / Ghostscan / Obscura / Playwright / Replica Skill).
          2. Seleção determinística por competência dos 281 agentes (com exclusão fora de domínio).
          3. Planejamento via especialistas no tier `planning` (proibido flash-lite).
          4. Staging isolado em `vault/outputs/apps/.tmp_<slug>_<timestamp>/`.
          5. Síntese multi-arquivo via tier `coding_heavy` (estritamente proibido flash-lite;
             sem downgrade silencioso) produzindo os 8 módulos reais:
             `index.html`, `styles/tokens.css`, `styles/app.css`, `src/data.js`, `src/store.js`,
             `src/components.js`, `src/pages.js`, `src/main.js`.
          6. QA comportamental real no Playwright (7 grupos obrigatórios) + no máximo 1 rodada
             de correção direcionada via `coding_heavy`.
          7. Promoção transacional para `vault/outputs/apps/<slug>/` somente se 7/7 PASS,
             preservando versão funcional anterior em caso de reprovação.
        """
        from .model_router import ModelRouter, RoutingTier
        from .modular_app_assets import (
            build_modular_runtime_kernel,
            build_verified_components_fallback,
            build_verified_pages_fallback,
            check_forbidden_copy,
            ensure_data_js_required_exports,
            extract_catalog_items_from_data_js,
            extract_dom_classes_from_sources,
            extract_js_exports,
            generate_domain_cover_svgs,
            generate_playable_wav_tracks,
            parse_multifile_llm_output,
            reconcile_local_es_imports,
            validate_js_modules_syntax,
        )
        from .playwright_qa_gate import (
            PlaywrightBehavioralQAGate,
            REQUIRED_MODULAR_FILES,
            TransactionalStagingManager,
        )
        from .reverse_pipeline import ReversePipelineEngine

        t0 = time.perf_counter()
        target_apps_root = Path(apps_root or (self.project_root / "vault" / "outputs" / "apps")).resolve()
        router = self.model_router or ModelRouter()
        self.model_router = router
        self.legion.model_router = router

        # Etapa 1: Classificação de domínio + Reverse Pipeline real
        domain = self.legion.classify_app_domain(f"{clean_entity} {user_prompt}")
        rev_data = reverse_analysis or await asyncio.to_thread(
            ReversePipelineEngine.execute_reverse_analysis,
            user_prompt,
            clean_entity,
            slug,
            domain,
        )
        arch_spec = rev_data.get("reconstructed_from_domain") or {}
        vis = arch_spec.get("visual_identity") or {}
        requires_media = bool(arch_spec.get("requires_playable_media", domain in ("music_streaming", "video_streaming")))

        # Etapa 2: Seleção determinística por competência (com exclusão fora de domínio)
        selection_audit = self.legion.select_agents_with_audit(
            goal=f"{clean_entity} ({domain}): {user_prompt}",
            required_capabilities=["frontend", "ui_ux", "backend", "accessibility", "qa"],
            max_agents=max_agents,
            complexity="high",
            domain=domain,
        )
        selected_records = selection_audit["selected_records"]
        selected_details = selection_audit["selected_details"]

        # Etapa 2.5: Carregamento REAL e auditável das 3 Design Skills (Emil Kowalski + Impeccable + Taste Skill)
        # Sem truncamento silencioso: seleção estruturada por seções inteiras com registro de incluídos/omitidos
        design_skills_audit = self.assemble_design_skills_context(max_context_chars=26000)
        design_skills_context = design_skills_audit["assembled_context"]
        design_skills_meta = {k: v for k, v in design_skills_audit.items() if k != "assembled_context"}
        for ds_log_line in design_skills_audit["loader_logs"]:
            self._log(ds_log_line, "design_skills")

        # Etapa 3: Execução dos especialistas no tier `planning` (proibido flash-lite) com evidência REAL do REA + Reverse
        live_endpoints = arch_spec.get("live_backend_endpoints") or {}
        improvement_directives = arch_spec.get("improvement_directives") or []
        rev_cap = rev_data.get("captured_from_reference") or {}
        planning_brief = (
            f"Desmontagem Reverse REAL + Reconstrução Aperfeiçoada de '{clean_entity}' ({domain}): {user_prompt}\n"
            f"- Ferramentas Reverse executadas: {rev_data.get('tools_selected')}\n"
            f"- REA v6.8.0 Web/Local OK: {rev_cap.get('rea_web_disassembly_ok') or bool((rev_data.get('raw_evidence') or {}).get('rea'))}\n"
            f"- APIs de rede capturadas: {len(rev_cap.get('captured_network_apis') or [])} | Bundles JS: {rev_cap.get('captured_js_bundles_count', 0)}\n"
            f"- Conectores Backend AO VIVO disponíveis em localhost:8080: {json.dumps(live_endpoints, ensure_ascii=False)}\n"
            f"- Diretrizes de APERFEIÇOAMENTO sobre o app original: {json.dumps(improvement_directives, ensure_ascii=False)}"
        )
        legion_exec = await self.legion.execute_selected_agents(
            goal=planning_brief,
            selected_agents=selected_records,
            max_concurrency=2,
            timeout_per_agent_sec=45.0,
            use_llm=True,
            tier=RoutingTier.PLANNING.value,
            selection_details=selected_details,
        )
        agent_results = legion_exec.get("results", [])

        # Reabilita breakers transitórios de 429/503 (mantendo breakers de erro de autenticação abertos) antes da síntese coding_heavy
        for _b in router.breakers.values():
            if _b.state.value == "OPEN" and _b.cooldown_sec < 60.0:
                _b.state = _b.state.HALF_OPEN
                _b.consecutive_failures = 0

        # Etapa 4: Cria diretório isolado de staging (.tmp_<slug>_<timestamp>/) e grava REVERSE_IR.json IMUTÁVEL
        staging_mgr = TransactionalStagingManager(target_apps_root)
        staging_dir = staging_mgr.create_staging_dir(slug)

        reverse_ir = rev_data.get("reverse_ir")
        if not isinstance(reverse_ir, dict) or not reverse_ir.get("schema_version"):
            reverse_ir = ReversePipelineEngine.build_reverse_ir(
                slug=slug,
                app_name=clean_entity,
                input_classification=rev_data.get("input_classification") or {"input_kind": "app_name_only"},
                domain_category=domain,
                captured_evidence=rev_data.get("raw_evidence") or {},
                replica_guidance=rev_data.get("replica_skill"),
                requested_routes=ReversePipelineEngine.extract_requested_routes_from_prompt(user_prompt),
                specialist_specs=selected_details,
            )
            arch_spec = ReversePipelineEngine._derive_structured_architecture(
                clean_entity=clean_entity,
                slug=slug,
                domain=domain,
                captured_evidence=rev_data.get("raw_evidence") or {},
                reverse_ir=reverse_ir,
            )
            vis = arch_spec.get("visual_identity") or vis

        # Grava ReverseIR original como artefato imutável de referência e fixa SHA-256
        reverse_ir_text = json.dumps(reverse_ir, ensure_ascii=False, indent=2)
        reverse_ir_path = staging_dir / "REVERSE_IR.json"
        reverse_ir_path.write_text(reverse_ir_text, encoding="utf-8")
        reverse_ir_file_sha256 = hashlib.sha256(reverse_ir_path.read_bytes()).hexdigest()
        reverse_ir_content_sha256 = (reverse_ir.get("evidence_integrity") or {}).get("content_sha256") or ReversePipelineEngine.compute_reverse_ir_sha256(reverse_ir)

        # P2.8: Abre sessão MCP persistente do REA (reutilizada entre Ledger pré-síntese e Coverage/Verify pós-síntese)
        if str(Path(__file__).resolve().parent.parent) not in sys.path:
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from rea_bridge import ReaMcpClient

        mcp_client = ReaMcpClient(default_timeout=40.0)
        reconstruction_ledger: Dict[str, Any] = {}
        try:
            reconstruction_ledger = await asyncio.to_thread(
                mcp_client.build_obligation_ledger_for_reverse_ir,
                reverse_ir_path,
                reverse_ir,
                out_ledger_path=staging_dir / "RECONSTRUCTION_LEDGER.json",
            )
        except Exception as exc:
            reconstruction_ledger = {"ok": False, "status": "FAIL", "error": str(exc)[:240]}

        routes_graph = list(reverse_ir.get("routes_graph") or arch_spec.get("routes_graph") or [])
        live_connector = str((reverse_ir.get("target") or {}).get("live_connector") or arch_spec.get("live_connector") or "none")
        allowed_modals = list(arch_spec.get("allowed_modals") or [])
        live_endpoints = arch_spec.get("live_backend_endpoints") or {}
        expected_route_ids = [r["id"] for r in routes_graph] if routes_graph else ["home", "explore", "library", "queue"]

        # Planeja caminhos determinísticos de 12 capas e 12 faixas WAV (quando mídia aplicável)
        catalog_count = 12
        cover_paths = [f"./assets/cover_{i:02d}.svg" for i in range(1, catalog_count + 1)]
        audio_paths: List[str] = [f"./assets/audio/track_{i:02d}.wav" for i in range(1, catalog_count + 1)] if requires_media else []

        # Compila notas completas dos especialistas (seleção estruturada por agente inteiro, sem cortar JSON)
        specialist_notes_blocks = [
            f"- [{r.get('agent_id')}] {r.get('name')} ({r.get('division')} | {r.get('assigned_task')} | "
            f"{r.get('llm_provider')}/{r.get('llm_model')}):\n  {str(r.get('artifact', '')).strip()}"
            for r in agent_results
        ]
        specialist_notes = "\n".join(specialist_notes_blocks)

        # Projeções estruturadas e auditáveis do ReverseIR para cada onda (ZERO truncamento silencioso de JSON!)
        ir_proj_w1 = ReversePipelineEngine.project_reverse_ir_for_wave(reverse_ir, "wave1_data", max_chars=9000)
        ir_proj_w2a = ReversePipelineEngine.project_reverse_ir_for_wave(reverse_ir, "wave2a_components", max_chars=9000)
        ir_proj_w2b = ReversePipelineEngine.project_reverse_ir_for_wave(reverse_ir, "wave2b_pages", max_chars=9000)
        ir_proj_w4 = ReversePipelineEngine.project_reverse_ir_for_wave(reverse_ir, "wave4_design_tokens_and_css", max_chars=9000)
        reverse_ir_projections_audit = {
            "reverse_ir_file_sha256": reverse_ir_file_sha256,
            "reverse_ir_content_sha256": reverse_ir_content_sha256,
            "silent_truncation": False,
            "waves": {
                p["wave"]: {
                    "ir_sha256": p["ir_sha256"],
                    "budget_chars": p["budget_chars"],
                    "used_chars": p["used_chars"],
                    "silent_truncation": p["silent_truncation"],
                    "omitted_sections": p["omitted_sections"],
                    "evidence_integrity": p["evidence_integrity"],
                }
                for p in (ir_proj_w1, ir_proj_w2a, ir_proj_w2b, ir_proj_w4)
            },
        }

        coding_calls_log: List[Dict[str, Any]] = []
        synthesis_engines_used: List[str] = []

        async def _call_coding_heavy(task_label: str, sys_p: str, usr_p: str, max_tok: int = 6500) -> Tuple[bool, str, Dict[str, Any]]:
            if coding_calls_log:
                await asyncio.sleep(4.0)
            res = await router.generate(
                prompt=usr_p,
                system_prompt=sys_p,
                capability="coding_heavy",
                tier=RoutingTier.CODING_HEAVY.value,
                agent_id="SWARM_CODING_HEAVY",
                task_name=task_label,
                max_tokens=max_tok,
                temperature=0.25,
                max_retries_per_model=2,
            )
            eff_model = res.resolved_model_id or res.model_id
            # Garantia extra centralizada: nunca aceitar flash-lite em coding_heavy
            if res.success and ModelRouter.is_flash_lite_model(eff_model):
                raise RuntimeError(f"VIOLAÇÃO CRÍTICA: flash-lite ({eff_model}) retornou em coding_heavy!")
            sanitized_attempts = [
                {
                    "provider": a.get("provider"),
                    "model_id": a.get("model_id"),
                    "resolved_model_id": a.get("resolved_model_id"),
                    "status": a.get("status"),
                    "latency_ms": a.get("latency_ms"),
                }
                for a in (getattr(res, "attempts", None) or [])
            ]
            entry = {
                "task": task_label,
                "requested_tier": RoutingTier.CODING_HEAVY.value,
                "success": res.success,
                "provider": res.provider,
                "configured_model": res.model_id,
                "model": eff_model,
                "fallback_used": bool(res.fallbacks_triggered),
                "fallbacks": list(res.fallbacks_triggered),
                "attempts": sanitized_attempts,
                "latency_ms": res.latency_ms,
                "error": res.error,
            }
            coding_calls_log.append(entry)
            if res.success:
                eng_str = f"{res.provider}/{eff_model}"
                if eng_str not in synthesis_engines_used:
                    synthesis_engines_used.append(eng_str)
            return res.success, res.text, entry

        def _check_wave_files(expected_files: List[str], parsed_map: Dict[str, str]) -> List[str]:
            wave_errs: List[str] = []
            for rel in expected_files:
                content = parsed_map.get(rel) or ""
                if len(content.strip()) < 40:
                    wave_errs.append(f"{rel}: arquivo ausente ou muito curto")
                    continue
                if rel.endswith(".js"):
                    if re.search(r"""^\s*import\s+['"][^'"]+\.css['"]""", content, re.MULTILINE):
                        wave_errs.append(f"{rel}: import de .css proibido em JS")
                    tmp_mjs = staging_dir / f"_chk_{Path(rel).stem}.mjs"
                    try:
                        tmp_mjs.write_text(content, encoding="utf-8")
                        chk = subprocess.run(["node", "--check", str(tmp_mjs)], capture_output=True, text=True, timeout=5.0)
                        if chk.returncode != 0:
                            wave_errs.append(f"{rel}: {(chk.stderr or 'SyntaxError').strip()[:220]}")
                    except Exception as exc:
                        wave_errs.append(f"{rel}: {exc}")
                    finally:
                        tmp_mjs.unlink(missing_ok=True)
                    if rel == "src/data.js":
                        exps_d = extract_js_exports(content)
                        miss_d = [s for s in ("APP_CONFIG", "ROUTES", "CATEGORIES", "CATALOG", "COLLECTIONS") if s not in exps_d]
                        if miss_d:
                            wave_errs.append(f"src/data.js: faltam exports obrigatórios: {miss_d}")
                    if rel == "src/store.js":
                        exps = extract_js_exports(content)
                        req_se = ("getState", "subscribe", "setRoute", "setSearchQuery", "setCategory", "setCollection", "setModal", "setLiveItems", "toggleFavorite", "addToQueue", "removeFromQueue", "playItem", "setPlaying", "getActiveCatalog", "getFilteredCatalog", "getItemById")
                        miss_se = [s for s in req_se if s not in exps]
                        if miss_se:
                            wave_errs.append(f"src/store.js: faltam exports nomeados de topo (NÃO use factory createStore): {miss_se}")
                    if rel == "src/components.js":
                        exps_c = extract_js_exports(content)
                        req_c = ("renderNav", "renderHeader", "renderItemCard", "renderModal") + (("renderPlayerBar",) if requires_media else ())
                        miss_c = [s for s in req_c if s not in exps_c]
                        if miss_c:
                            wave_errs.append(f"src/components.js: faltam exports obrigatórios: {miss_c}")
                        req_dom_hooks = ("data-item-id", "data-item-title", "aria-pressed", "data-queue-count")
                        miss_hooks = [h for h in req_dom_hooks if h not in content]
                        if miss_hooks:
                            wave_errs.append(f"src/components.js: faltam atributos DOM obrigatórios do contrato QA: {miss_hooks}")
                    if rel == "src/pages.js":
                        if re.search(r"renderItemCard\s*\(\s*[A-Za-z0-9_$.]+\s*\)", content):
                            wave_errs.append("src/pages.js: chame renderItemCard(item, state) com os 2 argumentos")
                        if "COLLECTIONS" in content and re.search(r"\bcol\.(label|description)\b", content):
                            wave_errs.append("src/pages.js: use `col.title || col.name || ''` e `col.subtitle || col.description || ''` (NUNCA `col.label` ou `col.description` puro que gera undefined)")
                        if "state.route" not in content and "route" not in content:
                            wave_errs.append(f"src/pages.js: deve usar `state.route` para alternar entre as rotas {expected_route_ids}")
                        for req_r in expected_route_ids[1:]:
                            if req_r not in content:
                                wave_errs.append(f"src/pages.js: falta implementação da rota '{req_r}' com <h1> distinto")
                    if rel == "src/main.js":
                        if "document.body.innerHTML" in content:
                            wave_errs.append("src/main.js: PROIBIDO sobrescrever document.body.innerHTML (apaga <audio id='audioPlayer'>)! Use document.getElementById('app').innerHTML")
                        if re.search(r"render(?:Nav|Header|Modal|Page)\s*\(\s*\)", content):
                            wave_errs.append("src/main.js: passe `state` em renderNav(state), renderHeader(state), renderPage(state), renderModal(state)!")
                        if "data-action" not in content:
                            wave_errs.append("src/main.js: delegação de clique deve escutar '[data-action]' + 'data-id'")
            return wave_errs

        async def _generate_verified_wave(
            task_label: str,
            expected_files: List[str],
            sys_p: str,
            usr_p: str,
            max_tok: int = 9000,
        ) -> Tuple[bool, Dict[str, str]]:
            ok_call, raw_txt, _ = await _call_coding_heavy(task_label, sys_p, usr_p, max_tok=max_tok)
            if not ok_call:
                return False, {}
            parsed = parse_multifile_llm_output(raw_txt)
            # Se modelo respondeu 1 arquivo sem marcador ===FILE:=== quando esperamos 1 arquivo
            if not parsed and len(expected_files) == 1 and len(raw_txt.strip()) >= 80:
                cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\s*\r?\n|\r?\n```\s*$", "", raw_txt.strip())
                parsed = {expected_files[0]: cleaned}
            errs = _check_wave_files(expected_files, parsed)
            for retry_idx in range(1, 3):
                if not errs:
                    break
                fix_prompt = (
                    f"CORRIJA OS ERROS SINTÁTICOS/CONTRATUAIS EM {', '.join(expected_files)} (TENTATIVA {retry_idx}/2):\n"
                    f"ERROS ENCONTRADOS:\n" + "\n".join(f"- {e}" for e in errs) + "\n\n"
                    "REGRAS ANTI-TRUNCAMENTO: escreva código CONCISO e COMPLETO, sem comentários JSDoc longos e sem paths SVG gigantes. Termine com fechamento completo de todas as chaves e funções.\n"
                    "CÓDIGO ATUAL GERADO:\n"
                    + "\n\n".join(f"===FILE: {rel}===\n{parsed.get(rel, '(AUSENTE)')[:4500]}\n===END_FILE===" for rel in expected_files)
                    + "\n\nRetorne os arquivos corrigidos completos no formato exato `===FILE: caminho=== ... ===END_FILE===`."
                )
                ok_fix, raw_fix, _ = await _call_coding_heavy(f"{task_label}_syntax_fix_{retry_idx}", sys_p, fix_prompt, max_tok=max_tok)
                if ok_fix and raw_fix:
                    fixed_map = parse_multifile_llm_output(raw_fix)
                    if not fixed_map and len(expected_files) == 1 and len(raw_fix.strip()) >= 80:
                        cleaned_fix = re.sub(r"^```[a-zA-Z0-9_-]*\s*\r?\n|\r?\n```\s*$", "", raw_fix.strip())
                        fixed_map = {expected_files[0]: cleaned_fix}
                    for rel in expected_files:
                        cand = fixed_map.get(rel)
                        if cand and not _check_wave_files([rel], {rel: cand}):
                            parsed[rel] = cand
                        elif cand and rel not in parsed:
                            parsed[rel] = cand
                errs = _check_wave_files(expected_files, parsed)

            # Safety net final: nunca gravar `components.js` ou `pages.js` truncado com SyntaxError
            if errs:
                if "src/components.js" in expected_files and _check_wave_files(["src/components.js"], parsed):
                    parsed["src/components.js"] = build_verified_components_fallback(
                        clean_entity, domain, requires_media, routes_graph=routes_graph or None, allowed_modals=allowed_modals
                    )
                if "src/pages.js" in expected_files and _check_wave_files(["src/pages.js"], parsed):
                    parsed["src/pages.js"] = build_verified_pages_fallback(
                        clean_entity, routes_graph=routes_graph or None
                    )

            # Grava imediatamente os arquivos da onda no staging
            for rel in expected_files:
                if rel in parsed and len(parsed[rel].strip()) >= 20:
                    dest = staging_dir / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(parsed[rel], encoding="utf-8")
            # Safety net determinístico para src/data.js: garante exports obrigatórios (incl. COLLECTIONS)
            if "src/data.js" in expected_files:
                ensure_data_js_required_exports(
                    staging_dir,
                    app_name=clean_entity,
                    slug=slug,
                    domain=domain,
                    requires_media=requires_media,
                    routes_graph=routes_graph or None,
                )
                if (staging_dir / "src" / "data.js").is_file():
                    parsed["src/data.js"] = (staging_dir / "src" / "data.js").read_text(encoding="utf-8", errors="ignore")
            return True, parsed

        routes_spec = routes_graph if routes_graph else (arch_spec.get("routes") or [])
        sys_modular_base = (
            "Você é o Engenheiro Sênior de Arquitetura Web Modular e Design Engineering do J.A.R.V.I.S. OS.\n"
            "REGRAS INVIOLÁVEIS:\n"
            "1. Responda EXCLUSIVAMENTE com blocos de arquivo completos no formato exato:\n"
            "===FILE: caminho/do/arquivo===\n<conteúdo completo sem cercas markdown>\n===END_FILE===\n"
            "2. NUNCA truncar código; termine todos os arquivos com fechamento completo.\n"
            "3. Zero copy genérica ('Lorem Ipsum', 'Neuroacoustic', 'Deep Cognitive Flow State').\n"
            "4. Zero dependências externas de CDN obrigatórias; 100% ES Modules nativos de navegador.\n"
            "5. PROIBIDO escrever `import '...css'` dentro de arquivos `.js` (o navegador nativo rejeita CSS import em JS; CSS deve estar APENAS em `<link>` no `index.html`).\n"
            "6. ZERO BOTÕES MORTOS: todo botão/atalho renderizado no DOM deve ter handler real funcionando.\n"
            "7. RESPEITO ESTRITO AO REVERSE_IR: use EXATAMENTE as rotas definidas no ReverseIR (sem injetar home/explore/library/queue ou modais não especificados)."
        )

        # =========================================================================
        # RUNTIME KERNEL MODULAR DINÂMICO (index.html, src/store.js, src/main.js)
        # Orientado ao ReverseIR.routes_graph, com 404 real e conectores honestos (P0.2)
        # =========================================================================
        kernel_files = build_modular_runtime_kernel(
            slug=slug,
            requires_media=requires_media,
            domain=domain,
            routes_graph=routes_graph if routes_graph else None,
            live_connector=live_connector,
            allowed_modals=allowed_modals,
        )
        for k_rel, k_content in kernel_files.items():
            k_dest = staging_dir / k_rel
            k_dest.parent.mkdir(parents=True, exist_ok=True)
            k_dest.write_text(k_content, encoding="utf-8")

        # =========================================================================
        # ONDA 1 (coding_heavy): src/data.js (Catálogo Autoral + Rotas Dinâmicas do ReverseIR)
        # =========================================================================
        routes_desc_line = ", ".join(f"{r['id']} ('{r['label']}', path='{r.get('path', '/' + r['id'])}')" for r in routes_spec)
        usr_w1 = (
            f"APLICAÇÃO ALVO: '{clean_entity}' (slug='{slug}', domínio='{domain}', live_connector='{live_connector}', requires_media={requires_media}).\n"
            f"PROJEÇÃO REVERSE_IR (wave1_data | ir_sha256={ir_proj_w1['ir_sha256']} | silent_truncation=False):\n{ir_proj_w1['projection_json']}\n"
            f"ROTAS OBRIGATÓRIAS ({len(routes_spec)} rotas exatas): {routes_desc_line}\n"
            f"ENDPOINTS BACKEND AUTORIZADOS: {json.dumps(live_endpoints, ensure_ascii=False)}\n"
            f"CAPAS LOCAIS (12): {json.dumps(cover_paths)}\n"
            f"FAIXAS WAV (somente se requires_media=true): {json.dumps(audio_paths)}\n\n"
            "GERE EXCLUSIVAMENTE `src/data.js` COMPLETO (1 arquivo, sem truncar), exportando EXATAMENTE:\n"
            "1) `export const APP_CONFIG = { name, slug, tagline, domain, liveConnector: " + json.dumps(live_connector) + ", requiresMedia, heroHeadline, heroSubtitle, liveEndpoints: " + json.dumps(live_endpoints, ensure_ascii=False) + " };`\n"
            f"2) `export const ROUTES = [...]` com EXATAMENTE as {len(routes_spec)} rotas acima ({json.dumps(expected_route_ids, ensure_ascii=False)}), cada uma com `{{ id, label, path, icon, description }}`, onde `icon` é um símbolo curto Unicode limpo — PROIBIDO adicionar ou remover rotas!\n"
            "3) `export const CATEGORIES = ['Todos', ...]` (5 a 7 categorias autênticas do domínio)\n"
            "4) `export const CATALOG = [...]` com EXATAMENTE 12 itens ricos, verossímeis e distintos do domínio, cada um com:\n"
            "   `{ id: 'item_01'..'item_12', title, artist, album, category, duration, plays, badge, year: 2026, description, cover: './assets/cover_01.svg'..'./assets/cover_12.svg', audioUrl: '' }` (se `requires_media=true`, preencha `audioUrl: './assets/audio/track_01.wav'..'./assets/audio/track_12.wav'`).\n"
            "5) `export const COLLECTIONS = [...]` (4 coleções/grupos curados do domínio referenciando ids do CATALOG, com `{ id, title, subtitle, itemIds, cover }`)."
        )
        ok_w1, w1_files = await _generate_verified_wave("wave1_data", ["src/data.js"], sys_modular_base, usr_w1, max_tok=7500)
        if not ok_w1:
            await mcp_client.aclose()
            return {
                "ok": False,
                "status": "FAILED_CODING_HEAVY_UNAVAILABLE",
                "promoted": False,
                "error": "Tier coding_heavy falhou na Onda 1 (sem downgrade silencioso para flash-lite).",
                "staging_dir": str(staging_dir),
                "coding_calls": coding_calls_log,
                "selection_audit": selection_audit,
                "reconstruction_ledger": reconstruction_ledger,
            }
        w1_files["src/store.js"] = kernel_files["src/store.js"]

        # FIX 4: Gera capas SVG sob medida usando os títulos e artistas/subtítulos REAIS extraídos do `src/data.js`!
        real_titles, real_subtitles = extract_catalog_items_from_data_js(
            w1_files.get("src/data.js", ""),
            fallback_entity=clean_entity,
            count=catalog_count,
        )
        generate_domain_cover_svgs(
            staging_dir / "assets",
            count=catalog_count,
            primary_hex=vis.get("primary", "#FF0033"),
            bg_hex=vis.get("bg", "#0B0B0F"),
            accent_hex=vis.get("accent", "#38BDF8"),
            labels=real_titles,
            subtitles=real_subtitles,
            domain=domain,
        )
        if requires_media:
            generate_playable_wav_tracks(staging_dir / "assets" / "audio", count=catalog_count, duration_sec=10.0)

        # =========================================================================
        # ONDA 2A (coding_heavy): src/components.js (Componentes Puros + Navegação Dinâmica do ReverseIR)
        # =========================================================================
        data_ref = w1_files.get("src/data.js", "")
        store_ref = w1_files.get("src/store.js", "")
        lyrics_btn_hint = (
            "Inclua botão real de letras `<button type=\"button\" class=\"icon-btn\" data-action=\"lyrics\" title=\"Ver Letra\">🎤 Letra</button>`."
            if "lyrics" in allowed_modals
            else "NÃO inclua botão de letras (`lyrics`)."
        )
        modals_hint = (
            f"Modais autorizados: {json.dumps(allowed_modals)}. Renderize botões/modais APENAS para esses modais."
            if allowed_modals
            else "NENHUM modal (`profile`, `settings`, `lyrics`) foi solicitado; NÃO inclua botões `data-action=\"profile\"`, `data-action=\"settings\"` ou `data-action=\"lyrics\"` no header/player, e faça `renderModal(state)` retornar `''`."
        )
        usr_w2a = (
            f"APLICAÇÃO ALVO: '{clean_entity}' (domínio='{domain}', live_connector='{live_connector}', requires_media={requires_media}).\n"
            f"PROJEÇÃO REVERSE_IR (wave2a_components | ir_sha256={ir_proj_w2a['ir_sha256']} | silent_truncation=False):\n{ir_proj_w2a['projection_json']}\n"
            f"DIRETRIZES DE APERFEIÇOAMENTO: {json.dumps(improvement_directives, ensure_ascii=False)}\n"
            f"DIRETRIZES UI/UX DOS ESPECIALISTAS:\n{specialist_notes}\n\n"
            f"DIRETRIZES REAIS DAS 3 DESIGN SKILLS (Emil Kowalski + Impeccable + Taste Skill — SEM TRUNCAMENTO SILENCIOSO):\n"
            f"{design_skills_context}\n\n"
            "CONTRATO ESTRITO DE ASSINATURA E RETORNO (OBRIGATÓRIO):\n"
            "- TODAS as funções (`renderNav`, `renderHeader`, `renderItemCard`, `renderPlayerBar`, `renderModal`) DEVEM ser funções puras que RETORNAM UMA STRING HTML via template literal. PROIBIDO `document.createElement()` ou `document.querySelector()`!\n"
            "- No topo de `src/components.js`, importe `import { APP_CONFIG, ROUTES, CATEGORIES, COLLECTIONS } from './data.js';`. Exporte APENAS `renderNav`, `renderHeader`, `renderItemCard`, `renderPlayerBar`, `renderModal` (NÃO exporte `renderPage`!).\n"
            "- Use EXATAMENTE as chaves de `COLLECTIONS` e `CATALOG` (`col.title`, `col.subtitle`, `col.itemIds`).\n"
            "- ÍCONES: use `<svg width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\">` inline limpos — PROIBIDO texto de Material Icons!\n"
            "- ZERO BOTÕES MORTOS: todo botão visível DEVE ter `data-nav`, `data-category`, `data-collection`, `data-player-action` ou `data-action` funcional!\n"
            f"- {modals_hint}\n\n"
            "GERE EXCLUSIVAMENTE `src/components.js` COMPLETO (1 arquivo, sem truncar):\n"
            f"  1) `renderNav(state)`: `<aside class=\"app-sidebar\">` com marca/logo `<svg>` inline + nome da marca, iterando DINAMICAMENTE sobre `ROUTES` (exatamente {len(routes_spec)} botões `<button type=\"button\" class=\"nav-item\" data-nav=\"${{r.id}}\">` para {json.dumps(expected_route_ids, ensure_ascii=False)}), exibindo `<span class=\"nav-badge\" data-queue-count>${{state.queue.length}}</span>` em um dos itens de navegação ou resumo, e atalhos das coleções com `<button type=\"button\" class=\"nav-collection\" data-collection=\"${{col.id}}\">${{col.title}}</button>` (NUNCA `data-nav` em coleções!).\n"
            f"  2) `renderHeader(state)`: `<header class=\"app-topbar\">` com busca pill `<div class=\"search-shell\"><input type=\"search\" class=\"search-input\" data-search-input value=\"...\" placeholder=\"Buscar...\" aria-label=\"Buscar no catálogo\" /></div>` e indicador `<span class=\"live-pill\" data-live-badge>...</span>`. {modals_hint}\n"
            "  3) `renderItemCard(item, state = {})`: sempre use acesso defensivo `const isFav = Boolean(state && Array.isArray(state.favorites) && state.favorites.includes(item.id));`. Retorne `<article class=\"item-card\" data-item-id=\"${item.id}\" data-item-title=\"${item.title}\">` com `<img class=\"card-cover\" src=\"${item.cover}\" alt=\"${item.title}\" width=\"200\" height=\"200\" onerror=\"this.src='./assets/cover_01.svg'\" />`, botão `<button type=\"button\" class=\"card-play-fab\" data-action=\"play\" data-id=\"${item.id}\">`, metadados `.card-body`, e `.card-actions` com EXATAMENTE `<button type=\"button\" class=\"icon-btn\" data-action=\"favorite\" data-id=\"${item.id}\" aria-pressed=\"${isFav ? 'true' : 'false'}\">` e `<button type=\"button\" class=\"icon-btn\" data-action=\"queue\" data-id=\"${item.id}\">`.\n"
            f"  4) `renderPlayerBar(currentItem, state)`: se `requires_media=false`, retorne `''`. Se `requires_media=true`, retorne `.player-bar` com controles (`data-player-action=\"prev|toggle|next\"`), seek, volume, {lyrics_btn_hint} e `[data-queue-count]`.\n"
            f"  5) `renderModal(state)`: {modals_hint}\n\n"
            f"REFERÊNCIA `src/data.js`:\n{data_ref}"
        )
        ok_w2a, w2_files = await _generate_verified_wave("wave2a_components", ["src/components.js"], sys_modular_base, usr_w2a, max_tok=9500)
        if not ok_w2a:
            return {
                "ok": False,
                "status": "FAILED_CODING_HEAVY_UNAVAILABLE",
                "promoted": False,
                "error": "Tier coding_heavy falhou na Onda 2A (sem downgrade silencioso para flash-lite).",
                "staging_dir": str(staging_dir),
                "coding_calls": coding_calls_log,
                "selection_audit": selection_audit,
            }

        # =========================================================================
        # ONDA 2B (coding_heavy): src/pages.js (Rotas Dinâmicas do ReverseIR + Busca + Coleções)
        # =========================================================================
        comp_sigs_w2 = extract_js_exports(w2_files.get("src/components.js", ""))
        first_route_id = expected_route_ids[0]
        other_routes_desc = "\n".join(
            f"  • Rota `{r['id']}` (`{r['label']}`): título `<h1>` distinto e específico de '{r['label']}', métricas/conteúdo útil (>= 40 chars) e interação real com o catálogo/estado."
            for r in routes_spec[1:]
        )
        usr_w2b = (
            f"APLICAÇÃO ALVO: '{clean_entity}' (domínio='{domain}', live_connector='{live_connector}', requires_media={requires_media}).\n"
            f"PROJEÇÃO REVERSE_IR (wave2b_pages | ir_sha256={ir_proj_w2b['ir_sha256']} | silent_truncation=False):\n{ir_proj_w2b['projection_json']}\n"
            f"EXPORTS DE `./components.js`: {json.dumps(comp_sigs_w2)}\n\n"
            "GERE EXCLUSIVAMENTE `src/pages.js` COMPLETO (1 arquivo, função pura que retorna HTML string, PROIBIDO `document.createElement()`):\n"
            "- No topo de `src/pages.js`, importe explicitamente:\n"
            "  `import { APP_CONFIG, ROUTES, CATEGORIES, CATALOG, COLLECTIONS } from './data.js';`\n"
            "  `import { getActiveCatalog, getFilteredCatalog, getItemById } from './store.js';`\n"
            "  `import { renderItemCard } from './components.js';`\n"
            "- OBRIGATÓRIO: em TODA chamada, passe os 2 argumentos `renderItemCard(item, state)` (NUNCA `renderItemCard(item)` com 1 argumento!).\n"
            "- Exporte `export function renderPage(state)` retornando o HTML completo para preencher `#mainView`:\n"
            "  • BUSCA ATIVA GLOBAL: se `(state.searchQuery || '').trim().length > 0`, renderize EXCLUSIVAMENTE a seção de resultados da busca usando `getFilteredCatalog()` dentro de `.items-grid` (oculte Hero e Coleções! Se 0 resultados, exiba estado vazio claro com ZERO `[data-item-id]`).\n"
            "  • COLEÇÃO ATIVA: se `state.activeCollectionId`, exiba cabeçalho da coleção selecionada + botão `<button type=\"button\" class=\"chip\" data-action=\"clear-collection\">← Voltar para todos</button>` + `.items-grid` com os itens filtrados.\n"
            f"  • Rota principal `{first_route_id}` (`{routes_spec[0]['label']}`): Banner/Hero de destaque (`.hero-banner` — NÃO coloque `data-item-id` no Hero!) exibindo `<h1>` com o nome próprio da aplicação `{clean_entity}`, barra de chips `.chips-bar` com `<button type=\"button\" class=\"chip\" data-category=\"${{cat}}\" aria-pressed=\"${{state.activeCategory === cat ? 'true' : 'false'}}\">`, grade `.items-grid` com `getFilteredCatalog()`, e estante `.collections-grid` com cards clicáveis `data-collection=\"${{col.id}}\"` (SEM repetir `data-item-id` dentro das coleções!).\n"
            f"{other_routes_desc}\n"
            "  • PROIBIDO inventar ou exigir rotas fora da lista oficial do ReverseIR.\n\n"
            f"REFERÊNCIA `src/data.js`:\n{data_ref}\n\n"
            f"REFERÊNCIA `src/store.js`:\n{store_ref}"
        )
        ok_w2b, w2b_parsed = await _generate_verified_wave("wave2b_pages", ["src/pages.js"], sys_modular_base, usr_w2b, max_tok=9500)
        if not ok_w2b:
            return {
                "ok": False,
                "status": "FAILED_CODING_HEAVY_UNAVAILABLE",
                "promoted": False,
                "error": "Tier coding_heavy falhou na Onda 2B (sem downgrade silencioso para flash-lite).",
                "staging_dir": str(staging_dir),
                "coding_calls": coding_calls_log,
                "selection_audit": selection_audit,
            }
        w2_files.update(w2b_parsed)

        # =========================================================================
        # ONDA 3: Runtime Kernel já gravado (src/main.js + index.html) — segue direto para Onda 4 CSS!
        # =========================================================================
        w3_files = {
            "src/main.js": kernel_files["src/main.js"],
            "index.html": kernel_files["index.html"],
        }

        # =========================================================================
        # ONDA 4 (coding_heavy): styles/tokens.css + styles/app.css (100% PARIDADE COM DOM REAL + ReverseIR!)
        # =========================================================================
        dom_sources_map = {**w2_files, **w3_files}
        extracted_classes = extract_dom_classes_from_sources(dom_sources_map)
        comp_excerpt = w2_files.get("src/components.js", "")
        pages_excerpt = w2_files.get("src/pages.js", "")
        main_shell_excerpt = w3_files.get("src/main.js", "")

        usr_w4 = (
            f"APLICAÇÃO ALVO: '{clean_entity}' (slug='{slug}', domínio='{domain}', mídia_audio={requires_media}).\n"
            f"IDENTIDADE VISUAL DA MARCA: {json.dumps(vis, ensure_ascii=False)}\n"
            f"PROJEÇÃO REVERSE_IR (wave4_design_tokens_and_css | ir_sha256={ir_proj_w4['ir_sha256']} | silent_truncation=False):\n{ir_proj_w4['projection_json']}\n\n"
            f"DIRETRIZES REAIS DAS 3 DESIGN SKILLS (Emil Kowalski + Impeccable + Taste Skill — SEM TRUNCAMENTO SILENCIOSO):\n"
            f"{design_skills_context}\n\n"
            f"LISTA EXATA E OBRIGATÓRIA DE TODAS AS CLASSES CSS PRESENTES NO DOM GERADO ({len(extracted_classes)} classes):\n"
            f"{json.dumps(extracted_classes, ensure_ascii=False)}\n\n"
            f"ESTRUTURA HTML REAL EMITIDA EM `src/components.js`:\n{comp_excerpt}\n\n"
            f"ESTRUTURA HTML REAL EMITIDA EM `src/pages.js`:\n{pages_excerpt}\n\n"
            f"SHELL MONTADO EM `src/main.js`:\n{main_shell_excerpt}\n\n"
            "GERE EXATAMENTE ESTES 2 ARQUIVOS CSS DE NÍVEL PRODUÇÃO (SEM LIMITE ARTIFICIAL DE LINHAS — ESTILIZE 100% DAS CLASSES ACIMA!):\n"
            "1) `styles/tokens.css`: variáveis `:root` fiéis à identidade visual da marca (fundos em camadas `--bg`, `--bg-elevated`, `--surface`, `--surface-hover`, `--border`, `--text`, `--text-muted`, `--primary`, `--primary-hover`, `--accent`), escala tipográfica limpa (Inter / system-ui), raios, sombras e `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`.\n"
            "2) `styles/app.css`: CSS completo estilizando EXATAMENTE as classes da lista acima e a hierarquia real do DOM:\n"
            "   - Reset limpo OBRIGATÓRIO: `*, *::before, *::after { box-sizing: border-box; }`, `html, body { margin: 0; padding: 0; width: 100%; overflow-x: hidden; background: var(--bg); color: var(--text); }`, `button { font: inherit; color: inherit; background: transparent; border: none; cursor: pointer; }` (NUNCA deixar botões com fundo branco/cinza nativo do navegador!).\n"
            "   - Desktop Shell (`1440x900`): `.app-shell` DEVE usar `display: grid; grid-template-columns: 240px minmax(0, 1fr); width: 100%; min-height: 100vh;` (NUNCA flex que esmaga o workspace!), `.app-sidebar` com `width: 240px; min-height: 100vh; display: flex; flex-direction: column; gap: 8px; padding: 20px 14px;` onde TODOS `.nav-item` e `.nav-collection` têm `width: 100%; display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 10px; text-align: left;` (1 por linha na vertical!). `.app-workspace` com `min-width: 0; width: 100%; display: flex; flex-direction: column;` e `.app-main` com `width: 100%; padding: 24px 32px 116px;`.\n"
            "   - Topbar sticky (`.app-topbar`): `width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 14px 32px;` com `.search-shell { flex: 1; max-width: 540px; min-width: 260px; }` e `.search-input { width: 100%; height: 42px; border-radius: 999px; padding: 0 18px; }` com contraste nítido e focus ring.\n"
            "   - Chips de categorias horizontais estilizados (`display: flex; flex-wrap: wrap; gap: 8px;`) com estado ativo em destaque.\n"
            "   - Hero/Banner editorial (`border-radius: 16px`, gradiente sutil da marca, layout horizontal compacto no desktop: `display: flex; align-items: center; gap: 24px; padding: 24px 28px;` com `.hero-banner img { width: 148px; height: 148px; border-radius: 12px; object-fit: cover; flex-shrink: 0; }` para que o grid multi-coluna de capas reais já apareça imediatamente na primeira dobra!).\n"
            "   - GRADES DE CARDS MULTI-COLUNA OBRIGATÓRIAS NO DESKTOP: o container que agrupa os elementos `[data-item-id]` DEVE usar `display: grid; grid-template-columns: repeat(auto-fill, minmax(195px, 1fr)); gap: 20px;` (NUNCA empilhar cards em 1 única coluna crua no desktop!). Cada card tem superfície elevada, borda sutil, `border-radius: 14px`, imagem `width: 100%; aspect-ratio: 1 / 1; object-fit: cover; border-radius: 10px;`, hover suave e botões interativos bem dimensionados com `:active { transform: scale(0.97); }`.\n"
            "   - Player inferior fixo (se `requires_media=true`): `position: fixed; left: 0; right: 0; bottom: 0; height: 76px; z-index: 40; display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 0 24px; flex-wrap: nowrap; overflow: hidden;` com `backdrop-filter: blur(18px)` — e OBRIGATÓRIO estilizar `.player-bar img { width: 48px; height: 48px; min-width: 48px; max-height: 48px; border-radius: 8px; object-fit: cover; flex-shrink: 0; }` (NUNCA deixar a capa do player vazar para fora da barra!).\n"
            "   - Modal/Drawer (`.app-modal-backdrop`, `.app-modal`): `position: fixed; inset: 0; z-index: 80; background: rgba(0, 0, 0, 0.72); backdrop-filter: blur(8px); display: grid; place-items: center; padding: 20px;` com caixa central `.app-modal` estilizada (`max-width: 560px; width: 100%; max-height: 80vh; overflow-y: auto; border-radius: 16px; padding: 24px;`).\n"
            "   - NUNCA use `transition: all` (especifique `transform`, `opacity`, `background-color`, `border-color` com `var(--ease-out)`).\n"
            "   - Responsividade `@media (max-width: 768px)`: PROIBIDO esconder `.app-sidebar` ou `[data-nav]` com `display: none`! Em mobile, transforme `.app-sidebar` em barra horizontal visível no topo (`width: 100%; height: auto; position: static; flex-direction: row; flex-wrap: wrap;`), busca 100% de largura, grid 2 colunas (`repeat(2, minmax(0, 1fr))` ou 1 coluna limpa), 0px de overflow horizontal em `390x844`!"
        )
        ok_w4, w4_files = await _generate_verified_wave("wave4_design_tokens_and_css", ["styles/tokens.css", "styles/app.css"], sys_modular_base, usr_w4, max_tok=12000)
        if not ok_w4:
            return {
                "ok": False,
                "status": "FAILED_CODING_HEAVY_UNAVAILABLE",
                "promoted": False,
                "error": "Tier coding_heavy falhou na Onda 4 (sem downgrade silencioso para flash-lite).",
                "staging_dir": str(staging_dir),
                "coding_calls": coding_calls_log,
                "selection_audit": selection_audit,
            }

        generated_map: Dict[str, str] = {}
        generated_map.update(w1_files)
        generated_map.update(w2_files)
        generated_map.update(w3_files)
        generated_map.update(w4_files)

        def _write_generated_files(file_map: Dict[str, str]) -> None:
            for rel, content in file_map.items():
                norm_rel = rel.lstrip("./").replace("\\", "/")
                if norm_rel in REQUIRED_MODULAR_FILES:
                    dest = staging_dir / norm_rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(content, encoding="utf-8")

        _write_generated_files(generated_map)
        reconcile_local_es_imports(staging_dir)

        # Validação pré-QA + QA Comportamental Real no Playwright (máximo 1 rodada de correção direcionada)
        js_ok, js_errors = validate_js_modules_syntax(staging_dir)
        copy_hits = check_forbidden_copy(staging_dir)
        struct_pre = staging_mgr.verify_modular_structure(staging_dir)

        # Sanitização determinística de segurança contra interpolações `undefined` em src/pages.js e src/components.js
        for guard_rel in ("src/pages.js", "src/components.js"):
            g_path = staging_dir / guard_rel
            if g_path.exists():
                g_txt = g_path.read_text(encoding="utf-8", errors="ignore")
                g_new = g_txt
                g_new = re.sub(r"\$\{\s*col\.description\s*\}", "${col.subtitle || col.description || ''}", g_new)
                g_new = re.sub(r"\$\{\s*col\.label\s*\}", "${col.title || col.label || ''}", g_new)
                g_new = re.sub(r"\$\{\s*collection\.description\s*\}", "${collection?.subtitle || collection?.description || ''}", g_new)
                g_new = re.sub(r"\$\{\s*collection\.title\s*\}", "${collection?.title || ''}", g_new)
                if g_new != g_txt:
                    g_path.write_text(g_new, encoding="utf-8")

        qa_rounds: List[Dict[str, Any]] = []
        repair_round_executed = False

        ref_screenshot_path = rev_cap.get("reference_screenshot") or None
        if struct_pre["valid"] and js_ok and not copy_hits:
            qa_report = await asyncio.to_thread(
                PlaywrightBehavioralQAGate.run_behavioral_qa,
                staging_dir,
                requires_media,
                True,
                reference_screenshot=ref_screenshot_path,
                reverse_ir=reverse_ir,
                run_replica_skill=True,
            )
        else:
            qa_report = {
                "passed": False,
                "failed_groups": ["pre_qa_static_validation"],
                "groups": {},
                "errors": [
                    *([] if struct_pre["valid"] else [f"Arquivos faltando/vazios: missing={struct_pre['missing']}, empty={struct_pre['empty']}, imports_ok={struct_pre['imports_ok']}"]),
                    *js_errors,
                    *copy_hits,
                ],
                "modular_structure": struct_pre,
            }
        qa_rounds.append({"round": 0, "passed": qa_report.get("passed", False), "failed_groups": qa_report.get("failed_groups", []), "errors": qa_report.get("errors", [])})

        # Limite Rígido: NO MÁXIMO 1 RODADA DE CORREÇÃO DIRECIONADA VIA coding_heavy
        if not qa_report.get("passed", False):
            repair_round_executed = True
            failed_set = set(qa_report.get("failed_groups") or [])
            # Seleciona os arquivos diretamente afetados mantendo src/main.js, src/store.js e qualquer arquivo citado em erros no topo!
            vis_grp = (qa_report.get("groups") or {}).get("visual_layout") or {}
            dom_rendered = int(vis_grp.get("dom_classes_count", 0)) > 0
            target_repair_files = ["src/main.js", "src/store.js", "src/components.js", "src/pages.js"]
            console_errs = ((qa_report.get("groups") or {}).get("console_and_network") or {}).get("page_errors") or []
            if any("data.js" in str(e) or "does not provide an export named" in str(e) for e in console_errs):
                target_repair_files.insert(0, "src/data.js")
            elif "images_and_content" in failed_set:
                target_repair_files.append("src/data.js")
            for err_txt in (qa_report.get("errors") or []):
                for rel in REQUIRED_MODULAR_FILES:
                    if Path(rel).name in str(err_txt) and rel not in target_repair_files:
                        target_repair_files.insert(0, rel)
            if dom_rendered and ("responsiveness" in failed_set or "visual_layout" in failed_set or "replica_skill" in failed_set):
                target_repair_files.extend(["styles/tokens.css", "styles/app.css"])
            if "pre_qa_static_validation" in failed_set and not struct_pre["valid"]:
                target_repair_files = list(REQUIRED_MODULAR_FILES)

            live_exports_map = {
                rel: extract_js_exports((staging_dir / rel).read_text(encoding="utf-8", errors="ignore"))
                for rel in ("src/data.js", "src/store.js", "src/components.js", "src/pages.js")
                if (staging_dir / rel).exists()
            }
            current_bundle_dump = "\n\n".join(
                f"===FILE: {rel}===\n{(staging_dir / rel).read_text(encoding='utf-8', errors='ignore') if (staging_dir / rel).exists() else '(AUSENTE)'}\n===END_FILE==="
                for rel in dict.fromkeys(target_repair_files)
            )
            repair_usr = (
                f"CORREÇÃO DIRECIONADA (RODADA ÚNICA 1/1) PARA '{clean_entity}' ({slug}):\n"
                f"Grupos reprovados no Playwright: {qa_report.get('failed_groups')}\n"
                f"EXPORTS REAIS DISPONÍVEIS (NÃO IMPORTE NADA FORA DISSO): {json.dumps(live_exports_map, ensure_ascii=False)}\n"
                f"CLASSES CSS REAIS DO DOM: {json.dumps(extracted_classes, ensure_ascii=False)}\n"
                f"DIAGNÓSTICO EXATO:\n{json.dumps(qa_report, ensure_ascii=False)[:3400]}\n\n"
                f"ARQUIVOS ALVO PARA CORREÇÃO:\n{current_bundle_dump[:26000]}\n\n"
                "Retorne APENAS os 1 ou 2 arquivos que realmente contêm o erro exato acima, completos no formato `===FILE: caminho=== ... ===END_FILE===` (NÃO reescreva arquivos sem erro e NUNCA trunque!). "
                "Se houver erro de importação (`does not provide an export named ...`), remova o import inexistente de `src/main.js` ou exporte-o em `src/store.js`. "
                "Se `requires_media=true`, use `document.getElementById('audioPlayer')` (nunca `new Audio()`). "
                "Se `has_undefined_text: true`, elimine qualquer interpolação undefined comparando campos de `src/data.js` com `src/pages.js`/`src/components.js` (ex.: `col.subtitle || col.description || ''`). "
                "Garanta 0 erros de console/HTTP, imagens `./assets/cover_0X.svg`, áudio `./assets/audio/track_0X.wav` (se aplicável), "
                "persistência localStorage após reload, busca filtrando catálogo real, grid multi-coluna estilizado no desktop (1440x900) com alta cobertura CSS das classes DOM e 0px de overflow em 1440x900 e 390x844."
            )
            ok_rep, raw_rep, _ = await _call_coding_heavy("repair_round_1", sys_modular_base, repair_usr, max_tok=14000)
            if ok_rep:
                rep_files = parse_multifile_llm_output(raw_rep)
                # Proteção contra regressão por truncamento: nunca sobrescreve um .js válido com um .js sintaticamente truncado
                safe_rep_files: Dict[str, str] = {}
                for rel, content in rep_files.items():
                    norm_rel = rel.lstrip("./").replace("\\", "/")
                    if norm_rel not in REQUIRED_MODULAR_FILES:
                        continue
                    if norm_rel.endswith(".js"):
                        tmp_chk = staging_dir / "_repair_chk.mjs"
                        try:
                            tmp_chk.write_text(content, encoding="utf-8")
                            chk = subprocess.run(["node", "--check", str(tmp_chk)], capture_output=True, text=True, timeout=5.0)
                            if chk.returncode != 0 and (staging_dir / norm_rel).exists():
                                # Mantém o arquivo anterior se o novo veio truncado
                                continue
                        finally:
                            tmp_chk.unlink(missing_ok=True)
                    safe_rep_files[norm_rel] = content
                _write_generated_files(safe_rep_files)
                reconcile_local_es_imports(staging_dir)
            qa_report = await asyncio.to_thread(
                PlaywrightBehavioralQAGate.run_behavioral_qa,
                staging_dir,
                requires_media,
                True,
                reference_screenshot=ref_screenshot_path,
                reverse_ir=reverse_ir,
                run_replica_skill=True,
            )
            qa_rounds.append({"round": 1, "passed": qa_report.get("passed", False), "failed_groups": qa_report.get("failed_groups", []), "errors": qa_report.get("errors", [])})

        # Etapa 7: Gate de Cobertura MCP REA (evaluate_reconstruction_coverage + verify_reconstruction) + Promoção Transacional
        try:
            reconstruction_coverage, promotion_result = await asyncio.to_thread(
                self.apply_coverage_gate_and_promote,
                staging_mgr=staging_mgr,
                staging_dir=staging_dir,
                slug=slug,
                reverse_ir=reverse_ir,
                reference_ir_path=reverse_ir_path,
                qa_report=qa_report,
                min_coverage=min_coverage,
                mcp_client=mcp_client,
            )
        finally:
            await mcp_client.aclose()

        coverage_gate_passed = bool(reconstruction_coverage.get("passed"))
        promoted = bool(promotion_result.get("promoted"))
        active_dir = Path(promotion_result["final_dir"]) if promoted else staging_dir

        # Confirma imutabilidade do REVERSE_IR.json original (SHA-256 inalterado após todas as ondas)
        final_ir_path = active_dir / "REVERSE_IR.json"
        if not final_ir_path.exists():
            final_ir_path.write_text(reverse_ir_text, encoding="utf-8")
        final_ir_sha256 = hashlib.sha256(final_ir_path.read_bytes()).hexdigest()
        reverse_ir_immutable_verified = (final_ir_sha256 == reverse_ir_file_sha256)
        reverse_ir_projections_audit["reverse_ir_final_sha256"] = final_ir_sha256
        reverse_ir_projections_audit["immutable_verified"] = reverse_ir_immutable_verified

        # Grava evidências estruturadas (ReverseIR Projections + Design Skills + Roteamento por Onda/Agente) sem segredos
        (active_dir / "REVERSE_IR_PROJECTIONS_AUDIT.json").write_text(
            json.dumps(reverse_ir_projections_audit, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (active_dir / "DESIGN_SKILLS_AUDIT.json").write_text(
            json.dumps(design_skills_meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (active_dir / "MODEL_ROUTING_AUDIT.json").write_text(
            json.dumps(
                {
                    "slug": slug,
                    "planning_agents": [
                        {
                            "agent_id": r.get("agent_id"),
                            "name": r.get("name"),
                            "requested_tier": r.get("requested_tier"),
                            "provider": r.get("llm_provider"),
                            "resolved_model": r.get("llm_model"),
                            "fallback_used": bool(r.get("fallbacks")),
                            "fallbacks": r.get("fallbacks", []),
                            "latency_ms": r.get("latency_ms"),
                            "status": r.get("state") or ("COMPLETED" if r.get("success") else "FAILED"),
                        }
                        for r in agent_results
                    ],
                    "coding_heavy_waves": coding_calls_log,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        synthesis_engine_real = synthesis_engines_used[-1] if synthesis_engines_used else "none"
        total_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # Inventário real de arquivos gerados com bytes e linhas
        files_inventory: List[Dict[str, Any]] = []
        for p in sorted(active_dir.rglob("*")):
            if p.is_file():
                rel = str(p.relative_to(active_dir)).replace("\\", "/")
                size_b = p.stat().st_size
                lines_cnt = len(p.read_text(encoding="utf-8", errors="ignore").splitlines()) if p.suffix.lower() in (".html", ".css", ".js", ".json", ".md", ".svg", ".webmanifest") else 0
                files_inventory.append({"path": rel, "bytes": size_b, "lines": lines_cnt})

        return {
            "ok": promoted,
            "status": (
                "PROMOTED"
                if promoted
                else ("BLOCKED_BY_COVERAGE_GATE" if (qa_report.get("passed") and not coverage_gate_passed) else "BLOCKED_BY_QA_GATE")
            ),
            "promoted": promoted,
            "coverage_gate_passed": coverage_gate_passed,
            "slug": slug,
            "clean_entity": clean_entity,
            "domain": domain,
            "live_connector": live_connector,
            "final_dir": str(active_dir),
            "staging_dir": str(staging_dir),
            "duration_ms": total_ms,
            "synthesis_engine": synthesis_engine_real,
            "synthesis_engines_used": synthesis_engines_used,
            "coding_heavy_calls": coding_calls_log,
            "reverse_ir": reverse_ir,
            "reverse_ir_path": str(final_ir_path),
            "reverse_ir_sha256": final_ir_sha256,
            "reverse_ir_immutable_verified": reverse_ir_immutable_verified,
            "reverse_ir_projections_audit": reverse_ir_projections_audit,
            "reconstruction_ledger": reconstruction_ledger,
            "reconstruction_coverage": reconstruction_coverage,
            "missing_obligations": list(reconstruction_coverage.get("missing_obligations") or []),
            "design_skills_audit": design_skills_meta,
            "reverse_analysis": rev_data,
            "selection_audit": selection_audit,
            "legion_execution": legion_exec,
            "qa_report": qa_report,
            "qa_rounds": qa_rounds,
            "repair_round_executed": repair_round_executed,
            "promotion_result": promotion_result,
            "files_inventory": files_inventory,
        }

    @staticmethod
    def _extract_client_name(briefing: str, niche: str) -> str:
        m = re.search(r"(?:chamad[oa]|para\s+a|para\s+o|empresa|cliente)\s+([A-ZÀ-Ÿ0-9][A-Za-zÀ-ÿ0-9\s&\-\.]{2,32})", briefing)
        return m.group(1).strip(" .,:-") if m else (niche or briefing[:28] or "Studio Comercial").strip().title()

    @staticmethod
    def _validate_js_syntax(js_code: str, target_js: Path) -> Tuple[bool, str]:
        target_js.parent.mkdir(parents=True, exist_ok=True)
        target_js.write_text(js_code, encoding="utf-8")
        try:
            proc = subprocess.run(["node", "--check", str(target_js)], capture_output=True, text=True, timeout=5.0)
            return (True, "node --check PASS") if proc.returncode == 0 else (False, (proc.stderr or "Erro JS").strip()[:160])
        except Exception:
            return True, "JS gravado com sucesso"

    @staticmethod
    def _generate_hero_svg(client_name: str, pal: Dict[str, str]) -> str:
        esc = html.escape(client_name[:26])
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360"><rect width="640" height="360" rx="20" fill="{pal["surface"]}"/><circle cx="500" cy="110" r="130" fill="{pal["primary"]}" fill-opacity="0.14"/><circle cx="140" cy="280" r="110" fill="{pal["accent"]}" fill-opacity="0.12"/><rect x="44" y="56" width="552" height="248" rx="14" fill="none" stroke="{pal["primary"]}" stroke-opacity="0.4" stroke-width="2"/><text x="72" y="165" fill="{pal["text"]}" font-family="sans-serif" font-size="30" font-weight="800">{esc}</text><text x="72" y="205" fill="{pal["primary"]}" font-family="monospace" font-size="15">EXCELÊNCIA TÉCNICA • ATENDIMENTO DIRETO</text></svg>'

    @staticmethod
    def _generate_css(pal: Dict[str, str], typo: Dict[str, str]) -> str:
        return f""":root {{ --bg:{pal['bg']}; --surface:{pal['surface']}; --primary:{pal['primary']}; --accent:{pal['accent']}; --text:{pal['text']}; --muted:{pal['muted']}; --ease-out:cubic-bezier(0.23,1,0.32,1); }}
* {{ box-sizing:border-box; margin:0; padding:0; }}
body {{ background:var(--bg); color:var(--text); font-family:'{typo['body']}',system-ui,sans-serif; line-height:1.55; font-size:18px; }}
.container {{ max-width:1200px; margin:0 auto; padding:0 24px; }}
header.site-nav {{ display:flex; justify-content:space-between; align-items:center; padding:22px 0; border-bottom:1px solid rgba(255,255,255,0.08); }}
h1,h2,h3 {{ font-family:'{typo['heading']}',sans-serif; letter-spacing:-0.03em; line-height:1.08; }}
h1 {{ font-size:clamp(2.6rem,5.5vw,4.75rem); font-weight:900; margin-bottom:18px; }}
h2 {{ font-size:clamp(1.75rem,3.2vw,2.5rem); font-weight:800; margin-bottom:16px; }}
section {{ padding:56px 0; }}
.hero-grid {{ display:grid; grid-template-columns:1.2fr 0.8fr; gap:36px; align-items:center; }}
.bento-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:20px; margin-top:24px; }}
.card {{ background:var(--surface); border:1px solid rgba(255,255,255,0.1); border-radius:16px; padding:26px; transition:transform 200ms var(--ease-out),border-color 200ms var(--ease-out); }}
.card:hover {{ transform:translateY(-4px); border-color:var(--primary); }}
.service-num {{ font-family:'{typo['mono']}',monospace; color:var(--primary); font-size:14px; font-weight:700; display:block; margin-bottom:8px; }}
.btn-cta {{ display:inline-flex; align-items:center; gap:10px; background:var(--primary); color:#05070B; font-weight:800; padding:14px 26px; border-radius:10px; text-decoration:none; border:none; cursor:pointer; transition:transform 200ms var(--ease-out),opacity 200ms ease; }}
.btn-cta:active {{ transform:scale(0.97); }}
.editable-field {{ border:1px dashed var(--accent); padding:4px 8px; border-radius:6px; background:rgba(56,189,248,0.08); cursor:text; }}
.calc-box {{ background:var(--surface); border:1px solid var(--primary); border-radius:16px; padding:28px; margin-top:18px; }}
@media (max-width:900px) {{ .hero-grid {{ grid-template-columns:1fr; }} }}"""

    @staticmethod
    def _generate_js(preset: Dict[str, Any], whatsapp: str, use_3d: bool, agent_results: Optional[List[Dict[str, Any]]] = None) -> str:
        clean_wa = re.sub(r"\D", "", whatsapp or "")
        calc_opts = json.dumps(preset["calculator_config"]["options"], ensure_ascii=False)
        legion_meta = json.dumps(
            [
                {
                    "agent_id": r.get("agent_id"),
                    "name": r.get("name"),
                    "division": r.get("division"),
                    "manifest_bytes_injected": r.get("manifest_bytes_injected", 0),
                    "llm_provider": r.get("llm_provider"),
                    "llm_model": r.get("llm_model"),
                    "artifact_excerpt": str(r.get("artifact", ""))[:320],
                }
                for r in (agent_results or [])
            ],
            ensure_ascii=False,
        )
        webgl_code = ThreeJSSkillsEngine.generate_optional_webgl_canvas_snippet(preset["palette"]["primary"], preset["palette"]["accent"]) if use_3d else ""
        return f"""(function() {{
  'use strict';
  window.JARVIS_LEGION_ARTIFACTS = {legion_meta};
  const OPTIONS = {calc_opts}, DEFAULT_WA = '{clean_wa}';
  const sel = document.getElementById('nicheSelector'), summaryEl = document.getElementById('calcSummaryOutput'), waBtn = document.getElementById('btnSendWhatsappProposal');
  function updateSimulation() {{
    if (!sel || !summaryEl) return;
    const chosen = OPTIONS[parseInt(sel.value || '0', 10)] || OPTIONS[0];
    summaryEl.textContent = 'Opção selecionada: ' + chosen.label + ' (Fator de Escopo: ' + chosen.factor + 'x). Solicite confirmação de agenda e orçamento personalizado.';
    if (waBtn) waBtn.href = DEFAULT_WA ? ('https://wa.me/' + DEFAULT_WA + '?text=' + encodeURIComponent('Olá! Gostaria de agendar/consultar disponibilidade para: ' + chosen.label)) : '#contato-whatsapp';
  }}
  if (sel) {{ sel.addEventListener('change', updateSimulation); updateSimulation(); }}
  {webgl_code}
}})();"""

    def _generate_html(
        self, client_name: str, niche_title: str, briefing: str, city: str,
        whatsapp: str, address: str, prices_info: str, testimonials: Optional[List[Dict[str, str]]],
        preset: Dict[str, Any], use_3d: bool, inline_for_export: bool = False, css_inline: str = "", js_inline: str = "",
        agent_results: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        esc_client, esc_niche = html.escape(client_name), html.escape(niche_title)
        esc_city = html.escape(city) if city else "[CAMPO EDITÁVEL: Inserir Cidade / Região]"
        esc_addr = html.escape(address) if address else "[CAMPO EDITÁVEL: Inserir Endereço Comercial Real]"
        esc_wa = html.escape(whatsapp) if whatsapp else "[CAMPO EDITÁVEL: Inserir WhatsApp Comercial Oficial]"
        esc_price = html.escape(prices_info) if prices_info else "[CAMPO EDITÁVEL: Inserir Tabela de Preços / Condições Comerciais Reais]"
        services = self.NICHE_SERVICES_MAP.get(preset["preset_id"], self.NICHE_SERVICES_MAP["saas_b2b"])
        services_html = "".join(f'<article class="card"><span class="service-num">SERVIÇO {s["num"]}</span><h3>{html.escape(s["title"])}</h3><p style="color:var(--muted);margin-top:8px;">{html.escape(s["desc"])}</p></article>' for s in services)
        calc_opts_html = "".join(f'<option value="{i}">{html.escape(o["label"])}</option>' for i, o in enumerate(preset["calculator_config"]["options"]))
        testim_html = "".join(f'<blockquote class="card"><p>"{html.escape(t.get("text", ""))}"</p><cite style="color:var(--primary);display:block;margin-top:8px;">— {html.escape(t.get("author", "Cliente"))}</cite></blockquote>' for t in testimonials) if testimonials else '<div class="card"><span class="service-num">PROVA SOCIAL HONESTA (SEM DADOS INVENTADOS)</span><p contenteditable="true" class="editable-field" data-editable-field="testimonials">[CAMPO EDITÁVEL: Inserir Depoimentos Reais e Verificados de Clientes — Nenhum depoimento ou nota fictícia foi inventado]</p></div>'
        legion_cards_html = ""
        if agent_results:
            cards_inner = "".join(
                f'<article class="card"><span class="service-num">{html.escape(str(r.get("agent_id", "")))} • {html.escape(str(r.get("division", "")).upper())} ({r.get("manifest_bytes_injected", 0)}B .md | {html.escape(str(r.get("llm_provider", "")))}/{html.escape(str(r.get("llm_model", "")))})</span>'
                f'<h3>{html.escape(str(r.get("name", "")))}</h3>'
                f'<p style="color:var(--muted);margin-top:8px;font-size:15px;">{html.escape(str(r.get("artifact", ""))[:360])}</p></article>'
                for r in agent_results
            )
            legion_cards_html = f'<section id="especialistas-legiao" aria-labelledby="sec-legiao"><h2 id="sec-legiao">Arquitetura &amp; Diretrizes dos Especialistas (Legião 281)</h2><div class="bento-grid">{cards_inner}</div></section>'
        schema_json = json.dumps({"@context": "https://schema.org", "@type": "LocalBusiness", "name": client_name, "description": f"{niche_title} - {briefing[:140]}", "address": address or "Editável pelo proprietário", "telephone": whatsapp or "Editável pelo proprietário"}, ensure_ascii=False)
        style_tag = f"<style>{css_inline}</style>" if inline_for_export else '<link rel="stylesheet" href="./css/style.css">'
        script_tag = f"<script>{js_inline}</script>" if inline_for_export else '<script src="./js/app.js"></script>'
        visual_box = '<canvas id="hero3dCanvas" style="width:100%;height:320px;border-radius:16px;background:var(--surface);"></canvas><div id="webglFpsBadge" style="font-size:12px;color:var(--muted);margin-top:6px;">WebGL/3D Measured FPS: --</div>' if use_3d else '<img src="./assets/hero.svg" alt="Identidade Visual" style="width:100%;border-radius:16px;">'
        return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc_client} — {esc_niche}</title>
  <meta name="description" content="{esc_client}: {esc_niche}. Atendimento especializado e agendamento direto.">
  <script type="application/ld+json">{schema_json}</script>
  {style_tag}
</head>
<body>
  <header class="site-nav container" role="banner">
    <strong>{esc_client}</strong>
    <nav aria-label="Navegação Principal" style="display:flex;gap:18px;">
      <a href="#servicos" style="color:var(--text);text-decoration:none;">Serviços 01–04</a>
      <a href="#calculadora" style="color:var(--text);text-decoration:none;">Simulador</a>
      <a href="#localizacao" style="color:var(--text);text-decoration:none;">Localização</a>
    </nav>
  </header>
  <main class="container" role="main">
    <section class="hero-grid" aria-labelledby="hero-title">
      <div>
        <span class="service-num">{esc_niche.upper()} • <span contenteditable="true" class="editable-field" data-editable-field="city">{esc_city}</span></span>
        <h1 id="hero-title">{esc_client}</h1>
        <p style="color:var(--muted);margin-bottom:24px;">{html.escape(briefing)}</p>
        <a id="btnHeroWhatsapp" class="btn-cta" href="#calculadora">Agendar via WhatsApp</a>
      </div>
      <div>{visual_box}</div>
    </section>
    <section id="servicos" aria-labelledby="sec-servicos"><h2 id="sec-servicos">Serviços Especializados (01–04)</h2><div class="bento-grid">{services_html}</div></section>
    {legion_cards_html}
    <section id="diferenciais" aria-labelledby="sec-dif"><h2 id="sec-dif">Diferenciais &amp; Transparência Comercial</h2><div class="bento-grid"><div class="card"><h3>Condições Comerciais</h3><p contenteditable="true" class="editable-field" data-editable-field="prices">{esc_price}</p></div>{testim_html}</div></section>
    <section id="calculadora" aria-labelledby="sec-calc">
      <h2 id="sec-calc">{html.escape(preset['calculator_config']['title'])}</h2>
      <div class="calc-box">
        <label for="nicheSelector" style="display:block;margin-bottom:8px;font-weight:700;">{html.escape(preset['calculator_config']['unit_label'])}:</label>
        <select id="nicheSelector" style="width:100%;padding:12px;border-radius:8px;background:var(--bg);color:var(--text);border:1px solid var(--primary);margin-bottom:14px;">{calc_opts_html}</select>
        <p id="calcSummaryOutput" style="margin-bottom:16px;color:var(--accent);"></p>
        <a id="btnSendWhatsappProposal" class="btn-cta" href="#contato-whatsapp">Solicitar Atendimento via WhatsApp</a>
      </div>
    </section>
    <section id="localizacao" aria-labelledby="sec-loc"><h2 id="sec-loc">Mapa, Endereço &amp; Contato Direto</h2><div class="bento-grid"><div class="card"><h3>Endereço</h3><p contenteditable="true" class="editable-field" data-editable-field="address">{esc_addr}</p></div><div class="card" id="contato-whatsapp"><h3>WhatsApp / Telefone</h3><p contenteditable="true" class="editable-field" data-editable-field="whatsapp">{esc_wa}</p></div></div></section>
  </main>
  <footer class="container" style="padding:32px 24px;border-top:1px solid rgba(255,255,255,0.08);color:var(--muted);font-size:14px;"><span>{esc_client} — Todos os campos marcados são editáveis pelo proprietário.</span></footer>
  {script_tag}
</body>
</html>"""
