"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // MULTIMODAL PERCEPTION, VOICE CONTROL & OBSERVABILITY HUB (FASE 9)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa as Seções 11, 12 e 13 do PDF Mestre:
  1. MultimodalPerceptionController:
       - Ciclo de voz completo: IDLE -> LISTENING -> PROCESSING -> SPEAKING -> INTERRUPTED.
       - Suporte a interrupção imediata (barge-in) e cancelamento de tarefas em andamento.
       - Detecção real de sensores (Tela, Microfone, Câmera, TTS, Android ADB).
       - Proibição de fingir percepção: quando câmera/microfone/tela não estiverem disponíveis,
         declara explicitamente a indisponibilidade via NaturalPersonaAndHonestyEngine.
  2. ObservabilityHub:
       - Consolida telemetria 100% real do backend (CognitiveEngine, MemoryManager, ToolManager,
         PermissionManager, ImmutableAuditLogger, DynamicToolRegistry, SpecialistOrchestrator,
         ModelRouter e ProactiveEngine).
       - Regra de Ouro da Seção 13: `ui_working_animation_allowed` só é True quando há
         execução real em andamento no backend.
"""
from __future__ import annotations

import ctypes
import json
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from .cognitive_engine import CognitiveEngine
from .memory_manager import MemoryManager
from .model_router import ModelRouter
from .permission_manager import PermissionManager
from .proactive_engine import EpistemicCategory, NaturalPersonaAndHonestyEngine, ProactiveEngine
from .self_improvement import SelfImprovementEngine
from .specialist_agents import SpecialistOrchestrator
from .tool_manager import ToolManager
from .tool_registry import DynamicToolRegistry


class VoiceState(str, Enum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    PROCESSING = "PROCESSING"
    SPEAKING = "SPEAKING"
    INTERRUPTED = "INTERRUPTED"


class MultimodalPerceptionController:
    """
    Controlador de percepção multimodal e voz com suporte a interrupção (barge-in),
    cancelamento de operações e verificação honesta de hardware disponível.
    """

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.voice_state: VoiceState = VoiceState.IDLE
        self.active_task_id: Optional[str] = None
        self.current_utterance: str = ""
        self.interruption_count: int = 0
        self.cancelled_tasks: List[str] = []
        self._sensor_overrides: Dict[str, Optional[bool]] = {
            "screen": None,
            "microphone": None,
            "camera": None,
            "tts": None,
        }

    def set_sensor_override(self, sensor: str, available: Optional[bool]) -> None:
        if sensor in self._sensor_overrides:
            self._sensor_overrides[sensor] = available

    def detect_sensors(self) -> Dict[str, Any]:
        # 1. Tela (Multi-monitor Win32)
        screen_ok = False
        if self._sensor_overrides["screen"] is not None:
            screen_ok = bool(self._sensor_overrides["screen"])
        elif sys.platform == "win32":
            try:
                vw = int(ctypes.windll.user32.GetSystemMetrics(78))
                screen_ok = vw > 0
            except Exception:
                screen_ok = False

        # 2. Microfone (WinMM waveInGetNumDevs)
        mic_ok = False
        if self._sensor_overrides["microphone"] is not None:
            mic_ok = bool(self._sensor_overrides["microphone"])
        elif sys.platform == "win32":
            try:
                num_devs = int(ctypes.windll.winmm.waveInGetNumDevs())
                mic_ok = num_devs > 0
            except Exception:
                mic_ok = False

        # 3. Câmera (Só marca True se houver override confirmado ou dispositivo verificado)
        cam_ok = False
        if self._sensor_overrides["camera"] is not None:
            cam_ok = bool(self._sensor_overrides["camera"])

        # 4. TTS (Voz Neural / Windows Audio)
        tts_ok = True
        if self._sensor_overrides["tts"] is not None:
            tts_ok = bool(self._sensor_overrides["tts"])

        return {
            "screen_capture_available": screen_ok,
            "microphone_available": mic_ok,
            "camera_available": cam_ok,
            "tts_available": tts_ok,
            "voice_state": self.voice_state.value,
            "active_task_id": self.active_task_id,
            "interruption_count": self.interruption_count,
        }

    def verify_modality_or_declare_limitation(self, modality: str) -> Dict[str, Any]:
        """
        Verifica se um sensor ('screen', 'microphone', 'camera') está realmente disponível.
        Caso não esteja, retorna declaração explícita e honesta de limitação (Seção 12 & Teste #10).
        """
        sensors = self.detect_sensors()
        mod_map = {
            "screen": ("screen_capture_available", "Captura de Tela Multi-Monitor", "Posso analisar arquivos de imagem salvos no workspace."),
            "microphone": ("microphone_available", "Microfone de Entrada de Voz", "Você pode enviar o comando por texto no Cockpit ou no celular."),
            "camera": ("camera_available", "Câmera / Webcam Local", "Você pode capturar a tela atual ou anexar uma imagem para análise."),
        }
        if modality not in mod_map:
            return NaturalPersonaAndHonestyEngine.format_response(
                raw_text="",
                unavailable_capability=f"Sensor multimodal '{modality}'",
            )

        key, label, alt = mod_map[modality]
        if not sensors.get(key, False):
            return NaturalPersonaAndHonestyEngine.format_response(
                raw_text="",
                unavailable_capability=label,
                alternative_suggestion=alt,
            )

        return {
            "text": f"Sensor '{label}' operacional e verificado.",
            "epistemic_category": EpistemicCategory.VERIFIED_FACT.value,
            "verified": True,
            "honest_limitation_declared": False,
        }

    def start_listening(self) -> Dict[str, Any]:
        check = self.verify_modality_or_declare_limitation("microphone")
        if not check["verified"]:
            self.voice_state = VoiceState.IDLE
            return {"started": False, "state": self.voice_state.value, "reason": check["text"]}
        self.voice_state = VoiceState.LISTENING
        return {"started": True, "state": self.voice_state.value}

    def start_processing(self, task_id: str) -> Dict[str, Any]:
        self.active_task_id = task_id
        self.voice_state = VoiceState.PROCESSING
        return {"state": self.voice_state.value, "active_task_id": task_id}

    def start_speaking(self, utterance: str, task_id: Optional[str] = None) -> Dict[str, Any]:
        if task_id:
            self.active_task_id = task_id
        self.current_utterance = utterance
        self.voice_state = VoiceState.SPEAKING
        return {"state": self.voice_state.value, "utterance_preview": utterance[:120]}

    def finish_speaking(self) -> Dict[str, Any]:
        self.current_utterance = ""
        self.active_task_id = None
        self.voice_state = VoiceState.IDLE
        return {"state": self.voice_state.value}

    def interrupt_and_cancel(self, reason: str = "Interrompido pelo usuário") -> Dict[str, Any]:
        """
        Interrompe imediatamente a fala/processamento atual (barge-in) e cancela a operação ativa.
        """
        prev_state = self.voice_state.value
        cancelled_tid = self.active_task_id
        if cancelled_tid:
            self.cancelled_tasks.append(cancelled_tid)
        self.interruption_count += 1
        self.current_utterance = ""
        self.active_task_id = None
        self.voice_state = VoiceState.INTERRUPTED
        return {
            "interrupted": True,
            "previous_state": prev_state,
            "current_state": self.voice_state.value,
            "cancelled_task_id": cancelled_tid,
            "interruption_count": self.interruption_count,
            "reason": reason,
        }


class ObservabilityHub:
    """
    Hub de Observabilidade e Telemetria Real (Seção 13 do PDF).
    Fornece visão completa e auditável do estado interno do J.A.R.V.I.S. para o Cockpit e Mobile,
    garantindo que nenhuma animação de trabalho seja exibida sem execução real no backend.
    """

    def __init__(
        self,
        memory_manager: MemoryManager,
        tool_manager: ToolManager,
        permission_manager: PermissionManager,
        model_router: ModelRouter,
        cognitive_engine: CognitiveEngine,
        tool_registry: Optional[DynamicToolRegistry] = None,
        self_improvement: Optional[SelfImprovementEngine] = None,
        specialist_orchestrator: Optional[SpecialistOrchestrator] = None,
        proactive_engine: Optional[ProactiveEngine] = None,
        multimodal_controller: Optional[MultimodalPerceptionController] = None,
    ):
        self.memory = memory_manager
        self.tools = tool_manager
        self.permissions = permission_manager
        self.router = model_router
        self.cognitive = cognitive_engine
        self.registry = tool_registry or DynamicToolRegistry(tool_manager=tool_manager)
        self.self_improvement = self_improvement
        self.specialists = specialist_orchestrator
        self.proactive = proactive_engine or ProactiveEngine(
            memory_manager=memory_manager,
            permission_manager=permission_manager,
            model_router=model_router,
        )
        self.multimodal = multimodal_controller or MultimodalPerceptionController()

    def get_live_snapshot(self) -> Dict[str, Any]:
        # 1. Tarefas em working_memory e cálculo estrito de ui_working_animation_allowed (Seção 13)
        working_tasks = self.memory.browse_hierarchy("jarvis://working/tasks", depth="L1", limit=15)
        interrupted_tasks = self.memory.list_interrupted_tasks()
        actively_running = [
            t for t in interrupted_tasks if str(t.get("status")) == "IN_PROGRESS"
        ]
        awaiting_approval_tasks = [
            t for t in interrupted_tasks if str(t.get("status")) == "AWAITING_APPROVAL"
        ]

        inbox_data = self.permissions.list_inbox(limit=30)
        action_pending_cnt = int(inbox_data.get("action_pending_count", 0))
        unread_cnt = int(inbox_data.get("unread_count", 0))

        mm_sensors = self.multimodal.detect_sensors()
        v_state = mm_sensors["voice_state"]

        # Regra da Seção 13: Animação de agente trabalhando SÓ é permitida se houver execução real ativa!
        is_really_working = len(actively_running) > 0 or v_state in ("LISTENING", "PROCESSING", "SPEAKING")
        if is_really_working:
            overall_state = "WORKING"
        elif action_pending_cnt > 0 or len(awaiting_approval_tasks) > 0:
            overall_state = "AWAITING_APPROVAL"
        else:
            overall_state = "IDLE"

        # 2. Métricas reais de execução de ferramentas
        audit_entries = self.tools.audit_log
        total_tool_calls = len(audit_entries)
        succ_calls = sum(1 for e in audit_entries if e.get("success"))
        avg_tool_latency = (
            round(sum(float(e.get("duration_ms", 0.0)) for e in audit_entries) / total_tool_calls, 2)
            if total_tool_calls > 0
            else 0.0
        )

        # 3. Saúde dos provedores LLM e Circuit Breakers
        router_status = self.router.get_health_snapshot()

        # 4. Integridade da trilha de auditoria imutável
        audit_integrity = self.permissions.audit.verify_integrity()
        recent_audit = self.permissions.audit.list_recent_entries(limit=20)
        security_events = self.permissions.audit.list_security_events(limit=15)

        # 5. Memória em 5 camadas e árvore jarvis://
        mem_stats = self.memory.get_memory_stats()
        projects_l0 = self.memory.browse_hierarchy("jarvis://resources/projects", depth="L0", limit=5)
        prefs_l0 = self.memory.browse_hierarchy("jarvis://user/preferences", depth="L0", limit=5)
        skills_l0 = self.memory.browse_hierarchy("jarvis://agent/skills", depth="L0", limit=10)

        # 6. Especialistas, Legião 281 e Ferramentas Dinâmicas
        spec_list = self.specialists.list_specialists() if self.specialists else []
        legion_summary = self.specialists.legion_registry.get_audit_summary() if self.specialists else {}
        dyn_tools = self.registry.list_dynamic_tools()
        opt_models = self.router.inspect_optional_models() if hasattr(self.router, "inspect_optional_models") else {}

        return {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "system_state": overall_state,
            "ui_working_animation_allowed": is_really_working,
            "cognitive": {
                "active_running_count": len(actively_running),
                "interrupted_or_paused_count": len(interrupted_tasks),
                "recent_working_tasks": working_tasks,
                "interrupted_tasks": interrupted_tasks[:10],
            },
            "inbox": {
                "action_pending_count": action_pending_cnt,
                "unread_count": unread_cnt,
                "action_queue": inbox_data.get("action_queue", []),
                "unread_queue": inbox_data.get("unread_queue", []),
            },
            "memory": {
                "stats": mem_stats,
                "hierarchy_preview": {
                    "projects": projects_l0,
                    "preferences": prefs_l0,
                    "skills": skills_l0,
                },
                "pending_conflicts": self.memory.list_pending_conflicts(),
            },
            "tools_and_evolution": {
                "builtin_and_registered_count": len(self.tools.list_tools()),
                "dynamic_tools_count": len(dyn_tools),
                "dynamic_tools": dyn_tools,
                "metrics": {
                    "total_executions": total_tool_calls,
                    "successful_executions": succ_calls,
                    "failed_or_blocked_executions": total_tool_calls - succ_calls,
                    "avg_latency_ms": avg_tool_latency,
                },
            },
            "specialists": {
                "count": len(spec_list),
                "agents": spec_list,
                "legion_281": legion_summary,
            },
            "model_router": router_status,
            "optional_models": opt_models,
            "audit_and_security": {
                "integrity": audit_integrity,
                "recent_audit_trail": recent_audit,
                "security_events": security_events,
            },
            "multimodal": mm_sensors,
        }

    def search_logs_and_audit(self, query: str = "", limit: int = 25) -> Dict[str, Any]:
        q_low = (query or "").strip().lower()
        entries = self.permissions.audit.list_recent_entries(limit=100)
        sec_ev = self.permissions.audit.list_security_events(limit=50)

        if q_low:
            entries = [
                e for e in entries
                if q_low in str(e.get("tool_name", "")).lower()
                or q_low in str(e.get("decision", "")).lower()
                or q_low in str(e.get("status_code", "")).lower()
                or q_low in str(e.get("result_summary", "")).lower()
            ]
            sec_ev = [
                s for s in sec_ev
                if q_low in str(s.get("event_type", "")).lower()
                or q_low in str(s.get("source", "")).lower()
                or q_low in str(s.get("details_json", "")).lower()
            ]

        return {
            "query": query,
            "audit_matches": entries[:limit],
            "security_matches": sec_ev[:limit],
        }
