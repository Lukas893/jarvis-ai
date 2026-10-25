# Diretrizes de Engenharia, Design UI/UX & Servidores MCP — Rafael System

Este projeto está configurado com os padrões internacionais de Design Engineering, UI/UX Anti-Slop e Servidores MCP (Playwright, Figma e REA). Todos os agentes de IA (Antigravity, Claude, Gemini e os 280 Agentes do `the_agency_orchestrator.py`) devem seguir estas diretrizes.

---

## 1. Repositórios de Skills e Padrões Integrados

As 18 skills oficiais estão instaladas em `.agent/skills/`, `.agents/skills/`, `server/design_skills/` e `~/.gemini/antigravity-cli/skills/`:

### A. Impeccable UI/UX Standards (`pbakaus/impeccable`)
- **Localização**: [`.agent/skills/impeccable/SKILL.md`](file:///C:/Users/LUCAS/Documents/Projetos/Projeto%20Jarvis/rafael-system/.agent/skills/impeccable/SKILL.md) e [`server/design_skills/impeccable/`](file:///C:/Users/LUCAS/Documents/Projetos/Projeto%20Jarvis/rafael-system/server/design_skills/impeccable)
- **Modos de Superfície**:
  - **Persuade** (Landing pages, marketing, vendas): Design autoral com ponto de vista forte, tipografia expressiva e prova real.
  - **Operate** (Dashboards, painéis, ferramentas, HUD): Escaneabilidade, precisão, densidade funcional e velocidade de operação acima de ornamentos.
  - **Read** (Documentação, artigos, relatórios): Hierarquia tipográfica, ritmo vertical e conforto de leitura.
  - **Experience** (Portfólios, showcases interativos): O artefato/produto lidera desde a primeira dobra.
- **Referências**: 25+ playbooks em `.agent/skills/impeccable/reference/` (`audit.md`, `critique.md`, `polish.md`, `craft-floor.md`, `harden.md`, `typeset.md`, `colorize.md`, `layout.md`).

### B. Emil Kowalski Design Engineering (`emilkowalski/skills`)
- **Localização**: [`.agent/skills/emil-design-eng/SKILL.md`](file:///C:/Users/LUCAS/Documents/Projetos/Projeto%20Jarvis/rafael-system/.agent/skills/emil-design-eng/SKILL.md) + 13 skills especializadas (`animate-expo`, `animation-performance`, `animation-vocabulary`, `apple-design`, `ask-sonner`, `break-ui`, `find-animation-opportunities`, `improve-animations`, `mobile-native`, `pick-ui-library`, `prototype`, `review-animations`, `write-swift`).
- **Regras Obrigatórias de Interação e Animação**:
  - **Nunca use `transition: all`**: Especifique exatamente `transition: transform 200ms cubic-bezier(0.23, 1, 0.32, 1), opacity 200ms ease`.
  - **Curvas Customizadas**:
    - `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)` (entradas/saídas rápidas e responsivas)
    - `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)` (movimento em tela)
    - `--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1)` (gavetas e modais estilo iOS)
  - **Feedback Tátil**: Botões interativos devem ter `:active { transform: scale(0.97); }`.
  - **Nunca animar de `scale(0)`**: Use `transform: scale(0.95); opacity: 0`.
  - **Ações de alta frequência (100+ vezes/dia, atalhos de teclado)**: Zero animação de abertura para resposta instantânea.

### C. Taste Skill v2 — Anti-Slop Frontend (`Leonxlnx/taste-skill`)
- **Localização**: [`.agent/skills/taste-skill/SKILL.md`](file:///C:/Users/LUCAS/Documents/Projetos/Projeto%20Jarvis/rafael-system/.agent/skills/taste-skill/SKILL.md) e [`server/design_skills/taste-skill/`](file:///C:/Users/LUCAS/Documents/Projetos/Projeto%20Jarvis/rafael-system/server/design_skills/taste-skill)
- **Diretrizes Anti-Slop**:
  - Proibido layout clichê de IA (headline centralizada genérica + 3 cards com ícones em quadrados coloridos + gradientes roxos aleatórios + números inventados).
  - Para sortear direções de arte baseadas no estudo de 247 sites premiados (Awwwards / One Page Love):
    ```bash
    node .agent/skills/taste-skill/scripts/draw.mjs --sector <sector> --brief "<resumo>" --sections hero,features,proof,pricing,cta --options 3
    ```
  - Para inspecionar o resultado renderizado no navegador real:
    ```bash
    node .agent/skills/taste-skill/scripts/inspect.mjs <url-ou-arquivo>
    ```

---

## 2. Servidores MCP Ativos (`mcp_config.json` / `.mcp.json`)

1. **`playwright` (`@playwright/mcp`)**:
   - Automação de navegador (Microsoft Edge / Chromium), captura de screenshots, inspeção de DOM/acessibilidade, testes E2E e validação visual de páginas criadas.
2. **`figma` (`figma-developer-mcp`)**:
   - Extração direta de layouts, componentes, variáveis/tokens e imagens de arquivos do Figma via `FIGMA_API_KEY` configurada em `server/.env` ou `mcp_config.json`.
3. **`rea` (`rea-agents` — `morluto/rea`)**:
   - Engenharia reversa e análise estática/dinâmica de pacotes JS/Electron, binários PE/ELF, bancos SQLite e APKs (207 ferramentas MCP / 153 comandos CLI).
