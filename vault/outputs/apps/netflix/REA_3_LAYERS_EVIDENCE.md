# 🔬 Dossiê REA (`morluto/rea` + `replica-skill`) — 3 Camadas: Netflix

- **Pedido Original:** `clonar netflix`
- **Entidade Limpa Extraída:** `Netflix` (`streaming_video_platform`)
- **Arquivos Gerados:** `index.html`, `styles.css`, `script.js`

## Camada ① TELA (UI Fiel ao App Original)
- Dark Cinema `#141414`, logo oficial `#E50914`, navbar inteligente que escurece no scroll, Hero Billboard em tela cheia e fileiras horizontais com hover cards.

## Camada ② LÓGICA (`script.js`)
- Busca instantânea em tempo real, filtros funcionais por categoria, 'Minha Lista' e 'Continuar Assistindo' persistidos em `localStorage`, e Modal de Player Real com 4 servidores.

## Camada ③ DADOS (APIs Públicas Ao Vivo)
- Conectado via `fetch()` a **TVMaze API**, **Apple/iTunes Media API** (com stream de vídeo MP4/M4V oficial) e **Jikan MyAnimeList API**.
