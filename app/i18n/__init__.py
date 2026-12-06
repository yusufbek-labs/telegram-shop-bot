"""Tiny i18n layer: dictionaries per language plus t() lookup."""
from __future__ import annotations

from app.i18n.en import TEXTS as EN
from app.i18n.ru import TEXTS as RU
from app.i18n.uz import TEXTS as UZ

LANGS = ("en", "ru", "uz")
DEFAULT_LANG = "en"
TEXTS: dict[str, dict[str, str]] = {"en": EN, "ru": RU, "uz": UZ}


def resolve_lang(language_code: str | None, default: str = DEFAULT_LANG) -> str:
    """Bot language from the user's Telegram app language; `default` when the bot has no such language."""
    base = (language_code or "").lower().split("-")[0]
    if base in ("ru", "uk", "be"):
        return "ru"
    if base in ("uz", "en"):
        return base
    return default if default in TEXTS else DEFAULT_LANG


def t(lang: str, key: str, **kwargs) -> str:
    table = TEXTS.get(lang, TEXTS[DEFAULT_LANG])
    text = table[key]  # a missing key is a bug; tests make sure both languages are complete
    return text.format(**kwargs) if kwargs else text
