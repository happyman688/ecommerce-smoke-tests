"""Акции: обещанная скидка действительно применяется в корзине, просроченные баннеры сняты.

На странице товара цена показывается без скидки по акции (есть кнопка «Узнать цену со СКИДКОЙ»),
поэтому проверяем цену в корзине.
"""

import re
from datetime import date

import pytest

from known_issues import known_bug
from pages.base import BasePage, to_int
from pages.basket import BasketPage
from pages.catalog import ProductPage

pytestmark = pytest.mark.smoke

PROMOS = [
    "skidki_15_na_boheme",
    "skidki_15_na_armadi_art",
    "skidki_15_na_kludi",
    "skidki_14_na_cezares",
    "skidki_15_na_belbagno",
    "skidki_12_na_sancos",
    "skidki_15_na_allen_brau",
    "skidki_10_na_aquame",
    "skidki_7_na_jacob_delafon",
    "skidki_5_na_oliveeka",
    "skidki_5_na_raglo",
    "skidki_10_na_frank",
    "skidki_3_na_avacan",
    "skidki_7_na_sunerzha",
    "skidki_7_na_aqwella",
    "skidki_5_na_alba_spa",
    "skidki_15_na_art_max",
    "skidki_7_na_veconi",
    "skidki_5_na_orans",
    "skidki_5_na_black_white",
]
# процент и бренд берём из заголовка страницы, а не из адреса: в адресе они бывают устаревшими
TITLE_RE = re.compile(r"Скидк[аи]\s+(\d+)\s*%\s+на\s+(.+)")

# Баннеры с датой окончания, написанной на картинке (прочитать её тестом нельзя — дату вписываем сюда)
BANNERS_WITH_END_DATE = {
    "banner-image-id": ("«Весна в Париже», Jacob Delafon до 50%", date(2026, 10, 30)),
}

SAMPLE = 3  # сколько товаров проверять в каждой акции: по одному судить нельзя
# известные проблемы конкретных акций
BROKEN_PROMOS = {"skidki_7_na_sunerzha": "BUG-015", "skidki_7_na_jacob_delafon": "BUG-016"}

BUYABLE_JS = """() => [...document.querySelectorAll('.catalog-block-view__item')]
    .filter(c => c.querySelector('.btn.to-cart')).map(c => c.querySelector('a.dark_link').getAttribute('href'))"""


def promo_products(page, count: int) -> list[str]:
    """Обычные (не распродажные) товары из списка на странице акции; список подгружается при прокрутке."""
    found: list[str] = []
    for _ in range(25):
        # распродажные экземпляры скидку по акции не получают — у них отдельный тест
        found = [href for href in page.evaluate(BUYABLE_JS) if "rasprodazha" not in href]
        if len(found) >= count:
            break
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(700)
    return found[:count]


def price_and_cart(page, href: str) -> tuple[int, int]:
    """(цена на странице товара, цена в пустой корзине)."""
    basket = BasketPage(page)
    basket.clear()
    product = ProductPage(page)
    product.open(href)
    product.title.wait_for()
    price = to_int(page.locator(".cost.prices:visible .price_value").first.inner_text())
    product.add_to_cart()
    basket.open_basket()
    return price, basket.item_sum


@pytest.mark.parametrize(
    "promo",
    [pytest.param(p, marks=known_bug(BROKEN_PROMOS[p])) if p in BROKEN_PROMOS else p for p in PROMOS],
)
def test_promo_discount_is_applied_in_cart(page, promo):
    """Обещанный в акции процент скидки действительно вычтен из цены в корзине."""
    response = BasePage(page).open(f"/sale/{promo}/")
    if response.status == 404:
        pytest.skip("Акция снята с сайта")
    heading = page.locator("h1").first.inner_text().strip()
    found = TITLE_RE.match(heading)
    assert found, f"Не понятен процент акции из заголовка «{heading}»"
    percent = int(found.group(1))
    products = promo_products(page, SAMPLE)
    if not products:
        pytest.skip(f"«{heading}»: на странице акции нет товаров, которые можно купить")

    wrong = []
    for href in products:
        price, in_cart = price_and_cart(page, href)
        expected = price * (100 - percent) / 100
        if abs(in_cart - expected) > 2:
            wrong.append(f"{price} ₽ -> должно быть {expected:.0f} ₽, в корзине {in_cart} ₽ ({href})")
    details = "; ".join(wrong)
    assert not wrong, f"«{heading}»: скидка не применилась у {len(wrong)} из {len(products)} товаров: {details}"


@known_bug("BUG-017")
def test_clearance_item_discount_matches_its_page(page):
    """Если на странице распродажного товара обещана скидка по акции, она должна действовать."""
    href = "/product/dushevaya_stoyka_kludi_cockpit_8020091_00_rasprodazha/"
    response = BasePage(page).open(href)
    if response.status == 404:
        pytest.skip("Распродажный товар уже продан")
    page.locator("h1").first.wait_for()
    promised = re.search(r"Скидки (\d+)% на ", page.inner_text("body"))
    if not promised:
        return  # скидка не обещана — всё честно
    price, in_cart = price_and_cart(page, href)
    expected = price * (100 - int(promised.group(1))) / 100
    assert abs(in_cart - expected) <= 2, f"Обещано {promised.group(0)}…, но цена {price} ₽ в корзине {in_cart} ₽"


def test_promo_page_shows_products(page):
    """На странице акции после прокрутки появляются товары."""
    BasePage(page).open("/sale/skidki_15_na_kludi/")
    cards = page.locator(".catalog-block-view__item")
    for _ in range(20):  # список подгружается, когда до него долистали
        if cards.count():
            break
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(700)
    assert cards.count() > 0, "На странице акции не появились товары"


@known_bug("BUG-014")
def test_no_expired_banners_on_home(page):
    """На главной нет баннеров акций, срок которых уже закончился."""
    BasePage(page).open("/")
    page.wait_for_timeout(3000)
    html = page.content()
    expired = [
        f"{name} — закончилась {end:%d.%m.%Y}"
        for image, (name, end) in BANNERS_WITH_END_DATE.items()
        if image in html and date.today() > end
    ]
    assert not expired, f"На главной висят просроченные акции: {expired}"
