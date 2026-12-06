"""Product search: /search, the menu button, and the query step."""
from __future__ import annotations

from html import escape

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.callbacks import Menu
from app.config import Settings
from app.handlers.catalog import position_in_category, render_card
from app.handlers.common import swap
from app.i18n import t
from app.keyboards import customer as kb
from app.menus import NAMES
from app.services.catalog import search_products
from app.services.money import format_money
from app.services.validation import clean_query
from app.states import Search

router = Router(name="search")

TEXT = F.text & ~F.text.startswith("/")
MAX_RESULTS = 10  # buttons in one results message


async def _ask(message: Message, state: FSMContext, lang: str) -> None:
    await state.set_state(Search.query)
    await message.answer(t(lang, "search_prompt"))


async def _search(message: Message, query: str, state: FSMContext, lang: str, session: AsyncSession,
                  settings: Settings) -> None:
    query = clean_query(query)
    if query is None:
        await message.answer(t(lang, "search_invalid"))
        return
    await state.clear()
    found = await search_products(session, query)
    safe_query = escape(query)
    if not found:
        await message.answer(t(lang, "search_nothing", query=safe_query), reply_markup=kb.after_search(lang))
        return
    if len(found) == 1:  # straight to the product
        product = found[0]
        pos = await position_in_category(session, product.category_id, product.id, 0)
        await render_card(message, lang, session, settings, message.from_user.id, product.category_id, pos)
        return
    shown = found[:MAX_RESULTS]
    lines = [f"• {escape(p.name)} — {format_money(p.price_cents, settings.currency)}" for p in shown]
    text = t(lang, "search_results", query=safe_query, count=len(found)) + "\n\n" + "\n".join(lines)
    if len(found) > len(shown):
        text += "\n\n" + t(lang, "search_more", shown=len(shown))
    await message.answer(text, reply_markup=kb.search_results(lang, shown, settings.currency))


@router.message(Command(*NAMES["search"]))
async def cmd_search(message: Message, command: CommandObject, state: FSMContext, lang: str,
                     session: AsyncSession, settings: Settings) -> None:
    await state.clear()
    if command.args:
        await _search(message, command.args, state, lang, session, settings)
    else:
        await _ask(message, state, lang)


@router.callback_query(Menu.filter(F.action == "search"))
async def open_search(cb: CallbackQuery, state: FSMContext, lang: str) -> None:
    """The button turns its own message into the prompt, so repeated taps leave no trail of menus."""
    await cb.answer()
    await state.set_state(Search.query)
    await swap(cb, t(lang, "search_prompt"), kb.back_to_menu(lang))


@router.message(Search.query, TEXT)
async def got_query(message: Message, state: FSMContext, lang: str, session: AsyncSession,
                    settings: Settings) -> None:
    await _search(message, message.text, state, lang, session, settings)
