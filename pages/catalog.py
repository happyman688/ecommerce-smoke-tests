import re

from .base import BasePage, to_int

CARD = ".catalog-block-view__item"
# «567 ₽ 644 ₽ -12% Экономия 77 ₽» -> цена, старая цена, процент, экономия
DISCOUNT_RE = re.compile(r"^([\d\s]+)₽\D*?([\d\s]+)₽\s*-\s*(\d+)\s*%\s*Экономия\s*([\d\s]+)₽")


class CatalogPage(BasePage):
    @property
    def cards(self):
        return self.page.locator(CARD)

    def wait_for_cards(self, timeout: int = 40_000):
        """Дождаться первой карточки. Каталог и поиск под нагрузкой отвечают медленно, поэтому таймаут щедрый."""
        self.cards.first.wait_for(timeout=timeout)

    def card_titles(self):
        return self.page.evaluate("(sel) => [...document.querySelectorAll(sel)].map(e => e.innerText)", f"{CARD} a.dark_link")

    def card_prices(self):
        """Цены всех карточек на странице (0 = «под заказ»)."""
        # в карточке три .price_value (цена, старая цена, экономия) — нужна первая
        texts = self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel)].map(c => {
                const p = c.querySelector('.price_value'); return p ? p.innerText : '0'; })""",
            CARD,
        )
        return [to_int(t) for t in texts]

    def card_base_prices(self):
        """Цены карточек ДО скидки. Именно по ним сайт сортирует список.
        В карточке со скидкой три значения (цена, старая цена, экономия) — старая вторая; без скидки — первая."""
        values = self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel)].map(
                c => [...c.querySelectorAll('.price_value')].map(e => e.innerText))""",
            CARD,
        )
        return [to_int(v[1] if len(v) >= 3 else v[0]) if v else 0 for v in values]

    def find_product(self, category: str, low: int, high: int, max_pages: int = 6):
        """Ищет в категории товар с ценой low..high, который можно положить в корзину.
        Возвращает (ссылка, цена) или (None, None)."""
        for n in range(1, max_pages + 1):
            self.open(f"{category}?PAGEN_1={n}")
            self.page.wait_for_selector(CARD)
            found = self.page.evaluate(
                """([sel, low, high]) => {
                    for (const c of document.querySelectorAll(sel)) {
                        const p = c.querySelector('.price_value');
                        const a = c.querySelector('a.thumb[href^="/product/"]');
                        const buy = c.querySelector('.btn.to-cart');
                        if (!p || !a || !buy) continue;
                        const price = parseInt(p.innerText.replace(/\\D/g, '') || '0');
                        if (price >= low && price <= high) return [a.getAttribute('href'), price];
                    }
                    return null;
                }""",
                [CARD, low, high],
            )
            if found:
                return found[0], found[1]
        return None, None

    # --- фильтр слева ---
    def set_price_filter(self, low: int, high: int):
        """Ввести диапазон цены. Сайт реагирует на нажатия клавиш, поэтому печатаем по символу, а не fill()."""
        self.page.locator("#MAX_SMART_FILTER_P1_MIN").press_sequentially(str(low), delay=80)
        self.page.wait_for_timeout(1500)
        self.page.locator("#MAX_SMART_FILTER_P1_MAX").press_sequentially(str(high), delay=80)
        self.page.wait_for_url(re.compile(rf"price-base-from-{low}-to-{high}"), wait_until="commit")

    def select_brand_filter(self, brand: str):
        """Отметить бренд галочкой."""
        label = self.page.locator("label[for^=MAX_SMART_FILTER]", has_text=re.compile(rf"^\s*{re.escape(brand)}\s*\("))
        label.first.click()
        self.page.wait_for_url(re.compile(r"brand-is-"), wait_until="commit")

    def discounted_cards(self) -> list[dict]:
        """Карточки со скидкой: {title, href, price, old, percent, saving, buyable}."""
        raw = self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel)].map(c => ({
                title: c.querySelector('a.dark_link')?.innerText || '',
                href: c.querySelector('a.dark_link')?.getAttribute('href') || '',
                cost: (c.querySelector('.cost')?.innerText || '').replace(/\\s+/g, ' ').trim(),
                buyable: !!c.querySelector('.btn.to-cart')}))""",
            CARD,
        )
        cards = []
        for item in raw:
            match = DISCOUNT_RE.search(item["cost"])
            if match:
                price, old, percent, saving = (int(re.sub(r"\D", "", g)) for g in match.groups())
                cards.append({**item, "price": price, "old": old, "percent": percent, "saving": saving})
        return cards

    # --- пагинация ---
    def next_page_link(self):
        return self.page.locator("a.flex-next").first

    # --- сортировка ---
    def open_sorted_by_price(self, category: str, order: str = "asc"):
        self.open(f"{category}?sort=price&order={order}")
        self.page.wait_for_selector(CARD)


class ProductPage(BasePage):
    @property
    def title(self):
        return self.page.locator("h1").first

    @property
    def product_id(self) -> str | None:
        loc = self.page.locator(".one_click")
        return loc.first.get_attribute("data-item") if loc.count() else None

    @property
    def price(self):
        return self.page.locator(".price_value:visible").first

    @property
    def main_image(self):
        return self.page.locator(".detail-gallery-big__link img, .product-detail-gallery__picture").first

    @property
    def add_to_cart_button(self):
        # у кнопки есть двойник в липкой шапке (.btn-sm) — берём основную, большую
        pid = self.product_id
        return self.page.locator(f".btn.to-cart:not(.btn-sm)[data-item='{pid}']").first

    @property
    def wish_button(self):
        return self.in_viewport(".wish_item")

    @property
    def compare_button(self):
        return self.in_viewport(".compare_item")

    def is_marked(self, button) -> bool:
        """Кнопка «В избранное» / «Сравнить» подсвечена (товар добавлен)."""
        return "added" in (button.get_attribute("class") or "")

    @property
    def in_cart_button(self):
        return self.page.locator(".btn.in-cart:not(.btn-sm)").first

    def add_to_cart(self):
        """Положить в корзину. Если товар уже там (кнопка стала «В корзине»), ничего не делаем."""
        if not self.in_cart_button.is_visible():
            self.add_to_cart_button.click()
        self.in_cart_button.wait_for(state="visible")
