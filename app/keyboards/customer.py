from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    WebAppInfo,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.callbacks import Browse, CardAct, Cat, CartAct, Confirm, Item, Lang, Menu, Pay
from app.config import Settings
from app.db.models import Category, Product
from app.i18n import t
from app.services.cart import CartLine, CartView
from app.services.money import Currency, format_money
from app.services.orders import PAYMENT_METHODS

NOOP = CartAct(action="noop")  # for labels that only show something (counter, quantity)


def _btn(text: str, data: CallbackData) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data.pack())


def main_menu(lang: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t(lang, "btn_catalog"), callback_data=Menu(action="catalog"))
    b.button(text=t(lang, "btn_cart"), callback_data=Menu(action="cart"))
    b.button(text=t(lang, "btn_search"), callback_data=Menu(action="search"))
    b.button(text=t(lang, "btn_orders"), callback_data=Menu(action="orders"))
    b.button(text=t(lang, "btn_language"), callback_data=Menu(action="language"))
    b.button(text=t(lang, "btn_help"), callback_data=Menu(action="help"))
    b.adjust(2, repeat=True)
    return b.as_markup()


def back_to_menu(lang: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t(lang, "btn_menu"), callback_data=Menu(action="home"))
    return b.as_markup()


def categories(lang: str, cats: list[Category]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for c in cats:
        b.button(text=c.name(lang), callback_data=Cat(id=c.id))
    b.adjust(2, repeat=True)
    b.row(*back_to_menu(lang).inline_keyboard[0])
    return b.as_markup()


def product_browser(lang: str, cat_id: int, pos: int, count: int, product_id: int, in_cart: int,
                    cart: CartView, currency: Currency | str) -> InlineKeyboardMarkup:
    """The live shop card: flip through the category, change the quantity, see the cart total."""
    rows = []
    if count > 1:
        rows.append([
            _btn("◀️", Browse(cat=cat_id, pos=(pos - 1) % count)),
            _btn(f"{pos + 1} / {count}", NOOP),
            _btn("▶️", Browse(cat=cat_id, pos=(pos + 1) % count)),
        ])
    here = dict(cat=cat_id, pos=pos, product_id=product_id)
    if in_cart:
        rows.append([
            _btn("➖", CardAct(action="dec", **here)),
            _btn(t(lang, "btn_in_cart", qty=in_cart), NOOP),
            _btn("➕", CardAct(action="inc", **here)),
        ])
    else:
        rows.append([_btn(t(lang, "btn_add"), CardAct(action="add", **here))])
    if not cart.is_empty:
        items = sum(line.quantity for line in cart.lines)
        label = t(lang, "btn_cart_total", count=items, total=format_money(cart.total_cents, currency))
        rows.append([_btn(label, Menu(action="cart"))])
    rows.append([_btn(t(lang, "btn_categories"), Menu(action="catalog")), _btn(t(lang, "btn_menu"), Menu(action="home"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def search_results(lang: str, products: list[Product], currency: Currency | str) -> InlineKeyboardMarkup:
    rows = [[_btn(f"{p.name} · {format_money(p.price_cents, currency)}", Item(product_id=p.id))] for p in products]
    rows.append([_btn(t(lang, "btn_search_again"), Menu(action="search")), _btn(t(lang, "btn_catalog"), Menu(action="catalog"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def after_products(lang: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t(lang, "btn_back"), callback_data=Menu(action="catalog"))
    b.button(text=t(lang, "btn_cart"), callback_data=Menu(action="cart"))
    b.adjust(2, repeat=True)
    return b.as_markup()


def after_search(lang: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t(lang, "btn_search_again"), callback_data=Menu(action="search"))
    b.button(text=t(lang, "btn_catalog"), callback_data=Menu(action="catalog"))
    b.button(text=t(lang, "btn_cart"), callback_data=Menu(action="cart"))
    b.adjust(2, 1)
    return b.as_markup()


def cart(lang: str, lines: list[CartLine], back: Browse | None = None) -> InlineKeyboardMarkup:
    """back: the product card the customer came from, for "Continue shopping"."""
    b = InlineKeyboardBuilder()
    for line in lines:
        pid = line.product_id
        b.button(text="➖", callback_data=CartAct(action="dec", product_id=pid))
        b.button(text=f"{line.name[:14]} · {line.quantity}", callback_data=CartAct(action="noop", product_id=pid))
        b.button(text="➕", callback_data=CartAct(action="inc", product_id=pid))
        b.button(text="✖️", callback_data=CartAct(action="del", product_id=pid))
    if lines:
        b.adjust(4, repeat=True)
    if lines:
        b.row(*_buttons(
            (t(lang, "btn_checkout"), CartAct(action="checkout")),
            (t(lang, "btn_clear"), CartAct(action="clear")),
        ))
    shop = _btn(t(lang, "btn_continue"), back) if back else _btn(t(lang, "btn_catalog"), Menu(action="catalog"))
    b.row(shop, _btn(t(lang, "btn_menu"), Menu(action="home")))
    return b.as_markup()


def _buttons(*pairs):
    return [_btn(text, cb) for text, cb in pairs]


def shop_keyboard(lang: str, url: str) -> ReplyKeyboardMarkup:
    """The shop window button under the message box. Only a keyboard button lets the window send
    the cart back to the bot (Telegram.WebApp.sendData), so it is not an inline button."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t(lang, "btn_webapp"), web_app=WebAppInfo(url=url))]],
        resize_keyboard=True,
        is_persistent=True,
    )


def resting_keyboard(lang: str, settings: Settings) -> ReplyKeyboardMarkup | ReplyKeyboardRemove:
    """What sits under the message box when no step needs its own keyboard."""
    return shop_keyboard(lang, settings.webapp_link(lang)) if settings.webapp_url else ReplyKeyboardRemove()


def phone_request(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t(lang, "btn_share_phone"), request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def payment(lang: str, with_transfer: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for method in PAYMENT_METHODS:
        if method == "transfer" and not with_transfer:
            continue
        b.button(text=t(lang, f"payment_{method}"), callback_data=Pay(method=method))
    b.adjust(1, repeat=True)
    return b.as_markup()


def confirm(lang: str, ctx: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t(lang, "btn_confirm"), callback_data=Confirm(ctx=ctx, ok=True))
    b.button(text=t(lang, "btn_cancel"), callback_data=Confirm(ctx=ctx, ok=False))
    b.adjust(2, repeat=True)
    return b.as_markup()


def languages() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🇬🇧 English", callback_data=Lang(code="en"))
    b.button(text="🇷🇺 Русский", callback_data=Lang(code="ru"))
    b.button(text="🇺🇿 O'zbekcha", callback_data=Lang(code="uz"))
    b.adjust(1, repeat=True)
    return b.as_markup()
