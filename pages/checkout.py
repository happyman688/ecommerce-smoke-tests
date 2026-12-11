from playwright.sync_api import Error as PlaywrightError

from .base import BasePage, to_int


class CheckoutPage(BasePage):
    @property
    def name_input(self):
        return self.page.locator("#soa-property-1")

    @property
    def email_input(self):
        return self.page.locator("#soa-property-2")

    @property
    def phone_input(self):
        return self.page.locator("#soa-property-3")

    @property
    def address_input(self):
        return self.page.locator("#soa-property-7")

    @property
    def agree_checkbox(self):
        return self.page.locator("label.license")

    @property
    def submit_button(self):
        # кнопка дублируется для мобильной версии — берём видимую
        return self.page.locator("a.btn-order-save:visible").first

    @property
    def total(self):
        return self.page.locator(".bx-soa-cart-total-line-total, .bx-soa-cart-total").first

    @property
    def comment_input(self):
        return self.page.locator("#orderDescription")

    def totals(self) -> dict[str, int]:
        """Строки итога заказа: {'Итого': 2662, 'Товаров на': 1462, 'Доставка': 1200}; «бесплатно» — 0."""
        # page.evaluate, а не locator.evaluate_all: последний ломается в WebKit (iPhone)
        try:
            lines = self.page.evaluate("() => [...document.querySelectorAll('.bx-soa-cart-total-line')].map(e => e.innerText)")
        except PlaywrightError:
            return {}  # страница перезагружается — вызывающий подождёт и прочитает ещё раз
        result = {}
        for line in lines:
            name, _, value = line.replace("\n", "").partition(":")
            result.setdefault(name.strip(), 0 if "бесплатно" in value else to_int(value))
        return result

    def choose_delivery(self, name: str):
        """Выбрать способ доставки («Доставка» или «Самовывоз») и дождаться пересчёта итога."""
        before = self.totals()
        self.page.locator(".bx-soa-pp-company-label", has_text=name).first.click()
        self.eventually(self.totals, lambda t: bool(t) and t != before, timeout=20)

    def wait_loaded(self):
        self.submit_button.wait_for()

    @property
    def is_returning_customer(self) -> bool:
        """Если пользователь уже заказывал, сайт прячет поля ФИО/телефон/e-mail и подставляет
        сохранённые данные (показывает карточку покупателя)."""
        return not self.phone_input.is_visible()

    def fill_required(self, phone: str, address: str):
        if not self.is_returning_customer:
            self.phone_input.click()
            self.phone_input.press_sequentially(phone)  # в поле маска телефона
        self.address_input.fill(address)

    def submit(self):
        self.submit_button.click()
