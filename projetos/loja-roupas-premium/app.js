const PRODUCTS = [
  {
    id: 1,
    title: "Jaqueta Bomber Noir Oversized",
    category: "Streetwear",
    price: 489.90,
    oldPrice: 620.00,
    rating: 4.9,
    reviews: 128,
    badge: "NOVO",
    badgeType: "new",
    sizes: ["P", "M", "G", "GG"],
    fabric: "Nylon balístico impermeável com forro acetinado térmico.",
    image: "https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=900&q=80"
  },
  {
    id: 2,
    title: "Blazer Alfaiataria Italiana Milano",
    category: "Alfaiataria",
    price: 749.90,
    oldPrice: 899.90,
    rating: 5.0,
    reviews: 94,
    badge: "-17%",
    badgeType: "sale",
    sizes: ["P", "M", "G", "GG"],
    fabric: "Lã fria Super 120s com corte slim estruturado e lapela clássica.",
    image: "https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=900&q=80"
  },
  {
    id: 3,
    title: "Vestido Midi Seda Atelier Gold",
    category: "Feminino",
    price: 599.90,
    oldPrice: null,
    rating: 4.9,
    reviews: 76,
    badge: "EXCLUSIVO",
    badgeType: "new",
    sizes: ["P", "M", "G"],
    fabric: "Toque de seda acetinada com caimento fluido e acabamento artesanal.",
    image: "https://images.unsplash.com/photo-1539008835657-9e8e9680c956?auto=format&fit=crop&w=900&q=80"
  },
  {
    id: 4,
    title: "Moletom Heavyweight Minimalist 420g",
    category: "Streetwear",
    price: 329.90,
    oldPrice: 399.90,
    rating: 4.8,
    reviews: 215,
    badge: "MAIS VENDIDO",
    badgeType: "new",
    sizes: ["P", "M", "G", "GG"],
    fabric: "100% Algodão Egípcio Felpado de alta gramatura (420g/m²).",
    image: "https://images.unsplash.com/photo-1556821840-3a63f95609a7?auto=format&fit=crop&w=900&q=80"
  },
  {
    id: 5,
    title: "Camisa Linho Puro Riviera",
    category: "Masculino",
    price: 279.90,
    oldPrice: 340.00,
    rating: 4.9,
    reviews: 142,
    badge: "-18%",
    badgeType: "sale",
    sizes: ["P", "M", "G", "GG"],
    fabric: "Linho belga respirável pré-encolhido com botões de madrepérola.",
    image: "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?auto=format&fit=crop&w=900&q=80"
  },
  {
    id: 6,
    title: "Conjunto Trench Coat & Calça Alfaiataria",
    category: "Feminino",
    price: 829.90,
    oldPrice: 990.00,
    rating: 5.0,
    reviews: 63,
    badge: "COLEÇÃO 26",
    badgeType: "new",
    sizes: ["P", "M", "G"],
    fabric: "Gabardine estruturada com resistência à água e cinto ajustável.",
    image: "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=900&q=80"
  },
  {
    id: 7,
    title: "Calça Cargo Tática Techwear V2",
    category: "Streetwear",
    price: 359.90,
    oldPrice: null,
    rating: 4.8,
    reviews: 184,
    badge: "NOVO",
    badgeType: "new",
    sizes: ["P", "M", "G", "GG"],
    fabric: "Ripstop com elastano 4-way stretch e 6 bolsos funcionais.",
    image: "https://images.unsplash.com/photo-1517445312882-bc9910d016b7?auto=format&fit=crop&w=900&q=80"
  },
  {
    id: 8,
    title: "Camiseta Pima Cotton Luxury Preta",
    category: "Masculino",
    price: 169.90,
    oldPrice: 219.90,
    rating: 4.9,
    reviews: 310,
    badge: "ESSENCIAL",
    badgeType: "new",
    sizes: ["P", "M", "G", "GG"],
    fabric: "Algodão Pima Peruano legítimo — não desbota e não forma pilling.",
    image: "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?auto=format&fit=crop&w=900&q=80"
  }
];

let state = {
  category: "Todos",
  search: "",
  sort: "featured",
  selectedSizes: {},
  wishlist: JSON.parse(localStorage.getItem("vertice_wishlist") || "[]"),
  cart: JSON.parse(localStorage.getItem("vertice_cart") || "[]"),
  coupon: null,
  discountRate: 0
};

function formatBRL(value) {
  return value.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function showToast(message) {
  const container = document.getElementById("toastContainer");
  const toast = document.createElement("div");
  toast.className = "toast";
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 3200);
}

function getSelectedSize(productId, defaultSizes) {
  if (!state.selectedSizes[productId]) {
    state.selectedSizes[productId] = defaultSizes[1] || defaultSizes[0];
  }
  return state.selectedSizes[productId];
}

function selectSize(productId, size) {
  state.selectedSizes[productId] = size;
  renderProducts();
}

function toggleWishlist(productId) {
  const idx = state.wishlist.indexOf(productId);
  if (idx >= 0) {
    state.wishlist.splice(idx, 1);
    showToast("Removido da sua lista de desejos.");
  } else {
    state.wishlist.push(productId);
    showToast("Adicionado aos favoritos!");
  }
  localStorage.setItem("vertice_wishlist", JSON.stringify(state.wishlist));
  updateBadges();
  renderProducts();
}

function addToCart(productId, customSize = null) {
  const product = PRODUCTS.find((p) => p.id === productId);
  if (!product) return;

  const size = customSize || getSelectedSize(product.id, product.sizes);
  const key = `${product.id}-${size}`;
  const existing = state.cart.find((item) => item.key === key);

  if (existing) {
    existing.qty += 1;
  } else {
    state.cart.push({
      key,
      id: product.id,
      title: product.title,
      price: product.price,
      image: product.image,
      size,
      qty: 1
    });
  }

  localStorage.setItem("vertice_cart", JSON.stringify(state.cart));
  updateBadges();
  renderCart();
  showToast(`✓ ${product.title} (Tam: ${size}) adicionado à sacola!`);
}

function changeQty(key, delta) {
  const item = state.cart.find((i) => i.key === key);
  if (!item) return;
  item.qty += delta;
  if (item.qty <= 0) {
    state.cart = state.cart.filter((i) => i.key !== key);
  }
  localStorage.setItem("vertice_cart", JSON.stringify(state.cart));
  updateBadges();
  renderCart();
}

function applyCoupon() {
  const input = document.getElementById("couponInput");
  const code = (input.value || "").trim().toUpperCase();
  if (code === "LUKAS10" || code === "PRIMEIRA10") {
    state.coupon = code;
    state.discountRate = 0.10;
    showToast(`Cupom ${code} aplicado: 10% de desconto!`);
  } else if (code === "VIP20") {
    state.coupon = code;
    state.discountRate = 0.20;
    showToast("Cupom VIP20 aplicado: 20% de desconto!");
  } else {
    showToast("Cupom inválido. Tente LUKAS10 ou VIP20.");
    return;
  }
  renderCart();
}

function updateBadges() {
  const cartCount = state.cart.reduce((acc, item) => acc + item.qty, 0);
  document.getElementById("cartCountBadge").textContent = cartCount;
  document.getElementById("wishlistCountBadge").textContent = state.wishlist.length;
}

function renderProducts() {
  const grid = document.getElementById("productGrid");
  let filtered = PRODUCTS.filter((p) => {
    const matchCat = state.category === "Todos" || p.category === state.category;
    const matchSearch =
      p.title.toLowerCase().includes(state.search.toLowerCase()) ||
      p.category.toLowerCase().includes(state.search.toLowerCase());
    return matchCat && matchSearch;
  });

  if (state.sort === "price-asc") {
    filtered.sort((a, b) => a.price - b.price);
  } else if (state.sort === "price-desc") {
    filtered.sort((a, b) => b.price - a.price);
  } else if (state.sort === "rating") {
    filtered.sort((a, b) => b.rating - a.rating);
  }

  if (filtered.length === 0) {
    grid.innerHTML = `<div style="grid-column: 1/-1; text-align:center; padding: 48px; color: var(--text-muted);">
      Nenhuma peça encontrada para este filtro.
    </div>`;
    return;
  }

  grid.innerHTML = filtered
    .map((p) => {
      const selectedSize = getSelectedSize(p.id, p.sizes);
      const isFav = state.wishlist.includes(p.id);
      const pixPrice = p.price * 0.9;

      return `
      <article class="product-card">
        <div class="product-media">
          <div class="product-badges">
            ${p.badge ? `<span class="tag-badge ${p.badgeType === "sale" ? "tag-sale" : "tag-new"}">${p.badge}</span>` : ""}
          </div>
          <button class="wishlist-btn ${isFav ? "active" : ""}" onclick="toggleWishlist(${p.id})" title="Favoritar">
            ♥
          </button>
          <img src="${p.image}" alt="${p.title}" loading="lazy" />
          <button class="quick-view-btn" onclick="openQuickView(${p.id})">
            Espiar Detalhes da Peça
          </button>
        </div>
        <div class="product-info">
          <span class="product-category">${p.category}</span>
          <h3 class="product-title">${p.title}</h3>
          <div class="product-rating">
            ★★★★★ <span>${p.rating.toFixed(1)} (${p.reviews} avaliações)</span>
          </div>
          <div class="size-selector">
            ${p.sizes
              .map(
                (s) => `
              <button class="size-chip ${selectedSize === s ? "selected" : ""}" onclick="selectSize(${p.id}, '${s}')">${s}</button>
            `
              )
              .join("")}
          </div>
          <div class="product-footer">
            <div class="price-wrap">
              ${p.oldPrice ? `<span class="old-price">${formatBRL(p.oldPrice)}</span>` : ""}
              <span class="current-price">${formatBRL(p.price)}</span>
              <span class="pix-note">${formatBRL(pixPrice)} no PIX (10% OFF)</span>
            </div>
            <button class="add-cart-btn" onclick="addToCart(${p.id})">
              + Sacola
            </button>
          </div>
        </div>
      </article>
    `;
    })
    .join("");
}

function renderCart() {
  const container = document.getElementById("cartItemsContainer");
  const subtotalEl = document.getElementById("cartSubtotal");
  const discountEl = document.getElementById("cartDiscount");
  const totalEl = document.getElementById("cartTotal");

  if (state.cart.length === 0) {
    container.innerHTML = `<div style="text-align:center; padding: 48px 16px; color: var(--text-muted);">
      Sua sacola está vazia. Explore a coleção e adicione suas peças favoritas.
    </div>`;
    subtotalEl.textContent = "R$ 0,00";
    discountEl.textContent = "- R$ 0,00";
    totalEl.textContent = "R$ 0,00";
    return;
  }

  let subtotal = 0;
  container.innerHTML = state.cart
    .map((item) => {
      const lineTotal = item.price * item.qty;
      subtotal += lineTotal;
      return `
      <div class="cart-item">
        <img src="${item.image}" alt="${item.title}" />
        <div class="cart-item-info">
          <div class="cart-item-title">${item.title}</div>
          <div class="cart-item-meta">Tamanho: <strong>${item.size}</strong> • ${formatBRL(item.price)}</div>
          <div style="display:flex; align-items:center; justify-content:space-between;">
            <div class="qty-controls">
              <button onclick="changeQty('${item.key}', -1)">−</button>
              <span>${item.qty}</span>
              <button onclick="changeQty('${item.key}', 1)">+</button>
            </div>
            <strong>${formatBRL(lineTotal)}</strong>
          </div>
        </div>
      </div>
    `;
    })
    .join("");

  const discount = subtotal * state.discountRate;
  const total = subtotal - discount;

  subtotalEl.textContent = formatBRL(subtotal);
  discountEl.textContent = `- ${formatBRL(discount)}`;
  totalEl.textContent = formatBRL(total);
}

function toggleCartDrawer(open) {
  const drawer = document.getElementById("cartDrawer");
  const overlay = document.getElementById("drawerOverlay");
  if (open) {
    drawer.classList.add("open");
    overlay.classList.add("open");
    renderCart();
  } else {
    drawer.classList.remove("open");
    overlay.classList.remove("open");
  }
}

function openQuickView(productId) {
  const p = PRODUCTS.find((item) => item.id === productId);
  if (!p) return;
  const modal = document.getElementById("quickViewModal");
  const content = document.getElementById("quickViewContent");
  const selectedSize = getSelectedSize(p.id, p.sizes);

  content.innerHTML = `
    <div class="modal-grid">
      <img src="${p.image}" alt="${p.title}" />
      <div class="modal-body">
        <span class="product-category">${p.category}</span>
        <h2 style="font-family:'Syne',sans-serif; font-size:1.6rem; margin:6px 0 12px;">${p.title}</h2>
        <p style="color:var(--text-secondary); font-size:0.92rem; margin-bottom:16px;">${p.fabric}</p>
        <div style="margin-bottom:18px;">
          <strong style="font-size:1.5rem;">${formatBRL(p.price)}</strong>
          <div style="color:var(--success); font-size:0.84rem; font-weight:600;">
            Em até 6x de ${formatBRL(p.price / 6)} sem juros ou ${formatBRL(p.price * 0.9)} no PIX
          </div>
        </div>
        <div style="display:flex; gap:12px;">
          <button class="btn-primary" style="width:100%; justify-content:center;" onclick="addToCart(${p.id}, '${selectedSize}'); closeQuickView(); toggleCartDrawer(true);">
            Adicionar à Sacola (${selectedSize})
          </button>
        </div>
      </div>
    </div>
  `;
  modal.classList.add("open");
}

function closeQuickView() {
  document.getElementById("quickViewModal").classList.remove("open");
}

function finalizeCheckout() {
  if (state.cart.length === 0) {
    showToast("Adicione pelo menos uma peça antes de finalizar o pedido!");
    return;
  }
  const subtotal = state.cart.reduce((acc, i) => acc + i.price * i.qty, 0);
  const total = subtotal * (1 - state.discountRate);
  showToast(`Pedido #VRT-${Math.floor(1000 + Math.random() * 9000)} gerado! Total: ${formatBRL(total)}`);
  state.cart = [];
  localStorage.setItem("vertice_cart", "[]");
  updateBadges();
  renderCart();
  toggleCartDrawer(false);
}

document.addEventListener("DOMContentLoaded", () => {
  renderProducts();
  updateBadges();

  document.getElementById("searchInput").addEventListener("input", (e) => {
    state.search = e.target.value;
    renderProducts();
  });

  document.getElementById("sortSelect").addEventListener("change", (e) => {
    state.sort = e.target.value;
    renderProducts();
  });

  document.querySelectorAll(".pill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".pill-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.category = btn.dataset.category;
      renderProducts();
    });
  });
});
