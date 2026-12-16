"""
═══════════════════════════════════════════════════════════════════════════════════════════
SUÍTE DE VALIDAÇÃO — MODEL ROUTER: REDAÇÃO DE SEGREDOS, COTAS, CIRCUIT-BREAKER & OLLAMA
═══════════════════════════════════════════════════════════════════════════════════════════
Cobre os 4 cenários obrigatórios da Seção 4.1:
  1. Redação centralizada de segredos (`gsk_...`, `AIza...`, `sk-or-...`, Bearer e `.env`)
     em logs, tracebacks, mensagens de erro, telemetria e payloads JSON.
  2. Circuit-breaker e cooldown reais em HTTP 401, 429 (`Retry-After`) e 503 acionando
     corretamente o próximo provedor da cadeia (`Groq -> Gemini -> Ollama`).
  3. Bloqueio estrito de `flash-lite` preservado em todas as etapas do tier `coding_heavy`.
  4. Detecção real do daemon Ollama local (`GET {OLLAMA_BASE_URL}/api/tags`, timeout 1.5s)
     sem mockar disponibilidade quando o serviço estiver offline.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import unittest
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = PROJECT_ROOT / "server"
for p in (str(PROJECT_ROOT), str(SERVER_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from server.core.model_router import (
    CircuitState,
    FlashLitePolicyViolationError,
    ModelRouter,
    ModelSpec,
    RoutingTier,
    sanitize_payload,
    sanitize_secrets,
)
from server.core.quality_gates_and_superpowers import ModularQualityGate


class TestModelRouterQuotasAndFallback(unittest.TestCase):
    def test_1_secret_redaction_in_logs_exceptions_and_json_payloads(self):
        """Cenário 1: nenhuma chave (gsk_, AIza, sk-or- ou valor real do .env) vaza em logs, erros ou JSON."""
        fake_groq = "gsk_FAKE99887766554433221100AABBCCDD"
        fake_gem = "AIzaSyFAKE1234567890ABCDEFGHIJKLMN12345"
        fake_or = "sk-or-v1-0123456789abcdef0123456789abcdef0123456789abcdef"

        sample_trace = (
            f"HTTPError Authorization: Bearer {fake_groq} | "
            f"x-goog-api-key={fake_gem} | openrouter={fake_or}"
        )
        redacted = sanitize_secrets(sample_trace)
        self.assertNotIn(fake_groq, redacted)
        self.assertNotIn(fake_gem, redacted)
        self.assertNotIn(fake_or, redacted)
        self.assertIn("REDACTED", redacted)

        # Valida também que um valor real do ambiente (se carregado) é redatado sem nunca aparecer na saída
        real_groq = os.getenv("GROQ_API_KEY", "").strip()
        if len(real_groq) >= 10:
            mixed_payload = {
                "error": f"Falha usando {real_groq}",
                "nested": [{"headers": f"Bearer {real_groq}"}],
            }
            safe_json = json.dumps(sanitize_payload(mixed_payload), ensure_ascii=False)
            self.assertNotIn(real_groq, safe_json)

        # Simula exceção contendo chave dentro do router e confirma que audit_log e telemetry ficam 100% redatados
        class _LeakyErrorRouter(ModelRouter):
            async def _call_provider(self, spec, messages, prompt, system_prompt, max_tokens, temperature):
                raise RuntimeError(f"Connection failed with key {fake_groq} and {fake_gem}")

        r = _LeakyErrorRouter(
            catalog=[ModelSpec(provider="groq", model_id="qwen/qwen3.8-27b", priority=1, tiers=["coding_heavy"])],
            probe_ollama=False,
        )
        res = asyncio.run(r.generate(prompt="test", tier="coding_heavy", max_retries_per_model=1))
        self.assertFalse(res.success)
        dump = json.dumps(
            {
                "error": res.error,
                "attempts": res.attempts,
                "audit": r.routing_audit_log,
                "telemetry": r.get_telemetry_summary(),
            },
            ensure_ascii=False,
        )
        self.assertNotIn(fake_groq, dump)
        self.assertNotIn(fake_gem, dump)

    def test_2_circuit_breaker_and_cooldown_401_429_503_groq_to_gemini_to_ollama(self):
        """Cenário 2: HTTP 401/429/503 aciona cooldown/desabilitação real e rotaciona Groq -> Gemini -> Ollama."""
        call_counts = {"groq": 0, "gemini": 0, "ollama": 0}

        class _ChainRouter(ModelRouter):
            PROVIDER_RATE_LIMITS = {
                "groq": {"max_concurrency": 2, "min_interval_sec": 0.0, "jitter_max_sec": 0.0},
                "gemini": {"max_concurrency": 2, "min_interval_sec": 0.0, "jitter_max_sec": 0.0},
                "ollama": {"max_concurrency": 1, "min_interval_sec": 0.0, "jitter_max_sec": 0.0},
            }

            async def _call_provider(self, spec, messages, prompt, system_prompt, max_tokens, temperature):
                call_counts[spec.provider] += 1
                if spec.provider == "groq":
                    return False, "Groq HTTP 401 (Auth)", True, spec.model_id, {"http_status": 401}
                if spec.provider == "gemini":
                    return False, "Gemini HTTP 429", False, spec.model_id, {"http_status": 429, "retry_after": 90.0}
                if spec.provider == "ollama":
                    return True, "export const OK = true;", False, spec.model_id, {"http_status": 200}
                return False, "unknown", False, spec.model_id, {"http_status": 500}

        r = _ChainRouter(
            catalog=[
                ModelSpec(provider="groq", model_id="qwen/qwen3.8-27b", priority=1, tiers=["coding_heavy"]),
                ModelSpec(provider="gemini", model_id="gemini-3-flash-preview", priority=2, tiers=["coding_heavy"]),
                ModelSpec(provider="ollama", model_id="qwen2.5-coder:7b", priority=3, tiers=["coding_heavy"]),
            ],
            probe_ollama=False,
        )

        res = asyncio.run(r.generate(prompt="Gere módulo JS", tier="coding_heavy", max_retries_per_model=2))
        self.assertTrue(res.success)
        self.assertEqual(res.provider, "ollama")
        self.assertEqual(res.model_id, "qwen2.5-coder:7b")
        # Groq 401 -> 1 tentativa única, marcado indisponível na sessão, sem loop!
        self.assertEqual(call_counts["groq"], 1)
        self.assertIn("groq", r._session_disabled_providers)
        # Gemini 429 com Retry-After=90s -> breaker OPEN com cooldown >= 60s e rotação imediata!
        gem_breaker = r.breakers["gemini:gemini-3-flash-preview"]
        self.assertEqual(gem_breaker.state, CircuitState.OPEN)
        self.assertGreaterEqual(gem_breaker.cooldown_sec, 60.0)
        self.assertLessEqual(gem_breaker.cooldown_sec, 180.0)
        # Segunda chamada pula Groq (sessão) e Gemini (cooldown) indo direto ao Ollama
        res2 = asyncio.run(r.generate(prompt="Segunda chamada", tier="coding_heavy", max_retries_per_model=2))
        self.assertTrue(res2.success)
        self.assertEqual(res2.provider, "ollama")
        self.assertEqual(call_counts["groq"], 1)
        self.assertEqual(call_counts["gemini"], 1)

        # Testa também HTTP 503 com 1 tentativa controlada + cooldown
        calls_503 = {"gemini": 0}

        class _Overload503Router(ModelRouter):
            PROVIDER_RATE_LIMITS = {
                "gemini": {"max_concurrency": 2, "min_interval_sec": 0.0, "jitter_max_sec": 0.0},
                "groq": {"max_concurrency": 2, "min_interval_sec": 0.0, "jitter_max_sec": 0.0},
            }

            async def _call_provider(self, spec, messages, prompt, system_prompt, max_tokens, temperature):
                if spec.provider == "gemini":
                    calls_503["gemini"] += 1
                    return False, "Gemini HTTP 503", False, spec.model_id, {"http_status": 503, "retry_after": 0.5}
                return True, "ok_from_groq", False, spec.model_id, {"http_status": 200}

        r503 = _Overload503Router(
            catalog=[
                ModelSpec(provider="gemini", model_id="gemini-3-flash-preview", priority=1, tiers=["coding_heavy"]),
                ModelSpec(provider="groq", model_id="qwen/qwen3.8-27b", priority=2, tiers=["coding_heavy"]),
            ],
            probe_ollama=False,
        )
        res503 = asyncio.run(r503.generate(prompt="Teste 503", tier="coding_heavy", max_retries_per_model=2))
        self.assertTrue(res503.success)
        self.assertEqual(res503.provider, "groq")
        self.assertEqual(calls_503["gemini"], 2)  # 1 inicial + 1 tentativa controlada
        self.assertEqual(r503.breakers["gemini:gemini-3-flash-preview"].state, CircuitState.OPEN)

    def test_3_flash_lite_strictly_blocked_in_coding_heavy(self):
        """Cenário 3: bloqueio de flash-lite preservado em descoberta, pré-chamada, fallback e modelo resolvido."""
        self.assertIs(ModularQualityGate.LINE_LIMIT_ENFORCED, False)
        router = ModelRouter()
        heavy = router.discover_tier_candidates(RoutingTier.CODING_HEAVY.value)
        self.assertGreater(len(heavy), 0)
        for sp in heavy:
            self.assertFalse(ModelRouter.is_flash_lite_model(sp.model_id))
        with self.assertRaises(FlashLitePolicyViolationError):
            ModelRouter.validate_model_for_tier("coding_heavy", "gemini-flash-lite-latest", raise_on_violation=True)

        # Mesmo se provedor externo tentar devolver flash-lite dinamicamente, deve bloquear e rotacionar
        class _ResolvedLiteBlocker(ModelRouter):
            async def _call_provider(self, spec, messages, prompt, system_prompt, max_tokens, temperature):
                if spec.model_id == "openrouter/free":
                    return True, "lite_sneak", False, "google/gemini-2.5-flash-lite", {"http_status": 200}
                return True, "valid_heavy", False, spec.model_id, {"http_status": 200}

        rb = _ResolvedLiteBlocker(
            catalog=[
                ModelSpec(provider="openrouter", model_id="openrouter/free", priority=1, tiers=["coding_heavy"]),
                ModelSpec(provider="groq", model_id="qwen/qwen3.8-27b", priority=2, tiers=["coding_heavy"]),
            ],
            probe_ollama=False,
        )
        res = asyncio.run(rb.generate(prompt="code", tier="coding_heavy"))
        self.assertTrue(res.success)
        self.assertEqual(res.provider, "groq")
        self.assertTrue(any(a.get("status") == "blocked_resolved_flash_lite" for a in res.attempts))

    def test_4_real_local_ollama_detection_no_fake_availability(self):
        """Cenário 4: detecção real do daemon Ollama local (sem mockar disponibilidade quando offline)."""
        base_url = ModelRouter.get_ollama_base_url()
        probe = ModelRouter.probe_ollama_local(timeout_sec=1.5)
        self.assertIn(probe["ollama_status"], ("AVAILABLE", "UNAVAILABLE"))
        self.assertEqual(probe["base_url"], base_url)
        self.assertIn("ollama pull", probe.get("activation_command", ""))

        # Confirma de forma independente contra o socket real se o daemon está realmente online ou offline
        actually_reachable = False
        real_models = []
        try:
            with urllib.request.urlopen(f"{base_url}/api/tags", timeout=1.5) as r:
                if r.status == 200:
                    data = json.loads(r.read().decode("utf-8", errors="ignore"))
                    real_models = [m.get("name") for m in (data.get("models") or []) if m.get("name")]
                    actually_reachable = len(real_models) > 0
        except Exception:
            actually_reachable = False

        if actually_reachable:
            self.assertEqual(probe["ollama_status"], "AVAILABLE")
            self.assertEqual(set(probe["installed_models"]), set(real_models))
        else:
            self.assertEqual(probe["ollama_status"], "UNAVAILABLE")
            self.assertEqual(probe["installed_models"], [])

        # Verifica coerência na telemetria do ModelRouter real
        rt = ModelRouter()
        tel = rt.get_telemetry_summary()
        self.assertEqual(tel["ollama_status"], probe["ollama_status"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
