"""Здоровье страниц: битые ссылки и картинки, ошибки JavaScript, упавшие файлы сайта."""

import re

import pytest

from known_issues import is_known_broken, known_bug
from pages.health import PageHealth

pytestmark = pytest.mark.smoke

PRODUCT = "<карточка товара>"  # подставляется из фикстуры affordable_product
PAGES = ["/", "/catalog/", "/catalog/keramika/rakoviny/", PRODUCT, "/basket/", "/contacts/", "/help/delivery/", "/sale/"]


@pytest.fixture
def health(page):
    return PageHealth(page)


def _path(path, affordable_product):
    return affordable_product[0] if path == PRODUCT else path


@pytest.mark.parametrize("path", PAGES)
def test_no_broken_links(health, affordable_product, path):
    """На странице нет ссылок на этот же сайт, которые отвечают ошибкой (4xx/5xx)."""
    path = _path(path, affordable_product)
    health.open_and_settle(path)
    urls = health.internal_links()
    assert urls, f"{path}: не нашлось ни одной внутренней ссылки — страница не отрисовалась?"
    # известные дефекты (BUG-001, BUG-002) не повторяем на каждой странице — у них есть свои тесты
    bad = [b for b in health.broken_links(urls) if not is_known_broken(re.sub(r"^\S+ ", "", b))]
    assert not bad, f"{path}: битые ссылки ({len(bad)} из {len(urls)}): {bad[:5]}"


@pytest.mark.parametrize("path", PAGES)
def test_no_broken_images(health, affordable_product, path):
    """Все видимые картинки страницы загрузились."""
    path = _path(path, affordable_product)
    health.open_and_settle(path)
    bad = health.broken_images()
    assert not bad, f"{path}: не загрузились картинки ({len(bad)}): {bad[:5]}"


@pytest.mark.parametrize("path", [pytest.param("/", marks=known_bug("BUG-005", flaky=True))] + PAGES[1:])
def test_no_js_errors_or_failed_files(health, affordable_product, path):
    """Нет необработанных ошибок JavaScript и упавших картинок, скриптов и стилей самого сайта."""
    path = _path(path, affordable_product)
    health.open_and_settle(path)
    problems = [f"JS: {e}" for e in health.js_errors] + [f"файл: {r}" for r in health.failed_resources]
    assert not problems, f"{path}: {problems[:5]}"
