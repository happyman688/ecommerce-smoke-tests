"""Фильтры каталога: выбрали цену и бренд — в выдаче только подходящие товары."""

import pytest

from known_issues import known_bug
from pages.catalog import CatalogPage

pytestmark = pytest.mark.smoke

CATEGORY = "/catalog/keramika/rakoviny/"
LOW, HIGH = 5000, 7000
BRAND = "Abber"


def wait_filtered(catalog, find_wrong) -> list:
    """Список перестраивается без перезагрузки и на мгновение пуст — ждём, пока появятся товары и все подойдут.
    Возвращает неподходящие (пустой список — всё хорошо)."""
    _, wrong = catalog.eventually(
        lambda: (catalog.cards.count(), find_wrong(catalog)), lambda r: r[0] > 0 and not r[1], timeout=30
    )
    return wrong


@pytest.fixture
def catalog(page):
    catalog = CatalogPage(page)
    catalog.open(CATEGORY)
    catalog.wait_for_cards()
    page.wait_for_timeout(2000)  # скрипт фильтра подключается позже карточек
    return catalog


def outside_price(catalog) -> list[int]:
    """Цены (до скидки — по ним фильтрует сайт), не попавшие в диапазон."""
    return [p for p in catalog.card_base_prices() if not LOW <= p <= HIGH]


def other_brands(catalog) -> list[str]:
    return [t for t in catalog.card_titles() if BRAND.lower() not in t.lower()]


def test_filter_by_price(catalog):
    """Фильтр по цене: все товары в выдаче укладываются в диапазон."""
    catalog.set_price_filter(LOW, HIGH)
    wrong = wait_filtered(catalog, outside_price)
    assert catalog.cards.count() > 0, "После фильтра по цене нет товаров"
    assert not wrong, f"Вне диапазона {LOW}–{HIGH} ₽: {wrong}"


def test_filter_by_brand(catalog):
    """Фильтр по бренду: в выдаче только выбранный бренд."""
    catalog.select_brand_filter(BRAND)
    wrong = wait_filtered(catalog, other_brands)
    assert catalog.cards.count() > 0, "После фильтра по бренду нет товаров"
    assert not wrong, f"В выдаче есть не {BRAND}: {wrong[:5]}"


def test_filter_by_price_and_brand_together(catalog):
    """Цена и бренд вместе: выполняются оба условия."""
    catalog.set_price_filter(LOW, HIGH)
    wait_filtered(catalog, outside_price)
    catalog.select_brand_filter(BRAND)
    wrong_brand = wait_filtered(catalog, other_brands)
    wrong_price = outside_price(catalog)
    assert catalog.cards.count() > 0, "По двум фильтрам нет товаров"
    assert not wrong_brand, f"В выдаче есть не {BRAND}: {wrong_brand[:5]}"
    assert not wrong_price, f"Вне диапазона {LOW}–{HIGH} ₽: {wrong_price}"


@known_bug("BUG-010")
def test_filter_price_matches_displayed_price(page):
    """Цена, которую видит покупатель (со скидкой), тоже не выходит за выбранный диапазон."""
    catalog = CatalogPage(page)
    catalog.open(f"{CATEGORY}filter/price-base-from-{LOW}-to-{HIGH}/apply/?sort=price&order=asc")
    catalog.wait_for_cards()
    wrong = [p for p in catalog.card_prices() if p and not LOW <= p <= HIGH]
    assert not wrong, f"Показаны цены вне выбранного диапазона {LOW}–{HIGH} ₽: {wrong}"
