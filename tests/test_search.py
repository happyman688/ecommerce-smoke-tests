"""Поиск по артикулу: покупатель вводит артикул — товар должен найтись."""

import pytest

from known_issues import known_bug
from pages.base import BasePage

pytestmark = pytest.mark.smoke

# артикулы разного вида: один дефис, несколько дефисов, цифры в начале
ARTICLES = ["E24364-BL", "E24367-CP", "E20849-CP", "WW-8105-1-CR", "AM-LAV-400-MR-A", "1801K-00"]

FOUND_JS = "() => [...document.querySelectorAll('.catalog-block-view__item .article_block')].map(e => e.dataset.value)"


def search_articles(page, query: str) -> list[str]:
    """Ввести запрос в строку поиска и вернуть артикулы найденных товаров."""
    base = BasePage(page)
    base.open("/")
    base.search(query)
    page.wait_for_load_state("domcontentloaded")
    wanted = query.lower()
    return base.eventually(lambda: page.evaluate(FOUND_JS), lambda found: wanted in [a.lower() for a in found], timeout=10)


@pytest.mark.parametrize("article", ARTICLES + [pytest.param("E24364-CP", marks=known_bug("BUG-009"))])
def test_search_by_article_with_hyphen(page, article):
    """Поиск по артикулу с дефисом находит именно этот товар."""
    found = search_articles(page, article)
    assert article in found, f"Поиск «{article}» не нашёл товар. Найдено артикулов: {len(found)} {found[:5]}"


@pytest.mark.parametrize(
    "query,expected",
    [
        ("раковна", "раковин"),  # пропущенная буква
        ("унитас", "унитаз"),  # неверная буква
        ("раковин", "раковин"),  # начало слова
        ("AM LAV 400", "am-lav-400"),  # артикул через пробелы
        ("jacob delafon", "jacob delafon"),  # бренд маленькими буквами
    ],
    ids=["пропуск_буквы", "неверная_буква", "часть_слова", "артикул_с_пробелами", "бренд"],
)
def test_search_tolerates_inexact_query(page, query, expected):
    """Поиск прощает опечатки и неполный ввод."""
    base = BasePage(page)
    base.open("/")
    base.search(query)
    titles_js = "() => [...document.querySelectorAll('.catalog-block-view__item a.dark_link')].map(e => e.innerText)"
    titles = base.eventually(lambda: page.evaluate(titles_js), bool, timeout=15)
    assert titles, f"По запросу «{query}» ничего не найдено"
    assert any(expected in t.lower() for t in titles), f"По «{query}» найдено не то: {titles[:3]}"


def test_search_by_article_ignores_case(page):
    """Артикул, набранный маленькими буквами, тоже находится."""
    found = search_articles(page, "e24367-cp")
    assert "E24367-CP" in found, f"Поиск строчными буквами не нашёл товар: {found[:5]}"


TITLES_JS = "() => [...document.querySelectorAll('.catalog-block-view__item a.dark_link')].map(e => e.innerText)"


def search_titles(page, query: str) -> list[str]:
    """Названия товаров, найденных по запросу."""
    base = BasePage(page)
    base.open("/")
    base.search(query)
    return base.eventually(lambda: page.evaluate(TITLES_JS), bool, timeout=15)


@known_bug("BUG-012")
@pytest.mark.parametrize("query,expected", [("hfrjdbyf", "раковин"), ("eybnfp", "унитаз")], ids=["раковина", "унитаз"])
def test_search_wrong_keyboard_layout(page, query, expected):
    """Запрос, набранный с невыключенной английской раскладкой, всё равно находит товар."""
    titles = search_titles(page, query)
    assert any(expected in t.lower() for t in titles), f"По «{query}» не найдено «{expected}»: {titles[:3]}"


@pytest.mark.parametrize(
    "query,brand",
    [
        ("гроэ", "grohe"),
        ("цезарес", "cezares"),
        pytest.param("жакоб делафон", "jacob delafon", marks=known_bug("BUG-013")),
    ],
    ids=["гроэ", "цезарес", "жакоб делафон"],
)
def test_search_brand_written_in_russian(page, query, brand):
    """Бренд, написанный по-русски, находит товары этого бренда."""
    titles = search_titles(page, query)
    assert any(brand in t.lower() for t in titles), f"По «{query}» не найден бренд {brand}: {titles[:3]}"
