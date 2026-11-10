"""
Pacote central da arquitetura J.A.R.V.I.S. v2.0 (Fases 2 a 10 completas).
"""
from .builtin_tools import AndroidArtemisConnector, TerminalRiskClassifier, register_all_phase4_tools
from .cognitive_engine import CognitiveEngine, CognitiveExecutionTrace, CognitiveStep
from .memory_manager import MemoryManager
from .model_router import CircuitState, ModelRouter, ModelSpec, RouteResponse
from .multimodal_and_observability import (
    MultimodalPerceptionController,
    ObservabilityHub,
    VoiceState,
)
from .permission_manager import ImmutableAuditLogger, PermissionManager, PromptInjectionGuard, SanitizationResult
from .proactive_engine import (
    EpistemicCategory,
    NaturalPersonaAndHonestyEngine,
    ProactiveCandidate,
    ProactiveEngine,
)
from .self_improvement import (
    ImprovementStep,
    SelfImprovementCycleTrace,
    SelfImprovementEngine,
    SkillAuditReport,
    SkillDiscoveryEngine,
)
from .specialist_agents import SpecialistContract, SpecialistExecutionResult, SpecialistOrchestrator
from .tool_manager import PermissionLevel, ToolContract, ToolExecutionResult, ToolManager
from .tool_registry import DynamicToolRegistry

__all__ = [
    "AndroidArtemisConnector",
    "CircuitState",
    "CognitiveEngine",
    "CognitiveExecutionTrace",
    "CognitiveStep",
    "DynamicToolRegistry",
    "EpistemicCategory",
    "ImmutableAuditLogger",
    "ImprovementStep",
    "MemoryManager",
    "ModelRouter",
    "ModelSpec",
    "MultimodalPerceptionController",
    "NaturalPersonaAndHonestyEngine",
    "ObservabilityHub",
    "PermissionLevel",
    "PermissionManager",
    "ProactiveCandidate",
    "ProactiveEngine",
    "PromptInjectionGuard",
    "RouteResponse",
    "SanitizationResult",
    "SelfImprovementCycleTrace",
    "SelfImprovementEngine",
    "SkillAuditReport",
    "SkillDiscoveryEngine",
    "SpecialistContract",
    "SpecialistExecutionResult",
    "SpecialistOrchestrator",
    "TerminalRiskClassifier",
    "ToolContract",
    "ToolExecutionResult",
    "ToolManager",
    "VoiceState",
    "register_all_phase4_tools",
]
