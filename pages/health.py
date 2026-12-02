"""Проверки «здоровья» страницы: битые ссылки, битые картинки, ошибки JS, упавшие ресурсы сайта."""

from urllib.parse import urldefrag, urlparse

from playwright.sync_api import Page

from .base import BasePage

MAX_PLAIN_LINKS = 60  # обычные ссылки на страницу
MAX_FILTER_LINKS = 8  # ссылки фильтров каталога (/filter/...) их сотни, берём немного


class PageHealth(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.js_errors: list[str] = []
        self.failed_resources: list[str] = []
        page.on("pageerror", lambda e: self.js_errors.append(str(e)[:300]))
        page.on("response", self._on_response)

    def _on_response(self, response):
        """Свои (того же сайта) картинки, скрипты и стили, которые не загрузились."""
        if response.status < 400 or response.request.resource_type not in ("image", "script", "stylesheet", "font"):
            return
        if urlparse(response.url).netloc.endswith(self._host):
            self.failed_resources.append(f"{response.status} {response.url}")

    @property
    def _host(self) -> str:
        return urlparse(self.page.url or "https://shop.example").netloc or "shop.example"

    def open_and_settle(self, path: str):
        """Открыть страницу и пролистать до конца, чтобы подгрузились ленивые картинки."""
        resp = self.open(path)
        self.page.wait_for_timeout(1500)
        height = self.page.evaluate("() => document.documentElement.scrollHeight")
        for y in range(0, height, 700):
            self.page.evaluate("(y) => window.scrollTo(0, y)", y)
            self.page.wait_for_timeout(120)
        self.page.evaluate("() => window.scrollTo(0, 0)")
        self.page.wait_for_timeout(800)
        return resp

    def internal_links(self) -> list[str]:
        """Адреса внутренних ссылок страницы (с учётом относительных адресов), без дублей."""
        host = self._host
        hrefs = self.page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.href)")
        plain, filters, seen = [], [], set()
        for href in hrefs:
            url = urldefrag(href)[0]
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https") or parsed.netloc != host or url in seen:
                continue
            seen.add(url)
            (filters if "/filter/" in url else plain).append(url)
        return plain[:MAX_PLAIN_LINKS] + filters[:MAX_FILTER_LINKS]

    def broken_links(self, urls: list[str]) -> list[str]:
        bad = []
        for url in urls:
            try:
                r = self.page.context.request.get(url, max_redirects=5, timeout=20_000, fail_on_status_code=False)
                if r.status >= 400:
                    bad.append(f"{r.status} {url}")
            except Exception as e:  # таймаут, обрыв соединения
                bad.append(f"нет ответа {url} ({type(e).__name__})")
        return bad

    def broken_images(self) -> list[str]:
        """Картинки, которые видны на странице, но не отрисовались."""
        return self.page.evaluate(
            """() => [...document.images]
                .filter(i => i.complete && i.naturalWidth === 0 && i.currentSrc && !i.currentSrc.startsWith('data:')
                             && i.getBoundingClientRect().width > 0 && getComputedStyle(i).visibility !== 'hidden')
                .map(i => i.currentSrc)"""
        )
