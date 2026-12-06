/* Shop window for the Telegram shop bot (a Telegram Mini App, no build step).
 *
 * Opens from the bot's "Open the shop" keyboard button with ?shop=<name>&lang=<xx>, shows the catalog
 * exported by scripts/export_webapp.py and sends the cart back to the bot with Telegram.WebApp.sendData.
 * Only product ids and quantities are sent: the bot prices the order from its own database.
 */
(() => {
  "use strict";

  const tg = window.Telegram && window.Telegram.WebApp;
  const inTelegram = Boolean(tg && tg.platform && tg.platform !== "unknown");
  const can = (version) => inTelegram && tg.isVersionAtLeast && tg.isVersionAtLeast(version);
  const params = new URLSearchParams(location.search);
  const shop = (params.get("shop") || "").toLowerCase().replace(/[^a-z0-9_-]/g, "").slice(0, 32);
  const MAX_QTY = 99;
  const MAX_LINES = 50;

  const TEXT = {
    en: {
      search: "Search", add: "Add", cart: "Cart", checkout: "Place order", clear: "Clear", total: "Total",
      empty: "Nothing found", cartEmpty: "Your cart is empty", retry: "Try again", added: "Added to cart",
      hint: "Next, the bot asks for your name, phone and address right in the chat.",
      loadError: "Could not load the catalog. Check the connection and try again.",
      noShop: "This link has no shop in it. Open the shop from the button in the bot.",
      clearAsk: "Remove everything from the cart?", sent: "Sent to the bot",
    },
    ru: {
      search: "Поиск", add: "В корзину", cart: "Корзина", checkout: "Оформить заказ", clear: "Очистить", total: "Итого",
      empty: "Ничего не нашлось", cartEmpty: "Корзина пуста", retry: "Повторить", added: "Добавлено в корзину",
      hint: "Дальше бот спросит имя, телефон и адрес прямо в чате.",
      loadError: "Не удалось загрузить каталог. Проверьте интернет и попробуйте ещё раз.",
      noShop: "В ссылке нет магазина. Откройте магазин кнопкой в боте.",
      clearAsk: "Убрать всё из корзины?", sent: "Отправлено в бот",
    },
    uz: {
      search: "Qidirish", add: "Savatga", cart: "Savat", checkout: "Buyurtma berish", clear: "Tozalash", total: "Jami",
      empty: "Hech narsa topilmadi", cartEmpty: "Savat bo'sh", retry: "Qayta urinish", added: "Savatga qo'shildi",
      hint: "Keyin bot ismingiz, telefon va manzilingizni chatning o'zida so'raydi.",
      loadError: "Katalogni yuklab bo'lmadi. Internetni tekshirib, qayta urinib ko'ring.",
      noShop: "Havolada do'kon yo'q. Do'konni botdagi tugma orqali oching.",
      clearAsk: "Savatdagi hamma narsa olib tashlansinmi?", sent: "Botga yuborildi",
    },
  };

  const $ = (id) => document.getElementById(id);
  const ui = {
    app: $("app"), shopName: $("shopName"), q: $("q"), qClear: $("qClear"), chips: $("chips"), list: $("list"),
    empty: $("empty"), error: $("error"), errorText: $("errorText"), retry: $("retry"),
    sheet: $("sheet"), sheetBack: $("sheetBack"), sheetImg: $("sheetImg"), sheetPrice: $("sheetPrice"),
    sheetName: $("sheetName"), sheetDesc: $("sheetDesc"), sheetAction: $("sheetAction"),
    cart: $("cart"), cartTitle: $("cartTitle"), cartClear: $("cartClear"), cartLines: $("cartLines"),
    totalLabel: $("totalLabel"), cartTotal: $("cartTotal"), cartHint: $("cartHint"),
    toast: $("toast"), fallbackBar: $("fallbackBar"), fallbackBtn: $("fallbackBtn"),
  };

  let catalog = null;
  let T = TEXT.en;
  let lang = "en";
  let view = "grid"; // grid | sheet | cart
  let sheetProduct = null;
  const products = new Map(); // id -> product
  const cards = new Map(); // id -> {act, ph}
  const cart = new Map(); // id -> qty

  // --- helpers ---------------------------------------------------------------------------------

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function pickLang(fallback) {
    const asked = (params.get("lang") || "").toLowerCase();
    if (TEXT[asked]) return asked;
    const tgLang = ((inTelegram && tg.initDataUnsafe && tg.initDataUnsafe.user && tg.initDataUnsafe.user.language_code) || "")
      .toLowerCase().split("-")[0];
    if (["ru", "uk", "be"].includes(tgLang)) return "ru";
    if (TEXT[tgLang]) return tgLang;
    return TEXT[fallback] ? fallback : "en";
  }

  function money(cents) {
    const cur = catalog.currency;
    let units = Math.floor(Math.abs(cents) / 100);
    const rest = Math.abs(cents) % 100;
    let amount;
    if (cur.decimals === 0) {
      if (rest >= 50) units += 1;
      amount = String(units).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    } else {
      amount = `${units}.${String(rest).padStart(2, "0")}`;
    }
    const sign = cents < 0 ? "-" : "";
    return cur.after ? `${sign}${amount} ${cur.symbol}` : `${sign}${cur.symbol}${amount}`;
  }

  function safeImage(src) {
    if (typeof src !== "string") return null;
    return /^https:\/\//.test(src) || /^img\/[a-z0-9_-]+\/\d+\.jpg$/.test(src) ? src : null;
  }

  function fold(text) {
    return String(text || "").toLowerCase().replace(/ё/g, "е").replace(/[‘’ʻʼ`´]/g, "'");
  }

  const haptic = {
    tap() { if (can("6.1")) tg.HapticFeedback.impactOccurred("light"); },
    select() { if (can("6.1")) tg.HapticFeedback.selectionChanged(); },
    ok() { if (can("6.1")) tg.HapticFeedback.notificationOccurred("success"); },
    warn() { if (can("6.1")) tg.HapticFeedback.notificationOccurred("warning"); },
  };

  let toastTimer = 0;
  function toast(text) {
    ui.toast.textContent = text;
    ui.toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { ui.toast.hidden = true; }, 1600);
  }

  // --- cart ------------------------------------------------------------------------------------

  const storeKey = () => `cart:${shop}`;

  function loadCart() {
    try {
      const saved = JSON.parse(localStorage.getItem(storeKey()) || "{}");
      for (const [id, qty] of Object.entries(saved)) {
        const n = Number(id);
        if (products.has(n) && Number.isInteger(qty) && qty > 0) cart.set(n, Math.min(qty, MAX_QTY));
      }
    } catch (e) { /* a broken saved cart is just an empty one */ }
  }

  function saveCart() {
    try { localStorage.setItem(storeKey(), JSON.stringify(Object.fromEntries(cart))); } catch (e) { /* private mode */ }
  }

  function setQty(id, qty) {
    const before = cart.get(id) || 0;
    qty = Math.max(0, Math.min(MAX_QTY, qty));
    if (qty > before && !before && cart.size >= MAX_LINES) return;
    if (qty === before) { if (qty === MAX_QTY) haptic.warn(); return; }
    if (qty) cart.set(id, qty); else cart.delete(id);
    qty > before ? haptic.tap() : haptic.select();
    saveCart();
    refreshProduct(id);
    if (view === "cart") renderCart();
    updateMainButton();
  }

  function cartCount() { let n = 0; for (const q of cart.values()) n += q; return n; }
  function cartTotal() { let s = 0; for (const [id, q] of cart) s += products.get(id).price * q; return s; }

  // --- add button / stepper ----------------------------------------------------------------------

  function actionFor(product, big) {
    const qty = cart.get(product.id) || 0;
    if (!qty) {
      const add = el("button", "add");
      add.type = "button";
      add.append(el("span", "", big ? `${T.add} · ${money(product.price)}` : money(product.price)), el("span", "plus", "+"));
      add.addEventListener("click", (e) => {
        e.stopPropagation();
        setQty(product.id, 1);
        if (!big) toast(`${T.added}: ${product.name}`);
      });
      return add;
    }
    const box = el("div", "stepper");
    const minus = el("button", "", "−");
    const plus = el("button", "", "+");
    minus.type = plus.type = "button";
    minus.setAttribute("aria-label", "−1");
    plus.setAttribute("aria-label", "+1");
    minus.addEventListener("click", (e) => { e.stopPropagation(); setQty(product.id, qty - 1); });
    plus.addEventListener("click", (e) => { e.stopPropagation(); setQty(product.id, qty + 1); });
    box.append(minus, el("span", "qty", big ? `${qty} × ${money(product.price)}` : String(qty)), plus);
    box.addEventListener("click", (e) => e.stopPropagation());
    return box;
  }

  function refreshProduct(id) {
    const product = products.get(id);
    const card = cards.get(id);
    if (card) {
      card.act.replaceChildren(actionFor(product, false));
      const qty = cart.get(id) || 0;
      let badge = card.ph.querySelector(".badge");
      if (qty && !badge) { badge = el("span", "badge"); card.ph.append(badge); }
      if (badge) { if (qty) badge.textContent = `×${qty}`; else badge.remove(); }
    }
    if (view === "sheet" && sheetProduct && sheetProduct.id === id) {
      ui.sheetAction.replaceChildren(actionFor(product, true));
    }
  }

  // --- catalog grid ----------------------------------------------------------------------------

  function photo(container, src, name) {
    const safe = safeImage(src);
    if (!safe) { container.append(el("span", "letter", (name || "?").trim().charAt(0).toUpperCase())); return; }
    const img = el("img");
    img.alt = "";
    img.loading = "lazy";
    img.decoding = "async";
    img.addEventListener("load", () => img.classList.add("ok"));
    img.addEventListener("error", () => { img.remove(); container.prepend(el("span", "letter", name.charAt(0).toUpperCase())); });
    img.src = safe;
    container.prepend(img);
  }

  function renderCard(product) {
    const card = el("article", "card");
    const ph = el("div", "ph");
    photo(ph, product.thumb || product.image, product.name);
    const info = el("div", "info");
    info.append(el("div", "name", product.name));
    const act = el("div", "act");
    card.append(ph, info, act);
    card.addEventListener("click", () => openSheet(product));
    cards.set(product.id, { act, ph });
    refreshProduct(product.id);
    return card;
  }

  function renderList() {
    const query = fold(ui.q.value.trim());
    const words = query.split(/\s+/).filter(Boolean);
    ui.list.replaceChildren();
    cards.clear();
    let shown = 0;
    for (const cat of catalog.categories) {
      const catName = cat.name[lang] || cat.name.en;
      const items = catalog.products.filter((p) => p.category === cat.id && words.every(
        (w) => fold(`${p.name} ${p.description} ${catName}`).includes(w)));
      if (!items.length) continue;
      const title = el("h2", "section-title", catName);
      title.id = `cat-${cat.id}`;
      const grid = el("div", "grid");
      items.forEach((p, i) => {
        const card = renderCard(p);
        card.style.animationDelay = `${Math.min(i, 8) * 30}ms`;
        grid.append(card);
      });
      ui.list.append(title, grid);
      shown += items.length;
    }
    ui.empty.textContent = T.empty;
    ui.empty.hidden = shown > 0;
    ui.chips.hidden = Boolean(words.length);
    spy();
  }

  function renderChips() {
    ui.chips.replaceChildren();
    for (const cat of catalog.categories) {
      const chip = el("button", "chip", cat.name[lang] || cat.name.en);
      chip.type = "button";
      chip.dataset.cat = String(cat.id);
      chip.addEventListener("click", () => {
        haptic.select();
        const target = $(`cat-${cat.id}`);
        if (target) {
          const offset = document.querySelector(".top").offsetHeight + 4;
          window.scrollTo({ top: target.getBoundingClientRect().top + window.scrollY - offset, behavior: "smooth" });
        }
        markChip(cat.id);
      });
      ui.chips.append(chip);
    }
  }

  function markChip(catId) {
    for (const chip of ui.chips.children) {
      const on = chip.dataset.cat === String(catId);
      if (on && !chip.classList.contains("on")) chip.scrollIntoView({ inline: "center", block: "nearest", behavior: "smooth" });
      chip.classList.toggle("on", on);
    }
  }

  let spyQueued = false;
  function spy() {
    if (spyQueued) return;
    spyQueued = true;
    requestAnimationFrame(() => {
      spyQueued = false;
      const line = document.querySelector(".top").offsetHeight + 24;
      let current = null;
      for (const title of ui.list.querySelectorAll(".section-title")) {
        if (title.getBoundingClientRect().top <= line) current = title.id.slice(4);
      }
      const first = ui.list.querySelector(".section-title");
      markChip(current || (first && first.id.slice(4)));
    });
  }

  function renderSkeleton() {
    const grid = el("div", "grid skeleton");
    for (let i = 0; i < 6; i++) {
      const card = el("div", "card");
      card.append(el("div", "ph"), el("div", "line"), el("div", "line short"));
      grid.append(card);
    }
    ui.list.replaceChildren(grid);
  }

  // --- product sheet and cart page -----------------------------------------------------------------

  function openSheet(product) {
    haptic.tap();
    sheetProduct = product;
    const src = safeImage(product.image || product.thumb);
    ui.sheetImg.hidden = !src;
    if (src) ui.sheetImg.src = src; else ui.sheetImg.removeAttribute("src");
    ui.sheetPrice.textContent = money(product.price);
    ui.sheetName.textContent = product.name;
    ui.sheetDesc.textContent = product.description;
    ui.sheetAction.replaceChildren(actionFor(product, true));
    ui.sheetBack.hidden = ui.sheet.hidden = false;
    ui.sheet.scrollTop = 0;
    setView("sheet");
  }

  function renderCart() {
    ui.cartLines.replaceChildren();
    for (const [id, qty] of cart) {
      const p = products.get(id);
      const line = el("div", "line");
      const thumb = safeImage(p.thumb || p.image);
      if (thumb) { const img = el("img"); img.alt = ""; img.src = thumb; line.append(img); } else line.append(el("div", "thumb"));
      const meta = el("div", "meta");
      meta.append(el("div", "name", p.name), el("div", "total", money(p.price * qty)));
      if (qty > 1) meta.append(el("div", "sum", `${qty} × ${money(p.price)}`));
      line.append(meta, actionFor(p, false));
      ui.cartLines.append(line);
    }
    const empty = cart.size === 0;
    ui.cartLines.hidden = empty;
    ui.cartClear.hidden = empty;
    ui.cartHint.textContent = empty ? T.cartEmpty : T.hint;
    ui.cartTotal.textContent = money(cartTotal());
    ui.totalLabel.parentElement.hidden = empty;
  }

  function openCart() {
    haptic.tap();
    renderCart();
    ui.cart.hidden = false;
    ui.cart.scrollTop = 0;
    setView("cart");
  }

  function closeTop() {
    if (view === "cart") {
      ui.cart.hidden = true;
      setView(ui.sheet.hidden ? "grid" : "sheet");
    } else if (view === "sheet") {
      ui.sheet.hidden = ui.sheetBack.hidden = true;
      sheetProduct = null;
      setView("grid");
    }
  }

  function setView(next) {
    view = next;
    document.body.style.overflow = next === "grid" ? "" : "hidden";
    if (can("6.1")) { next === "grid" ? tg.BackButton.hide() : tg.BackButton.show(); }
    updateMainButton();
  }

  // --- main button: "Cart · total" on the shop, "Place order" in the cart -------------------------

  let mainAction = null;
  function onMain() { if (mainAction) mainAction(); }

  function updateMainButton() {
    let text = "";
    if (cart.size) {
      text = view === "cart"
        ? `${T.checkout} · ${money(cartTotal())}`
        : `${T.cart} (${cartCount()}) · ${money(cartTotal())}`;
    }
    mainAction = view === "cart" ? submit : openCart;
    if (inTelegram) {
      if (text) tg.MainButton.setParams({ text, is_visible: true, is_active: true });
      else tg.MainButton.hide();
    } else {
      ui.fallbackBar.hidden = !text;
      ui.fallbackBtn.textContent = text;
      document.body.classList.toggle("has-bar", Boolean(text));
    }
  }

  function submit() {
    const items = [...cart].slice(0, MAX_LINES).map(([id, qty]) => [id, qty]);
    if (!items.length) return;
    const payload = JSON.stringify({ v: 1, shop, items });
    haptic.ok();
    if (inTelegram) {
      cart.clear();
      saveCart();
      tg.sendData(payload); // Telegram closes the window and hands the cart to the bot
    } else {
      console.log("sendData", payload);
      toast(`${T.sent}: ${payload}`);
    }
  }

  // --- start -------------------------------------------------------------------------------------

  function applyTexts() {
    document.documentElement.lang = lang;
    ui.q.placeholder = T.search;
    ui.cartTitle.textContent = T.cart;
    ui.cartClear.textContent = T.clear;
    ui.totalLabel.textContent = T.total;
    ui.retry.textContent = T.retry;
  }

  async function load() {
    ui.error.hidden = true;
    renderSkeleton();
    if (!shop) throw new Error(T.noShop);
    const res = await fetch(`catalogs/${shop}.json`, { cache: "no-cache" });
    if (!res.ok) throw new Error(T.loadError);
    catalog = await res.json();
    lang = pickLang(catalog.language);
    T = TEXT[lang];
    applyTexts();
    for (const p of catalog.products) products.set(p.id, p);
    document.title = catalog.name;
    ui.shopName.textContent = catalog.name;
    loadCart();
    renderChips();
    renderList();
    updateMainButton();
    ui.app.removeAttribute("aria-busy");
  }

  function start() {
    lang = pickLang("en");
    T = TEXT[lang];
    applyTexts();
    if (inTelegram) {
      document.documentElement.dataset.tg = "1";
      tg.ready();
      tg.expand();
      if (can("6.1")) { tg.setHeaderColor("secondary_bg_color"); tg.setBackgroundColor("secondary_bg_color"); }
      if (can("7.7")) tg.disableVerticalSwipes();
      tg.MainButton.onClick(onMain);
      if (can("6.1")) tg.BackButton.onClick(closeTop);
    }
    ui.fallbackBtn.addEventListener("click", onMain);
    ui.sheetBack.addEventListener("click", closeTop);
    document.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", closeTop));
    ui.cartClear.addEventListener("click", () => {
      const clear = (ok) => {
        if (!ok) return;
        const ids = [...cart.keys()];
        cart.clear();
        saveCart();
        ids.forEach(refreshProduct);
        renderCart();
        updateMainButton();
        haptic.warn();
      };
      if (can("6.2")) tg.showConfirm(T.clearAsk, clear); else clear(window.confirm(T.clearAsk));
    });
    ui.q.addEventListener("input", () => { ui.qClear.hidden = !ui.q.value; window.scrollTo(0, 0); renderList(); });
    ui.qClear.addEventListener("click", () => { ui.q.value = ""; ui.qClear.hidden = true; renderList(); ui.q.focus(); });
    ui.q.addEventListener("keydown", (e) => { if (e.key === "Enter") ui.q.blur(); });
    window.addEventListener("scroll", spy, { passive: true });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeTop(); });
    const run = () => load().catch((err) => {
      ui.list.replaceChildren();
      ui.errorText.textContent = err.message && err.message !== "Failed to fetch" ? err.message : T.loadError;
      ui.error.hidden = false;
    });
    ui.retry.addEventListener("click", run);
    run();
  }

  start();
})();
