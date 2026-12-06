"""Orders from the shop window (Telegram Mini App, webapp/): the cart arrives as web_app_data.

The window sends only product ids and quantities. Anyone can send any data with a modified client,
so the payload is checked strictly and every price comes from the database, never from the window.
"""
from __future__ import annotations

import json

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.formatting import cart_text
from app.handlers.checkout import begin_checkout
from app.i18n import t
from app.services.cart import MAX_QTY, CartService, ProductUnavailable

router = Router(name="webapp")

MAX_LINES = 50
MAX_ID = 2**63


def parse_items(raw: str | None, allow_empty: bool = False) -> list[tuple[int, int]] | None:
    """{"v": 1, "items": [[product_id, qty], ...]} -> [(product_id, qty)], or None if anything is off.
    An order needs at least one line; the cart API also takes an empty list (the window was cleared)."""
    try:
        data = json.loads(raw or "")
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("v") != 1:
        return None
    items = data.get("items")
    if not isinstance(items, list) or not (0 if allow_empty else 1) <= len(items) <= MAX_LINES:
        return None
    cart: dict[int, int] = {}
    for item in items:
        if not (isinstance(item, list) and len(item) == 2 and all(type(x) is int for x in item)):
            return None
        product_id, qty = item
        if not (0 <= product_id < MAX_ID and 1 <= qty <= MAX_QTY):
            return None
        cart[product_id] = qty
    return list(cart.items())


@router.message(F.web_app_data)
async def got_cart(message: Message, state: FSMContext, lang: str, session: AsyncSession, settings: Settings) -> None:
    items = parse_items(message.web_app_data.data)
    if items is None:
        await message.answer(t(lang, "webapp_bad"))
        return
    await state.clear()  # the window's cart replaces whatever step the chat was at
    uid = message.from_user.id
    svc = CartService(session)
    await svc.clear(uid)
    skipped = 0
    for product_id, qty in items:
        try:
            await svc.add(uid, product_id, qty)
        except ProductUnavailable:
            skipped += 1
    view = await svc.view(uid)
    if view.is_empty:
        await message.answer(t(lang, "webapp_nothing"))
        return
    text = cart_text(lang, view, settings.currency)
    if skipped:
        text += f"\n\n{t(lang, 'webapp_skipped')}"
    await message.answer(text)
    await begin_checkout(message, state, lang, session, settings, uid)
