"""Configuration loaded from environment variables / a .env file."""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from app.services.money import Currency


class Settings(BaseSettings):
    # ENV_FILE lets one checkout run several bots, e.g. ENV_FILE=.env.uz for a second shop.
    model_config = SettingsConfigDict(env_file=os.environ.get("ENV_FILE", ".env"), env_file_encoding="utf-8",
                                      extra="ignore")

    bot_token: str = ""
    # Comma-separated Telegram user ids, e.g. "123456,987654".
    admin_ids: Annotated[list[int], NoDecode] = []
    db_path: str = "data/shop.db"
    shop_name: str = "Maple & Pine Goods"
    currency_symbol: str = "$"
    # 0 for currencies without cents (Uzbek so'm): prices show as "45 000 so'm".
    currency_decimals: int = 2
    # Put the symbol after the amount ("45 000 so'm") instead of before it ("$12.50").
    currency_after: bool = False
    # New users start in their Telegram app language; this one (en / ru / uz) when the bot does not have it.
    # Users can always switch with /language.
    default_language: str = "en"
    # Which demo catalog scripts/seed.py fills an empty database with: default or bakery_uz.
    seed_catalog: str = "default"
    timezone: str = "UTC"
    # Flood protection: updates one user may send per minute (admins are not limited); 0 turns it off.
    flood_per_minute: int = Field(default=60, ge=0)
    # Optional log file, rotated at 5 MB (3 old files kept). Empty: log to the console only.
    log_file: str = ""
    log_level: str = "INFO"
    # Messages per second for /broadcast. Telegram allows about 30/s globally.
    broadcast_rate: float = 20.0
    # Bank details shown to customers who pay by transfer; empty hides that payment option.
    # In .env write a line break as a backslash followed by n.
    payment_details: str = ""
    # Optional Google Sheets integration; it is on only when both the sheet id and the key file are set.
    google_sheet_id: str = ""
    google_service_account_file: str = ""
    sheets_sync_seconds: int = Field(default=60, ge=10)
    sheets_menu_sync: bool = True
    # Public demo: visitors can place test orders and see what the shop owner would receive.
    demo_mode: bool = False
    demo_max_orders_per_day: int = Field(default=5, ge=1)
    # Seconds until a visitor's new order moves to the next status by itself; 0 turns it off.
    demo_status_seconds: int = Field(default=60, ge=0)

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _parse_admin_ids(cls, value):
        if value is None or value == "":
            return []
        if isinstance(value, int):
            return [value]
        if isinstance(value, str):
            return [int(p) for p in value.replace(";", ",").split(",") if p.strip()]
        return [int(v) for v in value]

    @field_validator("payment_details")
    @classmethod
    def _unescape_newlines(cls, value: str) -> str:
        return value.replace("\\n", "\n").strip()

    @field_validator("currency_symbol", "shop_name")
    @classmethod
    def _no_markup(cls, value: str) -> str:
        if "<" in value or ">" in value:
            raise ValueError("must not contain < or >")
        return value

    @field_validator("currency_decimals")
    @classmethod
    def _check_decimals(cls, value: int) -> int:
        if value not in (0, 2):
            raise ValueError("CURRENCY_DECIMALS must be 0 or 2")
        return value

    @field_validator("default_language")
    @classmethod
    def _check_language(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in ("en", "ru", "uz"):
            raise ValueError("DEFAULT_LANGUAGE must be en, ru or uz")
        return value

    @field_validator("seed_catalog")
    @classmethod
    def _check_catalog(cls, value: str) -> str:
        if value not in ("default", "bakery_uz"):
            raise ValueError("SEED_CATALOG must be default or bakery_uz")
        return value

    @property
    def currency(self) -> Currency:
        return Currency(self.currency_symbol, self.currency_decimals, self.currency_after)

    @property
    def sheets_enabled(self) -> bool:
        return bool(self.google_sheet_id.strip() and self.google_service_account_file.strip())

    @property
    def db_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.db_path}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
