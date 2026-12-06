"""Catalog: categories and the live product card (one message, flipped with ◀️ ▶️)."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.callbacks import AddToCart, Browse, CardAct, Cat, Item, Menu
from app.config import Settings
from app.formatting import product_card
from app.handlers.common import swap
from app.i18n import t
from app.keyboards import customer as kb
from app.menus import NAMES
from app.repositories import CatalogRepo
from app.services.cart import CartService, ProductUnavailable

router = Router(name="catalog")

# The card each customer looked at last, so the cart can offer "Continue shopping" right there.
_last_card: dict[int, Browse] = {}
LAST_CARD_MAX = 10_000


def last_card(user_id: int) -> Browse | None:
    return _last_card.get(user_id)


def _remember_card(user_id: int, cat_id: int, pos: int) -> None:
    _last_card.pop(user_id, None)
    if len(_last_card) >= LAST_CARD_MAX:
        _last_card.pop(next(iter(_last_card)))  # the longest unused one
    _last_card[user_id] = Browse(cat=cat_id, pos=pos)


async def _show_categories(event: Message | CallbackQuery, lang: str, session: AsyncSession) -> None:
    cats = await CatalogRepo(session).categories()
    if not cats:
        await swap(event, t(lang, "catalog_empty"), kb.back_to_menu(lang))
        return
    await swap(event, t(lang, "catalog_title"), kb.categories(lang, cats))


async def render_card(event: Message | CallbackQuery, lang: str, session: AsyncSession, settings: Settings,
                      user_id: int, cat_id: int, pos: int) -> None:
    """Show product number `pos` (wrapping around) of the category in the live shop message."""
    repo = CatalogRepo(session)
    products = await repo.products(cat_id) if await repo.category(cat_id) else []
    if not products:
        await swap(event, t(lang, "category_empty"), kb.after_products(lang))
        return
    pos %= len(products)
    product = products[pos]
    cart = await CartService(session).view(user_id)
    in_cart = next((line.quantity for line in cart.lines if line.product_id == product.id), 0)
    markup = kb.product_browser(lang, cat_id, pos, len(products), product.id, in_cart, cart, settings.currency)
    _remember_card(user_id, cat_id, pos)
    await swap(event, product_card(lang, product, settings.currency), markup, photo=product.image_url)


async def position_in_category(session: AsyncSession, cat_id: int, product_id: int, fallback: int) -> int:
    """Where the product sits now: the list may have changed since the button was drawn."""
    ids = [p.id for p in await CatalogRepo(session).products(cat_id)]
    return ids.index(product_id) if product_id in ids else fallback


@router.message(Command(*NAMES["catalog"]))
async def cmd_catalog(message: Message, state: FSMContext, lang: str, session: AsyncSession) -> None:
    await state.clear()
    await _show_categories(message, lang, session)


@router.callback_query(Menu.filter(F.action == "catalog"))
async def open_catalog(cb: CallbackQuery, lang: str, session: AsyncSession) -> None:
    await cb.answer()
    await _show_categories(cb, lang, session)


@router.callback_query(Cat.filter())
async def open_category(cb: CallbackQuery, callback_data: Cat, lang: str, session: AsyncSession,
                        settings: Settings) -> None:
    await cb.answer()
    await render_card(cb, lang, session, settings, cb.from_user.id, callback_data.id, 0)


@router.callback_query(Browse.filter())
async def browse(cb: CallbackQuery, callback_data: Browse, lang: str, session: AsyncSession,
                 settings: Settings) -> None:
    await cb.answer()
    await render_card(cb, lang, session, settings, cb.from_user.id, callback_data.cat, callback_data.pos)


@router.callback_query(CardAct.filter(F.action.in_({"add", "inc", "dec"})))
async def card_action(cb: CallbackQuery, callback_data: CardAct, lang: str, session: AsyncSession,
                      settings: Settings) -> None:
    uid, pid, cat = cb.from_user.id, callback_data.product_id, callback_data.cat
    svc = CartService(session)
    toast = None
    try:
        if callback_data.action == "dec":
            await svc.change_quantity(uid, pid, -1)
        else:
            product = await svc.add(uid, pid)
            if callback_data.action == "add":
                toast = t(lang, "added_to_cart", name=product.name)
    except ProductUnavailable:
        await cb.answer(t(lang, "product_unavailable"), show_alert=True)
        await render_card(cb, lang, session, settings, uid, cat, callback_data.pos)
        return
    await cb.answer(toast)
    pos = await position_in_category(session, cat, pid, callback_data.pos)
    await render_card(cb, lang, session, settings, uid, cat, pos)


@router.callback_query(Item.filter())
async def open_item(cb: CallbackQuery, callback_data: Item, lang: str, session: AsyncSession,
                    settings: Settings) -> None:
    product = await CatalogRepo(session).product(callback_data.product_id)
    if product is None or not product.is_active:
        await cb.answer(t(lang, "product_unavailable"), show_alert=True)
        return
    await cb.answer()
    pos = await position_in_category(session, product.category_id, product.id, 0)
    await render_card(cb, lang, session, settings, cb.from_user.id, product.category_id, pos)


@router.callback_query(AddToCart.filter())
async def add_to_cart(cb: CallbackQuery, callback_data: AddToCart, lang: str, session: AsyncSession) -> None:
    try:
        product = await CartService(session).add(cb.from_user.id, callback_data.product_id)
    except ProductUnavailable:
        await cb.answer(t(lang, "product_unavailable"), show_alert=True)
        return
    await cb.answer(t(lang, "added_to_cart", name=product.name))
