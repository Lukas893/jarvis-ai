---
name: superpowers
description: >-
  Workflow de engenharia sênior adaptado para Gemini CLI e Antigravity CLI (obra/superpowers):
  Spec -> Aprovação -> Plano -> TDD -> Subagentes -> Verificação antes de concluir.
  Ative antes de tarefas arquiteturais, implementações multi-arquivo, refatorações ou debugging sistemático.
---

# Superpowers — Workflow de Engenharia Sênior (Adaptado para Gemini CLI / Antigravity CLI)

Repositório fonte sincronizado em `server/design_skills/superpowers/` (upstream: `https://github.com/obra/superpowers`).

## Fluxo Obrigatório (Spec -> Aprovação -> Plano -> TDD -> Subagentes)

1. **Spec (`brainstorming`)**:
   - Referência: `server/design_skills/superpowers/skills/brainstorming/SKILL.md`
   - Antes de escrever código para qualquer nova feature ou mudança arquitetural, clarifique requisitos, restrições, tradeoffs e critérios objetivos de aceitação.
2. **Aprovação**:
   - Apresente o desenho/spec de forma concisa e obtenha aprovação explícita antes de iniciar alterações amplas (ou confirme escopo fechado quando o prompt já trouxer spec endurecida).
3. **Plano (`writing-plans` & `executing-plans`)**:
   - Referências: `server/design_skills/superpowers/skills/writing-plans/SKILL.md` e `executing-plans/SKILL.md`
   - Quebre em etapas pequenas, ordenadas e verificáveis com `update_steps` (Antigravity CLI) ou `write_todos` (Gemini CLI).
4. **TDD (`test-driven-development`)**:
   - Referência: `server/design_skills/superpowers/skills/test-driven-development/SKILL.md`
   - Escreva/valide testes que comprovam o comportamento esperado e execute a suíte real (`pytest`) antes e depois das alterações.
5. **Subagentes (`subagent-driven-development` & `dispatching-parallel-agents`)**:
   - Referências: `server/design_skills/superpowers/skills/subagent-driven-development/SKILL.md` e `dispatching-parallel-agents/SKILL.md`
   - Mapeamento real de ferramentas:
     - **Antigravity CLI (`agy`)**: `invoke_subagent` (`self` / `research`), `read_file`, `edit_file`, `write_file`, `run_command`, `update_steps`.
     - **Gemini CLI**: `invoke_agent` (`generalist`), `read_file`, `replace`, `write_file`, `run_shell_command`, `write_todos`, `activate_skill`.
6. **Verificação Antes de Concluir (`verification-before-completion` & `systematic-debugging`)**:
   - Referências: `server/design_skills/superpowers/skills/verification-before-completion/SKILL.md` e `systematic-debugging/SKILL.md`
   - Nunca declare PASS/OK sem saída real verificada de comando/teste.

## Compatibilidade com Invariantes do RAFAEL OS
- Preserva integralmente `ModularQualityGate.LINE_LIMIT_ENFORCED = False`.
- Preserva a cadeia `coding_heavy` (`Groq <-> Gemini -> Ollama local`) sem `flash-lite`.
- Nunca expõe chaves, tokens ou segredos de `.env` / `server/.env`.
