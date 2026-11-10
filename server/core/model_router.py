"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // MODEL ROUTER & CIRCUIT BREAKER (FASE 2 — SEÇÃO 8 DO PDF)
═══════════════════════════════════════════════════════════════════════════════════════════
Roteador inteligente multi-provedor com:
  - Suporte unificado a Google Gemini, OpenRouter, Groq, FreeLLMAPI Local, Ollama e Pollinations.
  - Seleção dinâmica por capacidade (fast, reasoning, coding, vision, general), latência e custo.
  - Circuit Breaker real de 3 estados (CLOSED -> OPEN -> HALF_OPEN) com recuperação automática.
  - Retry com backoff exponencial, controle estrito de timeout e preservação do estado da tarefa.
  - Telemetria completa de custo estimado, latência, tokens, falhas e qualidade por modelo.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import time
import urllib.parse
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import httpx
except ImportError:
    httpx = None

try:
    from dotenv import load_dotenv
    _CORE_DIR = Path(__file__).resolve().parent
    load_dotenv(_CORE_DIR.parent.parent / ".env", override=False)
    load_dotenv(_CORE_DIR.parent / ".env", override=False)
except Exception:
    pass

logger = logging.getLogger("JARVIS_MODEL_ROUTER")


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


@dataclass
class ModelSpec:
    provider: str
    model_id: str
    capabilities: List[str] = field(default_factory=lambda: ["general", "fast"])
    context_window: int = 32768
    supports_tools: bool = True
    cost_per_1k_tokens_usd: float = 0.0
    default_timeout_sec: float = 12.0
    priority: int = 10


@dataclass
class CircuitBreakerRecord:
    state: CircuitState = CircuitState.CLOSED
    consecutive_failures: int = 0
    failure_threshold: int = 3
    cooldown_sec: float = 45.0
    opened_at: float = 0.0
    last_error: str = ""
    total_calls: int = 0
    total_successes: int = 0
    total_failures: int = 0
    total_latency_ms: float = 0.0
    estimated_tokens_in: int = 0
    estimated_tokens_out: int = 0
    estimated_cost_usd: float = 0.0

    def allow_request(self, now: Optional[float] = None) -> bool:
        now_ts = now if now is not None else time.time()
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if (now_ts - self.opened_at) >= self.cooldown_sec:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        # HALF_OPEN allows a probe request
        return True

    def record_success(self, latency_ms: float, tokens_in: int, tokens_out: int, cost_per_1k: float) -> None:
        self.total_calls += 1
        self.total_successes += 1
        self.consecutive_failures = 0
        self.state = CircuitState.CLOSED
        self.total_latency_ms += latency_ms
        self.estimated_tokens_in += tokens_in
        self.estimated_tokens_out += tokens_out
        self.estimated_cost_usd += ((tokens_in + tokens_out) / 1000.0) * cost_per_1k

    def record_failure(self, error_msg: str, is_auth_error: bool = False, now: Optional[float] = None) -> None:
        now_ts = now if now is not None else time.time()
        self.total_calls += 1
        self.total_failures += 1
        self.consecutive_failures += 1
        self.last_error = error_msg[:240]
        if is_auth_error:
            self.state = CircuitState.OPEN
            self.opened_at = now_ts
            self.cooldown_sec = 300.0  # 5 min cooldown on 401/403, then half-open probe
        elif self.state == CircuitState.HALF_OPEN or self.consecutive_failures >= self.failure_threshold:
            self.state = CircuitState.OPEN
            self.opened_at = now_ts

    @property
    def avg_latency_ms(self) -> float:
        if self.total_successes == 0:
            return 0.0
        return round(self.total_latency_ms / self.total_successes, 2)


@dataclass
class RouteResponse:
    success: bool
    text: str
    provider: str
    model_id: str
    latency_ms: float
    attempts: List[Dict[str, Any]] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    error: Optional[str] = None
    task_id: Optional[str] = None


class ModelRouter:
    """
    Roteador centralizado de provedores de LLM com seleção por capacidade,
    fallback resiliente, circuit breaker por modelo/provedor e métricas auditáveis.
    """

    DEFAULT_CATALOG: List[ModelSpec] = [
        ModelSpec(
            provider="gemini",
            model_id="gemini-3.5-flash-lite",
            capabilities=["general", "fast", "reasoning", "coding", "vision"],
            context_window=1000000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=12.0,
            priority=1,
        ),
        ModelSpec(
            provider="gemini",
            model_id="gemini-flash-lite-latest",
            capabilities=["general", "fast", "coding"],
            context_window=1000000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=12.0,
            priority=2,
        ),
        ModelSpec(
            provider="gemini",
            model_id="gemma-4-26b-a4b-it",
            capabilities=["general", "reasoning", "coding"],
            context_window=128000,
            supports_tools=False,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=14.0,
            priority=3,
        ),
        ModelSpec(
            provider="openrouter",
            model_id="openrouter/free",
            capabilities=["general", "fast", "reasoning", "coding"],
            context_window=64000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=12.0,
            priority=4,
        ),
        ModelSpec(
            provider="openrouter",
            model_id="nvidia/nemotron-3.5-lightning:free",
            capabilities=["general", "fast", "coding"],
            context_window=64000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=12.0,
            priority=5,
        ),
        ModelSpec(
            provider="openrouter",
            model_id="google/gemma-4-31b-it:free",
            capabilities=["general", "reasoning", "coding"],
            context_window=128000,
            supports_tools=False,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=12.0,
            priority=6,
        ),
        ModelSpec(
            provider="groq",
            model_id="llama-3.3-70b-versatile",
            capabilities=["general", "fast", "reasoning", "coding"],
            context_window=128000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=6.0,
            priority=7,
        ),
        ModelSpec(
            provider="freellmapi",
            model_id="auto",
            capabilities=["general", "fast"],
            context_window=32768,
            supports_tools=False,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=3.0,
            priority=8,
        ),
        ModelSpec(
            provider="ollama",
            model_id=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            capabilities=["general", "coding", "offline"],
            context_window=32768,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=8.0,
            priority=9,
        ),
        ModelSpec(
            provider="pollinations",
            model_id="openai-fast",
            capabilities=["general", "fast", "coding"],
            context_window=16384,
            supports_tools=False,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=12.0,
            priority=10,
        ),
    ]

    REFUSAL_PATTERNS = (
        "desculpe, mas não posso",
        "desculpe, não posso",
        "não posso ajudar com isso",
        "não posso atender a esses pedidos",
        "como assistente virtual",
    )

    def __init__(self, catalog: Optional[List[ModelSpec]] = None):
        self.catalog: List[ModelSpec] = list(catalog or self.DEFAULT_CATALOG)
        self.breakers: Dict[str, CircuitBreakerRecord] = {
            f"{m.provider}:{m.model_id}": CircuitBreakerRecord() for m in self.catalog
        }

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        return max(1, len(text or "") // 4)

    def get_breaker(self, spec: ModelSpec) -> CircuitBreakerRecord:
        key = f"{spec.provider}:{spec.model_id}"
        if key not in self.breakers:
            self.breakers[key] = CircuitBreakerRecord()
        return self.breakers[key]

    def select_candidates(
        self,
        capability: str = "general",
        min_context: int = 0,
        require_tools: bool = False,
        preferred_provider: Optional[str] = None,
    ) -> List[ModelSpec]:
        now = time.time()
        eligible: List[ModelSpec] = []
        for spec in self.catalog:
            breaker = self.get_breaker(spec)
            if not breaker.allow_request(now):
                continue
            if min_context > spec.context_window:
                continue
            if require_tools and not spec.supports_tools:
                continue
            eligible.append(spec)

        def _sort_key(s: ModelSpec) -> Tuple[int, int, float]:
            pref_rank = 0 if (preferred_provider and s.provider == preferred_provider) else 1
            cap_rank = 0 if capability in s.capabilities else 1
            b = self.get_breaker(s)
            latency_penalty = b.avg_latency_ms if b.total_successes > 0 else (s.priority * 100.0)
            return (pref_rank, cap_rank, s.priority + (latency_penalty / 10000.0))

        eligible.sort(key=_sort_key)
        return eligible

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        context: str = "",
        history: Optional[List[Dict[str, str]]] = None,
        capability: str = "general",
        max_tokens: int = 2048,
        temperature: float = 0.6,
        preferred_provider: Optional[str] = None,
        max_retries_per_model: int = 1,
        task_id: Optional[str] = None,
    ) -> RouteResponse:
        candidates = self.select_candidates(capability=capability, preferred_provider=preferred_provider)
        attempts_log: List[Dict[str, Any]] = []
        full_sys = system_prompt.strip()
        if context.strip():
            full_sys = f"{full_sys}\n\n[CONTEXTO RELEVANTE RECUPERADO]:\n{context.strip()}".strip()

        messages: List[Dict[str, str]] = []
        if full_sys:
            messages.append({"role": "system", "content": full_sys})
        if history:
            for h in history[-8:]:
                role = h.get("role", "user")
                if role not in ("user", "assistant", "system"):
                    role = "user"
                messages.append({"role": role, "content": str(h.get("content", ""))})
        messages.append({"role": "user", "content": prompt})

        tokens_in = self._estimate_tokens(json.dumps(messages, ensure_ascii=False))

        for spec in candidates:
            breaker = self.get_breaker(spec)
            for retry_idx in range(max_retries_per_model):
                t0 = time.perf_counter()
                try:
                    ok, text_or_err, is_auth_err = await self._call_provider(
                        spec=spec,
                        messages=messages,
                        prompt=prompt,
                        system_prompt=full_sys,
                        max_tokens=max_tokens,
                        temperature=temperature,
                    )
                    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    if ok and text_or_err:
                        low_txt = text_or_err.lower()
                        if any(rp in low_txt for rp in self.REFUSAL_PATTERNS):
                            breaker.record_failure("Refusal response filtered", is_auth_error=False)
                            attempts_log.append(
                                {
                                    "provider": spec.provider,
                                    "model": spec.model_id,
                                    "status": "filtered_refusal",
                                    "latency_ms": latency_ms,
                                }
                            )
                            break

                        tokens_out = self._estimate_tokens(text_or_err)
                        breaker.record_success(
                            latency_ms=latency_ms,
                            tokens_in=tokens_in,
                            tokens_out=tokens_out,
                            cost_per_1k=spec.cost_per_1k_tokens_usd,
                        )
                        attempts_log.append(
                            {
                                "provider": spec.provider,
                                "model": spec.model_id,
                                "status": "success",
                                "latency_ms": latency_ms,
                            }
                        )
                        return RouteResponse(
                            success=True,
                            text=text_or_err,
                            provider=spec.provider,
                            model_id=spec.model_id,
                            latency_ms=latency_ms,
                            attempts=attempts_log,
                            tokens_in=tokens_in,
                            tokens_out=tokens_out,
                            task_id=task_id,
                        )
                    else:
                        breaker.record_failure(text_or_err or "Empty response", is_auth_error=is_auth_err)
                        attempts_log.append(
                            {
                                "provider": spec.provider,
                                "model": spec.model_id,
                                "status": "error",
                                "error": text_or_err,
                                "latency_ms": latency_ms,
                            }
                        )
                        if is_auth_err:
                            break
                except Exception as exc:
                    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    breaker.record_failure(str(exc), is_auth_error=False)
                    attempts_log.append(
                        {
                            "provider": spec.provider,
                            "model": spec.model_id,
                            "status": "exception",
                            "error": str(exc)[:180],
                            "latency_ms": latency_ms,
                        }
                    )
                if retry_idx + 1 < max_retries_per_model:
                    await asyncio.sleep(0.35 * (2 ** retry_idx))

        return RouteResponse(
            success=False,
            text="",
            provider="none",
            model_id="none",
            latency_ms=0.0,
            attempts=attempts_log,
            tokens_in=tokens_in,
            tokens_out=0,
            error="Todos os provedores de LLM candidatos falharam ou estão em circuit breaker aberto.",
            task_id=task_id,
        )

    async def _call_provider(
        self,
        spec: ModelSpec,
        messages: List[Dict[str, str]],
        prompt: str,
        system_prompt: str,
        max_tokens: int,
        temperature: float,
    ) -> Tuple[bool, str, bool]:
        if httpx is None:
            return False, "httpx não instalado", False

        if spec.provider == "gemini":
            gem_key = os.getenv("GEMINI_API_KEY", "").strip()
            if not gem_key:
                return False, "GEMINI_API_KEY ausente no .env", True
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{spec.model_id}:generateContent"
            combined_text = "\n\n".join([f"[{m['role'].upper()}]: {m['content']}" for m in messages])
            payload = {
                "contents": [{"role": "user", "parts": [{"text": combined_text}]}],
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
            }
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post(
                    url,
                    headers={"Content-Type": "application/json", "x-goog-api-key": gem_key},
                    json=payload,
                )
                if res.status_code == 200:
                    data = res.json()
                    cands = data.get("candidates", [])
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        if parts and parts[0].get("text"):
                            return True, parts[0]["text"].strip(), False
                    return False, "Resposta Gemini sem texto", False
                if res.status_code in (401, 403):
                    return False, f"Gemini HTTP {res.status_code} (Auth)", True
                return False, f"Gemini HTTP {res.status_code}", False

        if spec.provider == "openrouter":
            or_key = (os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENROUTER_BACKUP_KEY") or "").strip()
            if not or_key:
                return False, "OPENROUTER_API_KEY ausente no .env", True
            headers = {
                "Authorization": f"Bearer {or_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:8080",
                "X-Title": "JARVIS Core",
            }
            payload = {
                "model": spec.model_id,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload)
                if res.status_code == 200:
                    choices = res.json().get("choices", [])
                    if choices:
                        txt = (choices[0].get("message", {}).get("content") or "").strip()
                        if txt:
                            return True, txt, False
                if res.status_code in (401, 402, 403):
                    return False, f"OpenRouter HTTP {res.status_code} (Auth/Quota)", True
                return False, f"OpenRouter HTTP {res.status_code}", False

        if spec.provider == "groq":
            gr_key = os.getenv("GROQ_API_KEY", "").strip()
            if not gr_key:
                return False, "GROQ_API_KEY ausente no .env", True
            headers = {"Authorization": f"Bearer {gr_key}", "Content-Type": "application/json"}
            payload = {
                "model": spec.model_id,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
                if res.status_code == 200:
                    choices = res.json().get("choices", [])
                    if choices:
                        txt = (choices[0].get("message", {}).get("content") or "").strip()
                        if txt:
                            return True, txt, False
                if res.status_code in (401, 403):
                    return False, f"Groq HTTP {res.status_code} (Invalid Key)", True
                return False, f"Groq HTTP {res.status_code}", False

        if spec.provider == "freellmapi":
            url = os.getenv("FREELLMAPI_URL", "http://127.0.0.1:31415/v1").rstrip("/") + "/chat/completions"
            headers = {"Content-Type": "application/json"}
            fl_key = os.getenv("FREELLMAPI_KEY", "").strip()
            if fl_key:
                headers["Authorization"] = f"Bearer {fl_key}"
            payload = {
                "model": spec.model_id,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code == 200:
                    choices = res.json().get("choices", [])
                    if choices:
                        txt = (choices[0].get("message", {}).get("content") or "").strip()
                        if txt:
                            return True, txt, False
                return False, f"FreeLLMAPI HTTP {res.status_code}", False

        if spec.provider == "ollama":
            host = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
            url = f"{host}/api/chat"
            payload = {"model": spec.model_id, "messages": messages, "stream": False}
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post(url, json=payload)
                if res.status_code == 200:
                    txt = (res.json().get("message", {}).get("content") or "").strip()
                    if txt:
                        return True, txt, False
                return False, f"Ollama HTTP {res.status_code}", False

        if spec.provider == "pollinations":
            headers = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
            payload = {
                "model": spec.model_id,
                "messages": messages,
                "seed": random.randint(100, 999999),
            }
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec, follow_redirects=True) as client:
                res = await client.post("https://text.pollinations.ai/openai", headers=headers, json=payload)
                if res.status_code == 200:
                    raw = res.text.strip()
                    if raw.startswith("{"):
                        try:
                            parsed = json.loads(raw)
                            raw = (parsed.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
                        except Exception:
                            pass
                    if raw and "<!doctype" not in raw.lower():
                        return True, raw, False
                return False, f"Pollinations HTTP {res.status_code}", False

        return False, f"Provedor desconhecido: {spec.provider}", False

    def get_telemetry_summary(self) -> Dict[str, Any]:
        models_stats: Dict[str, Any] = {}
        total_calls = 0
        total_successes = 0
        total_failures = 0
        total_cost = 0.0

        for key, b in self.breakers.items():
            total_calls += b.total_calls
            total_successes += b.total_successes
            total_failures += b.total_failures
            total_cost += b.estimated_cost_usd
            models_stats[key] = {
                "state": b.state.value,
                "calls": b.total_calls,
                "successes": b.total_successes,
                "failures": b.total_failures,
                "consecutive_failures": b.consecutive_failures,
                "avg_latency_ms": b.avg_latency_ms,
                "tokens_in": b.estimated_tokens_in,
                "tokens_out": b.estimated_tokens_out,
                "estimated_cost_usd": round(b.estimated_cost_usd, 6),
                "last_error": b.last_error,
            }

        return {
            "total_calls": total_calls,
            "total_successes": total_successes,
            "total_failures": total_failures,
            "total_estimated_cost_usd": round(total_cost, 6),
            "models": models_stats,
        }

    def get_health_snapshot(self) -> Dict[str, Any]:
        return self.get_telemetry_summary()
