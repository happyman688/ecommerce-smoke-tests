import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect

from .base import BasePage, to_int

ITEM = "tr.basket-items-list-item-wrapper"


class BasketPage(BasePage):
    URL = "/basket/"

    def open_basket(self):
        self.open(self.URL)
        # корзина рисуется скриптом: ждём либо товары, либо надпись «пуста»
        self.page.locator(f"{ITEM}, :text('Ваша корзина пуста')").first.wait_for()

    @property
    def items(self):
        return self.page.locator(ITEM)

    @property
    def empty_message(self):
        return self.page.get_by_text("Ваша корзина пуста").first

    @property
    def quantity_input(self):
        return self.page.locator(f"{ITEM} .basket-item-amount-filed").first

    @property
    def quantity(self) -> int:
        return int(self.quantity_input.input_value())

    @property
    def item_sum(self) -> int:
        return to_int(self.page.locator(f"{ITEM} div[id^='basket-item-sum-price-']:not([id*='old'])").first.inner_text())

    @property
    def total(self) -> int:
        return to_int(self.page.locator(".basket-coupon-block-total-price-current").first.inner_text())

    def plus(self):
        self._change_quantity(".basket-item-btn-plus")

    def minus(self):
        self._change_quantity(".basket-item-btn-minus")

    def _change_quantity(self, button: str):
        before = self.quantity
        self.page.locator(f"{ITEM} {button}").first.click()
        # expect, а не wait_for_function: последний на этом сайте падает в WebKit (как и dispatch_event ниже)
        expect(self.quantity_input).not_to_have_value(str(before), timeout=20_000)

    def remove_first(self):
        # иконка «×» — пустой span без размеров, Playwright считает её невидимой, поэтому шлём click напрямую
        self.page.evaluate("selector => document.querySelector(selector).click()", f"{ITEM} .basket-item-actions-remove")
        # сайт не убирает строку сразу, а пишет «Товар … был удалён из корзины. Восстановить»
        self.page.get_by_text("был удален из корзины").wait_for()

    def clear(self):
        """Очистить корзину (нужно для залогиненного пользователя: корзина хранится на сервере)."""
        self.open_basket()
        clear_btn = self.page.locator(".remove_all_basket:visible")
        if clear_btn.count():
            clear_btn.first.click()
            self.empty_message.wait_for()

    @property
    def checkout_button(self):
        return self.page.locator("button.basket-btn-checkout")

    def go_to_checkout(self):
        self.checkout_button.click()
        try:
            self.page.wait_for_url(re.compile(r"/order/"), wait_until="commit", timeout=20_000)
        except PlaywrightTimeoutError:
            # под нагрузкой кнопка иногда нажимается раньше, чем корзина закончила пересчёт
            self.checkout_button.click()
            self.page.wait_for_url(re.compile(r"/order/"), wait_until="commit")
