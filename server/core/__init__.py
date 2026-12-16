"""
Pacote central da arquitetura J.A.R.V.I.S. v2.0 (Fases 2 a 11 completas).
"""
from .agency_prospector import AgencyProspector
from .archify_generator import ArchifyDiagramGenerator
from .builtin_tools import AndroidArtemisConnector, TerminalRiskClassifier, register_all_phase4_tools
from .cloned_app_exporter import ClonedAppExporter, DEFAULT_EXPORT_DIR
from .cognitive_engine import CognitiveEngine, CognitiveExecutionTrace, CognitiveStep
from .godmode_autotune import AutoTuneClassifier, GodmodeEvaluator, OptionalModelsInspector, execute_godmode_race
from .gods_eye_cameras import (
    ALLOWED_PROXY_HOSTS,
    PROVIDER_DOCUMENTATION,
    CetSpCameraAdapter,
    GodsEyeCameraService,
    WindyWebcamsAdapter,
    compute_camera_metrics,
    inspect_url_and_header_expiration,
    normalize_caltrans_record,
    validate_camera_image_delivery,
    validate_coordinates,
    validate_proxy_target_url,
)
from .gods_eye_osint import GodsEyeOsintEngine
from .intent_router import IntentDecision, IntentRouter, IntentType, KNOWN_TARGETS_CATALOG, TargetCatalogEntry
from .legion_281_registry import AgentLifecycleState, Legion281Registry, LegionAgentRecord
from .memory_manager import MemoryManager, export_jarvis_dataset_for_unsloth
from .mobile_bridge_hub import MobileBridgeHub
from .model_router import CircuitState, ModelRouter, ModelSpec, RouteResponse
from .multimodal_and_observability import (
    MultimodalPerceptionController,
    ObservabilityHub,
    VoiceState,
)
from .orphan_modules_bridge import OrphanModulesBridge
from .permission_manager import ImmutableAuditLogger, PermissionManager, PromptInjectionGuard, SanitizationResult
from .proactive_engine import (
    EpistemicCategory,
    NaturalPersonaAndHonestyEngine,
    ProactiveCandidate,
    ProactiveEngine,
)
from .quality_gates_and_superpowers import ModularQualityGate, SuperpowersPlannerEngine
from .self_improvement import (
    ImprovementStep,
    SelfImprovementCycleTrace,
    SelfImprovementEngine,
    SkillAuditReport,
    SkillDiscoveryEngine,
)
from .skills_and_documents import AnthropicDocumentSkillsEngine, ThreeJSSkillsEngine, UIUXProMaxEngine
from .specialist_agents import SpecialistContract, SpecialistExecutionResult, SpecialistOrchestrator
from .swarm_site_builder import SwarmSiteBuilder
from .tool_manager import PermissionLevel, ToolContract, ToolExecutionResult, ToolManager
from .tool_registry import DynamicToolRegistry

__all__ = [
    "AgencyProspector",
    "AgentLifecycleState",
    "AndroidArtemisConnector",
    "AnthropicDocumentSkillsEngine",
    "ArchifyDiagramGenerator",
    "AutoTuneClassifier",
    "CircuitState",
    "CognitiveEngine",
    "CognitiveExecutionTrace",
    "CognitiveStep",
    "DynamicToolRegistry",
    "EpistemicCategory",
    "GodmodeEvaluator",
    "GodsEyeOsintEngine",
    "ImmutableAuditLogger",
    "ImprovementStep",
    "IntentDecision",
    "IntentRouter",
    "IntentType",
    "KNOWN_TARGETS_CATALOG",
    "Legion281Registry",
    "LegionAgentRecord",
    "MemoryManager",
    "MobileBridgeHub",
    "ModelRouter",
    "ModelSpec",
    "ModularQualityGate",
    "MultimodalPerceptionController",
    "NaturalPersonaAndHonestyEngine",
    "ObservabilityHub",
    "OptionalModelsInspector",
    "OrphanModulesBridge",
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
    "SuperpowersPlannerEngine",
    "SwarmSiteBuilder",
    "TerminalRiskClassifier",
    "ThreeJSSkillsEngine",
    "ToolContract",
    "ToolExecutionResult",
    "ToolManager",
    "UIUXProMaxEngine",
    "VoiceState",
    "execute_godmode_race",
    "export_jarvis_dataset_for_unsloth",
    "register_all_phase4_tools",
]
