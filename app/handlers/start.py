"""/start, main menu, help, language switch, /myorders, /cancel."""
from __future__ import annotations

from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.callbacks import Lang, Menu
from app.config import Settings
from app.i18n import LANGS, t
from app.keyboards import customer as kb
from app.repositories import OrderRepo, UserRepo
from app.handlers.common import show, swap
from app.menus import NAMES, set_chat_menu
from app.formatting import status_label
from app.services.money import format_money

router = Router(name="start")


def _help(lang: str, is_admin_user: bool) -> str:
    return t(lang, "help") + (t(lang, "help_admin") if is_admin_user else "")


@router.message(Command(*NAMES["start"]))
async def cmd_start(message: Message, state: FSMContext, lang: str, settings: Settings) -> None:
    await state.clear()
    if message.from_user.id in settings.admin_ids:
        await set_chat_menu(message.bot, message.from_user.id, lang, admin=True)
    welcome = t(lang, "welcome", shop=escape(settings.shop_name))
    if settings.demo_mode:
        welcome += f"\n\n{t(lang, 'demo_note')}"
    if settings.webapp_url:  # a message of its own: one message cannot carry both keyboards
        await message.answer(t(lang, "webapp_hint"), reply_markup=kb.shop_keyboard(lang, settings.webapp_link(lang)))
    await message.answer(f"{welcome}\n\n{t(lang, 'menu_title')}:", reply_markup=kb.main_menu(lang))


@router.message(Command(*NAMES["help"]))
async def cmd_help(message: Message, lang: str, settings: Settings) -> None:
    is_admin_user = message.from_user.id in settings.admin_ids
    await message.answer(_help(lang, is_admin_user), reply_markup=kb.main_menu(lang))


@router.message(Command(*NAMES["cancel"]))
async def cmd_cancel(message: Message, state: FSMContext, lang: str, settings: Settings) -> None:
    await state.clear()
    await message.answer(t(lang, "cancelled"), reply_markup=kb.resting_keyboard(lang, settings))
    await message.answer(t(lang, "menu_title"), reply_markup=kb.main_menu(lang))


@router.message(Command(*NAMES["language"]))
async def cmd_language(message: Message, lang: str) -> None:
    await message.answer(t(lang, "language_prompt"), reply_markup=kb.languages())


@router.callback_query(Lang.filter())
async def set_language(cb: CallbackQuery, callback_data: Lang, session: AsyncSession, settings: Settings) -> None:
    if callback_data.code not in LANGS:
        await cb.answer(t("en", "stale_button"))
        return
    await UserRepo(session).set_language(cb.from_user.id, callback_data.code)
    new = callback_data.code
    await show(cb, f"{t(new, 'language_set')}\n\n{t(new, 'menu_title')}:", kb.main_menu(new))
    # the command menu follows the language picked here, not the Telegram app's
    await set_chat_menu(cb.bot, cb.from_user.id, new, admin=cb.from_user.id in settings.admin_ids)
    if settings.webapp_url:  # the shop button carries the language: hand out one in the new language
        await cb.message.answer(t(new, "webapp_hint"), reply_markup=kb.shop_keyboard(new, settings.webapp_link(new)))


@router.callback_query(Menu.filter(F.action.in_({"home", "help", "language", "orders"})))
async def menu_action(cb: CallbackQuery, callback_data: Menu, state: FSMContext, lang: str,
                      session: AsyncSession, settings: Settings) -> None:
    action = callback_data.action
    await cb.answer()
    if action == "home":
        await state.clear()
        await swap(cb, f"{t(lang, 'welcome', shop=escape(settings.shop_name))}\n\n{t(lang, 'menu_title')}:", kb.main_menu(lang))
    elif action == "help":
        await swap(cb, _help(lang, cb.from_user.id in settings.admin_ids), kb.back_to_menu(lang))
    elif action == "language":
        await swap(cb, t(lang, "language_prompt"), kb.languages())
    else:  # orders
        await swap(cb, await _my_orders(lang, session, settings, cb.from_user.id), kb.back_to_menu(lang))


@router.message(Command(*NAMES["myorders"]))
async def cmd_my_orders(message: Message, state: FSMContext, lang: str, session: AsyncSession,
                        settings: Settings) -> None:
    await state.clear()
    await swap(message, await _my_orders(lang, session, settings, message.from_user.id), kb.back_to_menu(lang))


async def _my_orders(lang: str, session: AsyncSession, settings: Settings, user_id: int) -> str:
    orders = await OrderRepo(session).list(user_id=user_id, limit=10)
    if not orders:
        return t(lang, "my_orders_empty")
    lines = [
        t(lang, "order_line", id=o.id, status=status_label(lang, o.status),
          total=format_money(o.total_cents, settings.currency))
        for o in orders
    ]
    return t(lang, "my_orders_title") + "\n\n" + "\n".join(lines)
