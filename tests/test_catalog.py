"""Каталог, сортировка, пагинация, поиск, карточка товара."""

import re

import pytest

from known_issues import known_bug
from pages.base import BasePage
from pages.catalog import CatalogPage, ProductPage

CATEGORY = "/catalog/keramika/rakoviny/"


@pytest.mark.smoke
def test_category_shows_products(page):
    """Категория показывает товары с названиями и ценами."""
    catalog = CatalogPage(page)
    catalog.open(CATEGORY)
    catalog.wait_for_cards()
    assert catalog.cards.count() >= 10, f"В категории мало товаров: {catalog.cards.count()}"
    titles = catalog.card_titles()
    assert all(t.strip() for t in titles), "У части карточек пустое название"
    prices = catalog.card_prices()
    assert sum(1 for p in prices if p > 0) >= len(prices) * 0.8, f"У многих карточек нет цены: {prices}"


def test_category_pagination(page):
    """Переход на вторую страницу каталога меняет список товаров."""
    catalog = CatalogPage(page)
    catalog.open(CATEGORY)
    catalog.wait_for_cards()
    first_titles = catalog.card_titles()
    catalog.next_page_link().click()
    page.wait_for_url(re.compile(r"PAGEN_1=2"), wait_until="commit")
    catalog.wait_for_cards()
    assert catalog.card_titles() != first_titles, "После перехода на страницу 2 товары не изменились"


@pytest.mark.parametrize("order", ["asc", "desc"])
def test_sort_by_price(page, order):
    """Сортировка по цене: цены идут по порядку (товары «под заказ» с ценой 0 не считаем).
    Сайт сортирует по цене ДО скидки, поэтому сравниваем именно её."""
    catalog = CatalogPage(page)
    catalog.open_sorted_by_price(CATEGORY, order)
    prices = [p for p in catalog.card_base_prices() if p > 0]
    assert len(prices) >= 5, f"Слишком мало цен для проверки: {prices}"
    expected = sorted(prices, reverse=(order == "desc"))
    assert prices == expected, f"Сортировка {order} нарушена: {prices}"


@known_bug("BUG-003")
def test_sort_by_price_matches_displayed_prices(page):
    """Сортировка «по возрастанию»: цены, которые видит покупатель (со скидкой), тоже идут по порядку."""
    catalog = CatalogPage(page)
    catalog.open_sorted_by_price(CATEGORY, "asc")
    prices = [p for p in catalog.card_prices() if p > 0]
    assert prices == sorted(prices), f"Видимые цены идут не по возрастанию: {prices}"


@known_bug("BUG-004")
def test_no_zero_price_shown_for_products(page):
    """Ни у одного товара в списке не должна отображаться цена «0 ₽»."""
    catalog = CatalogPage(page)
    catalog.open_sorted_by_price("/catalog/dushevye/", "asc")
    zero = [t for t, p in zip(catalog.card_titles(), catalog.card_prices(), strict=True) if p == 0]
    assert not zero, f"Товары с ценой 0 ₽: {zero[:3]}"


def test_zero_price_products_are_not_purchasable(page):
    """Товар с ценой 0 ₽ нельзя положить в корзину (нет кнопки «В корзину»)."""
    catalog = CatalogPage(page)
    catalog.open_sorted_by_price("/catalog/dushevye/", "asc")
    buyable = page.evaluate(
        """(sel) => [...document.querySelectorAll(sel)].filter(c => {
            const p = c.querySelector('.price_value');
            return p && parseInt(p.innerText.replace(/\\D/g, '') || '0') === 0 && c.querySelector('.btn.to-cart');
        }).map(c => c.querySelector('a.dark_link').innerText)""",
        ".catalog-block-view__item",
    )
    assert not buyable, f"Можно купить за 0 ₽: {buyable}"


@pytest.mark.smoke
def test_search_finds_products(page):
    """Поиск «раковина» возвращает раковины."""
    base = BasePage(page)
    base.open("/")
    base.search("раковина")
    catalog = CatalogPage(page)
    catalog.wait_for_cards()
    titles = " ".join(catalog.card_titles()).lower()
    assert "раковин" in titles, f"В результатах поиска «раковина» нет раковин: {titles[:200]}"


def test_search_nothing_found(page):
    """Бессмысленный запрос: товаров нет, показано сообщение «ничего не найдено»."""
    base = BasePage(page)
    base.open("/")
    base.search("zzqqxx98765")
    page.wait_for_load_state("domcontentloaded")
    assert CatalogPage(page).cards.count() == 0, "На бессмысленный запрос поиск вернул товары"
    body = page.locator("body").inner_text().lower()
    assert "не найден" in body or "ничего" in body, "Нет сообщения «ничего не найдено»"


@pytest.mark.smoke
def test_product_card(page):
    """Карточка товара: заголовок, цена, фото и кнопка «В корзину»."""
    catalog = CatalogPage(page)
    catalog.open(CATEGORY)
    catalog.wait_for_cards()
    card_title = catalog.card_titles()[0].strip()
    href = page.locator(".catalog-block-view__item a.thumb").first.get_attribute("href")
    product = ProductPage(page)
    product.open(href)
    product.title.wait_for()
    assert product.title.inner_text().strip()[:15] == card_title[:15], "Заголовок карточки не совпал с каталогом"
    assert product.price.is_visible(), "На карточке не видна цена"
    assert product.main_image.is_visible(), "На карточке не видно фото товара"
    assert product.add_to_cart_button.is_visible(), "На карточке нет кнопки «В корзину»"
