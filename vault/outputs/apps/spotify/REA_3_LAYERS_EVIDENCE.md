# 🔬 Dossiê REA (`morluto/rea`) — 3 Camadas: Spotify Web Player

- **Pedido Original:** `clona o spotify`
- **Arquivos Gerados:** `index.html`, `styles.css`, `script.js`

## Camada ① TELA (Layout Oficial Spotify Desktop Dark `#000000` / `#121212` / `#1DB954`)
- Sidebar esquerda com *Início*, *Buscar*, *Sua Biblioteca*, *Músicas Curtidas* e 5 playlists criadas;
- Área central com saudação dinâmica, *Tocadas Recentemente*, *Álbuns em Alta*, *Artistas Populares* e Tabela de Faixas;
- Barra inferior fixa de `90px` com capa, artista, controles de transporte, barra de progresso real e volume.

## Camada ② LÓGICA (`<audio id="spotify-audio-engine">`)
- Reprodução real de áudio `.m4a` / `.mp3` no navegador, busca instantânea em tempo real e persistência de *Músicas Curtidas* em `localStorage`.

## Camada ③ DADOS (`iTunes Music Search API`)
- Conectado a `https://itunes.apple.com/search?term=...&media=music&entity=song&limit=30&country=BR` com `previewUrl` de áudio real.
