import re

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError


def to_int(text: str) -> int:
    """'1 122 ₽' / '1\xa0122 ₽/шт' -> 1122"""
    digits = re.sub(r"[^\d]", "", text.split("₽")[0])
    return int(digits) if digits else 0


class BasePage:
    def __init__(self, page: Page):
        self.page = page

    def open(self, path: str = "/"):
        # wait_until=domcontentloaded: событие load на сайте приходит очень поздно
        return self.page.goto(path, wait_until="domcontentloaded")

    # --- шапка сайта (есть на каждой странице) ---
    @property
    def search_input(self):
        return self.page.locator("input[name=q]:visible").first

    def search(self, text: str):
        """Ввести запрос в шапке и нажать Enter.
        Тест вводит текст мгновенно (человек так не делает), и скрипт автодополнения сайта иногда успевает
        очистить поле или «съесть» Enter. Поэтому успехом считаем только переход с НЕпустым запросом."""
        submitted = re.compile(r"[?&]q=[^&]+")
        for attempt in range(3):
            try:
                if not submitted.search(self.page.url) or attempt == 0:
                    self.search_input.fill(text)
                    self.search_input.press("Enter", timeout=8_000)
                self.page.wait_for_url(submitted, wait_until="commit", timeout=8_000)
                return
            except PlaywrightTimeoutError:
                if attempt == 2:
                    raise

    def in_viewport(self, selector: str, timeout: float = 10.0):
        """Первый элемент по селектору, который реально на экране (у многих кнопок есть невидимые
        двойники в липкой шапке и мобильном меню). Для мобильной версии прокручивает к элементу."""
        width = self.page.evaluate("() => window.innerWidth")
        waited = 0.0
        while True:
            for el in self.page.locator(selector).all():
                try:
                    box = el.bounding_box() if el.is_visible() else None
                    if box and box["width"] > 0 and box["y"] >= 0 and 0 <= box["x"] < width:
                        # в центр экрана: на телефоне снизу лежат панели, которые перекрывают край страницы
                        el.evaluate("e => e.scrollIntoView({block: 'center'})")
                        self.page.wait_for_timeout(300)
                        # после прокрутки страница перестраивается (липкие панели появляются и исчезают):
                        # возвращаем элемент, только если он остался видимым, иначе ищем дальше
                        if el.is_visible():
                            return el
                except Exception:
                    continue  # страница перерисовывается — пробуем ещё раз
            if waited >= timeout:
                raise AssertionError(f"На странице нет видимого элемента {selector}")
            self.page.wait_for_timeout(500)
            waited += 0.5

    def counter_values(self, selector: str) -> list[int]:
        """Значения счётчиков в шапке (избранное .wish_count, сравнение .compare_count)."""
        texts = self.page.evaluate("(sel) => [...document.querySelectorAll(sel)].map(e => e.innerText.trim())", selector)
        return [int(t) for t in texts if t.isdigit()]

    def eventually(self, getter, predicate, timeout: float = 10.0):
        """Ждёт, пока значение из getter() начнёт удовлетворять predicate, и возвращает последнее значение.
        Нужно там, где сайт пересчитывает цифры скриптом с задержкой или перезагружает страницу во время чтения."""
        waited, value = 0.0, None
        while True:
            try:
                value = getter()
                if predicate(value):
                    return value
            except PlaywrightError:  # страница сменилась прямо во время чтения — прочитаем ещё раз
                if waited >= timeout:
                    raise
            if waited >= timeout:
                return value
            self.page.wait_for_timeout(300)
            waited += 0.3

    def menu_link(self, href: str):
        return self.page.locator(f"a[href='{href}']:visible").first

    @property
    def header_cart_count(self):
        return self.page.locator(".basket_count, .basket_wrapp .count").first
