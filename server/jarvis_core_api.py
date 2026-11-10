"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // JSON BRIDGE PARA SERVER.JS, COCKPIT & MOBILE (FASE 9)
═══════════════════════════════════════════════════════════════════════════════════════════
Permite que o gateway HTTP/WebSocket Node.js (server/server.js) consulte e opere
diretamente os módulos reais do Core Python (ObservabilityHub, PermissionManager Inbox
Approve/Edit/Reject, MemoryManager FTS5/jarvis://, ProactiveEngine e MultimodalController).
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(BASE_DIR))

from server.core import (
    CognitiveEngine,
    DynamicToolRegistry,
    MemoryManager,
    ModelRouter,
    PermissionManager,
    SelfImprovementEngine,
    SpecialistOrchestrator,
    ToolManager,
    register_all_phase4_tools,
)
from server.core.multimodal_and_observability import (
    MultimodalPerceptionController,
    ObservabilityHub,
)
from server.core.proactive_engine import ProactiveEngine


def build_core_hub() -> ObservabilityHub:
    pm = PermissionManager(project_root=PROJECT_ROOT)
    mm = MemoryManager(project_root=PROJECT_ROOT, auto_migrate_legacy=False)
    router = ModelRouter()
    tm = ToolManager(workspace_root=PROJECT_ROOT, permission_manager=pm)
    register_all_phase4_tools(tm, permission_manager=pm, model_router=router)
    reg = DynamicToolRegistry(tool_manager=tm, project_root=PROJECT_ROOT)
    sie = SelfImprovementEngine(
        tool_manager=tm,
        permission_manager=pm,
        memory_manager=mm,
        tool_registry=reg,
        project_root=PROJECT_ROOT,
    )
    orch = SpecialistOrchestrator(
        tool_manager=tm,
        memory_manager=mm,
        model_router=router,
        permission_manager=pm,
    )
    proactive = ProactiveEngine(memory_manager=mm, permission_manager=pm, model_router=router)
    multimodal = MultimodalPerceptionController(project_root=PROJECT_ROOT)
    cog = CognitiveEngine(
        memory_manager=mm,
        tool_manager=tm,
        model_router=router,
        permission_manager=pm,
    )
    return ObservabilityHub(
        memory_manager=mm,
        tool_manager=tm,
        permission_manager=pm,
        model_router=router,
        cognitive_engine=cog,
        tool_registry=reg,
        self_improvement=sie,
        specialist_orchestrator=orch,
        proactive_engine=proactive,
        multimodal_controller=multimodal,
    )


def handle_cli_command(action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    hub = build_core_hub()
    act = (action or "snapshot").strip().lower()

    if act == "snapshot":
        return {"status": "ok", "data": hub.get_live_snapshot()}

    if act == "decide_checkpoint":
        chk_id = str(payload.get("checkpoint_id", ""))
        decision = str(payload.get("decision", "REJECT"))
        edited_args = payload.get("edited_arguments")
        note = str(payload.get("decision_note", ""))
        res = asyncio.run(
            hub.permissions.decide_checkpoint(
                checkpoint_id=chk_id,
                decision=decision,
                edited_arguments=edited_args if isinstance(edited_args, dict) else None,
                decision_note=note,
                tool_manager=hub.tools,
            )
        )
        return {"status": "ok" if res.get("success") else "error", "data": res}

    if act == "mark_read":
        item_id = str(payload.get("item_id", ""))
        ok = hub.permissions.mark_unread_as_read(item_id)
        return {"status": "ok", "marked": ok, "item_id": item_id}

    if act == "memory_search":
        q = str(payload.get("query", ""))
        uri = str(payload.get("uri_prefix", ""))
        depth = str(payload.get("depth", "L1"))
        if uri:
            items = hub.memory.browse_hierarchy(uri_prefix=uri, depth=depth, limit=25)
            return {"status": "ok", "mode": "hierarchy", "uri_prefix": uri, "depth": depth, "results": items}
        hits = hub.memory.search_fts(query=q, limit=15)
        return {"status": "ok", "mode": "fts5", "query": q, "results": hits}

    if act == "search_logs":
        q = str(payload.get("query", ""))
        return {"status": "ok", "data": hub.search_logs_and_audit(query=q, limit=30)}

    if act == "voice_interrupt":
        reason = str(payload.get("reason", "Interrompido via interface"))
        return {"status": "ok", "data": hub.multimodal.interrupt_and_cancel(reason=reason)}

    if act == "proactive_scan":
        return {"status": "ok", "opportunities": hub.proactive.scan_and_resume_opportunities()}

    return {"status": "error", "error": f"Ação desconhecida: {action}"}


if __name__ == "__main__":
    raw_act = sys.argv[1] if len(sys.argv) > 1 else "snapshot"
    raw_json = sys.argv[2] if len(sys.argv) > 2 else "{}"
    try:
        parsed_payload = json.loads(raw_json)
    except Exception:
        parsed_payload = {}
    out = handle_cli_command(raw_act, parsed_payload)
    sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
