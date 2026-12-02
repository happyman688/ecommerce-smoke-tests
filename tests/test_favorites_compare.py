"""Избранные товары и сравнение товаров (гость)."""

import pytest

from known_issues import known_bug
from pages.base import BasePage
from pages.catalog import CatalogPage, ProductPage

pytestmark = pytest.mark.smoke

FAVORITES_URL = "/personal/favorite/"
COMPARE_URL = "/catalog/compare.php"
WISH, COMPARE = ".wish_count", ".compare_count"


@pytest.fixture
def product(page, affordable_product):
    p = ProductPage(page)
    p.open(affordable_product[0])
    p.title.wait_for()
    p.name = p.title.inner_text().strip()
    return p


def test_add_to_favorites(product):
    """Добавление в избранное: кнопка подсвечивается, счётчик в шапке растёт, товар виден на странице избранного."""
    page = product.page
    button = product.wish_button
    button.click()
    assert product.eventually(lambda: product.is_marked(button), bool), "Кнопка «В избранное» не подсветилась"
    counters = product.eventually(lambda: product.counter_values(WISH), lambda c: any(v >= 1 for v in c))
    assert any(v == 1 for v in counters), f"Счётчик избранного в шапке не стал 1: {counters}"

    product.open(FAVORITES_URL)
    page.locator("h1").first.wait_for()
    assert "Избранные товары" in page.locator("h1").first.inner_text()
    cards = CatalogPage(page)
    cards.cards.first.wait_for()
    assert product.name[:20] in " ".join(cards.card_titles()), "Добавленный товар не появился на странице избранного"


def test_remove_from_favorites(product):
    """Повторный клик убирает товар из избранного, счётчик обнуляется."""
    page = product.page
    button = product.wish_button
    button.click()
    assert product.eventually(lambda: product.is_marked(button), bool)
    # кнопка подсвечивается сразу, а сервер отвечает позже — ждём счётчик, иначе второй клик потеряется
    product.eventually(lambda: product.counter_values(WISH), lambda c: any(v >= 1 for v in c))
    button.click()  # повторный клик снимает отметку
    assert product.eventually(lambda: not product.is_marked(button), bool), "Повторный клик не убрал товар из избранного"
    counters = product.eventually(lambda: product.counter_values(WISH), lambda c: all(v == 0 for v in c))
    assert all(v == 0 for v in counters), f"Счётчик избранного не обнулился: {counters}"
    product.open(FAVORITES_URL)
    page.locator("h1").first.wait_for()
    assert CatalogPage(page).cards.count() == 0, "Удалённый товар остался на странице избранного"


def test_favorites_page_empty_for_new_visitor(page):
    """У нового посетителя страница избранного открывается и пуста."""
    BasePage(page).open(FAVORITES_URL)
    page.locator("h1").first.wait_for()
    assert "Избранные товары" in page.locator("h1").first.inner_text()
    assert CatalogPage(page).cards.count() == 0


def test_add_to_compare(product):
    """Добавление к сравнению: кнопка подсвечивается, счётчик в шапке растёт."""
    button = product.compare_button
    button.click()
    assert product.eventually(lambda: product.is_marked(button), bool), "Кнопка «Сравнить» не подсветилась"
    counters = product.eventually(lambda: product.counter_values(COMPARE), lambda c: any(v >= 1 for v in c))
    assert any(v == 1 for v in counters), f"Счётчик сравнения в шапке не стал 1: {counters}"


@known_bug("BUG-001")
def test_compare_page_opens(product):
    """Страница сравнения должна открываться и показывать добавленный товар."""
    product.compare_button.click()
    product.eventually(lambda: product.counter_values(COMPARE), lambda c: any(v >= 1 for v in c))
    resp = product.open(COMPARE_URL)
    assert resp.status == 200, (
        f"Страница сравнения {COMPARE_URL} отдаёт код {resp.status} вместо 200 (в шапке и меню ссылка ведёт именно на неё)"
    )
    assert "не найдена" not in product.page.title().lower(), "Страница сравнения показывает «Страница не найдена»"
    assert product.name[:20] in product.page.locator("body").inner_text(), "Добавленный товар не виден на странице сравнения"
