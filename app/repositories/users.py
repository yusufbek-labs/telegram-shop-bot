from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User


class UserRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def upsert(self, user_id: int, username: str | None, full_name: str, language: str) -> tuple[User, bool]:
        """Create the user (with the detected language) or refresh profile data.

        Writes only when something changed: every update calls this, and a needless write
        would take SQLite's write lock for the whole update.
        """
        user = await self.get(user_id)
        if user is not None:
            if (user.username, user.full_name, user.is_blocked) != (username, full_name, False):
                user.username, user.full_name, user.is_blocked = username, full_name, False
            return user, False
        # INSERT ... ON CONFLICT: several first messages from one user may race on the insert.
        result = await self.session.execute(
            insert(User)
            .values(id=user_id, username=username, full_name=full_name, language=language)
            .on_conflict_do_nothing(index_elements=[User.id])
        )
        return await self.get(user_id), result.rowcount == 1

    async def set_language(self, user_id: int, language: str) -> None:
        await self.session.execute(update(User).where(User.id == user_id).values(language=language))

    async def mark_blocked(self, user_id: int) -> None:
        await self.session.execute(update(User).where(User.id == user_id).values(is_blocked=True))

    async def active_ids(self) -> list[int]:
        res = await self.session.scalars(select(User.id).where(User.is_blocked.is_(False)).order_by(User.id))
        return list(res)
