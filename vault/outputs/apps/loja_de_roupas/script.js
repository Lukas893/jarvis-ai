// ============================================================================
// ARQUIVO 2: script.js — Catálogo de Roupas, Tamanhos e Sacola Lateral
// DICA NO VS CODE: Edite a lista CATALOG_ITEMS abaixo para mudar roupas e preços!
// ============================================================================
const CATALOG_ITEMS = [
  { id: 1, name: "Jaqueta Bomber Techwear Oversized Black", cat: "jaquetas", badge: "NOVO DROP", price: 429.90, sizes: ["P", "M", "G", "GG"], img: "https://images.unsplash.com/photo-1551028719-00167b16eac5?w=900&q=85", desc: "Tecido impermeável importado de alta gramatura, zíperes selados e corte estruturado." },
  { id: 2, name: "Camiseta Heavyweight Boxy Fit 320g Off-White", cat: "camisetas", badge: "MAIS VENDIDA", price: 189.90, sizes: ["P", "M", "G", "GG"], img: "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=900&q=85", desc: "100% algodão egípcio penteado de altíssima gramatura, gola canelada de 3cm e caimento boxy." },
  { id: 3, name: "Moletom Hoodie Minimalist Luxury Charcoal", cat: "moletons", badge: "EDIÇÃO LIMITADA", price: 359.90, sizes: ["P", "M", "G", "GG"], img: "https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=900&q=85", desc: "Felpa interna aveludada 420g, capuz duplo arquitetônico sem cordão e costura invisível." },
  { id: 4, name: "Calça Cargo Alfaiataria Street Tactical", cat: "calcas", badge: "TENDÊNCIA", price: 319.90, sizes: ["38", "40", "42", "44"], img: "https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?w=900&q=85", desc: "Sarja premium com elastano, bolsos utilitários magnéticos e ajuste na barra." },
  { id: 5, name: "Camisa Linho Puro Resort Executive", cat: "camisas", badge: "ALFAIATARIA", price: 279.90, sizes: ["P", "M", "G", "GG"], img: "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=900&q=85", desc: "Linho natural respirável com corte italiano, botões em madrepérola e toque fresco." },
  { id: 6, name: "Conjunto Monocromático Essential Trench", cat: "jaquetas", badge: "COLEÇÃO VIP", price: 549.90, sizes: ["P", "M", "G"], img: "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=900&q=85", desc: "Conjunto completo de alta costura urbana com modelagem anatômica e caimento impecável." }
];

let activeCategory = 'all';
let selectedSizes = {};
let shoppingBag = [];

function renderCategoryFilters() {
  const categories = ['all', ...new Set(CATALOG_ITEMS.map(i => i.cat))];
  document.getElementById('categoryFilters').innerHTML = categories.map(cat => `
    <button class="filter-chip ${cat === activeCategory ? 'active' : ''}" onclick="selectCategory('${cat}')">
      ${cat === 'all' ? 'Todas as Peças (' + CATALOG_ITEMS.length + ')' : cat}
    </button>
  `).join('');
}
function selectCategory(cat) { activeCategory = cat; renderCategoryFilters(); renderCatalogGrid(); }
function chooseSize(id, sz) { selectedSizes[id] = sz; renderCatalogGrid(); }

function renderCatalogGrid() {
  const q = (document.getElementById('searchInput')?.value || '').toLowerCase();
  const filtered = CATALOG_ITEMS.filter(i => (activeCategory === 'all' || i.cat === activeCategory) && (!q || i.name.toLowerCase().includes(q) || i.desc.toLowerCase().includes(q)));
  document.getElementById('productsGrid').innerHTML = filtered.map(item => {
    const curSz = selectedSizes[item.id] || item.sizes[0];
    const szBtns = item.sizes.map(s => `<button class="size-btn ${curSz === s ? 'selected' : ''}" onclick="chooseSize(${item.id}, '${s}')">${s}</button>`).join('');
    return `
      <article class="product-card">
        <span class="product-badge">${item.badge}</span>
        <div class="product-img-box"><img src="${item.img}" alt="${item.name}"></div>
        <div class="product-info">
          <div>
            <div class="product-title">${item.name}</div>
            <p class="product-desc" style="margin-top:8px;">${item.desc}</p>
            <div class="size-selector"><span style="font-size:12px;color:#a1a1aa;">Tamanho:</span>${szBtns}</div>
          </div>
          <div class="product-footer">
            <div><div style="font-size:12px;color:#a1a1aa;">6x sem juros</div><div class="product-price">R$ ${item.price.toFixed(2).replace('.', ',')}</div></div>
            <button class="bag-button" onclick="addToBag(${item.id})">+ Comprar</button>
          </div>
        </div>
      </article>
    `;
  }).join('');
}

function addToBag(id) {
  const item = CATALOG_ITEMS.find(x => x.id === id);
  if (!item) return;
  shoppingBag.push({ ...item, chosenSize: selectedSizes[id] || item.sizes[0] });
  updateBagUI();
  toggleBagDrawer(true);
}
function updateBagUI() {
  document.getElementById('bagCounter').textContent = String(shoppingBag.length);
  const total = shoppingBag.reduce((s, x) => s + x.price, 0);
  document.getElementById('bagTotalValue').textContent = 'R$ ' + total.toFixed(2).replace('.', ',');
  document.getElementById('bagItemsList').innerHTML = shoppingBag.map((it, idx) => `
    <div style="display:flex;gap:12px;align-items:center;background:#16161d;padding:12px;border-radius:12px;">
      <img src="${it.img}" style="width:58px;height:58px;object-fit:cover;border-radius:8px;">
      <div style="flex:1;"><b style="font-size:14px;display:block;">${it.name}</b><span style="font-size:12px;color:#a1a1aa;">Tam: ${it.chosenSize} • R$ ${it.price.toFixed(2).replace('.', ',')}</span></div>
      <button onclick="shoppingBag.splice(${idx},1);updateBagUI();" style="background:none;border:none;color:#ef4444;cursor:pointer;font-size:18px;">✕</button>
    </div>
  `).join('') || '<p style="color:#a1a1aa;">Sua sacola está vazia.</p>';
}
function toggleBagDrawer(open) { document.getElementById('bagDrawer').classList.toggle('open', open); }
function finishOrder() {
  if (!shoppingBag.length) return alert('Adicione pelo menos 1 peça à sacola!');
  alert('✅ Pedido confirmado com sucesso! Obrigado, Senhor Lukas!');
  shoppingBag = []; updateBagUI(); toggleBagDrawer(false);
}
window.addEventListener('DOMContentLoaded', () => { renderCategoryFilters(); renderCatalogGrid(); updateBagUI(); });
