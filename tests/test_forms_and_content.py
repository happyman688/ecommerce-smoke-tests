"""Формы обратной связи, промокод, восстановление пароля, бренды и базовое SEO.

Реальные заявки (обратный звонок, «Купить в 1 клик») не отправляются: проверяем только, что форма открывается
и не принимает пустые обязательные поля.
"""

import pytest

from known_issues import known_bug
from pages.base import BasePage
from pages.catalog import CatalogPage, ProductPage

pytestmark = pytest.mark.smoke

SEO_PAGES = ["/", "/catalog/", "/catalog/keramika/rakoviny/", "/contacts/", "/help/delivery/"]


def test_callback_form_opens_and_validates(page):
    """«Заказать звонок»: форма открывается, пустая заявка не уходит."""
    BasePage(page).open("/")
    page.get_by_text("ЗАКАЗАТЬ ЗВОНОК").locator("visible=true").first.click()
    phone = page.locator("input[name=form_text_12]")
    phone.wait_for(state="visible")
    assert page.locator("input[name=form_text_11]").is_visible(), "В форме звонка нет поля «Ваше имя»"
    page.locator("form:has(input[name=form_text_12]) button[type=submit]").click()
    page.wait_for_timeout(1500)
    assert phone.is_visible(), "Форма звонка закрылась после отправки с пустыми полями — заявка ушла без телефона?"


def test_one_click_form_opens_and_validates(page, affordable_product):
    """«Купить в 1 клик»: форма открывается, пустой заказ не оформляется."""
    product = ProductPage(page)
    product.open(affordable_product[0])
    product.title.wait_for()
    product.in_viewport(".one_click").click()
    phone = page.locator("#one_click_buy_id_PHONE")
    phone.wait_for(state="visible")
    page.locator("#one_click_buy_form_button").click()
    page.wait_for_timeout(1500)
    assert phone.is_visible(), "Форма «в 1 клик» закрылась с пустым телефоном — заказ мог уйти без контактов"


def test_invalid_promo_code_is_rejected(guest_basket):
    """Несуществующий промокод отклоняется с понятным сообщением, итог не меняется."""
    basket = guest_basket
    total = basket.total
    basket.page.locator(".basket-coupon-block-field input").first.fill("WRONGCODE123")
    basket.page.locator(".basket-coupon-block-coupon-btn").first.click()
    alert = basket.page.locator(".basket-coupon-alert.text-danger").first
    alert.wait_for()
    assert "не найден" in alert.inner_text(), f"Нет сообщения «не найден»: {alert.inner_text()!r}"
    assert basket.total == total, "Неверный промокод изменил итог"


def test_forgot_password_page(page):
    """Страница восстановления пароля открывается, есть поле логина и кнопка."""
    BasePage(page).open("/auth/forgot-password/")
    assert "Восстановление пароля" in page.title()
    assert page.locator("#FORGOTPASSWD_USER_LOGIN").is_visible(), "Нет поля логина"
    assert page.locator("button[name=send_account_info]").is_visible(), "Нет кнопки «Восстановить»"


def test_brands_list_and_brand_page(page):
    """Список брендов открывается, страница бренда показывает его товары."""
    base = BasePage(page)
    base.open("/info/brands/")

    def brand_count() -> int:
        links = page.evaluate(
            "() => [...document.querySelectorAll(\"a[href^='/info/brands/']\")].map(a => a.getAttribute('href'))"
        )
        return len({link for link in links if link.count("/") == 4})  # /info/brands/<бренд>/

    # список брендов достраивается скриптом — ждём, а не читаем сразу после загрузки
    count = base.eventually(brand_count, lambda n: n >= 10, timeout=15)
    assert count >= 10, f"В списке брендов слишком мало брендов: {count}"
    base.open("/info/brands/jacob_delafon/")
    catalog = CatalogPage(page)
    catalog.wait_for_cards()
    assert "Jacob Delafon" in page.locator("h1").first.inner_text()
    assert catalog.cards.count() >= 10, "На странице бренда мало товаров"


@pytest.mark.parametrize("path", ["/robots.txt", "/sitemap.xml"])
def test_seo_files_available(page, base_url, path):
    """robots.txt и sitemap.xml доступны и не пусты."""
    response = page.request.get(f"{base_url}{path}", fail_on_status_code=False)
    assert response.status == 200, f"{path}: код {response.status}"
    assert len(response.body()) > 100, f"{path}: файл почти пуст"


@pytest.mark.parametrize("path", [pytest.param("/", marks=known_bug("BUG-007"))] + SEO_PAGES[1:])
def test_seo_title_description_h1(page, path):
    """У страницы есть заголовок вкладки, описание и ровно один заголовок H1."""
    BasePage(page).open(path)
    info = page.evaluate(
        """() => ({title: document.title.trim(),
                  description: ((document.querySelector('meta[name=description]') || {}).content || '').trim(),
                  h1: document.querySelectorAll('h1').length})"""
    )
    assert info["title"], f"{path}: пустой title"
    assert info["description"], f"{path}: нет meta description"
    assert info["h1"] == 1, f"{path}: заголовков H1 на странице {info['h1']}, должен быть ровно один"


@known_bug("BUG-008")
@pytest.mark.parametrize("path", SEO_PAGES)
def test_pages_have_canonical_link(page, path):
    """На странице указан канонический адрес (защита от дублей в поиске)."""
    BasePage(page).open(path)
    canonical = page.evaluate("() => (document.querySelector('link[rel=canonical]') || {}).href || ''")
    assert canonical, f"{path}: нет <link rel=canonical>"
