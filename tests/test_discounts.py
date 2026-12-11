"""Скидки: арифметика на карточках и одна и та же цена в каталоге, на странице товара и в корзине."""

import pytest

from pages.base import to_int
from pages.basket import BasketPage
from pages.catalog import CatalogPage, ProductPage

pytestmark = pytest.mark.smoke

CATEGORIES = [
    "/catalog/aksessuary/",
    "/catalog/keramika/rakoviny/?sort=price&order=asc",
    "/catalog/smesiteli/",
    "/catalog/aksessuary/?sort=price&order=asc",
]


def math_errors(cards: list[dict]) -> list[str]:
    errors = []
    for c in cards:
        if abs(c["old"] - c["saving"] - c["price"]) > 1:
            errors.append(f"{c['title']}: {c['old']} − {c['saving']} ≠ {c['price']}")
        # процент на ценнике округлён до целого, поэтому допускаем полпроцента от старой цены
        expected = c["old"] * (100 - c["percent"]) / 100
        if abs(expected - c["price"]) > c["old"] * 0.005 + 1:
            errors.append(f"{c['title']}: {c['old']} со скидкой {c['percent']}% = {expected:.0f}, а показано {c['price']}")
    return errors


@pytest.mark.parametrize("category", CATEGORIES)
def test_discount_math_in_catalog(page, category):
    """На каждой карточке со скидкой: старая цена − процент = новая цена, и сумма экономии сходится."""
    catalog = CatalogPage(page)
    catalog.open(category)
    catalog.wait_for_cards()
    cards = catalog.discounted_cards()
    if not cards:
        pytest.skip(f"{category}: сейчас нет товаров со скидкой")
    errors = math_errors(cards)
    assert not errors, f"{category}: неверный расчёт скидки:\n" + "\n".join(errors[:10])


@pytest.mark.parametrize("category", CATEGORIES[:3])
def test_same_price_in_catalog_product_and_cart(page, category):
    """Цена товара со скидкой одинакова в каталоге, на странице товара и в корзине."""
    catalog = CatalogPage(page)
    catalog.open(category)
    catalog.wait_for_cards()
    buyable = [c for c in catalog.discounted_cards() if c["buyable"]]
    if not buyable:
        pytest.skip(f"{category}: сейчас нет товаров со скидкой, которые можно купить")
    card = buyable[0]

    product = ProductPage(page)
    product.open(card["href"])
    product.title.wait_for()
    cost = page.locator(".cost.prices:visible").first
    on_page = [to_int(v) for v in cost.locator(".price_value").all_inner_texts()]
    assert on_page[:2] == [card["price"], card["old"]], (
        f"{card['title']}: в каталоге {card['price']} (было {card['old']}), на странице товара {on_page[:2]}"
    )

    product.add_to_cart()
    basket = BasketPage(page)
    basket.open_basket()
    old_in_cart = to_int(page.locator("[id^=basket-item-sum-price-old-]").first.inner_text())
    assert basket.item_sum == card["price"], f"{card['title']}: в каталоге {card['price']}, в корзине {basket.item_sum}"
    assert basket.total == card["price"], f"{card['title']}: итог корзины {basket.total}, а цена {card['price']}"
    assert old_in_cart == card["old"], f"{card['title']}: старая цена в каталоге {card['old']}, в корзине {old_in_cart}"
