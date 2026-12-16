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
import os
import sys
from pathlib import Path
from typing import Any, Dict

os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PYTHONUTF8"] = "1"
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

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

    if act == "legion_audit":
        from server.core import Legion281Registry
        reg = Legion281Registry(
            project_root=PROJECT_ROOT,
            memory_manager=hub.memory,
            specialist_orchestrator=hub.specialists,
            model_router=hub.router,
        )
        return {"status": "ok", "data": reg.get_audit_summary()}

    if act in ("swarm_status", "swarm_build", "swarm_cancel"):
        from server.core import SwarmSiteBuilder
        state_file = PROJECT_ROOT / "vault" / "generated_sites" / "_last_swarm_state.json"
        builder = SwarmSiteBuilder(
            project_root=PROJECT_ROOT,
            memory_manager=hub.memory,
            specialist_orchestrator=hub.specialists,
            model_router=hub.router,
        )
        if act == "swarm_cancel":
            res = builder.cancel_current_build()
            state_file.write_text(json.dumps({"state": builder.active_build_state, "history": builder.build_history}, ensure_ascii=False), encoding="utf-8")
            return {"status": "ok", "data": {"state": builder.active_build_state, "history": builder.build_history}}
        if act == "swarm_build":
            st = asyncio.run(
                builder.build_site(
                    briefing=str(payload.get("briefing", "Site comercial profissional")),
                    client_name=str(payload.get("client_name", "")),
                    niche=str(payload.get("niche", "estetica automotiva")),
                    city=str(payload.get("city", "Anápolis - GO")),
                    whatsapp=str(payload.get("whatsapp", "")),
                    address=str(payload.get("address", "")),
                    prices_info=str(payload.get("prices_info", "")),
                )
            )
            saved_hist = []
            if state_file.exists():
                try:
                    saved_hist = json.loads(state_file.read_text(encoding="utf-8")).get("history", [])
                except Exception:
                    saved_hist = []
            full_hist = (builder.build_history + saved_hist)[:20]
            state_file.write_text(json.dumps({"state": st, "history": full_hist}, ensure_ascii=False), encoding="utf-8")
            return {"status": "ok", "data": {"state": st, "history": full_hist}}
        if state_file.exists():
            try:
                saved = json.loads(state_file.read_text(encoding="utf-8"))
                return {"status": "ok", "data": saved}
            except Exception:
                pass
        return {"status": "ok", "data": {"state": builder.active_build_state, "history": builder.build_history}}

    if act == "godmode_race":
        prompt_txt = str(payload.get("prompt", "Explique a arquitetura modular J.A.R.V.I.S. em 2 frases."))
        max_m = int(payload.get("max_models", 4))
        free_only = bool(payload.get("free_only", True))
        res_race = asyncio.run(hub.router.race_models_godmode(prompt=prompt_txt, max_models=max_m, free_only=free_only))
        return {"status": "ok", "data": res_race}

    if act in ("archify_list", "archify_generate"):
        from server.core import ArchifyDiagramGenerator
        gen = ArchifyDiagramGenerator(project_root=PROJECT_ROOT)
        if act == "archify_list":
            return {"status": "ok", "data": gen.list_diagrams()}
        res_diag = gen.generate_diagram(
            target=str(payload.get("target", "server/core")),
            target_type=str(payload.get("target_type", "auto")),
            title=str(payload.get("title", "")),
            plan_data=payload.get("plan_data") if isinstance(payload.get("plan_data"), dict) else None,
        )
        return {"status": "ok", "data": res_diag}

    if act == "prospector_build":
        from server.core import AgencyProspector
        prosp = AgencyProspector(project_root=PROJECT_ROOT, permission_manager=hub.permissions, memory_manager=hub.memory)
        res_pkg = asyncio.run(
            prosp.build_prospection_package(
                niche=str(payload.get("niche", "estetica automotiva")),
                city=str(payload.get("city", "Anápolis - GO")),
                client_name=str(payload.get("client_name", "")),
                public_url=str(payload.get("public_url", "")),
                provided_facts=payload.get("provided_facts") if isinstance(payload.get("provided_facts"), dict) else None,
                request_external_send=bool(payload.get("request_external_send", False)),
                recipient_contact=str(payload.get("recipient_contact", "")),
                channel=str(payload.get("channel", "whatsapp")),
            )
        )
        return {"status": "ok", "data": res_pkg}

    if act == "quality_gate_check":
        from server.core import ModularQualityGate
        qg = ModularQualityGate(project_root=PROJECT_ROOT)
        res_qg = qg.evaluate_module(
            file_path=str(payload.get("path", "")),
            source_code=payload.get("source_code"),
            allow_non_code_exception=bool(payload.get("allow_non_code_exception", True)),
            exception_reason=str(payload.get("exception_reason", "")),
            is_legacy_untouched=bool(payload.get("is_legacy_untouched", False)),
        )
        return {"status": "ok", "data": res_qg}

    if act == "gods_eye":
        from server.core import GodsEyeOsintEngine
        ge = GodsEyeOsintEngine(workspace_root=PROJECT_ROOT)
        res_ge = ge.execute_action(
            action=str(payload.get("action", "radar_lan_wifi")),
            query=str(payload.get("query", "")),
            target_host=str(payload.get("target_host", "127.0.0.1")),
            lat=float(payload.get("lat", -16.3285)),
            lon=float(payload.get("lon", -48.9534)),
            camera_name=str(payload.get("camera_name", "")),
            camera_url=str(payload.get("camera_url", "")),
        )
        return {"status": "ok", "data": res_ge}

    if act == "mobile_hub":
        from server.core import MobileBridgeHub
        mh = MobileBridgeHub(workspace_root=PROJECT_ROOT)
        res_mh = mh.execute_hub_action(
            action=str(payload.get("action", "status")),
            filename=str(payload.get("filename", "")),
            content_base64=str(payload.get("content_base64", "")),
            category=str(payload.get("category", "file")),
            text=str(payload.get("text", "")),
            direction=str(payload.get("direction", "mobile_to_pc")),
            requested_path=str(payload.get("requested_path", "")),
        )
        return {"status": "ok", "data": res_mh}

    if act == "orphan_modules":
        from server.core import OrphanModulesBridge
        ob = OrphanModulesBridge(workspace_root=PROJECT_ROOT)
        res_ob = ob.execute_action(
            action=str(payload.get("action", "status")),
            query=str(payload.get("query", "")),
            target_url=str(payload.get("target_url", "http://127.0.0.1:8080")),
        )
        return {"status": "ok", "data": res_ob}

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
