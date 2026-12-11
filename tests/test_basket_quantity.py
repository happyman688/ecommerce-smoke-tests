"""Негативные проверки: неправильное количество в корзине не должно ломать сумму."""

import pytest

pytestmark = pytest.mark.smoke


def type_quantity(basket, value: str):
    """Ввести значение в поле количества и перезагрузить корзину: смотрим, что реально сохранил сервер."""
    basket.quantity_input.fill(value)
    basket.quantity_input.press("Tab")
    basket.page.wait_for_timeout(3000)  # корзина пересчитывается запросом к серверу
    basket.open_basket()


def assert_sum_is_consistent(basket, unit_price: int, value: str):
    quantity = basket.quantity
    expected = unit_price * quantity
    # цена за штуку округлена до рубля, поэтому на больших количествах допускаем рубль на штуку
    assert abs(basket.item_sum - expected) <= quantity, f"Ввели «{value}»: {quantity} шт × {unit_price} ₽ ≠ {basket.item_sum} ₽"
    assert basket.total == basket.item_sum, f"Ввели «{value}»: итог {basket.total} ≠ сумма товара {basket.item_sum}"


@pytest.mark.parametrize(
    "value", ["0", "-1", "-100", "abc", "", "!@#"], ids=["ноль", "минус1", "минус100", "буквы", "пусто", "символы"]
)
def test_invalid_quantity_becomes_one(guest_basket, value):
    """Ноль, отрицательное число, буквы и пустое поле: остаётся 1 штука, сумма не ломается."""
    basket = guest_basket
    unit = basket.item_sum
    type_quantity(basket, value)
    assert basket.items.count() == 1, f"Ввели «{value}»: товар пропал из корзины"
    assert basket.quantity == 1, f"Ввели «{value}»: в корзине стало {basket.quantity} шт"
    assert_sum_is_consistent(basket, unit, value)


def test_fractional_quantity_becomes_whole(guest_basket):
    """Дробное число (2.5) превращается в целое количество."""
    basket = guest_basket
    unit = basket.item_sum
    type_quantity(basket, "2.5")
    assert basket.quantity in (2, 3), f"Ввели 2.5, получили {basket.quantity}"
    assert_sum_is_consistent(basket, unit, "2.5")


def test_huge_quantity_keeps_sum_correct(guest_basket):
    """9999 штук: сумма по-прежнему равна цене, умноженной на количество."""
    basket = guest_basket
    unit = basket.item_sum
    type_quantity(basket, "9999")
    assert basket.quantity >= 1
    assert_sum_is_consistent(basket, unit, "9999")


def test_minus_button_does_not_go_below_one(guest_basket):
    """Кнопка «−» на одной штуке не уводит количество в ноль."""
    basket = guest_basket
    basket.page.locator("tr.basket-items-list-item-wrapper .basket-item-btn-minus").first.click()
    basket.page.wait_for_timeout(2000)
    assert basket.items.count() == 1 and basket.quantity == 1
