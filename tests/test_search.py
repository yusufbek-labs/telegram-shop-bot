"""Product search by name or category: handlers (real Dispatcher) and the matching service."""
import pytest
from sqlalchemy import select

from app.callbacks import Item, Menu, ProductToggle
from app.db.models import Product
from app.i18n import EN, RU
from app.repositories import CatalogRepo
from app.services.catalog import normalize, search_products
from tests.conftest import ADMIN_ID, CUSTOMER_ID


async def _add_products(harness, *items):
    """items: (category_id, name) pairs."""
    async with harness.dp.workflow_data["sessionmaker"]() as s:
        for category_id, name in items:
            await CatalogRepo(s).add_product(
                category_id=category_id, name=name, description="d", price_cents=500, image_url=None
            )
        await s.commit()


async def test_a_single_match_opens_its_product_card_right_away(harness):
    await harness.say(CUSTOMER_ID, "/search green")
    sent = harness.sent_to(CUSTOMER_ID)
    assert len(sent) == 1 and type(sent[0]).__name__ == "SendPhoto"
    assert sent[0].caption.startswith("<b>Alpine Green Tea, 100 g</b>") and "$12.50" in sent[0].caption
    labels = [b.text for row in sent[0].reply_markup.inline_keyboard for b in row]
    assert EN["btn_add"] in labels and "1 / 3" in labels


async def test_several_matches_come_as_one_message_with_a_button_each(harness):
    await harness.say(CUSTOMER_ID, "/search candle")
    sent = harness.sent_to(CUSTOMER_ID)
    assert len(sent) == 1, "no pile of cards"
    assert "Search: candle" in sent[0].text and "Found 4" in sent[0].text and "Travel Tin Candle — $9.00" in sent[0].text
    data = [b.callback_data for row in sent[0].reply_markup.inline_keyboard for b in row]
    assert Item(product_id=6).pack() in data and Menu(action="search").pack() in data
    await harness.press(CUSTOMER_ID, Item(product_id=6))  # Travel Tin Candle, third in Candles
    card = harness.sent_to(CUSTOMER_ID)[-1]
    assert "Travel Tin Candle" in card.caption
    assert "3 / 3" in [b.text for row in card.reply_markup.inline_keyboard for b in row]


async def test_search_is_case_insensitive_and_needs_every_word(harness):
    await harness.say(CUSTOMER_ID, "/search ALPINE green")
    assert "Alpine Green Tea" in " ".join(harness.texts_to(CUSTOMER_ID))
    await harness.say(CUSTOMER_ID, "/search alpine candle")
    assert harness.texts_to(CUSTOMER_ID)[-1] == EN["search_nothing"].format(query="alpine candle")


async def test_search_matches_cyrillic_names_in_any_case(harness):
    await _add_products(harness, (1, "Зелёный чай Алтай"), (1, "Чёрный чай с бергамотом"), (2, "Свеча Лаванда"))
    await harness.say(CUSTOMER_ID, "/search ЗЕЛЕНЫЙ")  # upper case, and е for ё
    shown = " ".join(harness.texts_to(CUSTOMER_ID))
    assert "Зелёный чай Алтай" in shown and "Чёрный" not in shown

    await harness.say(CUSTOMER_ID, "/search чАй")
    shown = " ".join(harness.texts_to(CUSTOMER_ID)[1:])
    assert "Зелёный чай Алтай" in shown and "Чёрный чай с бергамотом" in shown


async def test_search_matches_category_names_in_both_languages(harness):
    await harness.say(CUSTOMER_ID, "/search СВЕЧИ")  # the Russian name of "Candles"
    shown = " ".join(harness.texts_to(CUSTOMER_ID))
    assert "Pine Forest Candle" in shown and "Maple Morning Candle" in shown and "Travel Tin Candle" in shown
    assert "Alpine Green Tea" not in shown


async def test_search_nothing_found_offers_next_steps(harness):
    await harness.say(CUSTOMER_ID, "/search unicorn")
    reply = harness.sent_to(CUSTOMER_ID)[-1]
    assert reply.text == EN["search_nothing"].format(query="unicorn")
    labels = [b.text for row in reply.reply_markup.inline_keyboard for b in row]
    assert labels == [EN["btn_search_again"], EN["btn_catalog"], EN["btn_cart"]]
    assert len(harness.sent_to(CUSTOMER_ID)) == 1, "no header, cards or footer"


async def test_search_skips_hidden_products(harness):
    await harness.press(ADMIN_ID, ProductToggle(product_id=1))  # Alpine Green Tea off
    await harness.say(CUSTOMER_ID, "/search alpine")
    assert harness.texts_to(CUSTOMER_ID)[-1] == EN["search_nothing"].format(query="alpine")


async def test_search_query_is_escaped_in_replies(harness):
    await harness.say(CUSTOMER_ID, "/search <b>x</b>")
    assert "&lt;b&gt;x&lt;/b&gt;" in harness.texts_to(CUSTOMER_ID)[-1]


async def test_menu_button_asks_for_a_query_then_searches(harness):
    await harness.say(CUSTOMER_ID, "/start")
    menu = harness.sent_to(CUSTOMER_ID)[-1].reply_markup.inline_keyboard
    assert Menu(action="search").pack() in [b.callback_data for row in menu for b in row]

    sent_before = len(harness.sent_to(CUSTOMER_ID))
    for _ in range(3):  # tapping again and again must not pile up prompts and menus
        await harness.press(CUSTOMER_ID, Menu(action="search"))
    assert len(harness.sent_to(CUSTOMER_ID)) == sent_before
    assert harness.edits()[-1].text == EN["search_prompt"]
    await harness.say(CUSTOMER_ID, "maple")
    assert "Maple Morning Candle" in " ".join(harness.texts_to(CUSTOMER_ID))

    await harness.say(CUSTOMER_ID, "maple")  # the query step is over: plain text is not a search any more
    assert harness.texts_to(CUSTOMER_ID)[-1] == EN["unknown_input"]


async def test_search_without_arguments_prompts_and_rejects_bad_queries(harness):
    await harness.say(CUSTOMER_ID, "/search")
    assert harness.texts_to(CUSTOMER_ID)[-1] == EN["search_prompt"]
    await harness.say(CUSTOMER_ID, "a")
    assert harness.texts_to(CUSTOMER_ID)[-1] == EN["search_invalid"]
    await harness.say(CUSTOMER_ID, "x" * 51)
    assert harness.texts_to(CUSTOMER_ID)[-1] == EN["search_invalid"]
    await harness.say(CUSTOMER_ID, "linen")  # still in the query step
    assert "Linen Tea Towel" in " ".join(harness.texts_to(CUSTOMER_ID))


async def test_search_caps_the_number_of_results(harness):
    await _add_products(harness, *[(3, f"Widget {n}") for n in range(12)])
    await harness.say(CUSTOMER_ID, "/search widget")
    reply = harness.sent_to(CUSTOMER_ID)[-1]
    assert "Found 12" in reply.text and reply.text.endswith(EN["search_more"].format(shown=10))
    items = [b for row in reply.reply_markup.inline_keyboard for b in row if b.callback_data.startswith("i:")]
    assert len(items) == 10


async def test_search_in_russian(harness):
    await harness.say(CUSTOMER_ID, "/search tea", lang="ru")
    assert "Поиск: tea" in harness.texts_to(CUSTOMER_ID)[0]
    await harness.say(CUSTOMER_ID, "/search ничегонет", lang="ru")
    assert harness.texts_to(CUSTOMER_ID)[-1] == RU["search_nothing"].format(query="ничегонет")


@pytest.mark.parametrize("text,folded", [("  Зелёный   ЧАЙ ", "зеленый чай"), ("Tea", "tea"), ("", "")])
def test_normalize(text, folded):
    assert normalize(text) == folded


async def test_search_products_service_returns_active_matches_in_catalog_order(seeded):
    async with seeded() as s:
        tea = await search_products(s, "tea")
        assert [p.id for p in tea] == [1, 2, 3, 7, 8, 9]  # the Tea category plus other names containing "tea"
        assert await search_products(s, "   ") == []
        product = (await s.scalars(select(Product).where(Product.id == 2))).one()
        product.is_active = False
        await s.flush()
        assert 2 not in [p.id for p in await search_products(s, "tea")]
