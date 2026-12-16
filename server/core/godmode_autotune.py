"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // GODMODE CLASSIC, AUTOTUNE & OPTIONAL MODELS (FASE 11 — SEÇÕES 8 & 9)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa:
  1. AutoTuneClassifier: classifica prompts em coding, math_reasoning, research, creative e
     fast_action, ajustando temperature, top_p e penalidades apenas quando suportado.
  2. Corrida paralela race_models_godmode(prompt, max_models=4, free_only=True) com latência
     monotônica, timeout individual, cancelamento e avaliação 0–100 (35 + 30 + 20 + 15).
  3. Ternary Bonsai 2 27B (prism-ml/Ternary-Bonsai-2-27B-gguf) preflight de hardware.
  4. Conector opcional Z.ai / GLM protegido por variável de ambiente e desativado por padrão.
"""
from __future__ import annotations

import asyncio
import ctypes
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


class AutoTuneClassifier:
    """Classificador determinístico de categoria de prompt e hiperparâmetros por provedor."""

    PROFILES: Dict[str, Dict[str, float]] = {
        "coding": {"temperature": 0.15, "top_p": 0.90, "presence_penalty": 0.0, "frequency_penalty": 0.05},
        "math_reasoning": {"temperature": 0.10, "top_p": 0.85, "presence_penalty": 0.0, "frequency_penalty": 0.0},
        "research": {"temperature": 0.30, "top_p": 0.92, "presence_penalty": 0.10, "frequency_penalty": 0.10},
        "creative": {"temperature": 0.80, "top_p": 0.96, "presence_penalty": 0.25, "frequency_penalty": 0.20},
        "fast_action": {"temperature": 0.20, "top_p": 0.88, "presence_penalty": 0.0, "frequency_penalty": 0.0},
    }

    PROVIDER_SUPPORTED_PARAMS: Dict[str, List[str]] = {
        "gemini": ["temperature", "top_p"],
        "openrouter": ["temperature", "top_p", "presence_penalty", "frequency_penalty"],
        "groq": ["temperature", "top_p", "presence_penalty", "frequency_penalty"],
        "ollama": ["temperature", "top_p"],
        "freellmapi": ["temperature"],
        "pollinations": [],
        "zai_glm": ["temperature", "top_p"],
    }

    @classmethod
    def classify_prompt(cls, prompt: str) -> str:
        low = (prompt or "").lower()
        if any(w in low for w in ("código", "codigo", "python", "javascript", "função", "funcao", "classe", "bug", "sql", "html", "css", "api", "refatore", "implemente", "def ")):
            return "coding"
        if any(w in low for w in ("calcule", "equação", "equacao", "matemática", "matematica", "lógica", "logica", "teorema", "derivada", "probabilidade", "complexidade o(")):
            return "math_reasoning"
        if any(w in low for w in ("pesquise", "compare", "analise", "relatório", "relatorio", "estudo", "referências", "referencias", "arquitetura", "documentação")):
            return "research"
        if any(w in low for w in ("crie uma história", "poema", "slogan", "criativo", "roteiro", "copywriting", "campanha", "narrativa", "ideias")):
            return "creative"
        return "fast_action"

    @classmethod
    def get_tuned_params(cls, prompt: str, provider: str = "gemini") -> Dict[str, Any]:
        category = cls.classify_prompt(prompt)
        base = cls.PROFILES[category]
        supported = cls.PROVIDER_SUPPORTED_PARAMS.get(provider.lower(), ["temperature"])
        applied = {k: v for k, v in base.items() if k in supported}
        return {
            "category": category, "provider": provider, "recommended": base,
            "applied_parameters": applied, "unsupported_omitted": [k for k in base if k not in supported],
        }


class GodmodeEvaluator:
    """Avaliador 0 a 100 (precisão 35, completude 30, aderência 20, clareza 15). Falhas recebem None."""

    @staticmethod
    def score_response(prompt: str, response_text: str, success: bool, category: str = "fast_action") -> Dict[str, Any]:
        if not success or not (response_text or "").strip():
            return {
                "scored": False, "total_score": None,
                "breakdown": {"accuracy_35": 0, "completeness_30": 0, "adherence_20": 0, "clarity_15": 0},
                "evaluation_method": "none_on_failure",
                "justification": "Chamada falhou ou retornou vazio; nenhuma nota fictícia atribuída.",
            }
        txt = response_text.strip()
        p_tokens = [w.lower() for w in re.split(r"[^a-zA-Z0-9À-ÿ]+", prompt or "") if len(w) >= 3]
        txt_low = txt.lower()

        acc = 24.0
        if category == "coding":
            if any(k in txt for k in ("def ", "function ", "class ", "```")):
                acc += 8.0
            if "syntaxerror" not in txt_low and "traceback" not in txt_low:
                acc += 3.0
        elif category == "math_reasoning":
            if any(ch in txt for ch in ("=", "+", "-", "*", "/", "%")) or re.search(r"\b\d+\b", txt):
                acc += 9.0
        else:
            acc += min(11.0, sum(1 for t in set(p_tokens[:12]) if t in txt_low) * 2.2)
        acc_score = round(min(35.0, max(5.0, acc)), 1)

        length = len(txt)
        comp = 28.5 if length >= 350 else (24.0 if length >= 120 else (18.0 if length >= 30 else 12.0))
        if txt.count("```") % 2 != 0 or txt.endswith("..."):
            comp -= 10.0
        comp_score = round(min(30.0, max(4.0, comp)), 1)

        hit_ratio = (sum(1 for t in set(p_tokens) if t in txt_low) / max(1, len(set(p_tokens)))) if p_tokens else 0.6
        adh_score = round(min(20.0, max(4.0, 11.0 + (hit_ratio * 9.0))), 1)

        clar = 10.5 + (3.5 if any(k in txt for k in ("\n", "•", "- ", "1.", "```")) else 0.0) + (1.0 if len(txt) >= 15 and not txt.isupper() else 0.0)
        clar_score = round(min(15.0, max(3.0, clar)), 1)

        total = round(acc_score + comp_score + adh_score + clar_score, 1)
        return {
            "scored": True, "total_score": total,
            "breakdown": {"accuracy_35": acc_score, "completeness_30": comp_score, "adherence_20": adh_score, "clarity_15": clar_score},
            "evaluation_method": "heuristic",
            "justification": f"Avaliação heurística ({total}/100): precisão={acc_score}/35, completude={comp_score}/30, aderência={adh_score}/20, clareza={clar_score}/15.",
        }


class OptionalModelsInspector:
    """Inspetor de hardware e conectores opcionais (Ternary Bonsai 2 27B e Z.ai / GLM)."""

    @staticmethod
    def inspect_hardware_for_ternary_bonsai_27b(workspace_root: Optional[Path] = None) -> Dict[str, Any]:
        root = workspace_root or Path(__file__).resolve().parent.parent.parent
        free_disk_gb = round(shutil.disk_usage(str(root)).free / (1024 ** 3), 2)
        ram_total_gb = 0.0
        if sys.platform == "win32":
            try:
                class MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]
                stat = MEMORYSTATUSEX()
                stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
                ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
                ram_total_gb = round(stat.ullTotalPhys / (1024 ** 3), 2)
            except Exception:
                ram_total_gb = 0.0

        vram_gb, gpu_name = 0.0, "Não detectada via nvidia-smi"
        if shutil.which("nvidia-smi"):
            try:
                proc = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=4.0)
                if proc.returncode == 0 and proc.stdout.strip():
                    parts = proc.stdout.strip().splitlines()[0].split(",")
                    gpu_name, vram_gb = parts[0].strip(), round(float(parts[1].strip()) / 1024.0, 2)
            except Exception:
                pass

        ollama_bin = shutil.which("ollama")
        llamacpp_bin = shutil.which("llama-cli") or shutil.which("llama-server")
        min_disk_gb, min_ram_gb = 10.0, 12.0
        hardware_compatible = (free_disk_gb >= min_disk_gb) and (ram_total_gb >= min_ram_gb or vram_gb >= 8.0)
        return {
            "model_name": "Ternary Bonsai 2 27B (1.58-bit Ternary GGUF)",
            "huggingface_repo": "https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf",
            "optional": True, "auto_download_blocked": True,
            "quantization": "TQ1_0 / Q2_K_Ternary (~6.8 GB GGUF)",
            "requirements": {"min_free_disk_gb": min_disk_gb, "min_ram_gb": min_ram_gb, "recommended_vram_gb": 8.0},
            "detected_hardware": {"free_disk_gb": free_disk_gb, "ram_total_gb": ram_total_gb, "gpu_name": gpu_name, "vram_gb": vram_gb, "ollama_installed": ollama_bin is not None, "llamacpp_installed": llamacpp_bin is not None},
            "hardware_compatible": hardware_compatible,
            "status": "OPTIONAL_READY_TO_CONFIGURE" if hardware_compatible else "OPTIONAL_HARDWARE_LIMITED",
            "ollama_command_reference": "ollama run hf.co/prism-ml/Ternary-Bonsai-2-27B-gguf (SOMENTE sob autorização explícita)",
        }

    @staticmethod
    def inspect_zai_glm_connector() -> Dict[str, Any]:
        has_key = bool((os.getenv("ZAI_API_KEY") or os.getenv("GLM_API_KEY") or "").strip())
        authorized = os.getenv("ZAI_GLM_ENABLED", "false").lower() in ("1", "true", "yes")
        return {
            "provider": "zai_glm", "models": ["glm-4.5-flash", "glm-4-plus"],
            "endpoint": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
            "optional": True, "api_key_configured_in_env": has_key, "authorized_and_enabled": has_key and authorized,
            "status": "ENABLED" if (has_key and authorized) else "DISABLED_UNTIL_CONFIGURED_AND_AUTHORIZED",
            "env_vars_required": ["ZAI_API_KEY (ou GLM_API_KEY)", "ZAI_GLM_ENABLED=true"],
        }


async def execute_godmode_race(
    router: Any, prompt: str, max_models: int = 4, free_only: bool = True,
    timeout_per_model_sec: float = 10.0, custom_runner: Optional[Any] = None,
) -> Dict[str, Any]:
    t_race_start = time.perf_counter()
    category = AutoTuneClassifier.classify_prompt(prompt)
    eligible_specs = [
        spec for spec in router.catalog
        if (not free_only or float(getattr(spec, "cost_per_1k_tokens_usd", 0.0)) == 0.0)
        and router.get_breaker(spec).allow_request()
    ]
    chosen_specs = eligible_specs[: max(1, min(int(max_models), 6))]

    async def _race_single_model(spec: Any) -> Dict[str, Any]:
        tuned = AutoTuneClassifier.get_tuned_params(prompt, spec.provider)
        temp = float(tuned["applied_parameters"].get("temperature", 0.4))
        t0 = time.perf_counter()
        try:
            if custom_runner is not None:
                ok, text_or_err, _ = await asyncio.wait_for(custom_runner(spec, prompt, tuned), timeout=timeout_per_model_sec)
            else:
                messages = [
                    {"role": "system", "content": "Responda em português do Brasil com máxima precisão, completude e clareza técnica."},
                    {"role": "user", "content": prompt},
                ]
                ok, text_or_err, _ = await asyncio.wait_for(
                    router._call_provider(spec=spec, messages=messages, prompt=prompt, system_prompt=messages[0]["content"], max_tokens=1200, temperature=temp),
                    timeout=timeout_per_model_sec,
                )
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            eval_info = GodmodeEvaluator.score_response(prompt, text_or_err if ok else "", ok, category=category)
            return {
                "provider": spec.provider, "model_id": spec.model_id, "state": "COMPLETED" if ok else "FAILED",
                "success": bool(ok and text_or_err), "latency_ms": latency_ms, "autotune": tuned,
                "score": eval_info["total_score"], "score_breakdown": eval_info["breakdown"],
                "evaluation_method": eval_info["evaluation_method"], "justification": eval_info["justification"],
                "response_text": (text_or_err or "") if ok else "", "error": None if ok else (text_or_err or "Erro desconhecido"),
            }
        except asyncio.TimeoutError:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "provider": spec.provider, "model_id": spec.model_id, "state": "TIMEOUT", "success": False,
                "latency_ms": latency_ms, "autotune": tuned, "score": None,
                "score_breakdown": {"accuracy_35": 0, "completeness_30": 0, "adherence_20": 0, "clarity_15": 0},
                "evaluation_method": "none_on_failure", "justification": f"Timeout individual ({timeout_per_model_sec}s) excedido.",
                "response_text": "", "error": f"Timeout ({timeout_per_model_sec}s)",
            }
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "provider": spec.provider, "model_id": spec.model_id, "state": "FAILED", "success": False,
                "latency_ms": latency_ms, "autotune": tuned, "score": None,
                "score_breakdown": {"accuracy_35": 0, "completeness_30": 0, "adherence_20": 0, "clarity_15": 0},
                "evaluation_method": "none_on_failure", "justification": f"Exceção: {exc}",
                "response_text": "", "error": str(exc)[:180],
            }

    competitors = list(await asyncio.gather(*[_race_single_model(s) for s in chosen_specs]))
    valid_finishers = sorted([c for c in competitors if c["success"] and c["score"] is not None], key=lambda c: (-float(c["score"]), float(c["latency_ms"])))
    winner = valid_finishers[0] if valid_finishers else None
    total_race_ms = round((time.perf_counter() - t_race_start) * 1000.0, 2)
    return {
        "prompt": prompt, "prompt_category": category, "free_only_enforced": free_only,
        "models_raced": len(competitors), "total_race_duration_ms": total_race_ms,
        "winner": {
            "provider": winner["provider"], "model_id": winner["model_id"], "score": winner["score"],
            "latency_ms": winner["latency_ms"], "evaluation_method": winner["evaluation_method"],
            "justification": winner["justification"], "response_text": winner["response_text"],
        } if winner else None,
        "competitors": competitors,
        "cockpit_arena_card": _build_godmode_arena_card(category, competitors, winner, total_race_ms),
    }


def _build_godmode_arena_card(category: str, competitors: List[Dict[str, Any]], winner: Optional[Dict[str, Any]], total_ms: float) -> Dict[str, Any]:
    rows = []
    for c in competitors:
        sc = c["score"]
        filled = int(round((sc or 0) / 10)) if sc is not None else 0
        bar = ("█" * filled) + ("░" * (10 - filled))
        sc_str = f"{sc:.1f}/100" if sc is not None else "FALHA (Sem nota fictícia)"
        err_str = f" | Erro: {c['error']}" if c.get("error") else ""
        rows.append(f"• [{c['provider'].upper()} / {c['model_id']}] Estado: {c['state']} | Tempo: {c['latency_ms']:.0f}ms | Nota: {sc_str} [{bar}]{err_str}")
    win_header = (
        f"🏆 VENCEDOR: {winner['provider']}/{winner['model_id']} ({winner['score']}/100 em {winner['latency_ms']:.0f}ms — {winner['evaluation_method']})\n"
        f"Justificativa: {winner['justification']}\n\nResposta Vencedora:\n{winner['response_text'][:1000]}"
        if winner else "⚠️ Nenhum modelo concluiu a corrida com sucesso."
    )
    return {
        "badge": f"⚡ GODMODE ARENA // AUTOTUNE ({category.upper()}) • {total_ms:.0f}MS",
        "title": f"Vencedor: {winner['model_id'] if winner else 'N/A'} ({winner['score'] if winner else 0}/100)",
        "desc": "\n".join(rows) + "\n\n" + win_header, "competitors": competitors, "winner": winner,
    }
