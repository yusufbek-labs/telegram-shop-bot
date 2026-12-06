"""Typed callback data (aiogram CallbackData factories).

Anyone can send any callback data with a modified client, so ids are bounded to what SQLite can
store: an out-of-range id fails the filter cleanly instead of raising inside a handler.
"""
from typing import Annotated

from aiogram.filters.callback_data import CallbackData
from pydantic import Field

Id = Annotated[int, Field(ge=0, lt=2**63)]
Pos = Annotated[int, Field(ge=0, lt=10_000)]  # a product's place inside its category


class Menu(CallbackData, prefix="m"):
    action: str  # home | catalog | cart | search | orders | language | help


class Cat(CallbackData, prefix="c"):
    id: Id


class AddToCart(CallbackData, prefix="a"):
    """The old per-card button; kept so cards already sitting in chats keep working."""
    product_id: Id


class Browse(CallbackData, prefix="b"):
    """Show the product at `pos` of category `cat` in the one live shop message."""
    cat: Id
    pos: Pos = 0


class CardAct(CallbackData, prefix="ca"):
    action: str  # add | inc | dec
    cat: Id
    pos: Pos
    product_id: Id


class Item(CallbackData, prefix="i"):
    """Open one product (from search results) in its category browser."""
    product_id: Id


class CartAct(CallbackData, prefix="k"):
    action: str  # inc | dec | del | clear | checkout
    product_id: Id = 0


class Pay(CallbackData, prefix="pay"):
    method: str


class Confirm(CallbackData, prefix="cf"):
    ctx: str  # checkout | product | broadcast
    ok: bool


class Lang(CallbackData, prefix="l"):
    code: str


class OrderStatusCb(CallbackData, prefix="os"):
    order_id: Id
    status: str


class OrderOpen(CallbackData, prefix="oo"):
    order_id: Id


class OrdersFilter(CallbackData, prefix="of"):
    status: str  # "all" or a status


class ProductToggle(CallbackData, prefix="pt"):
    product_id: Id


class ProductEdit(CallbackData, prefix="pe"):
    product_id: Id


class PickCategory(CallbackData, prefix="pc"):
    category_id: Id


class EditField(CallbackData, prefix="ef"):
    field: str  # name | price | description | image


class OrderReceipt(CallbackData, prefix="or"):
    order_id: Id


class AdminNav(CallbackData, prefix="an"):
    section: str  # products | categories


class ProductDelete(CallbackData, prefix="pd"):
    product_id: Id
    confirmed: bool = False


class CategoryNew(CallbackData, prefix="cn"):
    pass


class CategoryEdit(CallbackData, prefix="ce"):
    category_id: Id


class CategoryDelete(CallbackData, prefix="cd"):
    category_id: Id
    confirmed: bool = False
