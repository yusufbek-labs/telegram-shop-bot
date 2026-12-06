"""The shop window (Telegram Mini App): its button, the cart it sends back, and the catalog export."""
import itertools
import json

import pytest
from aiogram.types import ReplyKeyboardMarkup, ReplyKeyboardRemove
from sqlalchemy import select, update

from app.config import Settings
from app.db.models import Order, Product
from app.handlers.webapp import parse_items
from app.i18n import EN, RU
from app.repositories import CatalogRepo
from app.services.cart import CartService
from scripts.export_webapp import build_catalog, thumb_url
from tests.conftest import CUSTOMER_ID, Harness
from tests.test_handlers import _db

URL = "https://example.github.io/shop/?shop=maple"
_ids = itertools.count(50_000)


@pytest.fixture
def h(settings, seeded) -> Harness:
    return Harness(settings.model_copy(update={"webapp_url": URL}), seeded)


async def _send_window(h: Harness, data: str, lang: str = "en") -> None:
    message = h._message(CUSTOMER_ID, lang, None, web_app_data={"data": data, "button_text": "🛍"})
    await h.dp.feed_raw_update(h.bot, {"update_id": next(_ids), "message": message})


def _payload(*items) -> str:
    return json.dumps({"v": 1, "shop": "maple", "items": [list(i) for i in items]})


async def _cart(h: Harness) -> dict[int, int]:
    async with h.dp.workflow_data["sessionmaker"]() as s:
        return {line.product_id: line.quantity for line in (await CartService(s).view(CUSTOMER_ID)).lines}


# --- the button

async def test_start_hands_out_the_shop_button_in_the_users_language(h):
    await h.say(CUSTOMER_ID, "/start", lang="ru")
    hint = h.sent_to(CUSTOMER_ID)[0]
    assert hint.text == RU["webapp_hint"] and isinstance(hint.reply_markup, ReplyKeyboardMarkup)
    button = hint.reply_markup.keyboard[0][0]
    assert button.text == RU["btn_webapp"] and button.web_app.url == URL + "&lang=ru"
    assert "Добро пожаловать" in h.sent_to(CUSTOMER_ID)[-1].text, "the main menu stays the last message"


async def test_no_shop_button_without_a_webapp_url(harness):
    await harness.say(CUSTOMER_ID, "/start")
    assert len(harness.sent_to(CUSTOMER_ID)) == 1
    assert not isinstance(harness.sent_to(CUSTOMER_ID)[0].reply_markup, ReplyKeyboardMarkup)


async def test_checkout_and_cancel_bring_the_shop_button_back(h):
    await _send_window(h, _payload((1, 1)))
    await h.say(CUSTOMER_ID, "Ann Lee")
    await h.say(CUSTOMER_ID, "+1 555 123 4567")
    address_step = h.sent_to(CUSTOMER_ID)[-1]
    assert address_step.text == EN["checkout_address"]
    assert address_step.reply_markup.keyboard[0][0].web_app.url.startswith(URL)
    await h.say(CUSTOMER_ID, "/cancel")
    assert isinstance(h.sent_to(CUSTOMER_ID)[-2].reply_markup, ReplyKeyboardMarkup)


async def test_without_a_webapp_the_phone_keyboard_is_simply_removed(harness):
    from tests.test_handlers import _place_order

    await _place_order(harness)
    address_step = [c for c in harness.sent_to(CUSTOMER_ID) if getattr(c, "text", None) == EN["checkout_address"]][0]
    assert isinstance(address_step.reply_markup, ReplyKeyboardRemove)


# --- the cart from the window

async def test_cart_from_the_window_replaces_the_cart_and_starts_checkout(h):
    await _send_window(h, _payload((4, 1)))  # an old cart line that the window's cart replaces
    await _send_window(h, _payload((1, 2), (5, 1)))
    assert await _cart(h) == {1: 2, 5: 1}
    summary, ask = h.texts_to(CUSTOMER_ID)[-2:]
    assert "Alpine Green Tea, 100 g × 2 = $25.00" in summary and "$46.00" in summary
    assert ask == EN["checkout_name"]
    await h.say(CUSTOMER_ID, "Ann Lee")
    assert h.texts_to(CUSTOMER_ID)[-1] == EN["checkout_phone"]


async def test_prices_always_come_from_the_database(h):
    await _send_window(h, json.dumps({"v": 1, "items": [[1, 1]], "price": 1, "total": 1}))
    await h.say(CUSTOMER_ID, "Ann Lee")
    await h.say(CUSTOMER_ID, "+1 555 123 4567")
    await h.say(CUSTOMER_ID, "12 Birch Street, Springfield")
    from app.callbacks import Confirm, Pay

    await h.press(CUSTOMER_ID, Pay(method="cash"))
    await h.press(CUSTOMER_ID, Confirm(ctx="checkout", ok=True))
    order = (await _db(h, select(Order)))[0]
    assert order.total_cents == 1250


@pytest.mark.parametrize("raw", [
    "", "not json", "[]", '{"v": 2, "items": [[1, 1]]}', '{"v": 1, "items": []}', '{"v": 1, "items": "1x1"}',
    '{"v": 1, "items": [[1, 0]]}', '{"v": 1, "items": [[1, -3]]}', '{"v": 1, "items": [[1, 100]]}',
    '{"v": 1, "items": [[1, 1.5]]}', '{"v": 1, "items": [["1", 1]]}', '{"v": 1, "items": [[1, true]]}',
    '{"v": 1, "items": [[-1, 1]]}', '{"v": 1, "items": [[9223372036854775808, 1]]}', '{"v": 1, "items": [[1, 1, 1]]}',
    json.dumps({"v": 1, "items": [[n, 1] for n in range(51)]}),
])
def test_forged_or_broken_payloads_are_refused(raw):
    assert parse_items(raw) is None


async def test_a_broken_payload_leaves_the_cart_alone(h):
    await _send_window(h, _payload((2, 1)))
    await _send_window(h, '{"v": 1, "items": [[1, 1000]]}')
    assert h.texts_to(CUSTOMER_ID)[-1] == EN["webapp_bad"]
    assert await _cart(h) == {2: 1}


async def test_items_gone_from_the_shop_are_left_out(h):
    async with h.dp.workflow_data["sessionmaker"]() as s:
        await s.execute(update(Product).where(Product.id == 1).values(is_active=False))
        await s.commit()
    await _send_window(h, _payload((1, 1), (2, 1), (999, 1)))
    assert await _cart(h) == {2: 1}
    assert EN["webapp_skipped"] in h.texts_to(CUSTOMER_ID)[-2]
    await _send_window(h, _payload((1, 1)))
    assert h.texts_to(CUSTOMER_ID)[-1] == EN["webapp_nothing"]


# --- settings and export

@pytest.mark.parametrize("url", ["http://x.io/?shop=a", "https://x.io/", "https://x.io/?shop=A", "https://x.io/?shop=a\"b"])
def test_webapp_url_must_be_https_with_a_shop(url):
    with pytest.raises(ValueError):
        Settings(_env_file=None, webapp_url=url)


async def test_export_builds_the_window_catalog_from_the_database(settings, seeded):
    async with seeded() as s:
        repo = CatalogRepo(s)
        await s.execute(update(Product).where(Product.id == 9).values(is_active=False))
        await s.commit()
        categories, products = await repo.categories(), await repo.products()
    s2 = settings.model_copy(update={"webapp_url": URL})
    images = {p.id: p.image_url for p in products}
    data = build_catalog(s2, categories, products, images)
    assert data["shop"] == "maple" and data["currency"] == {"symbol": "$", "decimals": 2, "after": False}
    assert [c["name"]["ru"] for c in data["categories"]] == ["Чай", "Свечи", "Дом и подарки"]
    assert [p["id"] for p in data["products"]] == [1, 2, 3, 4, 5, 6, 7, 8], "hidden products stay out"
    first = data["products"][0]
    assert first["price"] == 1250 and first["image"].endswith("w=1200&h=900") and "w=640&h=800" in first["thumb"]
    assert build_catalog(s2, categories, products, images)["version"] == data["version"]


def test_thumbnails_only_for_hosts_that_resize():
    assert thumb_url("https://x.test/a.jpg") == "https://x.test/a.jpg"
    assert "w=640&h=800" in thumb_url("https://images.pexels.com/photos/1/p.jpeg?auto=compress&w=1200&h=900")

