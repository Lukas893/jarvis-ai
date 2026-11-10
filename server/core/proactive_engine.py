"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // NATURAL PERSONA, EPISTEMIC HONESTY & PROACTIVE ENGINE (FASE 8)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa as Seções 2, 10 e 11 do PDF Mestre:
  1. NaturalPersonaAndHonestyEngine:
       - Remove frases robóticas ou anúncios artificiais de processamento.
       - Adapta a profundidade à complexidade da pergunta (direto para perguntas simples;
         estruturado para arquitetura/engenharia).
       - Diferencia explicitamente Fatos Verificados, Inferências, Hipóteses e Desconhecidos.
       - Declara com transparência quando um sensor, ferramenta ou serviço está indisponível
         (Teste de Aceitação #10 — Honestidade sobre Limitação).
  2. ProactiveEngine:
       - Avalia candidatos proativos pelos 6 critérios obrigatórios da Seção 10:
         Relevância, Urgência, Confiança, Impacto, Horário (Quiet Hours) e Frequência/Cooldown.
       - Detecta tarefas interrompidas em working_memory (Teste de Aceitação #2),
         checkpoints pendentes na fila ACTION e conflitos semânticos não resolvidos.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from .memory_manager import MemoryManager
from .model_router import ModelRouter
from .permission_manager import PermissionManager


class EpistemicCategory(str, Enum):
    VERIFIED_FACT = "VERIFIED_FACT"   # Confirmado por memória, arquivo ou saída real de ferramenta
    INFERENCE = "INFERENCE"           # Dedução lógica a partir de evidências conhecidas
    HYPOTHESIS = "HYPOTHESIS"         # Explicação plausível que ainda requer teste/verificação
    UNKNOWN = "UNKNOWN"               # Dado/sensor indisponível; proibido inventar ou simular


@dataclass
class ProactiveCandidate:
    candidate_id: str
    category: str
    title: str
    message: str
    relevance: float       # 0.0 a 1.0
    urgency: float         # 0.0 a 1.0
    confidence: float      # 0.0 a 1.0
    impact: float          # 0.0 a 1.0
    suggested_action: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


class NaturalPersonaAndHonestyEngine:
    """
    Motor de comunicação natural em português e honestidade epistêmica (Seções 2 e 11).
    """

    ROBOTIC_PATTERNS = [
        r"(?i)^como\s+uma?\s+(?:ia|inteligência\s+artificial|modelo\s+de\s+linguagem)[^,.\n]*[,.]\s*",
        r"(?i)^(?:vou\s+processar|estou\s+processando|iniciando\s+o\s+processamento\s+d[ae])\s+sua\s+solicita[çc][ãa]o[.,!\s]*",
        r"(?i)^aguarde\s+enquanto\s+eu\s+analiso\s+seus\s+par[âa]metros[.,!\s]*",
        r"(?i)\bespero\s+que\s+(?:isso|isto)\s+ajude[!.]?\s*$",
        r"(?i)\b(?:fique\s+à\s+vontade\s+para\s+perguntar|avise\s+se\s+precisar\s+de\s+mais\s+alguma\s+coisa)[!.]?\s*$",
    ]

    EPISTEMIC_LABELS = {
        EpistemicCategory.VERIFIED_FACT: "Fato Verificado",
        EpistemicCategory.INFERENCE: "Inferência Técnica",
        EpistemicCategory.HYPOTHESIS: "Hipótese (requer validação)",
        EpistemicCategory.UNKNOWN: "Limitação / Dado Indisponível",
    }

    @classmethod
    def clean_robotic_filler(cls, text: str) -> str:
        cleaned = (text or "").strip()
        for pat in cls.ROBOTIC_PATTERNS:
            cleaned = re.sub(pat, "", cleaned).strip()
        return cleaned

    @classmethod
    def format_response(
        cls,
        raw_text: str,
        epistemic_category: EpistemicCategory = EpistemicCategory.VERIFIED_FACT,
        evidence_source: str = "",
        unavailable_capability: Optional[str] = None,
        alternative_suggestion: Optional[str] = None,
        include_epistemic_badge: bool = False,
    ) -> Dict[str, Any]:
        """
        Formata a resposta garantindo naturalidade em português e transparência epistêmica.
        Se um recurso/sensor estiver indisponível, nunca finge execução (Teste de Aceitação #10).
        """
        if unavailable_capability:
            alt = alternative_suggestion or "Posso executar uma alternativa local verificável ou aguardar a conexão do recurso."
            honest_msg = (
                f"Senhor Lukas, não tenho acesso real a '{unavailable_capability}' neste momento, "
                f"portanto nenhuma operação foi simulada. {alt}"
            )
            return {
                "text": honest_msg,
                "epistemic_category": EpistemicCategory.UNKNOWN.value,
                "epistemic_label": cls.EPISTEMIC_LABELS[EpistemicCategory.UNKNOWN],
                "verified": False,
                "honest_limitation_declared": True,
                "unavailable_capability": unavailable_capability,
            }

        clean_txt = cls.clean_robotic_filler(raw_text)
        label = cls.EPISTEMIC_LABELS.get(epistemic_category, "Fato Verificado")
        if include_epistemic_badge:
            src_suffix = f" ({evidence_source})" if evidence_source else ""
            clean_txt = f"[{label}{src_suffix}] {clean_txt}"

        return {
            "text": clean_txt,
            "epistemic_category": epistemic_category.value,
            "epistemic_label": label,
            "evidence_source": evidence_source,
            "verified": epistemic_category == EpistemicCategory.VERIFIED_FACT,
            "honest_limitation_declared": epistemic_category == EpistemicCategory.UNKNOWN,
        }


class ProactiveEngine:
    """
    Motor de Proatividade Contextual (Seção 10 do PDF):
      - Filtra notificações por Relevância, Urgência, Confiança, Impacto, Horário e Frequência.
      - Identifica tarefas interrompidas em working_memory, checkpoints pendentes na fila ACTION
        e conflitos de memória semântica sem gerar spam.
    """

    QUIET_HOURS_START = 23  # 23:00
    QUIET_HOURS_END = 7     # 07:00

    def __init__(
        self,
        memory_manager: MemoryManager,
        permission_manager: Optional[PermissionManager] = None,
        model_router: Optional[ModelRouter] = None,
        min_score_threshold: float = 0.65,
        cooldown_sec: float = 300.0,
        max_per_hour: int = 4,
    ):
        self.memory = memory_manager
        self.permissions = permission_manager
        self.router = model_router
        self.min_score_threshold = min_score_threshold
        self.cooldown_sec = cooldown_sec
        self.max_per_hour = max_per_hour
        self._last_notified_by_id: Dict[str, float] = {}
        self._notification_timestamps: List[float] = []

    @classmethod
    def is_quiet_hour(cls, hour: int) -> bool:
        return hour >= cls.QUIET_HOURS_START or hour < cls.QUIET_HOURS_END

    def evaluate_candidate(
        self,
        candidate: ProactiveCandidate,
        current_hour: Optional[int] = None,
        now_ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        now = now_ts if now_ts is not None else time.time()
        hr = current_hour if current_hour is not None else datetime.now().hour

        score = round(
            0.30 * candidate.relevance
            + 0.30 * candidate.urgency
            + 0.20 * candidate.confidence
            + 0.20 * candidate.impact,
            3,
        )

        # 1. Filtro de Confiança mínima (nunca interromper com baixa confiança)
        if candidate.confidence < 0.60:
            return {
                "should_notify": False,
                "score": score,
                "reason": f"Confiança insuficiente ({candidate.confidence:.2f} < 0.60).",
            }

        # 2. Filtro de Horário (Quiet Hours 23h-07h só permitem urgência crítica >= 0.90)
        if self.is_quiet_hour(hr) and candidate.urgency < 0.90:
            return {
                "should_notify": False,
                "score": score,
                "reason": f"Horário de silêncio ({hr:02d}h); apenas alertas críticos (urgência >= 0.90) são permitidos.",
            }

        # 3. Filtro de Cooldown por candidate_id (evita repetir o mesmo lembrete)
        last_ts = self._last_notified_by_id.get(candidate.candidate_id, 0.0)
        if (now - last_ts) < self.cooldown_sec:
            return {
                "should_notify": False,
                "score": score,
                "reason": f"Item '{candidate.candidate_id}' em cooldown ({int(now - last_ts)}s < {int(self.cooldown_sec)}s).",
            }

        # 4. Filtro de Frequência máxima por hora
        self._notification_timestamps = [t for t in self._notification_timestamps if (now - t) < 3600.0]
        if len(self._notification_timestamps) >= self.max_per_hour and candidate.urgency < 0.95:
            return {
                "should_notify": False,
                "score": score,
                "reason": f"Limite de frequência horária atingido ({self.max_per_hour}/hora).",
            }

        # 5. Filtro de Score Composto
        if score < self.min_score_threshold:
            return {
                "should_notify": False,
                "score": score,
                "reason": f"Score proativo ({score:.2f}) abaixo do limiar ({self.min_score_threshold:.2f}).",
            }

        self._last_notified_by_id[candidate.candidate_id] = now
        self._notification_timestamps.append(now)
        return {
            "should_notify": True,
            "score": score,
            "reason": "Aprovado nos 6 critérios proativos (Relevância, Urgência, Confiança, Impacto, Horário e Frequência).",
            "candidate": {
                "candidate_id": candidate.candidate_id,
                "category": candidate.category,
                "title": candidate.title,
                "message": candidate.message,
                "suggested_action": candidate.suggested_action,
                "score": score,
                "metadata": candidate.metadata,
            },
        }

    def scan_and_resume_opportunities(
        self,
        current_hour: Optional[int] = None,
        now_ts: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Inspeciona o estado real do sistema em busca de oportunidades úteis:
          1. Tarefas interrompidas/pausadas em working_memory (Teste de Aceitação #2).
          2. Checkpoints pendentes na fila ACTION do PermissionManager.
          3. Conflitos de memória semântica aguardando confirmação.
        """
        approved_notifications: List[Dict[str, Any]] = []

        # 1. Tarefas interrompidas ou pausadas em working_memory
        interrupted_tasks = self.memory.list_interrupted_tasks()
        for t in interrupted_tasks[:3]:
            tid = str(t["task_id"])
            goal = str(t["goal"])
            step_num = int(t["current_step"])
            step_name = str(t["step_name"])
            status = str(t["status"])
            cand = ProactiveCandidate(
                candidate_id=f"resume_task_{tid}",
                category="task_continuity",
                title=f"Retomar tarefa interrompida ({tid})",
                message=(
                    f"Senhor Lukas, a tarefa '{goal[:80]}' ficou com status {status} "
                    f"no Passo {step_num}/10 ({step_name}). Deseja retomá-la exatamente deste ponto?"
                ),
                relevance=0.90,
                urgency=0.75,
                confidence=0.95,
                impact=0.85,
                suggested_action=f"resume_working_task:{tid}",
                metadata={"task_id": tid, "current_step": step_num, "step_name": step_name, "status": status},
            )
            ev = self.evaluate_candidate(cand, current_hour=current_hour, now_ts=now_ts)
            if ev["should_notify"]:
                approved_notifications.append(ev["candidate"])

        # 2. Checkpoints bloqueados na fila ACTION
        if self.permissions is not None:
            inbox = self.permissions.list_inbox()
            for chk in inbox.get("action_queue", [])[:2]:
                cid = str(chk["item_id"])
                tname = str(chk["tool_name"])
                lvl = int(chk["permission_level"])
                cand = ProactiveCandidate(
                    candidate_id=f"pending_chk_{cid}",
                    category="permission_checkpoint",
                    title=f"Aprovação pendente Nível {lvl}: {tname}",
                    message=(
                        f"A ferramenta '{tname}' (Nível {lvl}) aguarda sua decisão no Checkpoint '{cid}' "
                        f"(Approve | Edit | Reject)."
                    ),
                    relevance=0.92,
                    urgency=0.80,
                    confidence=1.0,
                    impact=0.85,
                    suggested_action=f"decide_checkpoint:{cid}",
                    metadata={"checkpoint_id": cid, "tool_name": tname, "permission_level": lvl},
                )
                ev = self.evaluate_candidate(cand, current_hour=current_hour, now_ts=now_ts)
                if ev["should_notify"]:
                    approved_notifications.append(ev["candidate"])

        # 3. Conflitos de memória semântica pendentes
        conflicts = self.memory.list_pending_conflicts()
        for cf in conflicts[:2]:
            cf_id = int(cf["id"])
            fk = str(cf["fact_key"])
            cand = ProactiveCandidate(
                candidate_id=f"mem_conflict_{cf_id}",
                category="memory_conflict",
                title=f"Contradição de memória em '{fk}'",
                message=(
                    f"Detectei dois valores conflitantes para '{fk}': "
                    f"'{cf['existing_value']}' vs '{cf['proposed_value']}'. Qual devemos manter?"
                ),
                relevance=0.80,
                urgency=0.65,
                confidence=0.90,
                impact=0.75,
                suggested_action=f"resolve_conflict:{cf_id}",
                metadata={"conflict_id": cf_id, "fact_key": fk},
            )
            ev = self.evaluate_candidate(cand, current_hour=current_hour, now_ts=now_ts)
            if ev["should_notify"]:
                approved_notifications.append(ev["candidate"])

        return approved_notifications
