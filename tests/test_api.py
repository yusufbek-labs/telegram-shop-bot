"""The cart API that lets the shop window and the chat share one cart (app/api.py)."""
import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import update

from app.api import make_app
from app.callbacks import CardAct
from app.config import Settings
from app.db.models import Product
from app.services.cart import CartService
from tests.conftest import CUSTOMER_ID, Harness

ORIGIN = "https://example.github.io"
WEBAPP = f"{ORIGIN}/shop/?shop=maple"


def init_data(token: str, user_id: int = CUSTOMER_ID, age: int = 0, **override) -> str:
    """Launch data signed the way Telegram signs it for a window opened from the bot."""
    fields = {
        "auth_date": str(int(time.time()) - age),
        "query_id": "AAH",
        "user": json.dumps({"id": user_id, "first_name": "Ann", "language_code": "en"}, separators=(",", ":")),
    }
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    fields.update(override)
    return urlencode(fields)


@pytest.fixture
def api_settings(settings) -> Settings:
    return settings.model_copy(update={"webapp_url": WEBAPP})


@pytest.fixture
async def client(api_settings, seeded):
    async with TestClient(TestServer(make_app(api_settings, seeded))) as c:
        yield c


def auth(settings: Settings, **kw) -> dict:
    return {"Authorization": f"tma {init_data(settings.bot_token, **kw)}"}


async def _put(client, settings, items, **kw):
    return await client.put("/api/cart", data=json.dumps({"v": 1, "items": items}),
                            headers={**auth(settings, **kw), "Content-Type": "application/json"})


async def _bot_cart(sessionmaker, user_id=CUSTOMER_ID) -> dict[int, int]:
    async with sessionmaker() as s:
        return {line.product_id: line.quantity for line in (await CartService(s).view(user_id)).lines}


# --- who may call it

@pytest.mark.parametrize("header", [
    None, "", "Bearer x", "tma ", "tma garbage", "tma auth_date=1&hash=00",
])
async def test_requests_without_valid_launch_data_are_refused(client, header):
    headers = {} if header is None else {"Authorization": header}
    assert (await client.get("/api/cart", headers=headers)).status == 401


async def test_launch_data_signed_by_another_bot_is_refused(client):
    headers = {"Authorization": f"tma {init_data('7:' + 'B' * 35)}"}
    assert (await client.get("/api/cart", headers=headers)).status == 401


async def test_a_forged_user_id_breaks_the_signature(client, api_settings):
    forged = json.dumps({"id": 999, "first_name": "Eve"})
    headers = {"Authorization": f"tma {init_data(api_settings.bot_token, user=forged)}"}
    assert (await client.get("/api/cart", headers=headers)).status == 401


async def test_old_launch_data_is_refused(client, api_settings):
    assert (await client.get("/api/cart", headers=auth(api_settings, age=25 * 3600))).status == 401
    assert (await client.get("/api/cart", headers=auth(api_settings, age=3600))).status == 200


# --- one cart for the window and the chat

async def test_the_window_saves_the_cart_the_chat_then_shows(client, api_settings, seeded):
    res = await _put(client, api_settings, [[1, 2], [5, 1]])
    assert res.status == 200 and (await res.json()) == {"v": 1, "items": [[1, 2], [5, 1]]}
    assert await _bot_cart(seeded) == {1: 2, 5: 1}
    h = Harness(api_settings, seeded)
    await h.say(CUSTOMER_ID, "/cart")
    assert "Alpine Green Tea, 100 g × 2" in h.texts_to(CUSTOMER_ID)[-1]


async def test_the_window_reads_what_the_chat_put_in_the_cart(client, api_settings, seeded):
    h = Harness(api_settings, seeded)
    await h.press(CUSTOMER_ID, CardAct(action="add", cat=1, pos=0, product_id=1))
    await h.press(CUSTOMER_ID, CardAct(action="inc", cat=1, pos=0, product_id=1))
    res = await client.get("/api/cart", headers=auth(api_settings))
    assert (await res.json())["items"] == [[1, 2]]


async def test_an_empty_list_clears_the_cart(client, api_settings, seeded):
    await _put(client, api_settings, [[2, 1]])
    res = await _put(client, api_settings, [])
    assert res.status == 200 and (await res.json())["items"] == []
    assert await _bot_cart(seeded) == {}


async def test_products_gone_from_the_shop_are_dropped(client, api_settings, seeded):
    async with seeded() as s:
        await s.execute(update(Product).where(Product.id == 1).values(is_active=False))
        await s.commit()
    res = await _put(client, api_settings, [[1, 1], [2, 3], [999, 1]])
    assert (await res.json())["items"] == [[2, 3]]


async def test_each_person_sees_only_their_own_cart(client, api_settings):
    await _put(client, api_settings, [[3, 1]])
    other = await client.get("/api/cart", headers=auth(api_settings, user_id=CUSTOMER_ID + 1))
    assert (await other.json())["items"] == []


async def test_a_first_visit_through_the_window_creates_the_customer(client, api_settings, seeded):
    newcomer = CUSTOMER_ID + 7
    res = await _put(client, api_settings, [[4, 1]], user_id=newcomer)
    assert res.status == 200 and await _bot_cart(seeded, newcomer) == {4: 1}


# --- what it accepts

@pytest.mark.parametrize("body", [
    "not json", '{"v": 2, "items": []}', '{"v": 1, "items": [[1, 0]]}', '{"v": 1, "items": [[1, 100]]}',
    '{"v": 1, "items": [["1", 1]]}', '{"v": 1, "items": [[1, 1.5]]}', '{"v": 1}',
    json.dumps({"v": 1, "items": [[n, 1] for n in range(51)]}),
])
async def test_broken_carts_are_refused_and_change_nothing(client, api_settings, seeded, body):
    await _put(client, api_settings, [[2, 1]])
    res = await client.put("/api/cart", data=body, headers=auth(api_settings))
    assert res.status == 400
    assert await _bot_cart(seeded) == {2: 1}


async def test_oversized_bodies_are_refused(client, api_settings):
    res = await client.put("/api/cart", data="x" * 5000, headers=auth(api_settings))
    assert res.status == 413


async def test_too_many_requests_are_slowed_down(api_settings, seeded):
    async with TestClient(TestServer(make_app(api_settings, seeded, per_minute=3))) as c:
        codes = [(await c.get("/api/cart", headers=auth(api_settings))).status for _ in range(4)]
    assert codes == [200, 200, 200, 429]


# --- browsers

async def test_only_the_shop_window_site_may_call_it_from_a_browser(client, api_settings):
    ok = await client.options("/api/cart", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "PUT"})
    assert ok.status == 204 and ok.headers["Access-Control-Allow-Origin"] == ORIGIN
    assert "Authorization" in ok.headers["Access-Control-Allow-Headers"]
    other = await client.get("/api/cart", headers={"Origin": "https://evil.example", **auth(api_settings)})
    assert "Access-Control-Allow-Origin" not in other.headers


# --- settings

def test_the_window_link_carries_the_api_address(api_settings):
    s = api_settings.model_copy(update={"api_public_url": "https://cart.example.com"})
    assert s.webapp_link("uz") == WEBAPP + "&lang=uz&api=https%3A%2F%2Fcart.example.com"
    assert api_settings.webapp_link("uz") == WEBAPP + "&lang=uz"


@pytest.mark.parametrize("url", [
    "http://cart.example.com", "https://cart.example.com/api", "https://cart.example.com?x=1",
    "https://user@cart.example.com", "https://cart example.com", "ftp://cart.example.com",
])
def test_the_api_address_must_be_a_bare_https_address(url):
    with pytest.raises(ValueError):
        Settings(_env_file=None, api_public_url=url)


def test_a_trailing_slash_is_fine():
    assert Settings(_env_file=None, api_public_url="https://a-b.trycloudflare.com/").api_public_url == \
        "https://a-b.trycloudflare.com"
