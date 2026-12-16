---
name: karpathy-guidelines
description: >-
  Behavioral guidelines to reduce common LLM coding mistakes (multica-ai/andrej-karpathy-skills):
  Think Before Coding, Simplicity First, Surgical Changes, and Goal-Driven Execution.
  Compatible with ModularQualityGate.LINE_LIMIT_ENFORCED = False.
license: MIT
---

# Karpathy Guidelines (Adaptado para Gemini CLI / Antigravity CLI)

Repositório fonte sincronizado em `server/design_skills/andrej-karpathy-skills/`.

## 1. Think Before Coding
- State assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them — don't pick silently.
- If a simpler approach exists, say so.

## 2. Simplicity First
- Minimum code that solves the problem. Nothing speculative.
- No features beyond what was asked, no single-use abstractions.
- Compatibilidade RAFAEL OS: nenhuma regra impõe teto artificial de linhas — preserva `ModularQualityGate.LINE_LIMIT_ENFORCED = False`.

## 3. Surgical Changes
- Touch only what you must. Clean up only your own mess.
- Don't refactor unrelated working code or remove pre-existing dead code unless asked.

## 4. Goal-Driven Execution
- Define verifiable success criteria and loop until verified by real tests/checks.
