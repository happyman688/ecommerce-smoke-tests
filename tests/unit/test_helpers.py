"""Юнит-тесты вспомогательного кода (без браузера и без обращения к сайту)."""

import pytest

from known_issues import BUGS, KNOWN_BROKEN_LINKS, is_known_broken, known_bug
from pages.base import to_int

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1 122 ₽", 1122),
        ("1\xa0122 ₽/шт", 1122),
        ("428 ₽", 428),
        ("0", 0),
        ("", 0),
        ("Итого: 2 662 ₽", 2662),
        ("486 ₽ Экономия 58 ₽", 486),  # после знака ₽ ничего не читаем
    ],
)
def test_to_int_parses_prices(text, expected):
    """Цена из текста страницы превращается в число."""
    assert to_int(text) == expected


def test_known_broken_links_match_by_path():
    """Известный битый адрес узнаётся по пути, параметры и домен не мешают."""
    assert is_known_broken("https://shop.example/catalog/compare.php")
    assert is_known_broken("https://shop.example/brands/?x=1")
    assert not is_known_broken("https://shop.example/info/brands/")


def test_known_registry_is_consistent():
    """Каждый адрес из реестра ссылается на заведённый баг."""
    assert set(KNOWN_BROKEN_LINKS.values()) <= set(BUGS)


def test_known_bug_strict_and_flaky_modes():
    """Обычный известный дефект — строгий xfail, плавающий — мягкий."""
    strict = known_bug("BUG-001").kwargs
    flaky = known_bug("BUG-005", flaky=True).kwargs
    assert strict["strict"] is True and flaky["strict"] is False
    assert strict["reason"].startswith("BUG-001:")
