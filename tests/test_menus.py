"""Выпадающие меню: раскрываются ли они и куда ведут все их ссылки (компьютер и телефон)."""

import pytest

from known_issues import is_known_broken
from pages.menu import DesktopMenu, MobileMenu
from tools.link_check import check_links, is_filter_url

pytestmark = pytest.mark.smoke

# страница для мобильных проверок: меню на всех страницах одинаковое, а главная на Android иногда «плывёт» (BUG-006)
MOBILE_START = "/contacts/"


def assert_links_work(links: dict[str, str], where: str):
    """Все ссылки отвечают без ошибки (известные дефекты проверяются отдельными тестами)."""
    urls = [url for url in links if not is_known_broken(url)]
    results = check_links(urls)
    broken = [f"{results[u][0]} «{links[u]}» {u}" for u in urls if not 200 <= results[u][0] < 400]
    assert not broken, f"{where}: не работают {len(broken)} из {len(urls)} ссылок:\n" + "\n".join(broken[:15])


def assert_filters_not_empty(links: dict[str, str], where: str):
    """Ссылки-подборки (фильтры каталога) ведут на страницы, где есть хотя бы один товар."""
    urls = [url for url in links if is_filter_url(url)]
    assert urls, f"{where}: не нашлось ни одной ссылки-подборки — изменилась разметка меню?"
    results = check_links(urls)
    empty = [f"«{links[u]}» {u}" for u in urls if results[u][0] == 200 and not results[u][1]]
    assert not empty, f"{where}: {len(empty)} из {len(urls)} подборок открываются без товаров:\n" + "\n".join(empty[:15])


# --- компьютер ---


@pytest.fixture
def desktop_menu(page):
    menu = DesktopMenu(page)
    menu.open("/")
    menu.item("/catalog/").wait_for()
    return menu


@pytest.mark.parametrize("href", ["/catalog/", "/help/"])
def test_dropdown_opens_on_hover(desktop_menu, href):
    """Выпадающее меню скрыто, а при наведении мыши раскрывается и показывает ссылки."""
    dropdown = desktop_menu.dropdown(href)
    assert not dropdown.is_visible(), f"{href}: меню раскрыто ещё до наведения"
    desktop_menu.open_dropdown(href)
    assert dropdown.locator("a[href]:visible").count() >= 3, f"{href}: в раскрытом меню меньше трёх ссылок"


def test_dropdown_links_work(desktop_menu):
    """Все ссылки выпадающих меню в шапке открываются."""
    links = desktop_menu.links()
    assert len(links) >= 100, f"В выпадающих меню найдено подозрительно мало ссылок: {len(links)}"
    assert_links_work(links, "Выпадающее меню")


def test_dropdown_filter_links_show_products(desktop_menu):
    """Подборки из выпадающего меню не ведут на пустые страницы."""
    assert_filters_not_empty(desktop_menu.links(), "Выпадающее меню")


# --- телефон ---


@pytest.fixture
def mobile_menu(mobile_page):
    menu = MobileMenu(mobile_page)
    menu.open(MOBILE_START)
    return menu


@pytest.mark.mobile
def test_mobile_catalog_three_levels(mobile_menu):
    """Телефон: Каталог → Сантехника → Ванны раскрываются по касанию, кнопка «Назад» возвращает."""
    mobile_menu.open_menu()
    mobile_menu.open_submenu("Каталог")
    plumbing = mobile_menu.open_submenu("Сантехника")
    baths = mobile_menu.open_submenu("Ванны")
    assert baths.locator(":scope > li > a[href^='/catalog/']").count() >= 3, "В разделе «Ванны» мало ссылок"
    mobile_menu.go_back(baths)
    mobile_menu.wait_on_screen(plumbing.locator(":scope > li.menu_back > a"))


@pytest.mark.mobile
@pytest.mark.parametrize("title", ["Как купить"])
def test_mobile_submenu_opens(mobile_menu, title):
    """Телефон: вложенное меню «Как купить» раскрывается и показывает ссылки."""
    mobile_menu.open_menu()
    submenu = mobile_menu.open_submenu(title)
    assert submenu.locator(":scope > li > a[href^='/help/']").count() >= 3


@pytest.mark.mobile
def test_mobile_menu_links_work(mobile_menu):
    """Телефон: все ссылки бургер-меню на всех уровнях открываются."""
    links = mobile_menu.links()
    assert len(links) >= 100, f"В мобильном меню найдено подозрительно мало ссылок: {len(links)}"
    assert_links_work(links, "Мобильное меню")


@pytest.mark.mobile
def test_mobile_menu_filter_links_show_products(mobile_menu):
    """Телефон: подборки из меню не ведут на пустые страницы."""
    assert_filters_not_empty(mobile_menu.links(), "Мобильное меню")
