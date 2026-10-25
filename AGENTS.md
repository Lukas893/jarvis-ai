# AGENTS.md — Instruções Globais de Agentes (Antigravity, Claude, Gemini & Enxame 280 Agentes)

Consulte também [`GEMINI.md`](file:///C:/Users/LUCAS/Documents/Projetos/Projeto%20Jarvis/rafael-system/GEMINI.md) para detalhes completos.

## Skills Ativas em `.agent/skills/`
- `impeccable` — Padrões de UI/UX, modos de superfície (`Persuade`, `Operate`, `Read`, `Experience`), auditoria e refinamento visual (`pbakaus/impeccable`).
- `taste-skill` (`design-taste-frontend`) — Direção de arte anti-slop baseada em 247 sites premiados, com gerador `scripts/draw.mjs` e inspetor `scripts/inspect.mjs` (`Leonxlnx/taste-skill`).
- `emil-design-eng` + 13 skills de engenharia de design e animação (`emilkowalski/skills`):
  - `animate`, `animate-expo`, `animation-performance`, `animation-vocabulary`, `apple-design`, `ask-sonner`, `break-ui`, `find-animation-opportunities`, `improve-animations`, `mobile-native`, `pick-ui-library`, `prototype`, `review-animations`, `write-swift`.
- `reverse-engineer-anything` — Engenharia reversa e análise de artefatos com `morluto/rea` (`rea-agents`).

## Servidores MCP Configurados (`.mcp.json` e `~/.gemini/config/mcp_config.json`)
- **`playwright`**: `@playwright/mcp` (`--browser msedge --caps vision,pdf`) para automação web, testes e validação visual.
- **`figma`**: `figma-developer-mcp` (`--stdio --env server/.env`) para leitura de arquivos e componentes do Figma via `FIGMA_API_KEY`.
- **`rea`**: `rea-agents` (`rea mcp`) para inspeção arquitetural e engenharia reversa.
