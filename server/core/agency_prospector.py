"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // AGENCY PROSPECTOR & PACKAGER (FASE 11 — SEÇÃO 10)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa `AgencyProspector` e a ferramenta `agency_prospect_packager` no ToolManager:
  - Recebe nicho e cidade (e opcionalmente nome/URL pública autorizada do prospecto).
  - Coleta apenas informações disponíveis de fontes públicas/autorizadas sem inventar dados
    nem violar termos/controles de acesso.
  - Produz e salva em vault/prospection/<slug_cliente>/:
      1. diagnostico.md
      2. fontes.json
      3. oportunidades.md
      4. proposta_comercial.md
      5. mensagem_abordagem.txt (WhatsApp + Instagram)
      6. landing_page/index.html (gerada via SwarmSiteBuilder)
  - JAMAIS envia mensagens automaticamente: qualquer envio externo exige aprovação Nível 3
    na fila ACTION do PermissionManager vinculada ao conteúdo, destinatário e ação exata.
"""
from __future__ import annotations

import json
import re
import shutil
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .permission_manager import PermissionManager, PromptInjectionGuard
from .skills_and_documents import UIUXProMaxEngine
from .swarm_site_builder import SwarmSiteBuilder
from .tool_manager import PermissionLevel


class AgencyProspector:
    """Empacotador ético de prospecção comercial B2B conectado ao SwarmSiteBuilder e PermissionManager."""

    def __init__(
        self,
        project_root: Optional[Path] = None,
        permission_manager: Optional[PermissionManager] = None,
        memory_manager: Optional[Any] = None,
        site_builder: Optional[SwarmSiteBuilder] = None,
    ):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.permission_manager = permission_manager
        self.memory_manager = memory_manager
        self.site_builder = site_builder or SwarmSiteBuilder(project_root=self.project_root, memory_manager=memory_manager)
        self.prospection_root = self.project_root / "vault" / "prospection"
        self.prospection_root.mkdir(parents=True, exist_ok=True)
        self.injection_guard = (
            permission_manager.injection_guard if permission_manager is not None else PromptInjectionGuard()
        )

    @staticmethod
    def _slugify(text: str) -> str:
        return re.sub(r"[^a-zA-Z0-9]+", "_", (text or "prospect").lower()).strip("_")[:40] or "prospect_jarvis"

    def _collect_authorized_public_sources(
        self, niche: str, city: str, client_name: str, public_url: str, provided_facts: Dict[str, Any]
    ) -> Dict[str, Any]:
        sources_list: List[Dict[str, Any]] = []
        digital_presence = {
            "has_verified_url": False,
            "url_inspected": public_url or None,
            "https_enabled": False,
            "has_title_tag": False,
            "has_meta_description": False,
            "has_mobile_viewport": False,
            "has_whatsapp_cta": False,
            "has_schema_org": False,
            "page_title_extracted": None,
        }

        # 1. Fatos fornecidos explicitamente pelo usuário / briefing autorizado
        sources_list.append({
            "source_type": "user_briefing_authorized",
            "niche": niche,
            "city": city,
            "client_name": client_name or "Não especificado (Prospecção Regional de Nicho)",
            "provided_facts": provided_facts,
            "verified": True,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })

        # 2. Memória interna autorizada (vault/01_CLIENTES e MemoryManager FTS5)
        if self.memory_manager is not None:
            hits = self.memory_manager.search_fts(f"{niche} {city} {client_name}".strip(), limit=3)
            if hits:
                sources_list.append({
                    "source_type": "jarvis_memory_fts5",
                    "matches_count": len(hits),
                    "uris": [h.get("uri") for h in hits],
                    "verified": True,
                })

        # 3. Inspeção de URL pública autorizada (se fornecida e HTTP/HTTPS padrão)
        if public_url and public_url.startswith(("http://", "https://")):
            digital_presence["https_enabled"] = public_url.startswith("https://")
            try:
                req = urllib.request.Request(public_url, headers={"User-Agent": "JARVIS-Ethical-Prospector/2.0"})
                with urllib.request.urlopen(req, timeout=6.0) as resp:
                    raw_html = resp.read().decode("utf-8", errors="replace")[:35000]
                san = self.injection_guard.sanitize_external_content(raw_html[:3000], source_label=f"prospect:{public_url}")
                low_html = raw_html.lower()
                m_t = re.search(r"<title[^>]*>(.*?)</title>", raw_html, flags=re.I | re.S)
                digital_presence.update({
                    "has_verified_url": True,
                    "has_title_tag": bool(m_t),
                    "has_meta_description": 'name="description"' in low_html or "name='description'" in low_html,
                    "has_mobile_viewport": 'name="viewport"' in low_html,
                    "has_whatsapp_cta": "wa.me/" in low_html or "api.whatsapp.com" in low_html or "whatsapp" in low_html,
                    "has_schema_org": "schema.org" in low_html,
                    "page_title_extracted": m_t.group(1).strip()[:120] if m_t else None,
                    "prompt_injection_filtered": san.is_suspicious,
                })
                sources_list.append({"source_type": "public_http_url", "url": public_url, "status": "FETCHED_OK", "verified": True})
            except Exception as exc:
                sources_list.append({"source_type": "public_http_url", "url": public_url, "status": f"UNREACHABLE ({exc})", "verified": False})

        return {"sources": sources_list, "digital_presence": digital_presence}

    async def build_prospection_package(
        self,
        niche: str,
        city: str,
        client_name: str = "",
        public_url: str = "",
        provided_facts: Optional[Dict[str, Any]] = None,
        request_external_send: bool = False,
        recipient_contact: str = "",
        channel: str = "whatsapp",
    ) -> Dict[str, Any]:
        clean_niche = (niche or "Serviços Especializados").strip()
        clean_city = (city or "Anápolis - GO").strip()
        facts = dict(provided_facts or {})
        display_client = (client_name or facts.get("client_name") or f"{clean_niche.title()} {clean_city.split('-')[0].strip()}").strip()
        slug = self._slugify(f"{display_client}_{clean_city}")

        pkg_dir = self.prospection_root / slug
        lp_dir = pkg_dir / "landing_page"
        pkg_dir.mkdir(parents=True, exist_ok=True)
        lp_dir.mkdir(parents=True, exist_ok=True)

        # 1. Coleta de fontes públicas/autorizadas sem inventar dados
        collected = self._collect_authorized_public_sources(clean_niche, clean_city, display_client, public_url, facts)
        dp = collected["digital_presence"]
        preset = UIUXProMaxEngine.search_bm25(clean_niche, top_k=1)[0]

        # 2. Diagnóstico e Oportunidades reais
        gaps = []
        if not dp["has_verified_url"]:
            gaps.append("Ausência de landing page própria verificada de alta conversão.")
        else:
            if not dp["https_enabled"]:
                gaps.append("Conexão sem HTTPS ativo.")
            if not dp["has_meta_description"] or not dp["has_schema_org"]:
                gaps.append("Metadados SEO locais e marcação Schema.org LocalBusiness ausentes ou incompletos.")
            if not dp["has_whatsapp_cta"]:
                gaps.append("Falta de funil rápido de conversão e simulador conectado ao WhatsApp.")
        if not gaps:
            gaps.append("Oportunidade de modernização visual (UI/UX Pro Max) e calculadora interativa de serviços.")

        diag_md = (
            f"# Diagnóstico de Presença Digital — {display_client}\n\n"
            f"- **Nicho**: {clean_niche} ({preset['niche']})\n"
            f"- **Cidade / Região**: {clean_city}\n"
            f"- **URL Pública Inspecionada**: {public_url or 'Não informada (nenhum dado inventado)'}\n"
            f"- **Telefone / Endereço Comercial**: {facts.get('address', '[NÃO INFORMADO NA FONTE — CAMPO EDITÁVEL]')}\n\n"
            f"## Pontos Críticos Identificados\n" + "\n".join(f"- {g}" for g in gaps) + "\n"
        )

        opps_md = (
            f"# Oportunidades Comerciais & Técnicas — {display_client} ({clean_city})\n\n"
            f"1. **Landing Page Orientada a Conversão ({preset['style_name']})**: Captura imediata de demanda local em {clean_city}.\n"
            f"2. **Calculadora / Seletor Interativo ({preset['calculator_config']['title']})**: Qualifica o cliente antes do atendimento no WhatsApp.\n"
            f"3. **SEO Local & Schema.org LocalBusiness**: Estruturação semântica para buscas regionais de {clean_niche} em {clean_city}.\n"
            f"4. **Transparência Comercial**: Campos editáveis prontos para inserir endereço, preços e depoimentos reais do cliente.\n"
        )

        # 3. Gera Landing Page real via SwarmSiteBuilder e copia para vault/prospection/<slug>/landing_page/
        site_res = await self.site_builder.build_site(
            briefing=f"Landing page comercial de alta conversão para {display_client} ({clean_niche}) em {clean_city}.",
            client_name=display_client,
            niche=clean_niche,
            city=clean_city,
            whatsapp=str(facts.get("whatsapp", "")),
            address=str(facts.get("address", "")),
            prices_info=str(facts.get("prices", "")),
        )
        src_site_dir = self.project_root / site_res["output_dir"]
        if src_site_dir.exists():
            shutil.copytree(src_site_dir, lp_dir, dirs_exist_ok=True)

        # 4. Proposta Comercial e Mensagem Personalizada (WhatsApp / Instagram)
        proposta_md = (
            f"# Proposta Comercial de Posicionamento Digital — {display_client}\n\n"
            f"## 1. Objetivo\n"
            f"Implementar a nova estrutura digital de **{display_client}** no segmento de **{clean_niche}** em **{clean_city}**.\n\n"
            f"## 2. Entregáveis Inclusos (Já Prototipados)\n"
            f"- Landing Page responsiva HTML5/CSS3/JS (`landing_page/index.html`)\n"
            f"- {preset['calculator_config']['title']} integrada ao WhatsApp\n"
            f"- Otimização SEO Local + Schema.org para {clean_city}\n\n"
            f"## 3. Investimento & Condições\n"
            f"- Valor do Projeto: `[CAMPO EDITÁVEL: Definir Valor Comercial]`\n"
            f"- Prazo de Ativação: `[CAMPO EDITÁVEL: Definir Prazo]`\n"
        )

        msg_txt = (
            f"[MENSAGEM WHATSAPP — {display_client} ({clean_city})]\n"
            f"Olá, equipe da {display_client}! Tudo bem? Analisei a presença digital do segmento de {clean_niche} em {clean_city} "
            f"e preparei uma demonstração funcional personalizada para vocês, já incluindo um {preset['calculator_config']['title'].lower()} "
            f"conectado ao WhatsApp. Posso enviar o link do preview para vocês avaliarem sem compromisso?\n\n"
            f"[MENSAGEM INSTAGRAM DM — {display_client}]\n"
            f"Olá, pessoal da {display_client}! Criei um protótipo de página interativa pensado para {clean_niche} em {clean_city}. "
            f"Se tiverem interesse em ver como ficou na tela, me avisem por aqui que envio a prévia!\n"
        )

        # 5. Grava todos os 6 artefatos em vault/prospection/<slug_cliente>/
        (pkg_dir / "diagnostico.md").write_text(diag_md, encoding="utf-8")
        (pkg_dir / "fontes.json").write_text(json.dumps(collected, ensure_ascii=False, indent=2), encoding="utf-8")
        (pkg_dir / "oportunidades.md").write_text(opps_md, encoding="utf-8")
        (pkg_dir / "proposta_comercial.md").write_text(proposta_md, encoding="utf-8")
        (pkg_dir / "mensagem_abordagem.txt").write_text(msg_txt, encoding="utf-8")

        # 6. Governança Nível 3: JAMAIS envia automaticamente; se solicitado envio externo, cria Checkpoint Nível 3 na fila ACTION!
        checkpoint_id = None
        if request_external_send:
            chk_res = self.queue_external_outreach(
                slug=slug,
                channel=channel,
                recipient=recipient_contact or "[DESTINATÁRIO A CONFIRMAR]",
                message_content=msg_txt,
            )
            checkpoint_id = chk_res["checkpoint_id"]

        rel_pkg = str(pkg_dir.relative_to(self.project_root)).replace("\\", "/")
        return {
            "status": "PACKAGE_CREATED_AWAITING_LEVEL_3_FOR_SEND" if checkpoint_id else "PACKAGE_CREATED_LOCAL_ONLY",
            "slug": slug,
            "client_name": display_client,
            "niche": clean_niche,
            "city": clean_city,
            "package_dir": rel_pkg,
            "files": {
                "diagnostico": f"{rel_pkg}/diagnostico.md",
                "fontes": f"{rel_pkg}/fontes.json",
                "oportunidades": f"{rel_pkg}/oportunidades.md",
                "proposta": f"{rel_pkg}/proposta_comercial.md",
                "mensagem": f"{rel_pkg}/mensagem_abordagem.txt",
                "landing_page": f"{rel_pkg}/landing_page/index.html",
            },
            "auto_sent": False,
            "external_send_requires_level_3": True,
            "action_checkpoint_id": checkpoint_id,
        }

    def queue_external_outreach(self, slug: str, channel: str, recipient: str, message_content: str) -> Dict[str, Any]:
        """
        Registra pedido de envio externo (WhatsApp/Instagram) na fila ACTION com Permissão Nível 3,
        vinculado ao conteúdo exato, destinatário e ação exata. Nunca dispara sem aprovação humana.
        """
        if self.permission_manager is None:
            raise RuntimeError("PermissionManager obrigatório para enfileirar envio externo Nível 3.")
        chk_id = self.permission_manager.create_action_checkpoint(
            tool_name="agency_prospect_external_send",
            category="external_communication",
            permission_level=int(PermissionLevel.LEVEL_3_EXTERNAL),
            proposed_arguments={
                "prospect_slug": slug,
                "action": f"send_{channel.lower()}_outreach",
                "channel": channel.lower(),
                "recipient": recipient,
                "exact_content": message_content,
            },
            reason=(
                f"Envio externo de prospecção ({channel.upper()}) para '{recipient}' exige aprovação Nível 3 "
                f"vinculada ao conteúdo e destinatário exatos."
            ),
            caller_id="agency_prospector",
            risk_summary=f"Nível 3 EXTERNO — Contato com terceiro ({recipient} via {channel}).",
        )
        return {
            "queued_in_action": True,
            "auto_sent": False,
            "permission_level": int(PermissionLevel.LEVEL_3_EXTERNAL),
            "checkpoint_id": chk_id,
            "recipient": recipient,
            "channel": channel,
        }
