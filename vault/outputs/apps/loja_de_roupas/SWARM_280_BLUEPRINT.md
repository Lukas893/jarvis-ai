# 🐝 Blueprint Gerado pela IA do RAFAEL (OpenRouter/openrouter/free)

- **Tema:** loja de roupas
- **Nível de Engenharia Atual:** Nível 1 (31 XP)

## Plano Arquitetural
1. Defina variáveis CSS personalizadas para a identidade visual da marca (cores primária/secundária, gradiente de fundo) e um sistema de grid responsivo com variáveis para o cabeçalho, navegação, grade de produtos, painel do carrinho e rodapé.  
2. Crie uma estrutura HTML5 semântica: `<header>` com logo e busca, `<nav>` com links de categorias, `<main>` contendo `<section id="product-grid">` para cartões de produtos (imagem, título, preço, botão “Adicionar”) e `<aside id="cart">` para itens do carrinho, controles de quantidade e total.  
3. Utilize módulos JavaScript simples: `Store` (array de produtos com `id`, `name`, `price`, `image`, `category`), `Cart` (estado `{items:[], total}` com `add`, `remove`, `clear`), e `UI` (manipuladores de eventos e funções de renderização).  
4. Renderize cartões de produtos dinamicamente via `Store.products.map(...).innerHTML`, cada cartão com `data-id` e ouvinte de clique que dispara `Cart.add(productId)` e atualiza a interface do carrinho.  
5. Implemente as funções do `Cart.add(id)`, `Cart.remove(id)`, `Cart.clear()` para manipular estado, persistir em `localStorage`, atualizar total e recarregar a visualização do carrinho.  
6. Associe funções interativas: clique no botão “Adicionar” atualiza badge do carrinho e alterna a visibilidade da barra lateral, botões de incremento/decremento modificam quantidade, e “Finalizar” abre um modal de resumo do pedido.  
7. Utilize consultas de mídia (`768px`, `480px`) para empilhar grade de produtos e painel do carrinho, ocultando o carrinho em dispositivos móveis até que o botão de alternância seja pressionado.  
8. Garanta acessibilidade com labels ARIA, semântica HTML adequada e navegação por teclado para controles do carrinho, além de logs de console para depuração.
