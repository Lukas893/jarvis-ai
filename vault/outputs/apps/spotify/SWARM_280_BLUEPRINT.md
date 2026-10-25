# 🐝 Blueprint Gerado pela IA do RAFAEL (OpenRouter/openrouter/free)

- **Tema:** spotify
- **Nível de Engenharia Atual:** Nível 2 (71 XP)

## Plano Arquitetural
1. **Identidade visual:** Defina variáveis CSS personalizadas para as cores da marca verde `#1DB954`, preto `#191414` e branco `#FFFFFF`; importe a fonte do Google Fonts “Circular Std”; utilize marcação semântica (`<header>`, `<nav>`, `<section>`, `<footer>`) com Flexbox para a navegação e CSS Grid para o layout de cartões de produtos.

2. **Layout de componentes:** Crie um `<header>` fixo contendo o `<img id="logo">` do Spotify e um `<nav>` com links “Home”, “Browse”, “Premium”; adicione uma classe de ocultação de rolagem que esconde o cabeçalho ao rolar para baixo.

3. **Carrossel da seção hero:** Construa um `<section id="hero">` de largura total com transições de fundo de imagens deslizantes de capa de álbum; programe a avançar automática a cada 4 segundos; sobreponha um título “Sua música, ilimitada” e um botão de chamada para ação “Comece a ouvir”.

4. **Grade de navegação e lista de reprodução:** Renderize um `<section id="browse">` usando CSS Grid (`repeat(auto-fit, minmax(160px,1fr))`) para cards de gênero; cada card exibe uma imagem, um título e uma transformação sutil ao passar o mouse; adicione um `<section id="playlist">` que mapeia dados de itens de lista de reprodução (capa, título, artista).

5. **Dados, estado e persistência:** Defina constantes de array `playlists` e `tracks` com dados de exemplo; exponha um objeto de estado simples `{ currentTrack, isPlaying, favorites = new Set() }`; armazene o conjunto de favoritos em `localStorage` sob a chave “spotify-favorites”.

6. **Comportamentos JavaScript interativos:** A classe de ocultação de rolagem do cabeçalho alterna ao rolar; links de navegação disparam rolamento suave; cliques em cards de gênero carregam a lista de reprodução correspondente; cliques em itens da lista de reprodução acionam um stub de player de áudio (botão de play/pause, atualização de `currentTrack`); o botão de estrela alterna o conjunto de favoritos com uma pequena animação; botão de alternância de tema alterna as variáveis CSS entre claro e escuro.

7. **Stub do player de áudio:** Crie uma barra inferior fixa com botões “anterior”, “play”, “próximo”; exibe o título e o artista da `currentTrack`; placeholder para visualização de forma de onda; o play/pause atualiza `isPlaying` e registra ações no console.

8. **Responsividade e acessibilidade:** Utilize marcação semântica, atribua `aria-label` aos botões e permita navegação por teclado; consultas de mídia ajustam a grade e os tamanhos da fonte para mobile (< 768 px) empilhando colunas, e para desktop expandindo o carrossel hero.
