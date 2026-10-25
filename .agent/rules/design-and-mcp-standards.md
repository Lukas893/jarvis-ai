---
trigger: always_on
description: Padrões obrigatórios de UI/UX (Impeccable, Emil Kowalski, Taste-Skill v2) e uso dos servidores MCP (Playwright, Figma, REA).
---

# Regras de Design Engineering & MCP

1. **Zero UI Genérica ("AI Slop")**: Ao criar ou editar páginas web, interfaces ou dashboards, aplique as regras de `.agent/skills/impeccable/SKILL.md`, `.agent/skills/emil-design-eng/SKILL.md` e `.agent/skills/taste-skill/SKILL.md`.
2. **Qualidade de Interação e Movimento (Emil Kowalski)**:
   - Use curvas `cubic-bezier(0.23, 1, 0.32, 1)` para `--ease-out`, nunca `transition: all`, adicione `:active { transform: scale(0.97) }` em botões e nunca inicie animações de `scale(0)` (use `scale(0.95); opacity: 0`).
3. **Validação Real com Playwright MCP**: Sempre valide interfaces web renderizadas, interações e sintaxe JavaScript antes de concluir entregas de frontend.
4. **Integração Figma MCP**: Quando uma URL ou chave do Figma for fornecida, utilize o servidor MCP `figma` (`figma-developer-mcp`) autenticado via `FIGMA_API_KEY`.
