"""Корзина гостя: добавление, изменение количества, удаление, пустая корзина."""

import pytest

from pages.basket import BasketPage


def test_empty_basket(page):
    """Пустая корзина показывает сообщение «Ваша корзина пуста»."""
    basket = BasketPage(page)
    basket.open_basket()
    assert basket.empty_message.is_visible(), "У пустой корзины нет сообщения «Ваша корзина пуста»"
    assert basket.items.count() == 0


@pytest.mark.smoke
def test_add_to_cart(guest_basket):
    """Товар попадает в корзину: одна позиция, количество 1, сумма совпадает с итогом."""
    basket = guest_basket
    assert basket.items.count() == 1, f"В корзине {basket.items.count()} позиций, ожидалась 1"
    assert basket.quantity == 1, f"Количество {basket.quantity}, ожидалось 1"
    assert basket.item_sum > 0, "У товара в корзине нет суммы"
    assert basket.total == basket.item_sum, f"Итого {basket.total} ≠ сумма товара {basket.item_sum}"


@pytest.mark.smoke
def test_change_quantity_recalculates_sum(guest_basket):
    """Кнопки «+» и «−» меняют количество, сумма товара и итог пересчитываются."""
    basket = guest_basket
    one = basket.item_sum
    basket.plus()
    assert basket.quantity == 2
    # сумму сайт пересчитывает скриптом с задержкой — ждём, пока значение установится
    two = basket.eventually(lambda: basket.item_sum, lambda s: abs(s - 2 * one) <= 2)
    assert abs(two - 2 * one) <= 2, f"После +1 сумма {two}, ожидалось ≈{2 * one}"
    total = basket.eventually(lambda: basket.total, lambda t: t == two)
    assert total == two, f"Итого {total} не совпало с суммой товара {two}"
    basket.minus()
    assert basket.quantity == 1
    back = basket.eventually(lambda: basket.item_sum, lambda s: abs(s - one) <= 2)
    assert abs(back - one) <= 2, f"После −1 сумма {back}, ожидалось {one}"


def test_basket_survives_reload(guest_basket):
    """После перезагрузки страницы товар остаётся в корзине."""
    basket = guest_basket
    basket.page.reload(wait_until="domcontentloaded")
    basket.items.first.wait_for()
    assert basket.items.count() == 1, "После перезагрузки страницы товар пропал из корзины"


@pytest.mark.smoke
def test_remove_item(guest_basket):
    """Удаление товара: итог становится 0, после перезагрузки корзина пуста."""
    basket = guest_basket
    basket.remove_first()
    assert basket.eventually(lambda: basket.total, lambda t: t == 0) == 0, "После удаления итого не стало 0"
    basket.open_basket()  # после перезагрузки товара в корзине быть не должно
    assert basket.items.count() == 0, "Удалённый товар вернулся в корзину после перезагрузки"
    assert basket.empty_message.is_visible()
