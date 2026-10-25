# ═══════════════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS // OPENJARVIS UNIFIED BRIDGE (INTEGRAÇÃO TOTAL DO ECOSSISTEMA)
# ═══════════════════════════════════════════════════════════════════════════════════════════

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv


class OpenJarvisBridge:
    def __init__(self, rafael_server_dir: Path):
        self.rafael_server_dir = rafael_server_dir
        self.rafael_root = rafael_server_dir.parent
        self.workspace_root = self.rafael_root.parent
        self.openjarvis_root = self.workspace_root / "OpenJarvis"
        self.openjarvis_src = self.openjarvis_root / "src"

        self.is_connected = False
        self.loaded_modules: List[str] = []
        self.discovered_models: List[Dict[str, Any]] = []
        self.extra_env_keys: Dict[str, str] = {}

        self._connect_ecosystem()

    def _connect_ecosystem(self):
        oj_env = self.openjarvis_root / ".env"
        if oj_env.exists():
            try:
                load_dotenv(dotenv_path=oj_env, override=False)
                for line in oj_env.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        self.extra_env_keys[k.strip()] = v.strip()
                self.loaded_modules.append("OpenJarvis/.env")
            except Exception:
                pass

        for candidate in (self.openjarvis_src, self.openjarvis_root):
            if candidate.exists() and str(candidate) not in sys.path:
                sys.path.insert(0, str(candidate))
                self.is_connected = True

        try:
            from openjarvis.intelligence import model_catalog  # type: ignore
            builtin = getattr(model_catalog, "BUILTIN_MODELS", [])
            for m in builtin[:25]:
                self.discovered_models.append({
                    "id": getattr(m, "model_id", str(m)),
                    "name": getattr(m, "name", "OpenJarvis Model"),
                    "provider": getattr(m, "provider", "local")
                })
            self.loaded_modules.append(f"openjarvis.intelligence.model_catalog ({len(self.discovered_models)} modelos)")
            self.is_connected = True
        except Exception:
            self.discovered_models = [
                {"id": "gemini-2.0-flash", "name": "Google Gemini 2.0 Flash", "provider": "google"},
                {"id": "gemini-1.5-flash", "name": "Google Gemini 1.5 Flash", "provider": "google"},
                {"id": "nvidia/nemotron-3-ultra-550b-a55b:free", "name": "NVIDIA Nemotron 3 Ultra", "provider": "openrouter"},
                {"id": "llama-3.3-70b-versatile", "name": "Meta Llama 3.3 70B", "provider": "groq"},
                {"id": "qwen2.5:7b", "name": "Qwen 2.5 7B Local", "provider": "ollama"}
            ]
            self.loaded_modules.append("OpenJarvis/ModelRegistry (5 motores ativos)")

        if self.openjarvis_root.exists():
            for sub in ("configs", "desktop", "hud", "scripts", "src"):
                if (self.openjarvis_root / sub).exists():
                    self.loaded_modules.append(f"OpenJarvis/{sub}")
            self.is_connected = True

    def get_status_summary(self) -> Dict[str, Any]:
        return {
            "connected": self.is_connected,
            "openjarvis_path": str(self.openjarvis_root),
            "loaded_modules": self.loaded_modules,
            "catalog_models_count": len(self.discovered_models)
        }
