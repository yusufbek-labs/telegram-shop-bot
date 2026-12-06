"""Cart API for the shop window, so the window and the chat share one cart.

The window reads the cart when it opens (and when it comes back to the screen) and writes it after
every change. Each request carries Telegram's signed launch data (`Authorization: tma <initData>`);
the bot checks the signature with its own token, so a request can only touch the cart of the person
who opened the window from this bot. Only product ids and quantities travel: prices stay in the
database, and checkout still goes through the chat.

The server listens on 127.0.0.1 only. A tunnel or a reverse proxy gives it the public https address
that API_PUBLIC_URL names (the window gets that address in its link).
"""
from __future__ import annotations

import logging
import time
from collections import deque
from urllib.parse import urlsplit

from aiogram.utils.web_app import WebAppUser, safe_parse_webapp_init_data
from aiohttp import web
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.handlers.webapp import parse_items
from app.i18n import resolve_lang
from app.repositories import UserRepo
from app.services.cart import CartService, ProductUnavailable

log = logging.getLogger(__name__)

MAX_AGE = 24 * 3600  # launch data older than this is refused (Telegram signs it when the window opens)
MAX_BODY = 4096  # 50 lines of [id, qty] fit with room to spare
PER_MINUTE = 120  # requests per person; the window sends one per change, a little after the last tap


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


def _error(status: int, code: str) -> web.Response:
    return web.json_response({"error": code}, status=status)


async def _cart(session: AsyncSession, user_id: int) -> dict:
    view = await CartService(session).view(user_id)
    return {"v": 1, "items": [[line.product_id, line.quantity] for line in view.lines]}


def make_app(settings: Settings, sessionmaker: async_sessionmaker[AsyncSession],
             per_minute: int = PER_MINUTE) -> web.Application:
    origin = _origin(settings.webapp_url)
    hits: dict[int, deque[float]] = {}

    def person(request: web.Request) -> WebAppUser | None:
        header = request.headers.get("Authorization", "")
        if not header.startswith("tma "):
            return None
        try:
            data = safe_parse_webapp_init_data(settings.bot_token, header[4:])
        except ValueError:
            return None
        if data.user is None or time.time() - data.auth_date.timestamp() > MAX_AGE:
            return None
        return data.user

    def allowed(user_id: int) -> bool:
        now = time.monotonic()
        if len(hits) > 10_000:  # forget quiet people now and then
            for uid in [u for u, q in hits.items() if not q or now - q[-1] > 60]:
                del hits[uid]
        recent = hits.setdefault(user_id, deque())
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= per_minute:
            return False
        recent.append(now)
        return True

    @web.middleware
    async def cors(request: web.Request, handler) -> web.StreamResponse:
        """Browsers may call the API only from the shop window's own site."""
        response = web.Response(status=204) if request.method == "OPTIONS" else await handler(request)
        if origin and request.headers.get("Origin") == origin:
            response.headers.update({
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Methods": "GET, PUT, OPTIONS",
                "Access-Control-Allow-Headers": "Authorization, Content-Type",
                "Access-Control-Max-Age": "600",
                "Vary": "Origin",
            })
        return response

    async def get_cart(request: web.Request) -> web.Response:
        user = person(request)
        if user is None:
            return _error(401, "unauthorized")
        if not allowed(user.id):
            return _error(429, "slow_down")
        async with sessionmaker() as session:
            return web.json_response(await _cart(session, user.id))

    async def put_cart(request: web.Request) -> web.Response:
        user = person(request)
        if user is None:
            return _error(401, "unauthorized")
        if not allowed(user.id):
            return _error(429, "slow_down")
        if request.content_length is None or request.content_length > MAX_BODY:
            return _error(413, "too_large")
        items = parse_items(await request.text(), allow_empty=True)
        if items is None:
            return _error(400, "bad_cart")
        async with sessionmaker() as session:
            full_name = " ".join(filter(None, (user.first_name, user.last_name))) or str(user.id)
            await UserRepo(session).upsert(user.id, user.username, full_name,
                                           resolve_lang(user.language_code, settings.default_language))
            carts = CartService(session)
            await carts.clear(user.id)
            for product_id, qty in items:
                try:
                    await carts.add(user.id, product_id, qty)
                except ProductUnavailable:
                    pass  # gone from the shop: the window drops it when it reads the answer
            await session.commit()
            return web.json_response(await _cart(session, user.id))

    app = web.Application(middlewares=[cors], client_max_size=MAX_BODY)
    app.router.add_get("/api/cart", get_cart)
    app.router.add_put("/api/cart", put_cart)
    app.router.add_route("OPTIONS", "/api/cart", get_cart)  # answered by the middleware
    return app


async def start_api(settings: Settings, sessionmaker: async_sessionmaker[AsyncSession]) -> web.AppRunner | None:
    """Starts the API when API_PORT is set; returns the runner to clean up on shutdown."""
    if not settings.api_port:
        return None
    runner = web.AppRunner(make_app(settings, sessionmaker), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", settings.api_port).start()
    log.info("cart API on 127.0.0.1:%s, public address %s", settings.api_port, settings.api_public_url or "(not set)")
    return runner
