"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // MODEL ROUTER, QUOTA CONTROL, SECRET REDACTION & OLLAMA FALLBACK
═══════════════════════════════════════════════════════════════════════════════════════════
Roteador multi-provedor com:
  1. Sanitização centralizada de segredos (`sanitize_secrets` / `sanitize_payload`):
     Redata automaticamente chaves (`gsk_...`, `AIza...`, `sk-or-...`, tokens Bearer e valores
     carregados do `.env`) em logs, tracebacks, exceções, telemetria e payloads JSON.
  2. Controle de cotas gratuitas (Groq + Gemini):
     - Semáforo de concorrência por provedor (evita rajadas simultâneas de 6 agentes).
     - Espaçamento mínimo com jitter curto entre chamadas consecutivas ao mesmo provedor.
     - Circuit-breaker e cooldown reais:
         * HTTP 401/403 -> marca credencial/provedor como indisponível na sessão atual e
           rotaciona imediatamente para o próximo provedor saudável.
         * HTTP 429/503 -> respeita header `Retry-After` (quando presente), executa backoff
           exponencial curto controlado (1 tentativa) e, se persistir, aplica cooldown
           temporário (60–180s) apenas naquele modelo/provedor e rotaciona.
  3. Separação rígida de Tiers (`coding_heavy`, `planning`, `fast_routing`):
     - `coding_heavy` e `planning`: PROIBIDO qualquer variante `flash-lite` (descoberta,
       pré-chamada, fallback, retry e modelo resolvido). Sem downgrade silencioso.
     - `fast_routing`: único tier autorizado a usar `flash-lite`.
  4. Integração real com Ollama local (`OLLAMA_BASE_URL`, `OLLAMA_CODING_MODEL`,
     `OLLAMA_FAST_MODEL`): descoberta real via `GET {OLLAMA_BASE_URL}/api/tags` (timeout 1.5s),
     listando apenas modelos efetivamente baixados na máquina, ou reportando honestamente
     `ollama_status: "UNAVAILABLE"` com comando `ollama pull qwen2.5-coder:7b`.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import re
import time
import urllib.request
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
    load_dotenv(_CORE_DIR.parent / ".env", override=False)
    load_dotenv(_CORE_DIR.parent.parent / ".env", override=False)
except Exception:
    pass

logger = logging.getLogger("JARVIS_MODEL_ROUTER")


class RoutingTier(str, Enum):
    CODING_HEAVY = "coding_heavy"
    PLANNING = "planning"
    FAST_ROUTING = "fast_routing"


class FlashLitePolicyViolationError(RuntimeError):
    """Exceção centralizada disparada quando um modelo flash-lite é bloqueado em tier proibido."""


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


# Padrões de credenciais que JAMAIS podem vazar em logs, exceções ou payloads JSON
_SECRET_REGEX_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"gsk_[0-9A-Za-z\-_]{10,}"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"AIza[0-9A-Za-z\-_]{20,}"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"sk-or-v1-[0-9a-fA-F]{16,}"), "[REDACTED_OPENROUTER_KEY]"),
    (re.compile(r"sk-or-[0-9A-Za-z\-_]{12,}"), "[REDACTED_OPENROUTER_KEY]"),
    (re.compile(r"sk-[0-9A-Za-z\-_]{20,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"(?i)(Bearer\s+)[0-9A-Za-z\-_\.]{16,}"), r"\1[REDACTED_TOKEN]"),
    (re.compile(r"(?i)(x-goog-api-key\s*[:=]\s*['\"]?)[^\s'\",}]+"), r"\1[REDACTED_GEMINI_KEY]"),
    (re.compile(r"(?i)(api[_-]?key\s*[:=]\s*['\"]?)[^\s'\",}]+"), r"\1[REDACTED_KEY]"),
)

_SENSITIVE_ENV_KEYWORDS = ("KEY", "TOKEN", "SECRET", "PASS", "PIN")


def _collect_env_secret_values() -> List[str]:
    """Coleta valores sensíveis carregados no ambiente para redação defensiva (nunca os expõe)."""
    vals: List[str] = []
    for k, v in os.environ.items():
        if any(tag in k.upper() for tag in _SENSITIVE_ENV_KEYWORDS):
            sv = (v or "").strip().strip('"').strip("'")
            if len(sv) >= 10:
                vals.append(sv)
    vals.sort(key=len, reverse=True)
    return vals


def sanitize_secrets(text: Any) -> str:
    """Redata qualquer padrão de chave/token ou valor carregado do .env em strings, tracebacks e exceções."""
    s = str(text if text is not None else "")
    if not s:
        return ""
    for rgx, repl in _SECRET_REGEX_PATTERNS:
        s = rgx.sub(repl, s)
    for secret_val in _collect_env_secret_values():
        if secret_val in s:
            s = s.replace(secret_val, "[REDACTED_ENV_SECRET]")
    return s


def sanitize_payload(obj: Any) -> Any:
    """Sanitiza recursivamente dicts, listas e strings antes de logar ou serializar JSON."""
    if isinstance(obj, str):
        return sanitize_secrets(obj)
    if isinstance(obj, dict):
        return {str(k): sanitize_payload(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_payload(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(sanitize_payload(v) for v in obj)
    return obj


@dataclass
class ModelSpec:
    provider: str
    model_id: str
    capabilities: List[str] = field(default_factory=lambda: ["general", "fast"])
    context_window: int = 32768
    supports_tools: bool = True
    cost_per_1k_tokens_usd: float = 0.0
    default_timeout_sec: float = 20.0
    priority: int = 10
    tiers: List[str] = field(default_factory=lambda: ["fast_routing"])


@dataclass
class CircuitBreakerRecord:
    state: CircuitState = CircuitState.CLOSED
    consecutive_failures: int = 0
    failure_threshold: int = 2
    cooldown_sec: float = 90.0
    opened_at: float = 0.0
    last_error: str = ""
    total_calls: int = 0
    total_successes: int = 0
    total_failures: int = 0
    cooldown_events: int = 0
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

    def record_failure(
        self,
        error_msg: str,
        is_auth_error: bool = False,
        now: Optional[float] = None,
        cooldown_override_sec: Optional[float] = None,
        force_open: bool = False,
    ) -> None:
        now_ts = now if now is not None else time.time()
        self.total_calls += 1
        self.total_failures += 1
        self.consecutive_failures += 1
        self.last_error = sanitize_secrets(error_msg)[:240]
        if is_auth_error:
            self.state = CircuitState.OPEN
            self.opened_at = now_ts
            self.cooldown_sec = 3600.0  # Indisponível na sessão atual
            self.cooldown_events += 1
        elif force_open or cooldown_override_sec is not None:
            self.state = CircuitState.OPEN
            self.opened_at = now_ts
            self.cooldown_sec = float(max(60.0, min(180.0, cooldown_override_sec or 90.0)))
            self.cooldown_events += 1
        elif self.state == CircuitState.HALF_OPEN or self.consecutive_failures >= self.failure_threshold:
            self.state = CircuitState.OPEN
            self.opened_at = now_ts
            self.cooldown_sec = float(max(60.0, min(180.0, self.cooldown_sec)))
            self.cooldown_events += 1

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
    requested_tier: str = "fast_routing"
    resolved_model_id: str = ""
    fallbacks_triggered: List[str] = field(default_factory=list)
    agent_id: Optional[str] = None
    task_name: Optional[str] = None


class ModelRouter:
    """
    Roteador centralizado de provedores de LLM com:
      - Redação automática de credenciais em todos os logs/erros/payloads;
      - Rate limiting (semáforo + espaçamento/jitter) por provedor gratuito;
      - Circuit-breaker real em HTTP 401/403 (sessão) e 429/503 (Retry-After + cooldown 60-180s);
      - Cadeia transparente `coding_heavy`: Groq <-> Gemini -> Ollama local (zero flash-lite);
      - Descoberta real do daemon Ollama local via `GET {OLLAMA_BASE_URL}/api/tags`.
    """

    FLASH_LITE_PATTERN = re.compile(r"flash[\-_]?lite", re.IGNORECASE)

    # Limites disciplinares por provedor gratuito (concorrência + intervalo mínimo em segundos)
    PROVIDER_RATE_LIMITS: Dict[str, Dict[str, float]] = {
        "groq": {"max_concurrency": 2, "min_interval_sec": 0.65, "jitter_max_sec": 0.18},
        "gemini": {"max_concurrency": 2, "min_interval_sec": 1.15, "jitter_max_sec": 0.25},
        "openrouter": {"max_concurrency": 2, "min_interval_sec": 1.00, "jitter_max_sec": 0.25},
        "ollama": {"max_concurrency": 1, "min_interval_sec": 0.10, "jitter_max_sec": 0.05},
        "openai": {"max_concurrency": 4, "min_interval_sec": 0.10, "jitter_max_sec": 0.05},
        "anthropic": {"max_concurrency": 4, "min_interval_sec": 0.10, "jitter_max_sec": 0.05},
        "deepseek": {"max_concurrency": 3, "min_interval_sec": 0.20, "jitter_max_sec": 0.05},
    }

    DEFAULT_CATALOG: List[ModelSpec] = [
        # --- TIER CODING_HEAVY & PLANNING: GROQ <-> GEMINI -> OLLAMA (PROIBIDO FLASH-LITE) ---
        ModelSpec(
            provider="gemini",
            model_id="gemini-3-flash-preview",
            capabilities=["general", "fast", "reasoning", "coding", "coding_heavy", "planning", "vision"],
            context_window=1000000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=45.0,
            priority=1,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="groq",
            model_id="qwen/qwen3.8-27b",
            capabilities=["general", "fast", "reasoning", "coding", "coding_heavy", "planning"],
            context_window=131072,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=40.0,
            priority=2,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="groq",
            model_id="openai/gpt-oss-120b",
            capabilities=["general", "reasoning", "coding", "coding_heavy", "planning"],
            context_window=131072,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=40.0,
            priority=3,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="gemini",
            model_id="gemma-4-26b-a4b-it",
            capabilities=["general", "fast", "reasoning", "coding", "coding_heavy", "planning"],
            context_window=131072,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=45.0,
            priority=4,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="groq",
            model_id="openai/gpt-oss-20b",
            capabilities=["general", "fast", "coding", "coding_heavy", "planning"],
            context_window=131072,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=30.0,
            priority=5,
            tiers=["coding_heavy", "planning", "fast_routing"],
        ),
        ModelSpec(
            provider="gemini",
            model_id="gemini-2.5-flash",
            capabilities=["general", "reasoning", "coding", "coding_heavy", "planning", "vision"],
            context_window=1000000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=40.0,
            priority=6,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="gemini",
            model_id="gemini-3.5-flash",
            capabilities=["general", "reasoning", "coding", "coding_heavy", "planning", "vision"],
            context_window=1000000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=35.0,
            priority=7,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="gemini",
            model_id="gemini-4-hydrogen",
            capabilities=["general", "reasoning", "coding", "coding_heavy", "planning"],
            context_window=1000000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=40.0,
            priority=8,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="openrouter",
            model_id="nvidia/nemotron-3.5-lightning:free",
            capabilities=["general", "fast", "reasoning", "coding", "coding_heavy", "planning"],
            context_window=131072,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=40.0,
            priority=11,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="openrouter",
            model_id="nvidia/nemotron-3.5-super-vl:free",
            capabilities=["general", "reasoning", "coding", "coding_heavy", "planning", "vision"],
            context_window=131072,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=45.0,
            priority=12,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="openrouter",
            model_id="openrouter/free",
            capabilities=["general", "fast", "reasoning", "coding", "coding_heavy", "planning"],
            context_window=64000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=35.0,
            priority=13,
            tiers=["coding_heavy", "planning", "fast_routing"],
        ),
        # --- TIER FAST_ROUTING (PRESERVA COTA DOS MODELOS FORTES) ---
        ModelSpec(
            provider="groq",
            model_id="allam-2-7b",
            capabilities=["general", "fast", "fast_routing"],
            context_window=32768,
            supports_tools=False,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=12.0,
            priority=18,
            tiers=["fast_routing"],
        ),
        ModelSpec(
            provider="gemini",
            model_id="gemini-flash-lite-latest",
            capabilities=["general", "fast", "fast_routing"],
            context_window=1000000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=14.0,
            priority=20,
            tiers=["fast_routing"],
        ),
        ModelSpec(
            provider="gemini",
            model_id="gemini-2.5-flash-lite",
            capabilities=["general", "fast", "fast_routing"],
            context_window=1000000,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=14.0,
            priority=21,
            tiers=["fast_routing"],
        ),
        # --- FALLBACK LOCAL OFFLINE: OLLAMA ---
        ModelSpec(
            provider="ollama",
            model_id=os.getenv("OLLAMA_CODING_MODEL", "qwen2.5-coder:7b"),
            capabilities=["general", "coding", "coding_heavy", "planning", "offline"],
            context_window=32768,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=120.0,
            priority=30,
            tiers=["coding_heavy", "planning"],
        ),
        ModelSpec(
            provider="ollama",
            model_id=os.getenv("OLLAMA_FAST_MODEL", "llama3.1:8b"),
            capabilities=["general", "fast", "fast_routing", "offline"],
            context_window=32768,
            supports_tools=True,
            cost_per_1k_tokens_usd=0.0,
            default_timeout_sec=60.0,
            priority=31,
            tiers=["fast_routing"],
        ),
    ]

    REFUSAL_PATTERNS = (
        "desculpe, mas não posso",
        "desculpe, não posso",
        "não posso ajudar com isso",
        "não posso atender a esses pedidos",
        "como assistente virtual",
    )

    def __init__(self, catalog: Optional[List[ModelSpec]] = None, probe_ollama: bool = True):
        self._custom_catalog = catalog is not None
        self.ollama_discovery: Dict[str, Any] = (
            self.probe_ollama_local(timeout_sec=1.5)
            if (probe_ollama and catalog is None)
            else {"ollama_status": "UNCHECKED", "installed_models": []}
        )
        self.catalog: List[ModelSpec] = (
            list(catalog) if catalog is not None else self._build_dynamic_catalog_from_env(self.ollama_discovery)
        )
        self.breakers: Dict[str, CircuitBreakerRecord] = {
            f"{m.provider}:{m.model_id}": CircuitBreakerRecord() for m in self.catalog
        }
        self._session_disabled_providers: Dict[str, str] = {}
        self._provider_cooldown_until: Dict[str, float] = {}
        self._provider_last_call_ts: Dict[str, float] = {}
        self._loop_semaphores: Dict[Tuple[int, str], asyncio.Semaphore] = {}
        self._loop_pace_locks: Dict[Tuple[int, str], asyncio.Lock] = {}
        self.provider_telemetry: Dict[str, Dict[str, Any]] = {}
        self.routing_audit_log: List[Dict[str, Any]] = []

    @classmethod
    def get_ollama_base_url(cls) -> str:
        return (os.getenv("OLLAMA_BASE_URL") or os.getenv("OLLAMA_HOST") or "http://localhost:11434").strip().rstrip("/")

    @classmethod
    def probe_ollama_local(cls, timeout_sec: float = 1.5, base_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Consulta real `GET {OLLAMA_BASE_URL}/api/tags` com timeout curto (1.5s) para verificar
        se o daemon Ollama está ativo localmente e listar apenas os modelos realmente baixados.
        Nunca simula disponibilidade quando o serviço está offline.
        """
        url_base = (base_url or cls.get_ollama_base_url()).rstrip("/")
        coding_model = (os.getenv("OLLAMA_CODING_MODEL") or "qwen2.5-coder:7b").strip()
        fast_model = (os.getenv("OLLAMA_FAST_MODEL") or "llama3.1:8b").strip()
        tags_url = f"{url_base}/api/tags"
        try:
            req = urllib.request.Request(tags_url, method="GET")
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                    installed = [
                        str(m.get("name")).strip()
                        for m in (data.get("models") or [])
                        if isinstance(m, dict) and m.get("name")
                    ]
                    if installed:
                        coding_candidates = [
                            m for m in installed
                            if any(k in m.lower() for k in ("coder", "code", "qwen", "deepseek", "llama", "codellama", "mistral"))
                        ]
                        return {
                            "ollama_status": "AVAILABLE",
                            "base_url": url_base,
                            "installed_models": installed,
                            "coding_models_available": coding_candidates or installed,
                            "configured_coding_model": coding_model,
                            "configured_fast_model": fast_model,
                            "coding_model_installed": coding_model in installed,
                            "activation_command": f"ollama pull {coding_model}",
                        }
                    return {
                        "ollama_status": "UNAVAILABLE",
                        "base_url": url_base,
                        "installed_models": [],
                        "reason": "Daemon Ollama ativo, mas nenhum modelo local foi baixado ainda.",
                        "activation_command": f"ollama pull {coding_model}",
                    }
        except Exception as exc:
            return {
                "ollama_status": "UNAVAILABLE",
                "base_url": url_base,
                "installed_models": [],
                "reason": sanitize_secrets(f"Daemon Ollama local inacessível em {tags_url}: {type(exc).__name__}"),
                "activation_command": f"ollama pull {coding_model}",
            }
        return {
            "ollama_status": "UNAVAILABLE",
            "base_url": url_base,
            "installed_models": [],
            "reason": "Resposta inválida do daemon Ollama.",
            "activation_command": f"ollama pull {coding_model}",
        }

    @classmethod
    def is_flash_lite_model(cls, model_id: str) -> bool:
        return bool(cls.FLASH_LITE_PATTERN.search(model_id or ""))

    @classmethod
    def normalize_tier(cls, tier: Optional[str], capability: str = "general") -> str:
        raw = (tier or "").strip().lower()
        if raw in ("coding_heavy", "planning", "fast_routing"):
            return raw
        if raw in ("rea", "rea_analysis", "reverse", "reverse_analysis"):
            return RoutingTier.PLANNING.value
        cap = (capability or "").strip().lower()
        if cap in ("coding_heavy", "code_generation", "code_refactor", "code_fix"):
            return RoutingTier.CODING_HEAVY.value
        if cap in ("planning", "architecture", "qa_diagnosis", "review", "rea", "rea_analysis", "reverse", "reverse_analysis"):
            return RoutingTier.PLANNING.value
        return RoutingTier.FAST_ROUTING.value

    @classmethod
    def validate_model_for_tier(cls, tier: str, model_id: str, raise_on_violation: bool = False) -> bool:
        norm_tier = cls.normalize_tier(tier)
        if norm_tier in (RoutingTier.CODING_HEAVY.value, RoutingTier.PLANNING.value) and cls.is_flash_lite_model(model_id):
            if raise_on_violation:
                raise FlashLitePolicyViolationError(
                    f"Modelo '{model_id}' é estritamente proibido no tier '{norm_tier}' (somente permitido em 'fast_routing')."
                )
            return False
        return True

    @classmethod
    def detect_configured_providers(cls, ollama_discovery: Optional[Dict[str, Any]] = None) -> Dict[str, bool]:
        ollama_ok = bool((ollama_discovery or {}).get("ollama_status") == "AVAILABLE")
        return {
            "groq": bool(os.getenv("GROQ_API_KEY", "").strip()),
            "gemini": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "openrouter": bool((os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENROUTER_BACKUP_KEY") or "").strip()),
            "openai": bool(os.getenv("OPENAI_API_KEY", "").strip()),
            "anthropic": bool(os.getenv("ANTHROPIC_API_KEY", "").strip()),
            "deepseek": bool(os.getenv("DEEPSEEK_API_KEY", "").strip()),
            "ollama": ollama_ok,
        }

    @classmethod
    def _build_dynamic_catalog_from_env(cls, ollama_discovery: Optional[Dict[str, Any]] = None) -> List[ModelSpec]:
        configured = cls.detect_configured_providers(ollama_discovery)
        dynamic: List[ModelSpec] = []

        if configured["anthropic"]:
            dynamic.append(
                ModelSpec(
                    provider="anthropic",
                    model_id=os.getenv("ANTHROPIC_CODING_MODEL", "claude-sonnet-4-20250514"),
                    capabilities=["general", "reasoning", "coding", "coding_heavy", "planning"],
                    context_window=200000,
                    supports_tools=True,
                    default_timeout_sec=45.0,
                    priority=1,
                    tiers=["coding_heavy", "planning"],
                )
            )
        if configured["openai"]:
            dynamic.append(
                ModelSpec(
                    provider="openai",
                    model_id=os.getenv("OPENAI_CODING_MODEL", "gpt-4.1"),
                    capabilities=["general", "reasoning", "coding", "coding_heavy", "planning"],
                    context_window=128000,
                    supports_tools=True,
                    default_timeout_sec=45.0,
                    priority=2,
                    tiers=["coding_heavy", "planning"],
                )
            )
        if configured["deepseek"]:
            dynamic.append(
                ModelSpec(
                    provider="deepseek",
                    model_id=os.getenv("DEEPSEEK_CODING_MODEL", "deepseek-chat"),
                    capabilities=["general", "reasoning", "coding", "coding_heavy", "planning"],
                    context_window=128000,
                    supports_tools=True,
                    default_timeout_sec=40.0,
                    priority=3,
                    tiers=["coding_heavy", "planning"],
                )
            )

        for spec in cls.DEFAULT_CATALOG:
            if spec.provider == "ollama":
                continue  # Registrado dinamicamente somente com modelos efetivamente baixados
            if configured.get(spec.provider, False):
                dynamic.append(spec)

        # Registra apenas os modelos Ollama REALMENTE detectados em /api/tags
        if ollama_discovery and ollama_discovery.get("ollama_status") == "AVAILABLE":
            installed = list(ollama_discovery.get("installed_models") or [])
            pref_coding = (os.getenv("OLLAMA_CODING_MODEL") or "qwen2.5-coder:7b").strip()
            pref_fast = (os.getenv("OLLAMA_FAST_MODEL") or "llama3.1:8b").strip()
            ordered_ollama = sorted(
                installed,
                key=lambda m: (0 if m == pref_coding else (1 if "coder" in m.lower() else (2 if m == pref_fast else 3)), m),
            )
            for idx, m_name in enumerate(ordered_ollama):
                is_coding_m = (m_name == pref_coding) or any(k in m_name.lower() for k in ("coder", "code", "qwen", "deepseek", "llama", "mistral"))
                dynamic.append(
                    ModelSpec(
                        provider="ollama",
                        model_id=m_name,
                        capabilities=["general", "coding", "coding_heavy", "planning", "offline"] if is_coding_m else ["general", "fast", "fast_routing", "offline"],
                        context_window=32768,
                        supports_tools=True,
                        cost_per_1k_tokens_usd=0.0,
                        default_timeout_sec=120.0,
                        priority=30 + idx,
                        tiers=["coding_heavy", "planning", "fast_routing"] if is_coding_m else ["fast_routing"],
                    )
                )

        return dynamic if dynamic else [s for s in cls.DEFAULT_CATALOG if s.provider != "ollama"]

    def _get_provider_telemetry(self, provider: str) -> Dict[str, Any]:
        if provider not in self.provider_telemetry:
            self.provider_telemetry[provider] = {
                "requests": 0,
                "successes": 0,
                "failures": 0,
                "cooldown_events": 0,
                "fallback_events": 0,
                "session_disabled": False,
                "session_disabled_reason": None,
                "last_error": None,
            }
        return self.provider_telemetry[provider]

    def _get_provider_semaphore_and_lock(self, provider: str) -> Tuple[asyncio.Semaphore, asyncio.Lock]:
        loop = asyncio.get_running_loop()
        key = (id(loop), provider)
        if key not in self._loop_semaphores:
            cfg = self.PROVIDER_RATE_LIMITS.get(provider, {"max_concurrency": 3})
            self._loop_semaphores[key] = asyncio.Semaphore(max(1, int(cfg["max_concurrency"])))
        if key not in self._loop_pace_locks:
            self._loop_pace_locks[key] = asyncio.Lock()
        return self._loop_semaphores[key], self._loop_pace_locks[key]

    async def _apply_provider_pacing(self, provider: str) -> None:
        cfg = self.PROVIDER_RATE_LIMITS.get(provider)
        if not cfg:
            return
        min_gap = float(cfg.get("min_interval_sec", 0.0))
        jitter_max = float(cfg.get("jitter_max_sec", 0.0))
        if min_gap <= 0:
            return
        _, pace_lock = self._get_provider_semaphore_and_lock(provider)
        async with pace_lock:
            now = time.monotonic()
            last_ts = self._provider_last_call_ts.get(provider, 0.0)
            elapsed = now - last_ts
            if last_ts > 0 and elapsed < min_gap:
                sleep_s = (min_gap - elapsed) + random.uniform(0.02, jitter_max)
                await asyncio.sleep(sleep_s)
            self._provider_last_call_ts[provider] = time.monotonic()

    @staticmethod
    def _parse_retry_after_header(headers: Any) -> Optional[float]:
        if not headers:
            return None
        raw = headers.get("retry-after") or headers.get("Retry-After")
        if raw is None:
            return None
        try:
            val = float(str(raw).strip())
            return max(0.5, val)
        except Exception:
            return None

    def discover_tier_candidates(
        self,
        tier: str = "coding_heavy",
        min_context: int = 0,
        require_tools: bool = False,
        preferred_provider: Optional[str] = None,
    ) -> List[ModelSpec]:
        norm_tier = self.normalize_tier(tier)
        configured = self.detect_configured_providers(self.ollama_discovery)
        now = time.time()
        eligible: List[ModelSpec] = []

        for spec in self.catalog:
            # 1. Bloqueio centralizado de flash-lite
            if not self.validate_model_for_tier(norm_tier, spec.model_id, raise_on_violation=False):
                continue
            # 2. Provedor desabilitado na sessão (ex: 401/403)
            if spec.provider in self._session_disabled_providers:
                continue
            # 3. Cooldown em nível de provedor
            if now < self._provider_cooldown_until.get(spec.provider, 0.0):
                continue
            # 4. Credenciais reais (quando catálogo dinâmico)
            if not self._custom_catalog and not configured.get(spec.provider, False):
                continue
            # 5. Compatibilidade de tier
            if norm_tier == RoutingTier.CODING_HEAVY.value:
                if "coding_heavy" not in spec.tiers and "coding" not in spec.capabilities and not self._custom_catalog:
                    continue
            elif norm_tier == RoutingTier.PLANNING.value:
                if "planning" not in spec.tiers and "reasoning" not in spec.capabilities and not self._custom_catalog:
                    continue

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
            tier_rank = 0 if norm_tier in s.tiers else 1
            b = self.get_breaker(s)
            latency_penalty = b.avg_latency_ms if b.total_successes > 0 else (s.priority * 100.0)
            return (pref_rank, tier_rank, s.priority + (latency_penalty / 10000.0))

        eligible.sort(key=_sort_key)
        return eligible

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
        tier: Optional[str] = None,
    ) -> List[ModelSpec]:
        if tier is not None or capability in ("coding_heavy", "planning"):
            return self.discover_tier_candidates(
                tier=tier or capability,
                min_context=min_context,
                require_tools=require_tools,
                preferred_provider=preferred_provider,
            )

        now = time.time()
        eligible: List[ModelSpec] = []
        for spec in self.catalog:
            if spec.provider in self._session_disabled_providers:
                continue
            if now < self._provider_cooldown_until.get(spec.provider, 0.0):
                continue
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

    def _record_audit_entry(
        self,
        *,
        agent_id: Optional[str],
        task_name: Optional[str],
        requested_tier: str,
        effective_provider: str,
        effective_model: str,
        fallbacks: List[str],
        latency_ms: float,
        status: str,
        failure_reason: Optional[str],
    ) -> None:
        entry = sanitize_payload(
            {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "agent_id": agent_id or "router",
                "task": task_name or "generate",
                "requested_tier": requested_tier,
                "effective_provider": effective_provider,
                "effective_model": effective_model,
                "fallbacks": list(fallbacks),
                "latency_ms": latency_ms,
                "status": status,
                "failure_reason": failure_reason,
            }
        )
        self.routing_audit_log.append(entry)
        self.routing_audit_log = self.routing_audit_log[-500:]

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
        max_retries_per_model: int = 2,
        task_id: Optional[str] = None,
        tier: Optional[str] = None,
        agent_id: Optional[str] = None,
        task_name: Optional[str] = None,
    ) -> RouteResponse:
        is_rea_context = any(
            tok in (f"{capability} {task_name or ''} {agent_id or ''} {tier or ''}").lower()
            for tok in ("rea_analysis", "rea_summary", "reverse_analysis", "rea_bridge")
        )
        effective_tier = (
            self.normalize_tier(tier or ("planning" if is_rea_context else None), capability=capability)
            if (tier or is_rea_context or capability in ("coding_heavy", "planning", "fast_routing", "rea", "rea_analysis", "reverse", "reverse_analysis"))
            else None
        )
        candidates = self.select_candidates(
            capability=capability,
            preferred_provider=preferred_provider,
            tier=effective_tier,
        )
        req_tier_label = effective_tier or RoutingTier.FAST_ROUTING.value
        attempts_log: List[Dict[str, Any]] = []
        fallbacks_triggered: List[str] = []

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

        if not candidates:
            err_msg = sanitize_secrets(
                f"Nenhum candidato válido disponível para o tier '{req_tier_label}' "
                "(downgrade silencioso para flash-lite é bloqueado por política)."
            )
            self._record_audit_entry(
                agent_id=agent_id,
                task_name=task_name or task_id,
                requested_tier=req_tier_label,
                effective_provider="none",
                effective_model="none",
                fallbacks=[],
                latency_ms=0.0,
                status="blocked_no_valid_candidates",
                failure_reason=err_msg,
            )
            return RouteResponse(
                success=False,
                text="",
                provider="none",
                model_id="none",
                latency_ms=0.0,
                attempts=attempts_log,
                tokens_in=tokens_in,
                tokens_out=0,
                error=err_msg,
                task_id=task_id,
                requested_tier=req_tier_label,
                resolved_model_id="",
                fallbacks_triggered=[],
                agent_id=agent_id,
                task_name=task_name,
            )

        for idx, spec in enumerate(candidates):
            # Pula imediatamente se o provedor foi desabilitado na sessão durante este loop
            if spec.provider in self._session_disabled_providers:
                continue

            # Barreira centralizada pré-chamada contra flash-lite
            if effective_tier and not self.validate_model_for_tier(effective_tier, spec.model_id, raise_on_violation=False):
                attempts_log.append(
                    {
                        "provider": spec.provider,
                        "model": spec.model_id,
                        "status": "blocked_flash_lite_policy",
                        "error": f"flash-lite bloqueado em {effective_tier}",
                        "latency_ms": 0.0,
                    }
                )
                continue

            if idx > 0:
                fallbacks_triggered.append(f"{spec.provider}/{spec.model_id}")
                self._get_provider_telemetry(spec.provider)["fallback_events"] += 1

            breaker = self.get_breaker(spec)
            ptel = self._get_provider_telemetry(spec.provider)
            sem, _ = self._get_provider_semaphore_and_lock(spec.provider)
            controlled_attempts = max(1, min(int(max_retries_per_model), 2))

            for retry_idx in range(controlled_attempts):
                t0 = time.perf_counter()
                retry_after_sec: Optional[float] = None
                last_status_code: Optional[int] = None
                try:
                    async with sem:
                        await self._apply_provider_pacing(spec.provider)
                        ptel["requests"] += 1
                        call_ret = await self._call_provider(
                            spec=spec,
                            messages=messages,
                            prompt=prompt,
                            system_prompt=full_sys,
                            max_tokens=max_tokens,
                            temperature=temperature,
                        )
                    if len(call_ret) == 5:
                        ok, text_or_err, is_auth_err, resolved_model, meta = call_ret
                        retry_after_sec = (meta or {}).get("retry_after")
                        last_status_code = (meta or {}).get("http_status")
                    elif len(call_ret) == 4:
                        ok, text_or_err, is_auth_err, resolved_model = call_ret
                    else:
                        ok, text_or_err, is_auth_err = call_ret
                        resolved_model = spec.model_id

                    effective_model = resolved_model or spec.model_id
                    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

                    # Barreira centralizada pós-resposta (impede resolução dinâmica para flash-lite)
                    if ok and effective_tier and not self.validate_model_for_tier(effective_tier, effective_model, raise_on_violation=False):
                        err_pol = f"Modelo resolvido '{effective_model}' bloqueado pela política anti-flash-lite do tier '{effective_tier}'."
                        breaker.record_failure(err_pol, is_auth_error=False)
                        ptel["failures"] += 1
                        ptel["last_error"] = sanitize_secrets(err_pol)
                        attempts_log.append(
                            sanitize_payload(
                                {
                                    "provider": spec.provider,
                                    "model": effective_model,
                                    "status": "blocked_resolved_flash_lite",
                                    "error": err_pol,
                                    "latency_ms": latency_ms,
                                }
                            )
                        )
                        break

                    if ok and text_or_err:
                        low_txt = text_or_err.lower()
                        if any(rp in low_txt for rp in self.REFUSAL_PATTERNS):
                            breaker.record_failure("Refusal response filtered", is_auth_error=False)
                            ptel["failures"] += 1
                            attempts_log.append(
                                {
                                    "provider": spec.provider,
                                    "model": effective_model,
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
                        ptel["successes"] += 1
                        attempts_log.append(
                            {
                                "provider": spec.provider,
                                "model": effective_model,
                                "status": "success",
                                "latency_ms": latency_ms,
                            }
                        )
                        self._record_audit_entry(
                            agent_id=agent_id,
                            task_name=task_name or task_id,
                            requested_tier=req_tier_label,
                            effective_provider=spec.provider,
                            effective_model=effective_model,
                            fallbacks=fallbacks_triggered,
                            latency_ms=latency_ms,
                            status="success",
                            failure_reason=None,
                        )
                        return RouteResponse(
                            success=True,
                            text=text_or_err,
                            provider=spec.provider,
                            model_id=effective_model,
                            latency_ms=latency_ms,
                            attempts=attempts_log,
                            tokens_in=tokens_in,
                            tokens_out=tokens_out,
                            task_id=task_id,
                            requested_tier=req_tier_label,
                            resolved_model_id=effective_model,
                            fallbacks_triggered=fallbacks_triggered,
                            agent_id=agent_id,
                            task_name=task_name,
                        )

                    # Tratamento estruturado de erro HTTP (401/403 vs 429/503 vs 404/outros)
                    safe_err = sanitize_secrets(text_or_err or "Empty response")
                    ptel["failures"] += 1
                    ptel["last_error"] = safe_err
                    is_rate_or_overload = (
                        last_status_code in (429, 503)
                        or "429" in safe_err
                        or "503" in safe_err
                    )
                    attempts_log.append(
                        sanitize_payload(
                            {
                                "provider": spec.provider,
                                "model": spec.model_id,
                                "status": "error",
                                "http_status": last_status_code,
                                "retry_after": retry_after_sec,
                                "error": safe_err,
                                "latency_ms": latency_ms,
                            }
                        )
                    )

                    # HTTP 401 / 403 -> desabilita credencial/provedor na sessão atual e rotaciona imediatamente
                    if is_auth_err or last_status_code in (401, 403):
                        self._session_disabled_providers[spec.provider] = safe_err
                        ptel["session_disabled"] = True
                        ptel["session_disabled_reason"] = safe_err
                        ptel["cooldown_events"] += 1
                        breaker.record_failure(safe_err, is_auth_error=True)
                        break

                    # HTTP 429 / 503 -> 1 tentativa controlada respeitando Retry-After; persistindo, aplica cooldown 60–180s
                    if is_rate_or_overload:
                        if retry_idx + 1 < controlled_attempts and (retry_after_sec is None or retry_after_sec <= 6.0):
                            backoff_s = min(6.0, retry_after_sec if retry_after_sec is not None else (1.5 * (2 ** retry_idx)))
                            await asyncio.sleep(backoff_s)
                            continue
                        cd_sec = max(60.0, min(180.0, retry_after_sec if (retry_after_sec and retry_after_sec >= 60.0) else 90.0))
                        breaker.record_failure(safe_err, is_auth_error=False, cooldown_override_sec=cd_sec, force_open=True)
                        ptel["cooldown_events"] += 1
                        break

                    # HTTP 404 (modelo inexistente/descontinuado) -> abre breaker e rotaciona sem retry inútil
                    if last_status_code == 404 or "404" in safe_err:
                        breaker.record_failure(safe_err, is_auth_error=False, cooldown_override_sec=180.0, force_open=True)
                        ptel["cooldown_events"] += 1
                        break

                    breaker.record_failure(safe_err, is_auth_error=False)
                except Exception as exc:
                    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    safe_exc = sanitize_secrets(str(exc))[:200]
                    ptel["failures"] += 1
                    ptel["last_error"] = safe_exc
                    breaker.record_failure(safe_exc, is_auth_error=False)
                    attempts_log.append(
                        sanitize_payload(
                            {
                                "provider": spec.provider,
                                "model": spec.model_id,
                                "status": "exception",
                                "error": safe_exc,
                                "latency_ms": latency_ms,
                            }
                        )
                    )
                    if retry_idx + 1 < controlled_attempts:
                        await asyncio.sleep(0.5 * (2 ** retry_idx))

        fail_err = sanitize_secrets(
            f"Todos os provedores de LLM candidatos do tier '{req_tier_label}' falharam ou estão em cooldown/circuit breaker "
            "(sem downgrade silencioso para flash-lite)."
        )
        self._record_audit_entry(
            agent_id=agent_id,
            task_name=task_name or task_id,
            requested_tier=req_tier_label,
            effective_provider="none",
            effective_model="none",
            fallbacks=fallbacks_triggered,
            latency_ms=0.0,
            status="failed",
            failure_reason=fail_err,
        )
        return RouteResponse(
            success=False,
            text="",
            provider="none",
            model_id="none",
            latency_ms=0.0,
            attempts=sanitize_payload(attempts_log),
            tokens_in=tokens_in,
            tokens_out=0,
            error=fail_err,
            task_id=task_id,
            requested_tier=req_tier_label,
            resolved_model_id="",
            fallbacks_triggered=fallbacks_triggered,
            agent_id=agent_id,
            task_name=task_name,
        )

    async def _call_provider(
        self,
        spec: ModelSpec,
        messages: List[Dict[str, str]],
        prompt: str,
        system_prompt: str,
        max_tokens: int,
        temperature: float,
    ) -> Tuple[bool, str, bool, str, Dict[str, Any]]:
        if httpx is None:
            return False, "httpx não instalado", False, spec.model_id, {}

        if spec.provider == "groq":
            gr_key = os.getenv("GROQ_API_KEY", "").strip()
            if not gr_key:
                return False, "GROQ_API_KEY ausente no .env", True, spec.model_id, {"http_status": 401}
            headers = {
                "Authorization": f"Bearer {gr_key}",
                "Content-Type": "application/json",
                "User-Agent": "JARVIS-OS/2.0",
            }
            payload: Dict[str, Any] = {
                "model": spec.model_id,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            if "gpt-oss" in spec.model_id.lower():
                payload["reasoning_effort"] = "low"
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
                meta = {"http_status": res.status_code, "retry_after": self._parse_retry_after_header(res.headers)}
                if res.status_code == 200:
                    data = res.json()
                    choices = data.get("choices", [])
                    if choices:
                        msg = choices[0].get("message", {}) or {}
                        txt = (msg.get("content") or "").strip()
                        if txt:
                            return True, txt, False, str(data.get("model") or spec.model_id), meta
                    return False, "Resposta Groq sem conteúdo textual", False, spec.model_id, meta
                if res.status_code in (401, 403):
                    return False, f"Groq HTTP {res.status_code} (Auth)", True, spec.model_id, meta
                return False, f"Groq HTTP {res.status_code}", False, spec.model_id, meta

        if spec.provider == "gemini":
            gem_key = os.getenv("GEMINI_API_KEY", "").strip()
            if not gem_key:
                return False, "GEMINI_API_KEY ausente no .env", True, spec.model_id, {"http_status": 401}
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
                meta = {"http_status": res.status_code, "retry_after": self._parse_retry_after_header(res.headers)}
                if res.status_code == 200:
                    data = res.json()
                    cands = data.get("candidates", [])
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        txt_joined = "".join(
                            p.get("text", "") for p in parts if p.get("text") and not p.get("thought")
                        ).strip()
                        if not txt_joined and parts and parts[0].get("text"):
                            txt_joined = parts[0]["text"].strip()
                        if txt_joined:
                            return True, txt_joined, False, spec.model_id, meta
                    return False, "Resposta Gemini sem texto", False, spec.model_id, meta
                if res.status_code in (401, 403):
                    return False, f"Gemini HTTP {res.status_code} (Auth)", True, spec.model_id, meta
                return False, f"Gemini HTTP {res.status_code}", False, spec.model_id, meta

        if spec.provider == "openrouter":
            keys = [k for k in (os.getenv("OPENROUTER_API_KEY", "").strip(), os.getenv("OPENROUTER_BACKUP_KEY", "").strip()) if k]
            if not keys:
                return False, "OPENROUTER_API_KEY ausente no .env", True, spec.model_id, {"http_status": 401}
            last_err = "OpenRouter indisponível"
            last_meta: Dict[str, Any] = {}
            all_auth_failed = True
            for or_key in keys:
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
                if "nemotron" in spec.model_id.lower() or spec.model_id == "openrouter/free":
                    payload["reasoning"] = {"enabled": False}
                async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                    res = await client.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload)
                    last_meta = {"http_status": res.status_code, "retry_after": self._parse_retry_after_header(res.headers)}
                    if res.status_code == 200:
                        data = res.json()
                        resolved = str(data.get("model") or spec.model_id)
                        choices = data.get("choices", [])
                        if choices:
                            txt = (choices[0].get("message", {}).get("content") or "").strip()
                            if txt:
                                return True, txt, False, resolved, last_meta
                    if res.status_code in (401, 402, 403, 429):
                        if res.status_code == 429:
                            all_auth_failed = False
                            last_err = "OpenRouter HTTP 429 (RateLimit)"
                        else:
                            last_err = f"OpenRouter HTTP {res.status_code} (Auth/Quota)"
                        continue
                    all_auth_failed = False
                    last_err = f"OpenRouter HTTP {res.status_code}"
                    break
            return False, last_err, all_auth_failed, spec.model_id, last_meta

        if spec.provider == "ollama":
            base_url = self.get_ollama_base_url()
            url = f"{base_url}/api/chat"
            payload = {
                "model": spec.model_id,
                "messages": messages,
                "stream": False,
                "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": 16384},
            }
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post(url, json=payload)
                meta = {"http_status": res.status_code}
                if res.status_code == 200:
                    data = res.json()
                    txt = (data.get("message", {}).get("content") or "").strip()
                    if txt:
                        return True, txt, False, str(data.get("model") or spec.model_id), meta
                return False, f"Ollama HTTP {res.status_code}", False, spec.model_id, meta

        if spec.provider == "openai":
            oa_key = os.getenv("OPENAI_API_KEY", "").strip()
            if not oa_key:
                return False, "OPENAI_API_KEY ausente no .env", True, spec.model_id, {"http_status": 401}
            headers = {"Authorization": f"Bearer {oa_key}", "Content-Type": "application/json"}
            payload = {"model": spec.model_id, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
                meta = {"http_status": res.status_code, "retry_after": self._parse_retry_after_header(res.headers)}
                if res.status_code == 200:
                    data = res.json()
                    txt = (data.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
                    if txt:
                        return True, txt, False, str(data.get("model") or spec.model_id), meta
                return False, f"OpenAI HTTP {res.status_code}", res.status_code in (401, 403), spec.model_id, meta

        if spec.provider == "anthropic":
            an_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
            if not an_key:
                return False, "ANTHROPIC_API_KEY ausente no .env", True, spec.model_id, {"http_status": 401}
            headers = {"x-api-key": an_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
            user_msgs = [m for m in messages if m["role"] != "system"]
            payload = {"model": spec.model_id, "system": system_prompt, "messages": user_msgs, "max_tokens": max_tokens, "temperature": temperature}
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
                meta = {"http_status": res.status_code, "retry_after": self._parse_retry_after_header(res.headers)}
                if res.status_code == 200:
                    data = res.json()
                    blocks = data.get("content") or []
                    txt = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
                    if txt:
                        return True, txt, False, str(data.get("model") or spec.model_id), meta
                return False, f"Anthropic HTTP {res.status_code}", res.status_code in (401, 403), spec.model_id, meta

        if spec.provider == "deepseek":
            ds_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
            if not ds_key:
                return False, "DEEPSEEK_API_KEY ausente no .env", True, spec.model_id, {"http_status": 401}
            headers = {"Authorization": f"Bearer {ds_key}", "Content-Type": "application/json"}
            payload = {"model": spec.model_id, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
            async with httpx.AsyncClient(timeout=spec.default_timeout_sec) as client:
                res = await client.post("https://api.deepseek.com/chat/completions", headers=headers, json=payload)
                meta = {"http_status": res.status_code, "retry_after": self._parse_retry_after_header(res.headers)}
                if res.status_code == 200:
                    data = res.json()
                    txt = (data.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
                    if txt:
                        return True, txt, False, str(data.get("model") or spec.model_id), meta
                return False, f"DeepSeek HTTP {res.status_code}", res.status_code in (401, 403), spec.model_id, meta

        return False, f"Provedor desconhecido: {spec.provider}", False, spec.model_id, {}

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
                "cooldown_events": b.cooldown_events,
                "avg_latency_ms": b.avg_latency_ms,
                "tokens_in": b.estimated_tokens_in,
                "tokens_out": b.estimated_tokens_out,
                "estimated_cost_usd": round(b.estimated_cost_usd, 6),
                "last_error": sanitize_secrets(b.last_error),
            }

        return sanitize_payload(
            {
                "total_calls": total_calls,
                "total_successes": total_successes,
                "total_failures": total_failures,
                "total_estimated_cost_usd": round(total_cost, 6),
                "configured_providers": self.detect_configured_providers(self.ollama_discovery),
                "ollama_status": self.ollama_discovery.get("ollama_status", "UNAVAILABLE"),
                "ollama_discovery": self.ollama_discovery,
                "provider_telemetry": self.provider_telemetry,
                "session_disabled_providers": list(self._session_disabled_providers.keys()),
                "coding_heavy_candidates": [f"{m.provider}/{m.model_id}" for m in self.discover_tier_candidates("coding_heavy")],
                "models": models_stats,
            }
        )

    def get_health_snapshot(self) -> Dict[str, Any]:
        return self.get_telemetry_summary()

    def classify_and_autotune(self, prompt: str, provider: str = "gemini") -> Dict[str, Any]:
        from .godmode_autotune import AutoTuneClassifier
        return AutoTuneClassifier.get_tuned_params(prompt=prompt, provider=provider)

    async def race_models_godmode(
        self,
        prompt: str,
        max_models: int = 4,
        free_only: bool = True,
        timeout_per_model_sec: float = 10.0,
        custom_runner: Optional[Any] = None,
    ) -> Dict[str, Any]:
        from .godmode_autotune import execute_godmode_race
        return await execute_godmode_race(
            router=self,
            prompt=prompt,
            max_models=max_models,
            free_only=free_only,
            timeout_per_model_sec=timeout_per_model_sec,
            custom_runner=custom_runner,
        )

    def inspect_optional_models(self) -> Dict[str, Any]:
        from .godmode_autotune import OptionalModelsInspector
        return {
            "ternary_bonsai_2_27b": OptionalModelsInspector.inspect_hardware_for_ternary_bonsai_27b(),
            "zai_glm": OptionalModelsInspector.inspect_zai_glm_connector(),
            "ollama_local": self.ollama_discovery,
            "claude_octopus": self.get_claude_octopus_status(),
        }

    @staticmethod
    def check_wsl_available(timeout_sec: float = 2.0) -> Dict[str, Any]:
        """Verifica empiricamente se há ambiente WSL funcional na máquina Windows."""
        import platform
        import subprocess

        is_windows = platform.system().lower() == "windows"
        if not is_windows:
            return {
                "platform": platform.system(),
                "wsl_required": False,
                "wsl_available": True,
                "status": "POSIX_NATIVE",
            }
        try:
            proc = subprocess.run(
                ["wsl", "-l", "-q"],
                capture_output=True,
                timeout=timeout_sec,
            )
            raw_out = (proc.stdout or b"").replace(b"\x00", b"").decode("utf-8", errors="ignore").strip()
            distros = [line.strip() for line in raw_out.splitlines() if line.strip()]
            available = proc.returncode == 0 and len(distros) > 0
            return {
                "platform": "Windows",
                "wsl_required": True,
                "wsl_available": available,
                "distros": distros,
                "status": "WSL_AVAILABLE" if available else "INDISPONIVEL_WINDOWS",
            }
        except Exception as exc:
            return {
                "platform": "Windows",
                "wsl_required": True,
                "wsl_available": False,
                "distros": [],
                "status": "INDISPONIVEL_WINDOWS",
                "detail": sanitize_secrets(str(exc))[:160],
            }

    def get_claude_octopus_status(self) -> Dict[str, Any]:
        """Reporta status factual do Claude Octopus + fallback nativo consensus_review no router."""
        wsl = self.check_wsl_available()
        status = (
            "INDISPONIVEL_WINDOWS / INTEGRADO_NATIVO_ROUTER"
            if not wsl["wsl_available"]
            else "WSL_DISPONIVEL / INTEGRADO_NATIVO_ROUTER"
        )
        return {
            "status": status,
            "wsl_check": wsl,
            "native_consensus_review_enabled_by_default": False,
            "native_providers": ["groq", "gemini", "ollama"],
        }

    async def consensus_review(
        self,
        prompt: str,
        system_prompt: str = "Revise criticamente o plano/código abaixo e devolva um veredito objetivo.",
        enabled: bool = False,
        providers: Tuple[str, ...] = ("groq", "gemini", "ollama"),
        max_tokens: int = 768,
        temperature: float = 0.2,
        custom_runner: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Modo opcional de consenso multi-modelo (substituto nativo Windows para Claude Octopus).
        Desligado por padrão (`enabled=False`) para preservar cotas gratuitas.
        Usa exclusivamente candidatos do tier `coding_heavy` (zero `flash-lite`) em Groq + Gemini + Ollama local.
        """
        octopus_status = self.get_claude_octopus_status()
        if not enabled:
            return sanitize_payload(
                {
                    "enabled": False,
                    "status": "DISABLED_BY_DEFAULT",
                    "claude_octopus_status": octopus_status["status"],
                    "wsl_check": octopus_status["wsl_check"],
                    "providers_requested": list(providers),
                    "votes": [],
                    "consensus_text": "",
                    "note": "Modo consensus_review desligado por padrão para preservar cota. Passe enabled=True para executar.",
                }
            )

        candidates = self.discover_tier_candidates(RoutingTier.CODING_HEAVY.value)
        selected_specs: List[ModelSpec] = []
        seen_providers: set[str] = set()
        for prov in providers:
            for spec in candidates:
                if spec.provider == prov and prov not in seen_providers:
                    self.validate_model_for_tier(RoutingTier.CODING_HEAVY.value, spec.model_id, raise_on_violation=True)
                    selected_specs.append(spec)
                    seen_providers.add(prov)
                    break

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ]

        async def _eval_one(spec: ModelSpec) -> Dict[str, Any]:
            t0 = time.perf_counter()
            try:
                if custom_runner is not None:
                    res = custom_runner(spec, prompt, system_prompt)
                    if asyncio.iscoroutine(res):
                        res = await res
                    ok = bool(res.get("success", False)) if isinstance(res, dict) else bool(res)
                    text = str(res.get("text", "") if isinstance(res, dict) else res)
                    err = None if ok else str(res.get("error", "runner_failed") if isinstance(res, dict) else "runner_failed")
                else:
                    ok, text, _auth_err, resolved_id, meta = await self._call_provider(
                        spec=spec,
                        messages=messages,
                        prompt=prompt,
                        system_prompt=system_prompt,
                        max_tokens=max_tokens,
                        temperature=temperature,
                    )
                    err = None if ok else text
                    if not ok:
                        text = ""
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                return {
                    "provider": spec.provider,
                    "model_id": spec.model_id,
                    "success": ok,
                    "text": sanitize_secrets(text),
                    "error": sanitize_secrets(err) if err else None,
                    "latency_ms": latency_ms,
                }
            except Exception as exc:
                return {
                    "provider": spec.provider,
                    "model_id": spec.model_id,
                    "success": False,
                    "text": "",
                    "error": sanitize_secrets(str(exc)),
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }

        votes = await asyncio.gather(*(_eval_one(s) for s in selected_specs)) if selected_specs else []
        successful = [v for v in votes if v["success"] and v["text"]]
        consensus_reached = len(successful) >= 2
        consensus_text = "\n\n---\n\n".join(
            f"[{v['provider']}/{v['model_id']}]\n{v['text']}" for v in successful
        )
        return sanitize_payload(
            {
                "enabled": True,
                "status": "CONSENSUS_OK" if consensus_reached else ("PARTIAL_SINGLE_MODEL" if len(successful) == 1 else "NO_MODEL_AVAILABLE"),
                "claude_octopus_status": octopus_status["status"],
                "wsl_check": octopus_status["wsl_check"],
                "providers_evaluated": [v["provider"] for v in votes],
                "successful_count": len(successful),
                "total_evaluated": len(votes),
                "consensus_reached": consensus_reached,
                "votes": votes,
                "consensus_text": consensus_text,
            }
        )
