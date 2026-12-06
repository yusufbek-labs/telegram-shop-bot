"""Slash commands: Uzbek names next to the English ones, the customer's own orders, and the menus."""
import re

import pytest
from aiogram.methods import SetMyCommands

from app.callbacks import Lang
from app.i18n import EN, RU, UZ
from app.menus import ADMIN_EXTRA, CUSTOMER_MENU, NAMES, set_commands
from tests.conftest import ADMIN_ID, CUSTOMER_ID


@pytest.mark.parametrize("english, uzbek", [
    ("/catalog", "/katalog"), ("/cart", "/savat"), ("/search", "/qidirish"), ("/myorders", "/buyurtmalarim"),
    ("/language", "/til"), ("/help", "/yordam"), ("/cancel", "/bekor"), ("/start", "/menyu"),
])
async def test_uzbek_names_do_what_the_english_ones_do(settings, seeded, english, uzbek):
    from tests.conftest import Harness

    answers = []
    for command in (english, uzbek):
        h = Harness(settings, seeded)
        await h.say(CUSTOMER_ID, command, lang="uz")
        answers.append(h.texts_to(CUSTOMER_ID))
    assert answers[0] == answers[1] and answers[0]
    assert UZ["unknown_command"] not in answers[1]


async def test_customers_see_their_own_orders(harness):
    await harness.say(CUSTOMER_ID, "/myorders")
    assert harness.texts_to(CUSTOMER_ID)[-1] == EN["my_orders_empty"]
    await harness.say(CUSTOMER_ID, "/orders")  # the shop's order list stays admin only
    assert harness.texts_to(CUSTOMER_ID)[-1] == EN["no_permission"]


async def test_the_menu_follows_the_language_picked_in_the_bot(harness):
    await harness.say(CUSTOMER_ID, "/start", lang="ru")
    await harness.press(CUSTOMER_ID, Lang(code="uz"), lang="ru")
    menus = [c for c in harness.session.calls if isinstance(c, SetMyCommands)]
    assert len(menus) == 1 and menus[0].scope.chat_id == CUSTOMER_ID
    assert [c.command for c in menus[0].commands] == [c for c, _ in CUSTOMER_MENU["uz"]]


async def test_an_admin_keeps_the_shop_tools_after_switching_language(harness):
    await harness.say(ADMIN_ID, "/start")
    await harness.press(ADMIN_ID, Lang(code="ru"))
    last = [c for c in harness.session.calls if isinstance(c, SetMyCommands)][-1]
    names = [c.command for c in last.commands]
    assert names[:2] == ["start", "catalog"] and "myorders" in names and "stats" in names


@pytest.mark.parametrize("texts", [EN, RU, UZ], ids=["en", "ru", "uz"])
def test_help_mentions_only_commands_that_exist(texts):
    known = {name for names in NAMES.values() for name in names} | {c for c, _ in ADMIN_EXTRA}
    mentioned = set(re.findall(r"(?<![\w/<])/([a-z_]+)", " ".join(v for v in texts.values() if isinstance(v, str))))
    assert mentioned and mentioned <= known, mentioned - known


def test_every_menu_entry_is_a_known_command():
    known = {name for names in NAMES.values() for name in names}
    for lang, items in CUSTOMER_MENU.items():
        assert {c for c, _ in items} <= known, lang
        assert len(items) == len(CUSTOMER_MENU["en"])


async def test_the_default_menu_is_in_the_shops_language(harness, settings):
    await set_commands(harness.bot, settings.model_copy(update={"default_language": "uz"}))
    calls = [c for c in harness.session.calls if isinstance(c, SetMyCommands)]
    default = [c for c in calls if c.language_code is None and c.scope is None][0]
    assert [c.command for c in default.commands][:3] == ["start", "katalog", "qidirish"]
    assert {c.language_code for c in calls} >= {"en", "ru", "uz"}
