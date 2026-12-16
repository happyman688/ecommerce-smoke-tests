"""Оформление заказа под тестовым пользователем.

По умолчанию заказ НЕ отправляется. Реальный заказ (попадёт в CRM) — только с флагом:
    pytest --place-order

Важно: после первого реального заказа сайт запоминает данные покупателя и подставляет их сам
(поля ФИО/телефон/e-mail прячутся). Тесты работают в обоих состояниях.
"""

import re

import pytest

from pages.auth import AuthPage
from pages.basket import BasketPage
from pages.catalog import ProductPage
from pages.checkout import CheckoutPage

pytestmark = [pytest.mark.auth, pytest.mark.order, pytest.mark.xdist_group("account-cart")]

TEST_PHONE = "9000000000"
TEST_ADDRESS = "АВТОТЕСТ, заказ не выполнять"


@pytest.mark.smoke
def test_checkout_page_content(checkout):
    """Страница оформления: данные покупателя, доставка, оплата, итог и кнопка «Оформить заказ»."""
    page = checkout.page
    assert "/order/" in page.url
    body = page.locator("body").inner_text()
    assert re.search(r"\S+@\S+\.\S+", body), "На странице оформления не виден e-mail покупателя"
    assert page.get_by_text("Способ доставки").first.is_visible(), "Нет блока выбора доставки"
    assert checkout.address_input.is_visible(), "Нет поля «Адрес доставки»"
    assert "Оплата" in body, "Нет сведений о способе оплаты"
    assert checkout.submit_button.is_visible(), "Нет кнопки «Оформить заказ»"
    assert re.search(r"Итого", body), "Нет блока «Итого»"


def test_pickup_removes_delivery_cost(checkout):
    """Выбор «Самовывоз» убирает стоимость доставки: итог равен стоимости товаров."""
    with_delivery = checkout.totals()
    assert with_delivery.get("Доставка", 0) > 0, f"При способе «Доставка» не видна её стоимость: {with_delivery}"
    assert with_delivery["Итого"] == with_delivery["Товаров на"] + with_delivery["Доставка"]
    checkout.choose_delivery("Самовывоз")
    pickup = checkout.totals()
    assert pickup["Доставка"] == 0, f"При самовывозе доставка не бесплатна: {pickup}"
    assert pickup["Итого"] == pickup["Товаров на"], f"При самовывозе итог не равен сумме товаров: {pickup}"


@pytest.mark.smoke
def test_order_is_not_sent_without_required_fields(checkout):
    """Без адреса доставки и без согласия на обработку данных заказ не оформляется."""
    page = checkout.page
    checkout.address_input.fill("")
    checkout.submit()
    page.wait_for_timeout(2500)
    assert "/order/" in page.url and "ORDER_ID" not in page.url, f"Заказ ушёл без обязательных полей! Адрес: {page.url}"
    errors = page.locator(".has-error, .bx-soa-tooltip, .alert-danger, .error, [class*=error]:visible")
    assert errors.count() > 0, "Нет подсказки об ошибке в незаполненных полях"


def test_order_is_not_sent_without_consent(checkout):
    """Все поля заполнены, но галочка согласия на обработку персональных данных не стоит."""
    page = checkout.page
    checkout.fill_required(TEST_PHONE, TEST_ADDRESS)
    checkout.submit()
    page.wait_for_timeout(2500)
    assert "ORDER_ID" not in page.url, f"Заказ ушёл без согласия на обработку данных! Адрес: {page.url}"


@pytest.mark.smoke
@pytest.mark.mobile
def test_mobile_order_up_to_submit(mobile_page, credentials, affordable_product):
    """Телефон: вход, товар в корзину, оформление заполняется до конца. Заказ НЕ отправляется (нет галочки согласия)."""
    AuthPage(mobile_page).login_and_wait(*credentials)
    basket = BasketPage(mobile_page)
    basket.clear()
    try:
        product = ProductPage(mobile_page)
        product.open(affordable_product[0])
        product.title.wait_for()
        if not product.in_cart_button.is_visible():
            product.in_viewport(f".btn.to-cart:not(.btn-sm)[data-item='{product.product_id}']").tap()
        product.in_cart_button.wait_for(state="attached")
        basket.open_basket()
        assert basket.items.count() == 1, "Товар не попал в корзину на телефоне"
        for _ in range(3):  # минимальная сумма заказа — 1000 ₽
            if basket.total >= 1000:
                break
            basket.plus()
        basket.go_to_checkout()

        order = CheckoutPage(mobile_page)
        order.wait_loaded()
        order.fill_required(TEST_PHONE, TEST_ADDRESS)
        assert order.address_input.input_value() == TEST_ADDRESS, "Адрес доставки не вводится с телефона"
        totals = order.totals()
        assert totals.get("Итого", 0) >= 1000, f"На телефоне не виден итог заказа: {totals}"

        button = order.submit_button
        button.scroll_into_view_if_needed()
        box, width = button.bounding_box(), mobile_page.evaluate("() => window.innerWidth")
        assert box and box["x"] >= 0 and box["x"] + box["width"] <= width + 1, f"Кнопка «Оформить заказ» не помещается: {box}"
        button.tap()
        mobile_page.wait_for_timeout(2500)
        assert "ORDER_ID" not in mobile_page.url, "Заказ ушёл с телефона без согласия на обработку данных!"
    finally:
        basket.clear()  # не оставляем товар в корзине тестового пользователя


@pytest.mark.flaky(reruns=0)  # повтор создал бы второй заказ в CRM
def test_one_click_order(place_order, logged_in_page, affordable_product):
    """«Купить в 1 клик» до конца (только с флагом --place-order): сайт отвечает «Спасибо за заказ»."""
    page = logged_in_page
    product = ProductPage(page)
    product.open(affordable_product[0])
    product.title.wait_for()
    product.in_viewport(".one_click").click()
    phone = page.locator("#one_click_buy_id_PHONE")
    phone.wait_for(state="visible")
    page.locator("#one_click_buy_id_FIO").fill("АВТОТЕСТ")
    phone.fill("")
    phone.press_sequentially(TEST_PHONE, delay=60)  # в поле маска телефона
    page.locator("#one_click_buy_id_COMMENT").fill("АВТОТЕСТ. Заявка тестовая, не выполнять.")
    form = page.locator("form:has(#one_click_buy_id_PHONE)")
    if not form.locator("input[type=checkbox]").first.is_checked():
        form.locator("label.license, label[for^=licenses]").first.click(position={"x": 10, "y": 10})
    page.locator("#one_click_buy_form_button").click()
    result = page.locator("#one_click_buy_result.has_order")
    result.wait_for(state="visible", timeout=30_000)
    assert "Спасибо за заказ" in result.inner_text(), f"Нет подтверждения заявки: {result.inner_text()!r}"
    print("\nСоздана тестовая заявка «в 1 клик»  <- отмените её в CRM")


@pytest.mark.flaky(reruns=0)  # повтор создал бы второй заказ в CRM
def test_place_order(place_order, checkout):
    """Оформление заказа до конца (только с флагом --place-order): сайт подтверждает «Заказ сформирован»."""
    page = checkout.page
    checkout.fill_required(TEST_PHONE, TEST_ADDRESS)
    checkout.comment_input.fill("АВТОТЕСТ. Заказ тестовый, не выполнять.")
    checkout.agree_checkbox.click()
    checkout.submit()
    page.wait_for_url(re.compile(r"ORDER_ID=\d+"), wait_until="commit", timeout=30_000)
    page.get_by_text("Заказ сформирован").first.wait_for()  # страница подтверждения рисуется с задержкой
    confirmation = page.get_by_text(re.compile(r"Ваш заказ\s*№\s*\d+.*успешно создан")).first
    assert confirmation.is_visible(), f"Нет подтверждения «Ваш заказ №… успешно создан». Страница: {page.url}"
    print(f"\nСоздан тестовый заказ: {confirmation.inner_text()}  <- отмените его в CRM")
