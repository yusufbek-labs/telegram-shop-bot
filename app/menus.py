"""Slash-command menus: customers see theirs in their language, admins see the shop tools as well."""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, BotCommandScopeChat

from app.config import Settings

log = logging.getLogger(__name__)

CUSTOMER_MENU = {
    None: [("start", "Main menu"), ("catalog", "Browse products"), ("search", "Find a product"),
           ("cart", "Your cart"), ("language", "Language / Язык / Til"), ("help", "Help")],
    "ru": [("start", "Главное меню"), ("catalog", "Каталог"), ("search", "Поиск товара"),
           ("cart", "Корзина"), ("language", "Язык / Language / Til"), ("help", "Помощь")],
    "uz": [("start", "Asosiy menyu"), ("catalog", "Katalog"), ("search", "Mahsulot qidirish"),
           ("cart", "Savat"), ("language", "Til / Язык / Language"), ("help", "Yordam")],
}

ADMIN_EXTRA = [
    ("orders", "Orders by status"),
    ("products", "Manage products"),
    ("add_product", "Add a product"),
    ("edit_product", "Edit a product"),
    ("categories", "Manage categories"),
    ("stats", "Orders and revenue"),
    ("broadcast", "Message all users"),
]


def _commands(items) -> list[BotCommand]:
    return [BotCommand(command=c, description=d) for c, d in items]


async def set_admin_menu(bot: Bot, admin_id: int) -> bool:
    """Telegram accepts a per-chat menu only after that person has opened the bot, so this also runs
    on the admin's /start. Returns whether it worked."""
    try:
        await bot.set_my_commands(_commands(CUSTOMER_MENU[None] + ADMIN_EXTRA),
                                  scope=BotCommandScopeChat(chat_id=admin_id))
        return True
    except TelegramAPIError as exc:  # admin has not started the bot yet: chat not found
        log.info("admin menu for %s not set yet (%s)", admin_id, exc)
        return False


async def set_commands(bot: Bot, settings: Settings) -> None:
    await bot.set_my_commands(_commands(CUSTOMER_MENU[None]))
    for lang in ("ru", "uz"):
        await bot.set_my_commands(_commands(CUSTOMER_MENU[lang]), language_code=lang)
    for admin_id in settings.admin_ids:
        await set_admin_menu(bot, admin_id)
