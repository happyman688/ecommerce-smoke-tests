import pytest

from pages.auth import AuthPage
from pages.basket import BasketPage
from pages.catalog import CatalogPage, ProductPage
from pages.checkout import CheckoutPage

# Минимальная сумма заказа на сайте — 1000 ₽ (по цене со скидкой), по условиям теста — до 5000 ₽.
CATEGORY = "/catalog/aksessuary/"
PRICE_FROM, PRICE_TO = 1500, 4000
MIN_ORDER = 1000


@pytest.fixture(scope="session")
def affordable_product(browser, base_url):
    """Товар за PRICE_FROM..PRICE_TO ₽ — ищем один раз за весь прогон."""
    page = browser.new_page(base_url=base_url, locale="ru-RU")
    page.set_default_timeout(20_000)
    try:
        href, price = CatalogPage(page).find_product(CATEGORY, PRICE_FROM, PRICE_TO)
    finally:
        page.close()
    assert href, f"В категории {CATEGORY} не нашёлся товар за {PRICE_FROM}-{PRICE_TO} ₽, который можно купить"
    return href, price


# Устройства для мобильных тестов (любые имена из playwright.devices: "iPhone 15 Pro", "Galaxy S9+", ...).
# Движок берётся из описания устройства: iPhone -> WebKit (как в Safari), Android -> Chromium (как в Chrome).
MOBILE_DEVICES = ["iPhone 13", "Pixel 7"]


@pytest.fixture(scope="session")
def mobile_browsers(playwright):
    """Браузеры для мобильных тестов запускаются по требованию и закрываются в конце прогона."""
    launched = {}

    def get(engine: str):
        if engine not in launched:
            launched[engine] = getattr(playwright, engine).launch()
        return launched[engine]

    yield get
    for browser in launched.values():
        browser.close()


@pytest.fixture(params=MOBILE_DEVICES)
def mobile_page(request, playwright, mobile_browsers, base_url):
    """Страница в эмуляции телефона: его экран, касания вместо мыши, мобильный User-Agent."""
    device = dict(playwright.devices[request.param])
    browser = mobile_browsers(device.pop("default_browser_type"))
    context = browser.new_context(**device, base_url=base_url, locale="ru-RU")
    page = context.new_page()
    page.device_name = request.param  # нужно тестам, чтобы учитывать особенности конкретного устройства
    page.set_default_timeout(20_000)
    page.set_default_navigation_timeout(45_000)
    yield page
    context.close()


@pytest.fixture
def guest_basket(page, affordable_product):
    """Гость положил товар в корзину и открыл корзину."""
    href, price = affordable_product
    ProductPage(page).open(href)
    product = ProductPage(page)
    product.add_to_cart()
    basket = BasketPage(page)
    basket.open_basket()
    basket.price = price
    return basket


@pytest.fixture
def logged_in_page(page, credentials):
    AuthPage(page).login_and_wait(*credentials)
    return page


@pytest.fixture
def checkout(logged_in_page, affordable_product):
    """Вошли, очистили корзину, положили товар, дошли до страницы оформления."""
    page = logged_in_page
    basket = BasketPage(page)
    basket.clear()
    href, _ = affordable_product
    ProductPage(page).open(href)
    ProductPage(page).add_to_cart()
    basket.open_basket()
    for _ in range(3):  # скидка пользователя может увести сумму ниже минимума — добавляем штуки
        if basket.total >= MIN_ORDER:
            break
        basket.plus()
    basket.go_to_checkout()
    order = CheckoutPage(page)
    order.wait_loaded()
    yield order
    try:  # не оставляем мусор в корзине тестового пользователя
        basket.clear()
    except Exception:
        pass
