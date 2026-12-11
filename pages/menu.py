"""Выпадающее меню в шапке (компьютер) и многоуровневое бургер-меню (телефон)."""

from urllib.parse import urlparse

from .base import BasePage

# все ссылки меню, ведущие на этот же сайт: [{text, url}] без повторов
LINKS_JS = """([selector, skip]) => {
  const seen = new Map();
  for (const a of document.querySelectorAll(selector)) {
    if (skip && a.closest(skip)) continue;
    const raw = (a.getAttribute('href') || '').trim();
    if (!raw || raw.startsWith('#') || /^(javascript|tel|mailto):/i.test(raw)) continue;
    const url = a.href.split('#')[0];
    if (!seen.has(url)) seen.set(url, (a.textContent || a.title || '').replace(/\\s+/g, ' ').trim());
  }
  return [...seen].map(([url, text]) => ({url, text}));
}"""


class _Menu(BasePage):
    def _links(self, selector: str, skip: str = "") -> dict[str, str]:
        """{адрес: подпись} только для внутренних ссылок."""
        host = urlparse(self.page.url).netloc
        found = self.page.evaluate(LINKS_JS, [selector, skip])
        return {item["url"]: item["text"] for item in found if urlparse(item["url"]).netloc == host}


class DesktopMenu(_Menu):
    def item(self, href: str):
        """Пункт верхнего меню с выпадающим списком."""
        toggle = self.page.locator(f"a.dropdown-toggle[href='{href}']")
        return self.page.locator("td.menu-item.dropdown:visible", has=toggle).first

    def dropdown(self, href: str):
        return self.item(href).locator(".dropdown-menu").first

    def open_dropdown(self, href: str):
        self.item(href).locator(f"a.dropdown-toggle[href='{href}']").first.hover()
        self.dropdown(href).wait_for(state="visible", timeout=8_000)

    def links(self) -> dict[str, str]:
        return self._links(".dropdown-menu a[href]", skip=".mobilemenu-v1")


class MobileMenu(_Menu):
    ROOT = ".mobilemenu-v1"

    def open_menu(self):
        burger = self.page.locator(".mobileheader-v1 .burger")
        burger.tap()
        self.wait_on_screen(self.page.locator(f"{self.ROOT} a[href='/catalog/']").first)

    def wait_on_screen(self, locator) -> dict:
        """Меню и подменю выезжают с анимацией: ждём, пока элемент окажется в пределах экрана."""
        locator.wait_for(state="visible")
        width = self.page.evaluate("() => window.innerWidth")
        box = self.eventually(locator.bounding_box, lambda b: b is not None and 0 <= b["x"] < width, timeout=6)
        assert box and 0 <= box["x"] < width, f"Пункт меню не выехал на экран: {box}"
        return box

    def parent_link(self, title: str):
        """Пункт, у которого есть вложенный список (со стрелкой)."""
        return self.page.locator(f"{self.ROOT} li:has(> ul.dropdown) > a.parent", has_text=title).first

    def open_submenu(self, title: str):
        """Нажать на стрелку пункта и вернуть выехавший вложенный список."""
        link = self.parent_link(title)
        self.wait_on_screen(link)
        link.locator(".arrow").first.tap()
        submenu = link.locator("xpath=following-sibling::ul[1]")
        self.wait_on_screen(submenu.locator(":scope > li.menu_back > a"))
        return submenu

    def go_back(self, submenu):
        back = submenu.locator(":scope > li.menu_back > a")
        back.tap()
        width = self.page.evaluate("() => window.innerWidth")
        self.eventually(back.bounding_box, lambda b: b is None or not 0 <= b["x"] < width, timeout=6)

    def links(self) -> dict[str, str]:
        return self._links(f"{self.ROOT} a[href]")
