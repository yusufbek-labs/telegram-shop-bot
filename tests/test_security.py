"""Protections against abuse through Telegram: flooding, groups, forged buttons, fake files, races."""
import asyncio
import itertools

import pytest
from aiogram.methods import LeaveChat, SendDocument, SendMessage, SendPhoto
from sqlalchemy import select, text

from app import demo
from app.callbacks import AddToCart, Confirm, Pay
from app.config import Settings
from app.db.models import Order
from app.db.session import create_engine_and_sessionmaker, init_db
from app.i18n import EN
from app.middlewares import ThrottleMiddleware
from app.repositories import UserRepo
from tests.conftest import ADMIN_ID, CUSTOMER_ID, Harness
from tests.test_handlers import _db
from tests.test_receipts import _to_payment_step, _to_receipt_step

GROUP_ID = -100123
_ids = itertools.count(10_000)


class _User:
    def __init__(self, uid: int):
        self.id = uid


# --- flooding

async def test_throttle_drops_updates_over_the_limit_and_spares_admins():
    mw = ThrottleMiddleware(per_minute=3, exempt=[ADMIN_ID])
    handled = []

    async def handler(event, data):
        handled.append(data["event_from_user"].id)

    for _ in range(5):
        await mw(handler, None, {"event_from_user": _User(CUSTOMER_ID)})
        await mw(handler, None, {"event_from_user": _User(ADMIN_ID)})
    assert handled.count(CUSTOMER_ID) == 3 and handled.count(ADMIN_ID) == 5


async def test_throttle_handles_at_most_two_updates_of_one_user_at_a_time():
    mw = ThrottleMiddleware(per_minute=100)
    gate, started = asyncio.Event(), []

    async def slow(event, data):
        started.append(1)
        await gate.wait()

    tasks = [asyncio.create_task(mw(slow, None, {"event_from_user": _User(1)})) for _ in range(5)]
    await asyncio.sleep(0)
    assert len(started) == 2  # the other three were dropped
    gate.set()
    await asyncio.gather(*tasks)
    await mw(slow, None, {"event_from_user": _User(1)})  # free again once those finished
    assert len(started) == 3


async def test_flooding_customer_gets_no_more_answers(settings, seeded):
    h = Harness(settings.model_copy(update={"flood_per_minute": 5}), seeded)
    for _ in range(8):
        await h.say(CUSTOMER_ID, "/help")
    assert len(h.texts_to(CUSTOMER_ID)) == 5


# --- groups

def _group_message(h: Harness, text_: str) -> dict:
    return {"update_id": next(_ids), "message": {
        "message_id": next(_ids), "date": 1_700_000_000, "chat": {"id": GROUP_ID, "type": "supergroup", "title": "g"},
        "from": h._user(ADMIN_ID, "en"), "text": text_}}


async def test_bot_stays_silent_in_groups_even_for_admin_commands(harness):
    for command in ("/start", "/orders", "/stats", "hello"):
        await harness.dp.feed_raw_update(harness.bot, _group_message(harness, command))
    assert harness.sent_to(GROUP_ID) == []


async def test_bot_leaves_a_group_it_is_added_to(harness):
    bot_user = {"id": 42, "is_bot": True, "first_name": "Shop"}
    update = {"update_id": next(_ids), "my_chat_member": {
        "chat": {"id": GROUP_ID, "type": "supergroup", "title": "g"}, "from": harness._user(CUSTOMER_ID, "en"),
        "date": 1_700_000_000, "old_chat_member": {"status": "left", "user": bot_user},
        "new_chat_member": {"status": "member", "user": bot_user}}}
    await harness.dp.feed_raw_update(harness.bot, update)
    assert any(isinstance(c, LeaveChat) and c.chat_id == GROUP_ID for c in harness.session.calls)


# --- forged buttons

async def _press_raw(h: Harness, uid: int, data: str) -> None:
    update = {"update_id": next(_ids), "callback_query": {
        "id": str(next(_ids)), "from": h._user(uid, "en"), "chat_instance": "ci", "data": data,
        "message": h._message(uid, "en", "old")}}
    await h.dp.feed_raw_update(h.bot, update)


@pytest.mark.parametrize("data", ["c:99999999999999999999", "a:-1", "k:inc:184467440737095516160", "oo:1e9",
                                  "b:1:10000", "b:1:-1", "ca:add:1:0:-5", "i:1e3"])
async def test_out_of_range_ids_are_stale_buttons_not_errors(harness, data):
    await _press_raw(harness, CUSTOMER_ID, data)
    assert EN["stale_button"] in harness.alerts()
    assert EN["error_generic"] not in harness.texts_to(CUSTOMER_ID)


async def test_forged_payment_method_is_refused(harness):
    await _to_payment_step(harness)
    await harness.press(CUSTOMER_ID, Pay(method="bitcoin"))
    assert EN["stale_button"] in harness.alerts()
    assert EN["error_generic"] not in harness.texts_to(CUSTOMER_ID)


# --- receipts

async def _send_file(h: Harness, name: str, mime: str, size: int = 50_000) -> None:
    document = {"file_id": "f", "file_unique_id": "u", "file_name": name, "mime_type": mime, "file_size": size}
    update = {"update_id": next(_ids), "message": h._message(CUSTOMER_ID, "en", None, document=document)}
    await h.dp.feed_raw_update(h.bot, update)


@pytest.mark.parametrize("name,mime,size", [
    ("receipt.pdf.exe", "application/pdf", 50_000),
    ("photo.scr", "image/jpeg", 50_000),
    ("logo.svg", "image/svg+xml", 5_000),
    ("receipt.pdf", "application/pdf", 50 * 1024 * 1024),
])
async def test_disguised_or_huge_receipt_files_are_refused(harness, name, mime, size):
    await _to_receipt_step(harness)
    await _send_file(harness, name, mime, size)
    assert harness.texts_to(CUSTOMER_ID)[-1] == EN["receipt_invalid"]


async def test_normal_pdf_receipt_is_accepted(harness):
    await _to_receipt_step(harness)
    await _send_file(harness, "Check.PDF", "application/pdf")
    assert harness.texts_to(CUSTOMER_ID)[-1] != EN["receipt_invalid"]


# --- checkout races

async def _to_summary(h: Harness) -> None:
    await _to_payment_step(h)
    await h.press(CUSTOMER_ID, Pay(method="cash"))


async def test_order_is_refused_if_the_cart_changed_after_the_summary(harness):
    await _to_summary(harness)
    await harness.press(CUSTOMER_ID, AddToCart(product_id=2))  # e.g. a receipt was sent for the smaller sum
    await harness.press(CUSTOMER_ID, Confirm(ctx="checkout", ok=True))
    assert harness.last_reply_text() == EN["cart_changed"]
    assert await _db(harness, select(Order)) == []


async def test_two_quick_taps_on_confirm_make_one_order(harness):
    await _to_summary(harness)
    await asyncio.gather(*(harness.press(CUSTOMER_ID, Confirm(ctx="checkout", ok=True)) for _ in range(3)))
    assert len(await _db(harness, select(Order))) == 1


# --- demo: strangers cannot flood the owner

def _demo(settings, seeded) -> Harness:
    return Harness(settings.model_copy(update={"demo_mode": True, "demo_status_seconds": 0}), seeded)


async def test_demo_visitor_order_reaches_the_owner_as_text_without_the_visitors_file(settings, seeded, monkeypatch):
    monkeypatch.setattr(demo, "_owner_notices", {})
    h = _demo(settings, seeded)
    await _to_receipt_step(h)
    await h.send_photo(CUSTOMER_ID, "visitor-photo")
    await h.press(CUSTOMER_ID, Confirm(ctx="checkout", ok=True))
    to_owner = h.sent_to(ADMIN_ID)
    assert any(isinstance(c, SendMessage) and "#1" in c.text for c in to_owner)
    assert not any(isinstance(c, (SendPhoto, SendDocument)) for c in to_owner)


async def test_demo_owner_notices_stop_at_the_daily_cap(settings, seeded, monkeypatch):
    monkeypatch.setattr(demo, "_owner_notices", {})
    monkeypatch.setattr(demo, "OWNER_NOTICES_PER_DAY", 0)
    h = _demo(settings, seeded)
    await _to_summary(h)
    await h.press(CUSTOMER_ID, Confirm(ctx="checkout", ok=True))
    assert len(await _db(h, select(Order))) == 1  # the visitor's order still works
    assert not any("#1" in (getattr(c, "text", "") or "") for c in h.sent_to(ADMIN_ID))


# --- database and settings

async def test_known_user_does_not_take_a_write_lock(sessionmaker):
    async with sessionmaker() as s:
        await UserRepo(s).upsert(7, "ann", "Ann", "en")
        await s.commit()
    async with sessionmaker() as s:
        _, created = await UserRepo(s).upsert(7, "ann", "Ann", "en")
        assert not created and not s.dirty and not s.new
        await UserRepo(s).upsert(7, "ann_new", "Ann", "en")
        assert s.dirty


async def test_sqlite_runs_in_wal_mode_with_a_busy_timeout(tmp_path):
    engine, _ = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{tmp_path / 'x.db'}")
    await init_db(engine)
    async with engine.connect() as conn:
        assert (await conn.execute(text("PRAGMA journal_mode"))).scalar() == "wal"
        assert (await conn.execute(text("PRAGMA busy_timeout"))).scalar() == 10000
    await engine.dispose()


@pytest.mark.parametrize("field", ["shop_name", "currency_symbol"])
def test_markup_is_not_allowed_in_shop_name_or_currency(field):
    with pytest.raises(ValueError):
        Settings(_env_file=None, **{field: "<a href='x'>shop</a>"})


async def test_shop_name_with_an_ampersand_is_escaped(settings, seeded):
    h = Harness(settings.model_copy(update={"shop_name": "Tom & Jerry"}), seeded)
    await h.say(CUSTOMER_ID, "/start")
    assert "Tom &amp; Jerry" in h.texts_to(CUSTOMER_ID)[0]


# --- command menus

async def test_admin_start_sets_the_admin_menu_and_customer_start_does_not(harness):
    from aiogram.methods import SetMyCommands

    await harness.say(CUSTOMER_ID, "/start")
    assert not any(isinstance(c, SetMyCommands) for c in harness.session.calls)
    await harness.say(ADMIN_ID, "/start")
    menus = [c for c in harness.session.calls if isinstance(c, SetMyCommands)]
    assert len(menus) == 1 and menus[0].scope.chat_id == ADMIN_ID
    assert "stats" in [c.command for c in menus[0].commands]
