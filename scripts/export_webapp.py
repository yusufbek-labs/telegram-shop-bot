"""Write the shop window catalog for this bot: webapp/catalogs/<shop>.json (and photos the admin uploaded).

Usage:  python -m scripts.export_webapp [--out webapp]
ENV_FILE picks the bot; WEBAPP_URL must contain ?shop=<name>. Run it after changing the catalog, then
publish the webapp folder (see webapp/README.md).

The prices in the file are only for display: the bot re-prices every order from its own database,
so an edited copy of the page cannot buy anything cheaper.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.config import Settings, get_settings
from app.db.models import Category, Product
from app.db.session import create_engine_and_sessionmaker, init_db
from app.repositories import CatalogRepo

THUMB_WIDTH, THUMB_HEIGHT = 640, 800  # portrait grid pictures; the product sheet uses the full photo


def thumb_url(url: str) -> str:
    """A smaller copy for the grid when the photo host can resize (Pexels does), else the photo itself."""
    parts = urlsplit(url)
    if parts.netloc != "images.pexels.com":
        return url
    query = dict(parse_qsl(parts.query))
    query.update(w=str(THUMB_WIDTH), h=str(THUMB_HEIGHT), fit="crop")
    return urlunsplit(parts._replace(query=urlencode(query)))


def build_catalog(settings: Settings, categories: list[Category], products: list[Product],
                  images: dict[int, str]) -> dict:
    """images: product id -> a public photo address (only products that have one)."""
    by_category: dict[int, list[Product]] = {}
    for p in products:
        by_category.setdefault(p.category_id, []).append(p)
    cats = [c for c in categories if by_category.get(c.id)]
    data = {
        "shop": settings.webapp_shop,
        "name": settings.shop_name,
        "language": settings.default_language,
        "currency": {"symbol": settings.currency_symbol, "decimals": settings.currency_decimals,
                     "after": settings.currency_after},
        "categories": [{"id": c.id, "name": {"en": c.name("en"), "ru": c.name("ru"), "uz": c.name("uz")}}
                       for c in cats],
        "products": [
            {"id": p.id, "category": p.category_id, "name": p.name, "description": p.description or "",
             "price": p.price_cents, "image": images.get(p.id), "thumb": thumb_url(images[p.id]) if p.id in images else None}
            for c in cats for p in by_category[c.id]
        ],
    }
    data["version"] = hashlib.sha1(json.dumps(data, sort_keys=True).encode()).hexdigest()[:10]
    return data


async def _download_uploaded(settings: Settings, products: list[Product], out: Path) -> dict[int, str]:
    """Photos the admin sent to the bot are Telegram file ids: copy them next to the page."""
    from aiogram import Bot

    images: dict[int, str] = {}
    uploaded = [p for p in products if p.image_url and not p.image_url.startswith(("https://", "http://"))]
    if uploaded:
        folder = out / "img" / settings.webapp_shop
        folder.mkdir(parents=True, exist_ok=True)
        async with Bot(settings.bot_token) as bot:
            for p in uploaded:
                target = folder / f"{p.id}.jpg"
                try:
                    await bot.download(p.image_url, destination=target)
                    images[p.id] = f"img/{settings.webapp_shop}/{p.id}.jpg"
                except Exception as exc:  # noqa: BLE001 - one bad photo must not stop the export
                    print(f"skipped the photo of {p.name!r}: {exc}")
    return images


async def export(settings: Settings, out: Path) -> Path:
    if not settings.webapp_shop:
        raise SystemExit("Set WEBAPP_URL with ?shop=<name> first (see webapp/README.md).")
    engine, sessionmaker = create_engine_and_sessionmaker(settings.db_url)
    await init_db(engine)
    async with sessionmaker() as session:
        repo = CatalogRepo(session)
        categories, products = await repo.categories(), await repo.products()
    await engine.dispose()
    images = {p.id: p.image_url for p in products if p.image_url and p.image_url.startswith("https://")}
    images.update(await _download_uploaded(settings, products, out))
    data = build_catalog(settings, categories, products, images)
    target = out / "catalogs" / f"{settings.webapp_shop}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return target


def main() -> None:
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else Path("webapp")
    target = asyncio.run(export(get_settings(), out))
    print(f"Wrote {target}")


if __name__ == "__main__":
    main()
