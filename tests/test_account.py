"""Личный кабинет: история заказов, профиль, корзина гостя после входа.

Все тесты работают с одним тестовым пользователем, поэтому идут в одном процессе (xdist_group).
"""

import re

import pytest

from pages.auth import AuthPage
from pages.base import BasePage, to_int
from pages.basket import BasketPage
from pages.catalog import ProductPage

pytestmark = [pytest.mark.smoke, pytest.mark.auth, pytest.mark.xdist_group("account-cart")]

ORDER_LINE = re.compile(r"Заказ №\s*(\d+) от [\d.]+, \d+ товар\w* на сумму ([\d\s]+)₽")


def test_order_history_matches_order_details(logged_in_page):
    """Заказ есть в «Моих заказах», а внутри него товары + доставка равны сумме из списка."""
    page = logged_in_page
    page.goto("/personal/orders/", wait_until="domcontentloaded")
    BasePage(page).eventually(lambda: ORDER_LINE.search(page.inner_text("body")), bool, timeout=20)
    found = ORDER_LINE.search(page.inner_text("body"))
    assert found, "В «Моих заказах» не нашлось ни одного заказа с суммой"
    number, total = found.group(1), to_int(found.group(2))

    page.goto(f"/personal/orders/{number}/", wait_until="domcontentloaded")
    page.get_by_text("Содержимое заказа").first.wait_for()
    body = page.inner_text("body")
    assert f"Мой заказ №{number}" in body, f"Открылся не тот заказ (ждали №{number})"
    content = body[body.index("Содержимое заказа") :]
    assert "шт" in content, f"Заказ №{number}: в составе нет товаров"
    # внизу таблицы: «Товар на / Стоимость доставки / Итого», затем суммы в том же порядке
    tail = content[content.rindex("Итого:") :].split("Вернуться")[0]
    amounts = [to_int(a) for a in re.findall(r"(\d[\d\s]*)₽", tail)]
    assert len(amounts) >= 2, f"Заказ №{number}: не прочитались суммы: {tail!r}"
    assert amounts[-1] == total, f"Заказ №{number}: в списке {total} ₽, внутри заказа {amounts[-1]} ₽"
    assert sum(amounts[:-1]) == amounts[-1], f"Заказ №{number}: слагаемые {amounts[:-1]} не дают итог {amounts[-1]}"


def test_profile_change_is_saved(logged_in_page):
    """Изменение в профиле сохраняется. После проверки прежнее значение возвращается."""
    page = logged_in_page
    field = page.locator("input[name=SECOND_NAME]")

    def save(value: str):
        page.goto("/personal/private/", wait_until="domcontentloaded")
        field.wait_for()
        field.fill(value)
        consent = page.locator("#licenses_popup")
        if not consent.is_checked():
            # переключатель слева; в середине подписи — ссылка на политику, клик по ней галочку не ставит
            page.locator("label[for=licenses_popup]:visible").first.click(position={"x": 10, "y": 10})
        assert consent.is_checked(), "Не ставится галочка согласия на обработку данных"
        page.locator("button[name=save]").click()
        page.wait_for_timeout(3000)
        page.goto("/personal/private/", wait_until="domcontentloaded")
        field.wait_for()
        return field.input_value()

    page.goto("/personal/private/", wait_until="domcontentloaded")
    field.wait_for()
    original = field.input_value()
    changed = "Проверка" if original != "Проверка" else "Автотест"
    try:
        assert save(changed) == changed, "Изменение в профиле не сохранилось"
    finally:
        restored = save(original)
    assert restored == original, f"Не удалось вернуть прежнее значение: было {original!r}, стало {restored!r}"


def test_guest_cart_survives_login(page, browser, base_url, credentials, affordable_product):
    """Гость положил товар в корзину и только потом вошёл — товар не пропал."""
    # сначала в отдельном окне очищаем корзину пользователя, чтобы не принять старый товар за гостевой
    other = browser.new_context(base_url=base_url, locale="ru-RU")
    try:
        cleaner = other.new_page()
        AuthPage(cleaner).login_and_wait(*credentials)
        BasketPage(cleaner).clear()
    finally:
        other.close()

    product = ProductPage(page)
    product.open(affordable_product[0])
    product.title.wait_for()
    name = product.title.inner_text().strip()
    product.add_to_cart()

    AuthPage(page).login_and_wait(*credentials)
    basket = BasketPage(page)
    try:
        basket.open_basket()
        assert basket.items.count() >= 1, "После входа корзина оказалась пустой — товар гостя потерян"
        assert name[:25] in basket.items.first.inner_text(), f"В корзине после входа другой товар, а не «{name}»"
    finally:
        basket.clear()
