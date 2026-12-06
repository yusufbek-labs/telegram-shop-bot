"""Dispatcher / bot construction (kept separate from main so tests can reuse it)."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeChat, ChatMemberUpdated, ErrorEvent
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.handlers import build_router
from app.i18n import t
from app.middlewares import DbMiddleware, ThrottleMiddleware

if TYPE_CHECKING:
    from app.sheets import SheetsSync

log = logging.getLogger(__name__)


def build_dispatcher(settings: Settings, sessionmaker: async_sessionmaker[AsyncSession],
                     sheets: SheetsSync | None = None) -> Dispatcher:
    # Extra kwargs become workflow data, injectable into handlers by name.
    dp = Dispatcher(storage=MemoryStorage(), settings=settings, sessionmaker=sessionmaker, sheets=sheets)
    dp.update.outer_middleware(ThrottleMiddleware(settings.flood_per_minute, exempt=settings.admin_ids))
    dp.update.outer_middleware(DbMiddleware(sessionmaker, settings.default_language))
    # The shop works in private chats only: in a group, order details would be visible to everyone.
    dp.message.filter(F.chat.type == ChatType.PRIVATE)
    dp.callback_query.filter(F.message.chat.type == ChatType.PRIVATE)
    dp.my_chat_member.register(_leave_group, F.chat.type != ChatType.PRIVATE)
    dp.include_router(build_router())

    @dp.errors()
    async def on_error(event: ErrorEvent, lang: str = "en") -> bool:
        update = event.update
        # Buttons pressed while the bot was offline arrive after Telegram's answer window;
        # there is nothing to show the user, so skip them without a traceback.
        if (
            update.callback_query
            and isinstance(event.exception, TelegramBadRequest)
            and "query is too old" in str(event.exception)
        ):
            log.info("skipped expired button press from user %s", update.callback_query.from_user.id)
            return True
        log.exception("unhandled error while processing update", exc_info=event.exception)
        try:
            if update.message:
                await update.message.answer(t(lang, "error_generic"))
            elif update.callback_query:
                await update.callback_query.answer(t(lang, "error_generic"), show_alert=True)
        except Exception:  # never let the error handler itself crash polling
            log.exception("could not report error to user")
        return True

    return dp


# Customer command menu per Telegram interface language (None = everyone else).
CUSTOMER_MENU = {
    None: [("start", "Main menu"), ("catalog", "Browse products"), ("search", "Find a product"),
           ("cart", "Your cart"), ("language", "Language / Язык / Til"), ("help", "Help")],
    "ru": [("start", "Главное меню"), ("catalog", "Каталог"), ("search", "Поиск товара"),
           ("cart", "Корзина"), ("language", "Язык / Language / Til"), ("help", "Помощь")],
    "uz": [("start", "Asosiy menyu"), ("catalog", "Katalog"), ("search", "Mahsulot qidirish"),
           ("cart", "Savat"), ("language", "Til / Язык / Language"), ("help", "Yordam")],
}


async def _leave_group(event: ChatMemberUpdated, bot: Bot) -> None:
    """Someone added the bot to a group or channel: leave at once."""
    if event.new_chat_member.status in ("member", "administrator", "restricted"):
        log.warning("added to %s %s by %s, leaving", event.chat.type, event.chat.id, event.from_user.id)
        try:
            await bot.leave_chat(event.chat.id)
        except TelegramBadRequest as exc:
            log.warning("could not leave %s: %s", event.chat.id, exc)


async def set_commands(bot: Bot, settings: Settings) -> None:
    """Register the slash-command menus (customers see theirs in their language, admins see more)."""
    menus = {lang: [BotCommand(command=c, description=d) for c, d in items] for lang, items in CUSTOMER_MENU.items()}
    customer = menus[None]
    admin = customer + [
        BotCommand(command="orders", description="Orders by status"),
        BotCommand(command="products", description="Manage products"),
        BotCommand(command="add_product", description="Add a product"),
        BotCommand(command="edit_product", description="Edit a product"),
        BotCommand(command="categories", description="Manage categories"),
        BotCommand(command="stats", description="Orders and revenue"),
        BotCommand(command="broadcast", description="Message all users"),
    ]
    await bot.set_my_commands(customer)
    for lang in ("ru", "uz"):
        await bot.set_my_commands(menus[lang], language_code=lang)
    for admin_id in settings.admin_ids:
        try:
            await bot.set_my_commands(admin, scope=BotCommandScopeChat(chat_id=admin_id))
        except Exception as exc:  # admin has not started the bot yet: chat not found
            log.info("admin menu for %s not set yet (%s)", admin_id, exc)
