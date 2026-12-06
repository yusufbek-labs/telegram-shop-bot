"""Fill the database with a small fictional catalog (SEED_CATALOG picks which one).  Usage: python -m scripts.seed [--force] [--demo]

Idempotent: does nothing when products already exist, unless --force is given
(which wipes products and categories first; orders and users are kept).
--demo (or DEMO_MODE=true) gives products without a photo a public placeholder.
"""
from __future__ import annotations

import asyncio
import sys
from urllib.parse import quote_plus

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.db.models import CartItem, Category, Product
from app.db.session import create_engine_and_sessionmaker, init_db
from app.repositories import CatalogRepo


def pexels(photo_id: int) -> str:
    """A free Pexels photo, cropped by their CDN to 4:3 so product cards keep one size."""
    return (f"https://images.pexels.com/photos/{photo_id}/pexels-photo-{photo_id}.jpeg"
            "?auto=compress&cs=tinysrgb&fit=crop&w=1200&h=900")


# (name_en, name_ru, name_uz, [(product name, description, price in cents, image_url)])
DEFAULT_CATALOG = [
    ("Tea", "Чай", "Choy", [
        ("Alpine Green Tea, 100 g", "Light, grassy green tea with a clean finish. Loose leaf.", 1250, pexels(4390014)),
        ("Smoked Black Tea, 100 g", "Dark, malty black tea with a gentle campfire note.", 1400, pexels(17751258)),
        ("Mint and Lemon Blend, 80 g", "Caffeine-free herbal blend, great iced in summer.", 1100, pexels(5648017)),
    ]),
    ("Candles", "Свечи", "Shamlar", [
        ("Pine Forest Candle", "Hand-poured soy wax candle, 40 hours burn time.", 1900, pexels(19578034)),
        ("Maple Morning Candle", "Warm maple and vanilla scent in a reusable glass jar.", 2100, pexels(5933684)),
        ("Travel Tin Candle", "Pocket-size 8-hour candle in a tin, linen scent.", 900, pexels(15503326)),
    ]),
    ("Home and gifts", "Дом и подарки", "Uy va sovg'alar", [
        ("Ceramic Tea Mug", "Stoneware mug, 300 ml, dishwasher safe.", 1600, pexels(12544793)),
        ("Linen Tea Towel", "Soft washed linen, 50 x 70 cm.", 1350, pexels(4794900)),
        ("Gift Box: Tea and Candle", "One tea of your choice plus a travel candle, wrapped.", 2800, pexels(34876378)),
    ]),
]

# A fictional Tashkent bakery priced in Uzbek so'm (use with CURRENCY_DECIMALS=0).
# Descriptions are in Uzbek and Russian, the way local shops usually write them.
SOM = 100  # one so'm in "cents"
BAKERY_UZ_CATALOG = [
    ("Cakes", "Торты", "Tortlar", [
        ("Medovik, 1 kg", "Asalli qatlamli tort, smetanali krem.\nМедовый торт со сметанным кремом.", 160_000 * SOM, pexels(30254427)),
        ("Napoleon, 1 kg", "Qatlamli xamir, vanilli krem.\nСлоёное тесто, ванильный заварной крем.", 150_000 * SOM, pexels(33469326)),
        ("Chizkeyk San-Sebastyan, 1 kg", "Kuydirilgan qaymoqli chizkeyk.\nБаскский чизкейк, нежный и сливочный.",
         210_000 * SOM, pexels(6168339)),
        ("Shokoladli tort, 1 kg", "Uch qavat shokoladli biskvit va ganash.\nТри слоя шоколадного бисквита и ганаш.",
         190_000 * SOM, pexels(12118046)),
    ]),
    ("Desserts", "Десерты", "Desertlar", [
        ("Ekler, 6 dona", "Vanilli va shokoladli krem bilan.\nЭклеры с ванильным и шоколадным кремом, 6 шт.",
         60_000 * SOM, pexels(13177922)),
        ("Makarons, 12 dona", "Fransuz pirojniylari: pista, malina, karamel.\n"
         "Французские пирожные макаронс: фисташка, малина, карамель, 12 шт.", 96_000 * SOM, pexels(32609373)),
        ("Trayfl", "Stakanda: biskvit, krem va rezavorlar.\nТрайфл в стаканчике: бисквит, крем и ягоды.", 32_000 * SOM, pexels(19287505)),
    ]),
    ("Bread and pastries", "Хлеб и выпечка", "Non va pishiriqlar", [
        ("Patir non", "Tandirda yopilgan, saryog'li.\nТандырная лепёшка на сливочном масле.", 12_000 * SOM, pexels(20045238)),
        ("Kruassan", "Saryog'li, har kuni ertalab yangi.\nКруассан на сливочном масле, свежий каждое утро.",
         18_000 * SOM, pexels(6537669)),
        ("Sinnabon", "Dolchin va qaymoqli krem bilan.\nБулочка с корицей и сливочным кремом.", 22_000 * SOM, pexels(14576632)),
    ]),
    ("Gift sets", "Подарочные наборы", "Sovg'a to'plamlari", [
        ("Shirinliklar qutisi", "Ekler, makarons va mini-keks sovg'a qutisida.\nЭклеры, макаронс и мини-кексы в подарочной коробке.",
         150_000 * SOM, pexels(38377151)),
        ("Bayram to'plami", "Mini-tort 0,5 kg, 6 ta ekler va otkritka.\nМини-торт 0,5 кг, 6 эклеров и открытка.",
         140_000 * SOM, pexels(30512888)),
    ]),
]

CATALOGS = {"default": DEFAULT_CATALOG, "bakery_uz": BAKERY_UZ_CATALOG}
CATALOG = DEFAULT_CATALOG


# Background/text colours of the placeholder photos, per catalog (default: placehold.co grey).
PLACEHOLDER_COLORS = {"bakery_uz": "f3e5d0/7a4a2a/"}


def placeholder_photo(name: str, catalog: str = "default") -> str:
    return f"https://placehold.co/600x400/{PLACEHOLDER_COLORS.get(catalog, '')}png?text={quote_plus(name)}"


async def seed(sessionmaker: async_sessionmaker[AsyncSession], force: bool = False, demo: bool = False,
               catalog: str = "default") -> int:
    """Insert the demo catalog. Returns the number of products created (0 if skipped).

    demo=True gives every product a public placeholder photo, for the public demo bot.
    catalog picks one of CATALOGS (SEED_CATALOG in .env).
    """
    async with sessionmaker() as session:
        repo = CatalogRepo(session)
        if await repo.count_products() and not force:
            return 0
        if force:
            await session.execute(delete(CartItem))
            await session.execute(delete(Product))
            await session.execute(delete(Category))
        created = 0
        for sort, (name_en, name_ru, name_uz, products) in enumerate(CATALOGS[catalog]):
            cat = await repo.add_category(name_en, name_ru, sort, name_uz=name_uz)
            for name, description, price, image in products:
                if image is None and demo:
                    image = placeholder_photo(name, catalog)
                await repo.add_product(
                    category_id=cat.id, name=name, description=description, price_cents=price, image_url=image
                )
                created += 1
        await session.commit()
        return created


async def _main() -> None:
    settings = get_settings()
    engine, sessionmaker = create_engine_and_sessionmaker(settings.db_url)
    await init_db(engine)
    demo = "--demo" in sys.argv or settings.demo_mode
    created = await seed(sessionmaker, force="--force" in sys.argv, demo=demo, catalog=settings.seed_catalog)
    await engine.dispose()
    print(f"Seeded {created} products." if created else "Catalog already has products; nothing to do (use --force to reset).")


if __name__ == "__main__":
    asyncio.run(_main())
