"""Быстрая проверка большого списка ссылок: несколько запросов параллельно, без браузера."""

import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from urllib.parse import quote, urlparse

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
PRODUCT_CARD = "catalog-block-view__item"
WORKERS = 6  # не больше, чтобы не нагружать магазин


@cache
def fetch(url: str) -> tuple[int, bool]:
    """(код ответа, есть ли на странице карточки товаров). Код 0 — сайт не ответил."""
    request = urllib.request.Request(quote(url, safe=":/?&=%#+,;@"), headers={"User-Agent": USER_AGENT})
    for attempt in (1, 2):  # одна повторная попытка на случай случайного сбоя сети или 5xx
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return response.status, PRODUCT_CARD in response.read().decode("utf-8", errors="ignore")
        except urllib.error.HTTPError as error:
            if error.code < 500 or attempt == 2:
                return error.code, False
        except OSError:
            if attempt == 2:
                return 0, False
    return 0, False


def check_links(urls: list[str]) -> dict[str, tuple[int, bool]]:
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        return dict(zip(urls, pool.map(fetch, urls), strict=True))


def is_filter_url(url: str) -> bool:
    """Ссылка на подборку товаров по фильтру: такая страница обязана показывать товары."""
    path = urlparse(url).path
    return "/filter/" in path and "/filter/clear/" not in path
