"""Мобильная версия сайта: эмуляция iPhone 13 (WebKit, как в Safari) и Pixel 7 (Chromium, как в Chrome на Android).

Устройства задаются в tests/conftest.py (MOBILE_DEVICES); каждый тест идёт на каждом устройстве.
"""

import re

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from known_issues import BUGS, known_bug
from pages.auth import AuthPage
from pages.base import BasePage
from pages.basket import BasketPage
from pages.catalog import CatalogPage, ProductPage

pytestmark = [pytest.mark.mobile]

# Ширину страницы сравниваем с шириной ЭКРАНА телефона (screen.width), а не окна: если содержимое шире экрана,
# мобильный браузер уменьшает масштаб, и окно «растягивается» — сравнение с innerWidth этого не заметило бы.
OVERFLOW_JS = "() => document.documentElement.scrollWidth - window.screen.width"
SCALE_JS = "() => (window.visualViewport ? window.visualViewport.scale : 1)"
# Какие элементы выступают за экран (без тех, что внутри каруселей с собственной прокруткой) — для понятного сообщения об ошибке
OFFENDERS_JS = """() => {
  const sw = screen.width;
  const clipped = e => { for (let p = e.parentElement; p; p = p.parentElement) {
      const o = getComputedStyle(p).overflowX;
      if (o === 'hidden' || o === 'auto' || o === 'scroll' || o === 'clip') return true; }
    return false; };
  return [...document.querySelectorAll('body *')].map(e => ({e, r: e.getBoundingClientRect()}))
    .filter(x => x.r.width > 0 && x.r.right > sw + 2 && getComputedStyle(x.e).position !== 'fixed' && !clipped(x.e))
    .sort((a, b) => b.r.right - a.r.right).slice(0, 3)
    .map(x => x.e.tagName.toLowerCase() + '.' + x.e.className.toString().split(' ').slice(0, 2).join('.')
                + ' (до ' + Math.round(x.r.right) + 'px)');
}"""
# в разметке есть и десктопная шапка (скрыта), и мобильная — берём мобильную
BURGER = ".mobileheader-v1 .burger"
SEARCH_BUTTON = ".mobileheader-v1 .inline-search-show"


DEVICES_WITH_WIDE_HOME = {"Pixel 7"}  # BUG-006: на этих устройствах главная иногда шире экрана


def xfail_if_known_wide_layout(page):
    """BUG-006: на Android-эмуляции главная примерно в половине загрузок шире экрана на 129 px — из-за этого
    сдвигаются фиксированные панели, и тапы по ним промахиваются. Такой случай не считаем новой ошибкой."""
    if page.device_name in DEVICES_WITH_WIDE_HOME and page.evaluate(OVERFLOW_JS) > 1:
        pytest.xfail(f"BUG-006: {BUGS['BUG-006']}")


def tap_retry(locator, attempts: int = 3, timeout: int = 8_000):
    """Касание с несколькими короткими попытками: под нагрузкой элемент иногда долго «не успокаивается»
    (страница достраивается), и одна длинная попытка просто зависает."""
    for attempt in range(1, attempts + 1):
        try:
            locator.tap(timeout=timeout)
            return
        except PlaywrightTimeoutError:
            if attempt == attempts:
                raise


def tap_and_wait_url(page, locator, url_pattern: str, force: bool = False):
    """Коснуться ссылки и дождаться перехода. WebKit иногда отменяет переход («Navigation canceled by policy check»)
    — в этом случае касание повторяем один раз."""
    for attempt in (1, 2):
        try:
            locator.tap(force=force)
            page.wait_for_url(re.compile(url_pattern), wait_until="commit")
            return
        except PlaywrightError as error:
            if attempt == 2 or "canceled" not in str(error):
                raise


def test_mobile_is_really_mobile(mobile_page):
    """Эмуляция включена: узкий экран и мобильная вёрстка сайта (бургер вместо верхнего меню)."""
    BasePage(mobile_page).open("/")
    mobile_page.wait_for_timeout(2500)  # растянутая вёрстка (BUG-006) проявляется не сразу
    xfail_if_known_wide_layout(mobile_page)
    assert mobile_page.evaluate("() => window.innerWidth") <= 430
    assert mobile_page.locator(BURGER).is_visible(), "На телефоне нет кнопки-бургера меню"


@pytest.mark.parametrize("path", ["/", "/catalog/keramika/rakoviny/", "/basket/", "/contacts/", "/auth/"])
def test_mobile_no_horizontal_scroll(mobile_page, path):
    """Страница помещается в ширину экрана: нет горизонтальной прокрутки."""
    BasePage(mobile_page).open(path)
    mobile_page.wait_for_timeout(2500)  # даём доехать картинкам и слайдерам
    overflow = mobile_page.evaluate(OVERFLOW_JS)
    scale = mobile_page.evaluate(SCALE_JS)
    if path == "/" and (overflow > 1 or scale < 0.98):
        xfail_if_known_wide_layout(mobile_page)
    culprits = mobile_page.evaluate(OFFENDERS_JS) if overflow > 1 or scale < 0.98 else []
    assert overflow <= 1, f"{path}: страница шире экрана на {overflow}px. Выступают: {culprits}"
    assert scale >= 0.98, f"{path}: страница уменьшена до {scale:.0%} — содержимое не помещается в экран. Выступают: {culprits}"


@pytest.mark.smoke
def test_mobile_burger_menu(mobile_page):
    """Бургер-меню открывается, пункты видны на экране, переход по пункту работает."""
    base = BasePage(mobile_page)
    base.open("/")
    xfail_if_known_wide_layout(mobile_page)
    tap_retry(mobile_page.locator(BURGER))
    menu = mobile_page.locator(".mobilemenu-v1")
    for href in ["/catalog/", "/sale/", "/contacts/", "/personal/", "/basket/"]:
        link = menu.locator(f"a[href='{href}']").first
        link.wait_for(state="visible")
        # меню выезжает слева с анимацией — ждём, пока оно встанет на место
        box = base.eventually(link.bounding_box, lambda b: b is not None and b["x"] >= 0, timeout=5)
        assert box and box["x"] >= 0, f"Пункт меню {href} не виден на экране (сдвинут: {box})"
    tap_and_wait_url(mobile_page, menu.locator("a[href='/contacts/']").first, r"/contacts/")


def test_mobile_bottom_panel(mobile_page):
    """Нижняя панель: главная, кабинет, корзина, избранное, сравнение."""
    BasePage(mobile_page).open("/")
    xfail_if_known_wide_layout(mobile_page)
    panel = mobile_page.locator(".bottom-icons-panel")
    panel.first.wait_for(state="visible")
    for href in ["/", "/personal/", "/basket/", "/personal/favorite/", "/catalog/compare.php"]:
        assert panel.locator(f"a[href='{href}']").count() > 0, f"В нижней панели нет ссылки {href}"
    # force: предпроверка Playwright иногда ложно считает значок перекрытым (на деле поверх него сама панель);
    # касание всё равно происходит по координатам, и браузер сам решает, в какой элемент оно попало
    tap_and_wait_url(mobile_page, panel.locator("a[href='/basket/']").first, r"/basket/", force=True)


@known_bug("BUG-002")
def test_mobile_bottom_panel_links_work(mobile_page):
    """Все пункты нижней мобильной панели ведут на существующие страницы."""
    BasePage(mobile_page).open("/")
    hrefs = mobile_page.evaluate(
        "() => [...new Set([...document.querySelectorAll('.bottom-icons-panel a[href]')].map(a => a.href))]"
    )
    bad = []
    for url in hrefs:
        r = mobile_page.context.request.get(url, max_redirects=5, timeout=20_000, fail_on_status_code=False)
        if r.status >= 400:
            bad.append(f"{r.status} {url}")
    assert hrefs and not bad, f"В мобильной панели есть битые ссылки: {bad}"


@pytest.mark.smoke
def test_mobile_search(mobile_page):
    """Поиск с телефона находит раковины."""
    base = BasePage(mobile_page)
    base.open("/")
    xfail_if_known_wide_layout(mobile_page)
    tap_retry(mobile_page.locator(SEARCH_BUTTON))
    box = mobile_page.locator("input[name=q]:visible").first
    box.fill("раковина")
    box.press("Enter")
    mobile_page.wait_for_url(re.compile(r"[?&]q="), wait_until="commit")
    catalog = CatalogPage(mobile_page)
    catalog.wait_for_cards()
    assert "раковин" in " ".join(catalog.card_titles()).lower(), "Поиск на телефоне не нашёл раковины"


def test_mobile_catalog(mobile_page):
    """Каталог на телефоне: товары показаны, карточки не шире экрана, цены есть."""
    catalog = CatalogPage(mobile_page)
    catalog.open("/catalog/keramika/rakoviny/")
    catalog.wait_for_cards()
    assert catalog.cards.count() >= 10, "В каталоге на телефоне мало товаров"
    first = catalog.cards.first.bounding_box()
    screen = mobile_page.evaluate("() => window.innerWidth")
    assert first["width"] <= screen, f"Карточка шире экрана: {first['width']}px при экране {screen}px"
    assert any(catalog.card_prices()), "Нет цен в карточках на телефоне"


@pytest.mark.smoke
def test_mobile_add_to_cart(mobile_page, affordable_product):
    """Положить товар в корзину с телефона и увидеть его там вместе с кнопкой оформления."""
    href, _ = affordable_product
    product = ProductPage(mobile_page)
    product.open(href)
    product.title.wait_for()
    pid = product.product_id
    # :not(.btn-sm) — у кнопки есть липкая копия, которая исчезает при прокрутке
    buy = product.in_viewport(f".btn.to-cart:not(.btn-sm)[data-item='{pid}']")
    buy.tap()
    product.in_cart_button.wait_for(state="attached")

    basket = BasketPage(mobile_page)
    basket.open_basket()
    assert basket.items.count() == 1, "Товар не попал в корзину на телефоне"
    basket.checkout_button.scroll_into_view_if_needed()
    assert basket.checkout_button.is_visible(), "На телефоне не видна кнопка «Перейти к оформлению»"
    assert abs(mobile_page.evaluate(OVERFLOW_JS)) <= 1, "Корзина на телефоне шире экрана"


def test_mobile_login(mobile_page, credentials):
    """Вход с телефона: форма помещается в экран, вход проходит."""
    auth = AuthPage(mobile_page)
    auth.open(auth.URL)
    box = auth.submit.bounding_box()
    screen = mobile_page.evaluate("() => window.innerWidth")
    assert box and box["x"] >= 0 and box["x"] + box["width"] <= screen, "Кнопка «Войти» выходит за экран телефона"
    auth.login_input.fill(credentials[0])
    auth.password_input.fill(credentials[1])
    auth.submit.tap()
    mobile_page.wait_for_url(re.compile(r"/personal/"), wait_until="commit")
    assert "Личный кабинет" in mobile_page.title()


def test_mobile_favorites(mobile_page, affordable_product):
    """Добавление в избранное с телефона: товар появляется на странице избранного."""
    href, _ = affordable_product
    product = ProductPage(mobile_page)
    product.open(href)
    product.title.wait_for()
    name = product.title.inner_text().strip()
    button = product.wish_button
    button.tap()
    assert product.eventually(lambda: product.is_marked(button), bool), "На телефоне кнопка «В избранное» не сработала"
    product.open("/personal/favorite/")
    cards = CatalogPage(mobile_page)
    cards.wait_for_cards()
    assert name[:20] in " ".join(cards.card_titles()), "На телефоне товар не появился в избранном"
