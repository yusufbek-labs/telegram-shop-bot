/* Shop window for the Telegram shop bot (a Telegram Mini App, no build step).
 *
 * Opens from the bot's "Browse and order" keyboard button with ?shop=<name>&lang=<xx>, shows the catalog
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
  const SVG = "http://www.w3.org/2000/svg";
  const ICONS = { plus: "M12 5v14M5 12h14", minus: "M5 12h14" };
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  const TEXT = {
    en: {
      search: "Search", addToCart: "Add to cart", done: "Done", cart: "Cart", checkout: "Place order",
      clear: "Clear", total: "Total", add: "Add", less: "One less", more: "One more", close: "Close", back: "Back",
      clearSearch: "Clear search", empty: "Nothing matches this search.", cartEmpty: "Your cart is empty.",
      browse: "Back to the shop", retry: "Try again",
      hint: "The bot will ask for your name, phone and address in the chat.",
      loadError: "Could not load the catalog. Check the connection and try again.",
      noShop: "This link has no shop in it. Open the shop from the button in the bot.",
      clearAsk: "Remove everything from the cart?", sent: "Sent to the bot",
    },
    ru: {
      search: "Поиск", addToCart: "В корзину", done: "Готово", cart: "Корзина", checkout: "Оформить заказ",
      clear: "Очистить", total: "Итого", add: "Добавить", less: "Убрать одну", more: "Добавить ещё", close: "Закрыть", back: "Назад",
      clearSearch: "Сбросить поиск", empty: "По этому запросу ничего нет.", cartEmpty: "Корзина пуста.",
      browse: "Вернуться к покупкам", retry: "Повторить",
      hint: "Имя, телефон и адрес бот спросит в чате.",
      loadError: "Не удалось загрузить каталог. Проверьте интернет и попробуйте ещё раз.",
      noShop: "В ссылке нет магазина. Откройте магазин кнопкой в боте.",
      clearAsk: "Убрать всё из корзины?", sent: "Отправлено в бот",
    },
    uz: {
      search: "Qidirish", addToCart: "Savatga", done: "Tayyor", cart: "Savat", checkout: "Buyurtma berish",
      clear: "Tozalash", total: "Jami", add: "Qo'shish", less: "Bittaga kamaytirish", more: "Yana bitta", close: "Yopish", back: "Orqaga",
      clearSearch: "Qidiruvni tozalash", empty: "Bu so'rov bo'yicha hech narsa yo'q.", cartEmpty: "Savat bo'sh.",
      browse: "Xaridga qaytish", retry: "Qayta urinish",
      hint: "Ism, telefon va manzilni bot chatda so'raydi.",
      loadError: "Katalogni yuklab bo'lmadi. Internetni tekshirib, qayta urinib ko'ring.",
      noShop: "Havolada do'kon yo'q. Do'konni botdagi tugma orqali oching.",
      clearAsk: "Savatni tozalaymizmi?", sent: "Botga yuborildi",
    },
  };

  const $ = (id) => document.getElementById(id);
  const ui = {
    app: $("app"), shopName: $("shopName"), q: $("q"), qClear: $("qClear"), tabs: $("tabs"), list: $("list"),
    empty: $("empty"), emptyText: $("emptyText"), emptyReset: $("emptyReset"),
    error: $("error"), errorText: $("errorText"), retry: $("retry"),
    sheet: $("sheet"), sheetBack: $("sheetBack"), sheetClose: $("sheetClose"), sheetScroll: $("sheetScroll"),
    sheetPhoto: $("sheetPhoto"), sheetName: $("sheetName"), sheetPrice: $("sheetPrice"), sheetDesc: $("sheetDesc"),
    sheetBar: $("sheetBar"),
    cart: $("cart"), cartBack: $("cartBack"), cartTitle: $("cartTitle"), cartClear: $("cartClear"),
    cartLines: $("cartLines"), cartSummary: $("cartSummary"), totalLabel: $("totalLabel"), cartTotal: $("cartTotal"),
    cartHint: $("cartHint"), cartEmpty: $("cartEmpty"), cartEmptyText: $("cartEmptyText"), cartBrowse: $("cartBrowse"),
    toast: $("toast"), fallbackBar: $("fallbackBar"), fallbackBtn: $("fallbackBtn"),
  };

  let catalog = null;
  let T = TEXT.en;
  let lang = "en";
  let view = "grid"; // grid | sheet | cart
  let sheetProduct = null;
  const theme = { btn: "#1c1a17", btnText: "#faf7f2" };
  const products = new Map(); // id -> product
  const cards = new Map(); // id -> the element that holds the card's "+" or counter
  const cart = new Map(); // id -> qty

  // --- helpers ---------------------------------------------------------------------------------

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function icon(name) {
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(SVG, "path");
    path.setAttribute("d", ICONS[name]);
    svg.append(path);
    return svg;
  }

  function iconButton(name, label, onClick, cls) {
    const button = el("button", cls);
    button.type = "button";
    button.setAttribute("aria-label", label);
    button.append(icon(name));
    button.addEventListener("click", onClick);
    return button;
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

  /* Shops that write each description in two languages, one per line (Uzbek, then Russian), get only
     the lines in the reader's script; anything else is shown as written. */
  function describe(text) {
    const lines = String(text || "").split("\n").map((s) => s.trim()).filter(Boolean);
    const cyrillic = (s) => /[а-яё]/i.test(s);
    const mine = lines.filter((s) => cyrillic(s) === (lang === "ru"));
    return (lines.length > 1 && mine.length ? mine : lines).join("\n");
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
    toastTimer = setTimeout(() => { ui.toast.hidden = true; }, 2400);
  }

  /* Plays a closing animation and resolves when it ends; the caller hides the node and calls the
     returned cleanup so the next opening starts from a clean state. */
  function animateOut(node, keyframes) {
    if (reducedMotion.matches || !node.animate) return Promise.resolve(() => {});
    const animation = node.animate(keyframes, { duration: 180, easing: "cubic-bezier(.4, 0, 1, 1)", fill: "forwards" });
    return animation.finished.then(() => () => animation.cancel(), () => () => animation.cancel());
  }

  // --- theme: light or dark, in the shop's own colours ---------------------------------------------

  function applyTheme() {
    const dark = inTelegram ? tg.colorScheme === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    const css = getComputedStyle(document.documentElement);
    const read = (name) => css.getPropertyValue(name).trim();
    theme.btn = read("--btn");
    theme.btnText = read("--btn-text");
    if (inTelegram) {
      const paper = read("--paper");
      if (can("6.9")) tg.setHeaderColor(paper);
      if (can("6.1")) tg.setBackgroundColor(paper);
      if (can("7.10")) tg.setBottomBarColor(paper);
    }
    if (catalog) updateMainButton();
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
    edited();
    refreshProduct(id);
    if (view === "cart") renderCart();
    updateMainButton();
  }

  function cartTotal() { let s = 0; for (const [id, q] of cart) s += products.get(id).price * q; return s; }

  // --- one cart with the chat: when the bot runs its cart API (app/api.py), the link carries its
  // address in ?api=. The window reads the bot's cart when it opens or comes back to the screen and
  // writes every change a moment after the last tap. Without the API it keeps its own cart. ----------

  const api = /^https:\/\/[A-Za-z0-9.-]+(:\d{1,5})?$/.test(params.get("api") || "") ? params.get("api") : "";
  const canSync = Boolean(inTelegram && api && tg.initData);
  const dirtyKey = () => `${storeKey()}:unsent`;
  let edits = 0; // counts local changes, so an answer that arrives after a newer tap is not applied
  let pushTimer = 0;

  function isDirty() { try { return localStorage.getItem(dirtyKey()) === "1"; } catch (e) { return false; } }
  function setDirty(on) { try { localStorage.setItem(dirtyKey(), on ? "1" : ""); } catch (e) { /* private mode */ } }

  async function callApi(method, body, keepalive) {
    const headers = { Authorization: `tma ${tg.initData}` };
    if (body) headers["Content-Type"] = "application/json";
    const res = await fetch(`${api}/api/cart`, { method, headers, body, keepalive: Boolean(keepalive), cache: "no-store" });
    if (!res.ok) throw new Error(`cart api ${res.status}`);
    return res.json();
  }

  /* The bot's cart becomes the window's; products the window does not show are left out. */
  function adopt(data) {
    if (!data || !Array.isArray(data.items)) return;
    const next = new Map();
    for (const item of data.items) {
      if (!Array.isArray(item) || item.length !== 2) continue;
      const [id, qty] = item;
      if (products.has(id) && Number.isInteger(qty) && qty > 0) next.set(id, Math.min(qty, MAX_QTY));
    }
    const changed = [...new Set([...cart.keys(), ...next.keys()])].filter((id) => cart.get(id) !== next.get(id));
    if (!changed.length) return;
    cart.clear();
    for (const [id, qty] of next) cart.set(id, qty);
    saveCart();
    changed.forEach(refreshProduct);
    if (view === "cart") renderCart();
    updateMainButton();
  }

  async function pull() {
    if (!canSync || !catalog) return;
    if (isDirty()) { push(); return; } // changes from last time have not reached the bot yet
    const since = edits;
    try {
      const data = await callApi("GET");
      if (since === edits) adopt(data);
    } catch (e) { /* offline: the window's own cart stays */ }
  }

  async function push(keepalive) {
    clearTimeout(pushTimer);
    if (!canSync) return;
    const since = edits;
    try {
      const data = await callApi("PUT", JSON.stringify({ v: 1, items: [...cart].slice(0, MAX_LINES) }), keepalive);
      if (since === edits) { setDirty(false); adopt(data); }
    } catch (e) { /* sent again after the next change or when the window comes back */ }
  }

  function edited() {
    edits += 1;
    if (!canSync) return;
    setDirty(true);
    clearTimeout(pushTimer);
    pushTimer = setTimeout(push, 300);
  }

  // --- quantity controls ---------------------------------------------------------------------------

  function counter(product, qty, cls) {
    const box = el("div", cls);
    box.append(
      iconButton("minus", T.less, () => setQty(product.id, qty - 1)),
      el("span", "n", String(qty)),
      iconButton("plus", T.more, () => setQty(product.id, qty + 1)),
    );
    return box;
  }

  function cardControl(product) {
    const qty = cart.get(product.id) || 0;
    if (qty) return counter(product, qty, "counter");
    return iconButton("plus", `${T.add}: ${product.name}`, () => setQty(product.id, 1), "fab");
  }

  function sheetControls(product) {
    const qty = cart.get(product.id) || 0;
    if (!qty) {
      const add = el("button", "primary split");
      add.type = "button";
      add.append(el("span", "", T.addToCart), el("span", "num", money(product.price)));
      add.addEventListener("click", () => setQty(product.id, 1));
      return [add];
    }
    const done = el("button", "primary", T.done);
    done.type = "button";
    done.addEventListener("click", closeTop);
    return [counter(product, qty, "stepper"), done];
  }

  function refreshProduct(id) {
    const product = products.get(id);
    const slot = cards.get(id);
    if (slot) slot.replaceChildren(cardControl(product));
    if (view === "sheet" && sheetProduct && sheetProduct.id === id) ui.sheetBar.replaceChildren(...sheetControls(product));
  }

  // --- catalog ---------------------------------------------------------------------------------------

  function picture(frame, src, name, lazy) {
    const safe = safeImage(src);
    const letter = () => frame.append(el("span", "letter", (name || "?").trim().charAt(0).toUpperCase()));
    if (!safe) { letter(); return; }
    const img = el("img");
    img.alt = "";
    img.decoding = "async";
    if (lazy) img.loading = "lazy";
    img.addEventListener("load", () => img.classList.add("ok"));
    img.addEventListener("error", () => { img.remove(); if (!frame.querySelector("img")) letter(); });
    img.src = safe;
    frame.append(img);
  }

  function renderCard(product) {
    const card = el("article", "card");
    const open = el("button", "open");
    open.type = "button";
    const ph = el("span", "ph frame");
    picture(ph, product.thumb || product.image, product.name, true);
    open.append(ph, el("span", "price", money(product.price)), el("span", "name", product.name));
    open.addEventListener("click", () => openSheet(product));
    const zone = el("div", "ctl-zone");
    const slot = el("div", "ctl");
    zone.append(slot);
    card.append(open, zone);
    cards.set(product.id, slot);
    refreshProduct(product.id);
    return card;
  }

  function renderList() {
    const words = fold(ui.q.value.trim()).split(/\s+/).filter(Boolean);
    unpinTab();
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
      for (const p of items) grid.append(renderCard(p));
      ui.list.append(title, grid);
      shown += items.length;
    }
    ui.empty.hidden = shown > 0;
    ui.tabs.hidden = Boolean(words.length);
    spy();
  }

  function renderTabs() {
    ui.tabs.replaceChildren();
    for (const cat of catalog.categories) {
      const tab = el("button", "tab", cat.name[lang] || cat.name.en);
      tab.type = "button";
      tab.dataset.cat = String(cat.id);
      tab.addEventListener("click", () => {
        haptic.select();
        pinnedTab = cat.id;
        const target = $(`cat-${cat.id}`);
        if (target) {
          const top = target.getBoundingClientRect().top + window.scrollY - ui.tabs.offsetHeight - 16;
          window.scrollTo({ top, behavior: reducedMotion.matches ? "auto" : "smooth" });
        }
        markTab(cat.id);
      });
      ui.tabs.append(tab);
    }
  }

  function markTab(catId) {
    for (const tab of ui.tabs.children) {
      const on = tab.dataset.cat === String(catId);
      if (on && !tab.classList.contains("on")) tab.scrollIntoView({ inline: "center", block: "nearest" });
      tab.classList.toggle("on", on);
    }
  }

  /* The tab follows the section under the tab bar. A tab the user tapped stays selected until they scroll
     by hand: the last sections are often too short to reach the tab bar, and the page would otherwise
     light up the section above the one they asked for. */
  let pinnedTab = null;
  const unpinTab = () => { pinnedTab = null; };

  let spyQueued = false;
  function spy() {
    if (spyQueued) return;
    spyQueued = true;
    requestAnimationFrame(() => {
      spyQueued = false;
      if (pinnedTab !== null) { markTab(pinnedTab); return; }
      const titles = ui.list.querySelectorAll(".section-title");
      if (!titles.length) return;
      const scroller = document.documentElement;
      const atEnd = window.scrollY > 0 && window.scrollY + window.innerHeight >= scroller.scrollHeight - 4;
      let current = titles[0];
      if (atEnd) {
        current = titles[titles.length - 1];
      } else {
        const line = ui.tabs.offsetHeight + 40;
        for (const title of titles) if (title.getBoundingClientRect().top <= line) current = title;
      }
      markTab(current.id.slice(4));
    });
  }

  function renderSkeleton() {
    const grid = el("div", "grid skeleton");
    for (let i = 0; i < 6; i++) {
      const card = el("div", "card");
      card.append(el("span", "ph frame"), el("span", "bar"), el("span", "bar"));
      grid.append(card);
    }
    ui.list.replaceChildren(grid);
  }

  // --- product sheet ---------------------------------------------------------------------------------

  function openSheet(product) {
    haptic.tap();
    sheetProduct = product;
    ui.sheetPhoto.replaceChildren();
    // the grid picture is already loaded: show it at once and let the large one fade in over it
    const small = safeImage(product.thumb);
    if (small && small !== product.image) picture(ui.sheetPhoto, small, product.name, false);
    picture(ui.sheetPhoto, product.image || product.thumb, product.name, false);
    ui.sheetName.textContent = product.name;
    ui.sheetPrice.textContent = money(product.price);
    ui.sheetDesc.textContent = describe(product.description);
    ui.sheetDesc.hidden = !ui.sheetDesc.textContent;
    ui.sheetBar.replaceChildren(...sheetControls(product));
    ui.sheetBack.hidden = ui.sheet.hidden = false;
    ui.sheetScroll.scrollTop = 0;
    setView("sheet");
  }

  /* Pull the sheet down to close it, as with Telegram's own sheets. */
  function enableSheetDrag() {
    let startY = 0;
    let dy = 0;
    let dragging = false;
    ui.sheet.addEventListener("touchstart", (e) => {
      dragging = ui.sheetScroll.scrollTop <= 0 && e.touches.length === 1;
      startY = e.touches[0].clientY;
      dy = 0;
    }, { passive: true });
    ui.sheet.addEventListener("touchmove", (e) => {
      if (!dragging) return;
      dy = e.touches[0].clientY - startY;
      if (dy <= 0) { dragging = dy === 0; ui.sheet.style.transform = ""; return; }
      e.preventDefault();
      ui.sheet.style.transform = `translateY(${dy}px)`;
      ui.sheetBack.style.opacity = String(Math.max(0, 1 - dy / 480));
    }, { passive: false });
    const end = () => {
      if (!dragging) return;
      dragging = false;
      if (dy > 96) { closeTop(); return; }
      ui.sheet.style.transition = "transform .2s ease-out";
      ui.sheet.style.transform = "";
      ui.sheetBack.style.opacity = "";
      setTimeout(() => { ui.sheet.style.transition = ""; }, 200);
    };
    ui.sheet.addEventListener("touchend", end);
    ui.sheet.addEventListener("touchcancel", end);
  }

  // --- cart page -------------------------------------------------------------------------------------

  function renderCart() {
    ui.cartLines.replaceChildren();
    for (const [id, qty] of cart) {
      const p = products.get(id);
      const line = el("li", "line");
      const thumb = el("span", "thumb frame");
      picture(thumb, p.thumb || p.image, p.name, false);
      const meta = el("div");
      meta.append(el("div", "line-name", p.name), el("div", "line-price num", money(p.price * qty)));
      if (qty > 1) meta.append(el("div", "line-each num", `${qty} × ${money(p.price)}`));
      line.append(thumb, meta, counter(p, qty, "stepper small"));
      ui.cartLines.append(line);
    }
    const empty = cart.size === 0;
    ui.cartLines.hidden = ui.cartSummary.hidden = ui.cartHint.hidden = ui.cartClear.hidden = empty;
    ui.cartEmpty.hidden = !empty;
    ui.cartTotal.textContent = money(cartTotal());
  }

  function openCart() {
    haptic.tap();
    renderCart();
    ui.cart.hidden = false;
    ui.cart.scrollTop = 0;
    setView("cart");
  }

  let closing = false;
  async function closeTop() {
    if (closing) return;
    closing = true;
    try {
      if (view === "cart") {
        const cleanup = await animateOut(ui.cart, [{ transform: "translateX(0)" }, { transform: "translateX(100%)" }]);
        ui.cart.hidden = true;
        cleanup();
        setView(ui.sheet.hidden ? "grid" : "sheet");
      } else if (view === "sheet") {
        const from = ui.sheet.style.transform || "translateY(0)";
        const [a, b] = await Promise.all([
          animateOut(ui.sheet, [{ transform: from }, { transform: "translateY(100%)" }]),
          animateOut(ui.sheetBack, [{ opacity: getComputedStyle(ui.sheetBack).opacity }, { opacity: 0 }]),
        ]);
        ui.sheet.hidden = ui.sheetBack.hidden = true;
        ui.sheet.style.transform = ui.sheetBack.style.opacity = "";
        a();
        b();
        sheetProduct = null;
        setView("grid");
      }
    } finally {
      closing = false;
    }
  }

  function setView(next) {
    view = next;
    document.body.style.overflow = next === "grid" ? "" : "hidden";
    if (can("6.1")) { next === "grid" ? tg.BackButton.hide() : tg.BackButton.show(); }
    updateMainButton();
  }

  // --- main button: the cart total on the shop, "Place order" in the cart ------------------------

  let mainAction = null;
  function onMain() { if (mainAction) mainAction(); }

  function updateMainButton() {
    let text = "";
    if (cart.size && view !== "sheet") {
      text = `${view === "cart" ? T.checkout : T.cart} · ${money(cartTotal())}`;
    }
    mainAction = view === "cart" ? submit : openCart;
    if (inTelegram) {
      if (text) tg.MainButton.setParams({ text, color: theme.btn, text_color: theme.btnText, is_visible: true, is_active: true });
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
      clearTimeout(pushTimer); // the order carries the cart itself
      cart.clear();
      saveCart();
      setDirty(false);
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
    ui.qClear.setAttribute("aria-label", T.clearSearch);
    ui.emptyText.textContent = T.empty;
    ui.emptyReset.textContent = T.clearSearch;
    ui.retry.textContent = T.retry;
    ui.sheetClose.setAttribute("aria-label", T.close);
    ui.cartBack.setAttribute("aria-label", T.back);
    ui.cartTitle.textContent = T.cart;
    ui.cartClear.textContent = T.clear;
    ui.totalLabel.textContent = T.total;
    ui.cartHint.textContent = T.hint;
    ui.cartEmptyText.textContent = T.cartEmpty;
    ui.cartBrowse.textContent = T.browse;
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
    renderTabs();
    renderList();
    updateMainButton();
    ui.app.removeAttribute("aria-busy");
    pull(); // the saved cart shows at once; the bot's cart replaces it when it arrives
  }

  function clearSearch() {
    ui.q.value = "";
    ui.qClear.hidden = true;
    renderList();
  }

  function start() {
    lang = pickLang("en");
    T = TEXT[lang];
    applyTexts();
    if (inTelegram) {
      document.documentElement.dataset.tg = "1";
      tg.ready();
      tg.expand();
      if (can("7.7")) tg.disableVerticalSwipes();
      tg.MainButton.onClick(onMain);
      if (can("6.1")) tg.BackButton.onClick(closeTop);
      tg.onEvent("themeChanged", applyTheme);
      tg.onEvent("activated", pull); // back from a minimised window: the chat may have changed the cart
    } else {
      window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applyTheme);
    }
    applyTheme();
    enableSheetDrag();
    ui.fallbackBtn.addEventListener("click", onMain);
    ui.sheetBack.addEventListener("click", closeTop);
    document.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", closeTop));
    ui.cartClear.addEventListener("click", () => {
      const clear = (ok) => {
        if (!ok) return;
        const ids = [...cart.keys()];
        cart.clear();
        saveCart();
        edited();
        ids.forEach(refreshProduct);
        renderCart();
        updateMainButton();
        haptic.warn();
      };
      if (can("6.2")) tg.showConfirm(T.clearAsk, clear); else clear(window.confirm(T.clearAsk));
    });
    ui.q.addEventListener("input", () => { ui.qClear.hidden = !ui.q.value; window.scrollTo(0, 0); renderList(); });
    ui.qClear.addEventListener("click", () => { clearSearch(); ui.q.focus(); });
    ui.emptyReset.addEventListener("click", clearSearch);
    ui.q.addEventListener("keydown", (e) => { if (e.key === "Enter") ui.q.blur(); });
    window.addEventListener("scroll", spy, { passive: true });
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") pull();
      else if (isDirty()) push(true); // the window may be closing: send the last change on its way
    });
    // a hand on the page (finger, wheel, keys) hands the tab bar back to the scroll position
    for (const type of ["touchstart", "wheel", "keydown"]) window.addEventListener(type, unpinTab, { passive: true });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeTop(); });
    const run = () => load().catch((err) => {
      ui.list.replaceChildren();
      ui.errorText.textContent = err.message && err.message !== "Failed to fetch" ? err.message : T.loadError;
      ui.retry.hidden = !shop; // trying again cannot fix a link without a shop
      ui.error.hidden = false;
    });
    ui.retry.addEventListener("click", run);
    run();
  }

  start();
})();
