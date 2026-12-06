"""Slash commands: their names in each language, and the menus Telegram shows next to the message box.

Telegram lets each language have its own command names, so Uzbek speakers get /katalog and /savat while
English and Russian speakers get /catalog and /cart. Every name works for everyone: a command copied from
any language's help text does what it says.
"""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, BotCommandScopeChat

from app.config import Settings

log = logging.getLogger(__name__)

# command -> every name it answers to (the first one is the English name)
NAMES = {
    "start": ("start", "menu", "menyu"),
    "catalog": ("catalog", "katalog"),
    "search": ("search", "qidirish"),
    "cart": ("cart", "savat"),
    "myorders": ("myorders", "buyurtmalarim"),
    "language": ("language", "til", "lang"),
    "help": ("help", "yordam"),
    "cancel": ("cancel", "bekor"),
}

CUSTOMER_MENU = {
    "en": [("start", "Main menu"), ("catalog", "Browse products"), ("search", "Find a product"),
           ("cart", "Your cart"), ("myorders", "Your orders"), ("language", "Language / Til / Язык"),
           ("help", "Help")],
    "ru": [("start", "Главное меню"), ("catalog", "Каталог"), ("search", "Поиск товара"),
           ("cart", "Корзина"), ("myorders", "Мои заказы"), ("language", "Язык / Til / Language"),
           ("help", "Помощь")],
    "uz": [("start", "Asosiy menyu"), ("katalog", "Katalog"), ("qidirish", "Mahsulot qidirish"),
           ("savat", "Savat"), ("buyurtmalarim", "Buyurtmalarim"), ("til", "Til / Язык / Language"),
           ("yordam", "Yordam")],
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


async def set_chat_menu(bot: Bot, chat_id: int, lang: str, admin: bool = False) -> bool:
    """One person's menu, in the language they picked in the bot (it may differ from their Telegram
    language). Telegram accepts it only after that person has opened the bot. Returns whether it worked."""
    items = CUSTOMER_MENU.get(lang, CUSTOMER_MENU["en"]) + (ADMIN_EXTRA if admin else [])
    try:
        await bot.set_my_commands(_commands(items), scope=BotCommandScopeChat(chat_id=chat_id))
        return True
    except TelegramAPIError as exc:  # the person has not started the bot yet: chat not found
        log.info("menu for %s not set (%s)", chat_id, exc)
        return False


async def set_commands(bot: Bot, settings: Settings) -> None:
    """Menus by Telegram app language; anyone else sees the shop's own language."""
    await bot.set_my_commands(_commands(CUSTOMER_MENU[settings.default_language]))
    for lang, items in CUSTOMER_MENU.items():
        await bot.set_my_commands(_commands(items), language_code=lang)
    for admin_id in settings.admin_ids:
        await set_chat_menu(bot, admin_id, settings.default_language, admin=True)
