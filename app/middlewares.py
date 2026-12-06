"""Per-update DB session, user bookkeeping and language resolution."""
from __future__ import annotations

import logging
import time
from collections import deque
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.i18n import resolve_lang
from app.repositories import UserRepo

log = logging.getLogger(__name__)


class DbMiddleware(BaseMiddleware):
    """Registered as an *outer* update middleware. Injects `session`, `user` and `lang`.

    The transaction commits when the handler returns and rolls back on error.
    """

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession], default_language: str = "en"):
        self.sessionmaker = sessionmaker
        # A new user starts in their Telegram app language; this one when the bot does not have it.
        self.default_language = default_language

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self.sessionmaker() as session:
            data["session"] = session
            tg_user = data.get("event_from_user")
            data["lang"] = "en"
            if tg_user is not None and not tg_user.is_bot:
                user, created = await UserRepo(session).upsert(
                    tg_user.id, tg_user.username, tg_user.full_name,
                    resolve_lang(tg_user.language_code, self.default_language),
                )
                await session.commit()  # release the write lock before the handler talks to Telegram
                if created:
                    log.info("new user %s (lang=%s)", user.id, user.language)
                data["user"] = user
                data["lang"] = user.language
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise


class ThrottleMiddleware(BaseMiddleware):
    """Outer update middleware against flooding: per user, at most `per_minute` updates a minute and
    `max_in_flight` being handled at once; extra updates are dropped. Admins are never limited."""

    def __init__(self, per_minute: int, exempt: Iterable[int] = (), max_in_flight: int = 2):
        self.per_minute = per_minute
        self.max_in_flight = max_in_flight
        self.exempt = set(exempt)
        self._hits: dict[int, deque[float]] = {}
        self._in_flight: dict[int, int] = {}

    def _allowed(self, user_id: int, now: float) -> bool:
        hits = self._hits.setdefault(user_id, deque())
        while hits and now - hits[0] >= 60:
            hits.popleft()
        if len(hits) >= self.per_minute or self._in_flight.get(user_id, 0) >= self.max_in_flight:
            return False
        hits.append(now)
        if len(self._hits) > 10_000:  # forget users who have been quiet for a minute
            self._hits = {uid: h for uid, h in self._hits.items() if h and now - h[-1] < 60}
        return True

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if self.per_minute <= 0 or user is None or user.id in self.exempt:
            return await handler(event, data)
        if not self._allowed(user.id, time.monotonic()):
            log.debug("flood: dropped an update from %s", user.id)
            return None
        self._in_flight[user.id] = self._in_flight.get(user.id, 0) + 1
        try:
            return await handler(event, data)
        finally:
            left = self._in_flight[user.id] - 1
            if left:
                self._in_flight[user.id] = left
            else:
                del self._in_flight[user.id]
