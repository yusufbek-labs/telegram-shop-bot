"""The live shop message: one product card flipped in place, the cart in the same message, no pile-up."""
from datetime import datetime

from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import DeleteMessage, EditMessageCaption, EditMessageMedia, EditMessageText, SendMessage, SendPhoto
from aiogram.types import Chat, Message, PhotoSize
from sqlalchemy import update

from app.callbacks import Browse, CardAct, Cat, Item, Menu
from app.db.models import Product
from app.handlers import common
from app.i18n import EN
from tests.conftest import CUSTOMER_ID


def _labels(markup) -> list[str]:
    return [b.text for row in markup.inline_keyboard for b in row]


def _data(markup) -> list[str]:
    return [b.callback_data for row in markup.inline_keyboard for b in row]


def _calls(h, kind) -> list:
    return [c for c in h.session.calls if isinstance(c, kind)]


async def _set_photo(h, product_id: int, url):
    async with h.dp.workflow_data["sessionmaker"]() as s:
        await s.execute(update(Product).where(Product.id == product_id).values(image_url=url))
        await s.commit()


async def test_category_opens_one_card_and_removes_the_category_list(harness):
    await harness.press(CUSTOMER_ID, Menu(action="catalog"))
    await harness.press(CUSTOMER_ID, Cat(id=1))
    sent = harness.sent_to(CUSTOMER_ID)
    assert len(sent) == 1 and isinstance(sent[0], SendPhoto), "one card, not one message per product"
    assert sent[0].caption.startswith("<b>Alpine Green Tea, 100 g</b>")
    assert _labels(sent[0].reply_markup)[:3] == ["◀️", "1 / 3", "▶️"]
    assert _data(sent[0].reply_markup)[0] == Browse(cat=1, pos=2).pack(), "◀️ on the first card wraps to the last"
    assert len(_calls(harness, DeleteMessage)) == 1


async def test_arrows_flip_the_card_in_place(harness):
    await harness.press(CUSTOMER_ID, Browse(cat=1, pos=1), on_photo=True)
    edit = _calls(harness, EditMessageMedia)[-1]
    assert "Smoked Black Tea" in edit.media.caption and "2 / 3" in _labels(edit.reply_markup)
    assert harness.sent_to(CUSTOMER_ID) == [] and _calls(harness, DeleteMessage) == []


async def test_position_wraps_around_and_survives_a_shorter_category(harness):
    await harness.press(CUSTOMER_ID, Browse(cat=1, pos=7), on_photo=True)  # 7 % 3 == 1
    assert "Smoked Black Tea" in _calls(harness, EditMessageMedia)[-1].media.caption


async def test_add_turns_into_a_quantity_stepper_with_the_cart_total(harness):
    here = dict(cat=1, pos=0, product_id=1)
    await harness.press(CUSTOMER_ID, CardAct(action="add", **here), on_photo=True)
    assert EN["added_to_cart"].format(name="Alpine Green Tea, 100 g") in harness.alerts()
    labels = _labels(_calls(harness, EditMessageMedia)[-1].reply_markup)
    assert ["➖", EN["btn_in_cart"].format(qty=1), "➕"] == labels[3:6]
    assert EN["btn_cart_total"].format(count=1, total="$12.50") in labels

    await harness.press(CUSTOMER_ID, CardAct(action="inc", **here), on_photo=True)
    labels = _labels(_calls(harness, EditMessageMedia)[-1].reply_markup)
    assert EN["btn_in_cart"].format(qty=2) in labels and EN["btn_cart_total"].format(count=2, total="$25.00") in labels

    for _ in range(2):
        await harness.press(CUSTOMER_ID, CardAct(action="dec", **here), on_photo=True)
    labels = _labels(_calls(harness, EditMessageMedia)[-1].reply_markup)
    assert EN["btn_add"] in labels and not any(label.startswith("🛒") for label in labels)


async def test_cart_replaces_the_card_and_leads_back_to_it(harness):
    await harness.press(CUSTOMER_ID, Browse(cat=2, pos=1), on_photo=True)
    await harness.press(CUSTOMER_ID, CardAct(action="add", cat=2, pos=1, product_id=5), on_photo=True)
    await harness.press(CUSTOMER_ID, Menu(action="cart"), on_photo=True)
    cart = harness.sent_to(CUSTOMER_ID)[-1]
    assert isinstance(cart, SendMessage) and "Maple Morning Candle × 1" in cart.text
    assert len(_calls(harness, DeleteMessage)) == 1, "the photo card is gone, not captioned with the cart"
    assert _calls(harness, EditMessageCaption) == []
    back = [b for row in cart.reply_markup.inline_keyboard for b in row if b.text == EN["btn_continue"]]
    assert back and back[0].callback_data == Browse(cat=2, pos=1).pack()


async def test_menu_from_a_card_replaces_the_photo(harness):
    await harness.press(CUSTOMER_ID, Menu(action="home"), on_photo=True)
    assert "Welcome" in harness.sent_to(CUSTOMER_ID)[-1].text
    assert _calls(harness, EditMessageCaption) == [] and len(_calls(harness, DeleteMessage)) == 1


async def test_product_without_a_photo_is_a_text_card_edited_in_place(harness):
    await _set_photo(harness, 1, None)
    await harness.press(CUSTOMER_ID, Cat(id=1))  # pressed on a text message
    edit = _calls(harness, EditMessageText)[-1]
    assert edit.text.startswith("<b>Alpine Green Tea, 100 g</b>") and harness.sent_to(CUSTOMER_ID) == []


async def test_a_broken_photo_link_falls_back_to_a_text_card(harness):
    await _set_photo(harness, 1, "https://example.invalid/x.jpg")
    real = harness.session.make_request

    async def failing_photos(bot, method, timeout=None):
        if isinstance(method, SendPhoto):
            raise TelegramBadRequest(method=method, message="Bad Request: wrong file identifier/HTTP URL specified")
        return await real(bot, method, timeout)

    harness.session.make_request = failing_photos
    await harness.press(CUSTOMER_ID, Menu(action="catalog"))
    await harness.press(CUSTOMER_ID, Cat(id=1))
    card = harness.sent_to(CUSTOMER_ID)[-1]
    assert isinstance(card, SendMessage) and card.text.startswith("<b>Alpine Green Tea")
    assert "1 / 3" in _labels(card.reply_markup)


async def test_hidden_product_button_explains_and_shows_the_category_again(harness):
    async with harness.dp.workflow_data["sessionmaker"]() as s:
        await s.execute(update(Product).where(Product.id == 1).values(is_active=False))
        await s.commit()
    await harness.press(CUSTOMER_ID, CardAct(action="add", cat=1, pos=0, product_id=1), on_photo=True)
    assert EN["product_unavailable"] in harness.alerts()
    assert "Smoked Black Tea" in _calls(harness, EditMessageMedia)[-1].media.caption
    await harness.press(CUSTOMER_ID, Item(product_id=1))
    assert harness.alerts().count(EN["product_unavailable"]) == 2


async def test_photo_is_reused_by_file_id_after_the_first_send(monkeypatch):
    monkeypatch.setattr(common, "_photo_ids", {})
    sent = Message(message_id=1, date=datetime.now(), chat=Chat(id=1, type="private"),
                   photo=[PhotoSize(file_id="small", file_unique_id="s", width=90, height=90),
                          PhotoSize(file_id="big", file_unique_id="b", width=1200, height=900)])
    common._remember_photo("https://x.test/a.jpg", sent)
    assert common._photo("https://x.test/a.jpg") == "big"
    assert common._photo("https://x.test/other.jpg") == "https://x.test/other.jpg"
