"""Страница товара: фотографии листаются, вкладки открываются."""

import pytest

from pages.catalog import ProductPage

pytestmark = pytest.mark.smoke

PRODUCT = "/product/rakovina_art_max_am_lav_400_mr_a_40_sm/"  # у товара два фото и все вкладки

ACTIVE_PHOTO_JS = """() => [...document.querySelectorAll('.detail-gallery-big__item')]
    .findIndex(e => e.classList.contains('swiper-slide-active'))"""


@pytest.fixture
def product(page):
    product = ProductPage(page)
    product.open(PRODUCT)
    product.title.wait_for()
    page.wait_for_timeout(2500)  # галерея и вкладки оживают после загрузки скриптов
    return product


def test_gallery_switches_photo(product):
    """Нажатие на вторую миниатюру показывает вторую фотографию."""
    page = product.page
    thumbs = page.locator(".gallery__item--thumb:visible")
    assert thumbs.count() >= 2, "У товара не видно миниатюр фотографий"
    before = page.evaluate(ACTIVE_PHOTO_JS)
    thumbs.nth(1).click()
    after = product.eventually(lambda: page.evaluate(ACTIVE_PHOTO_JS), lambda i: i != before, timeout=8)
    assert after != before, "Фотография не переключилась по клику на миниатюру"


@pytest.mark.parametrize(
    "anchor,expected",
    [("#payment", "Наличный расчет"), ("#delivery", "Доставка заказа"), ("#props", "Ширина")],
    ids=["Оплата", "Доставка", "Характеристики"],
)
def test_tab_opens(product, anchor, expected):
    """Вкладка открывается и показывает своё содержимое."""
    page = product.page
    if anchor == "#props":  # «Характеристики» открыты сразу — сначала уходим на другую вкладку
        product.in_viewport("a[href='#payment']").click()
    # у вкладок есть копия в липкой шапке за пределами экрана — берём ту, что на экране
    product.in_viewport(f"a[href='{anchor}']").click()
    pane = page.locator(anchor)
    pane.wait_for(state="visible", timeout=8_000)
    assert expected in pane.inner_text(), f"Во вкладке {anchor} нет текста «{expected}»"
