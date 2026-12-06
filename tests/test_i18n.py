"""i18n completeness: every language must define the same keys with the same placeholders."""
import re

import pytest

from app.i18n import EN, LANGS, RU, TEXTS, UZ, resolve_lang, t
from app.services.orders import PAYMENT_METHODS, STATUSES

PLACEHOLDER = re.compile(r"{(\w+)}")


@pytest.mark.parametrize("lang", [lang for lang in LANGS if lang != "en"])
def test_same_keys_in_every_language(lang):
    assert set(EN) - set(TEXTS[lang]) == set(), f"missing in {lang}"
    assert set(TEXTS[lang]) - set(EN) == set(), f"extra in {lang}"


@pytest.mark.parametrize("key", sorted(EN))
def test_placeholders_match_and_text_not_empty(key):
    for lang in LANGS:
        assert TEXTS[lang][key].strip(), f"{lang}:{key} is empty"
        assert set(PLACEHOLDER.findall(TEXTS[lang][key])) == set(PLACEHOLDER.findall(EN[key])), f"{lang}:{key}"


def test_every_status_and_payment_method_has_a_label():
    for key in [f"status_{s}" for s in STATUSES] + [f"payment_{m}" for m in PAYMENT_METHODS]:
        assert all(key in TEXTS[lang] for lang in LANGS)


def test_russian_texts_are_actually_translated():
    cyrillic = sum(1 for v in RU.values() if re.search("[а-яА-Я]", v))
    assert cyrillic >= len(RU) * 0.95


def test_uzbek_texts_are_actually_translated():
    same_as_english = [k for k in EN if UZ[k] == EN[k]]
    # only pure placeholders / emoji lines may stay identical
    assert all(not re.search("[a-zA-Z]{3,}", PLACEHOLDER.sub("", EN[k])) for k in same_as_english), same_as_english
    assert not any(re.search("[а-яА-Я]", v) for v in UZ.values()), "Uzbek texts are in Latin script"


@pytest.mark.parametrize("code,lang", [("ru", "ru"), ("ru-RU", "ru"), ("uk", "ru"), ("en", "en"),
                                       ("en-US", "en"), ("de", "en"), (None, "en"), ("", "en"),
                                       ("uz", "uz"), ("uz-Latn", "uz")])
def test_resolve_lang(code, lang):
    assert resolve_lang(code) == lang


def test_resolve_lang_fallback_only_for_languages_the_bot_lacks():
    assert resolve_lang("de", "uz") == "uz" and resolve_lang(None, "uz") == "uz"
    assert resolve_lang("en", "uz") == "en" and resolve_lang("ru", "uz") == "ru"
    assert resolve_lang("de", "xx") == "en"


def test_t_formats_and_falls_back_to_english():
    for lang in LANGS:
        assert "Maple" in t(lang, "welcome", shop="Maple")
    assert t("xx", "cancelled") == EN["cancelled"]
