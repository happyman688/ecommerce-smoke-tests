"""Доступность сайта, главное меню, служебные страницы, 404."""

import re

import pytest

from known_issues import known_bug
from pages.base import BasePage

pytestmark = pytest.mark.smoke

MENU = [
    ("Каталог", "/catalog/", r"/catalog/"),
    ("Акции", "/sale/", r"/sale/"),
    ("Как купить", "/help/", r"/help/"),
    ("Бренды", "/info/brands/", r"/info/brands/"),
    ("Контакты", "/contacts/", r"/contacts/"),
    ("Компания", "/company/index.php", r"/company/"),
]

STATIC_PAGES = [
    "/contacts/",
    "/help/payment/",
    "/help/delivery/",
    "/help/warranty/",
    "/help/exchange/",
    "/company/index.php",
    "/company/reviews/",
    "/info/brands/",
    "/sale/",
    "/catalog/",
]


def test_home_page_opens(page):
    """Главная открывается, без серверных ошибок, с меню, поиском и телефоном."""
    errors = []
    page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 500 else None)
    resp = BasePage(page).open("/")
    assert resp.status == 200, f"Главная вернула код {resp.status}"
    assert page.title().strip(), "У главной страницы пустой title"
    assert BasePage(page).search_input.is_visible(), "Нет строки поиска в шапке"
    assert page.locator("a[href^='tel:']:visible").count() > 0, "Не виден телефон магазина в шапке"
    assert page.locator("a[href='/catalog/']:visible").count() > 0, "Нет пункта меню «Каталог»"
    assert page.locator("a[href='/basket/']").count() > 0, "Нет ссылки на корзину"
    assert not errors, f"Серверные ошибки 5xx при загрузке главной: {errors}"


@pytest.mark.parametrize("title,href,url_re", MENU, ids=[m[0] for m in MENU])
def test_main_menu_item(page, title, href, url_re):
    """Каждый пункт главного меню ведёт на живую страницу."""
    BasePage(page).open("/")
    BasePage(page).menu_link(href).click()
    page.wait_for_url(re.compile(url_re), wait_until="commit")
    page.locator("h1").first.wait_for()
    assert page.locator("h1").first.inner_text().strip(), f"Пункт «{title}»: у страницы пустой заголовок"
    assert "Страница не найдена" not in page.title(), f"Пункт «{title}» ведёт на 404"


@pytest.mark.parametrize("path", STATIC_PAGES)
def test_static_page_opens(page, path):
    """Служебные страницы отвечают 200 и показывают заголовок."""
    resp = BasePage(page).open(path)
    assert resp.status == 200, f"{path}: код {resp.status}"
    assert page.locator("h1").first.is_visible(), f"{path}: нет заголовка h1"


def test_catalog_dropdown_has_categories(page):
    """В меню каталога есть основные разделы."""
    BasePage(page).open("/")
    for section in ["/catalog/keramika/", "/catalog/mebel/", "/catalog/otoplenie/"]:
        assert page.locator(f"a[href='{section}']").count() > 0, f"В меню нет раздела {section}"


def test_404_page(page):
    resp = BasePage(page).open("/no-such-page-xyz/")
    assert resp.status == 404, f"Несуществующая страница отдала код {resp.status}, а не 404"
    assert "не найдена" in page.title().lower(), "На странице 404 нет понятного сообщения"


@known_bug("BUG-011")
def test_requisites_page_from_mobile_panel(page):
    """Страница «Реквизиты», на которую ведёт нижняя панель телефона, открывается."""
    resp = BasePage(page).open("/info/requisites/")
    assert resp.status == 200, f"/info/requisites/: код {resp.status}"
