"""Базовая безопасность — только безвредные проверки того, что видно любому посетителю."""

import pytest

from pages.base import BasePage

pytestmark = pytest.mark.smoke


@pytest.mark.parametrize("path", ["/", "/auth/", "/basket/"])
def test_http_redirects_to_https(page, base_url, path):
    """Заход по незащищённому http переводит на https."""
    response = page.request.get(base_url.replace("https://", "http://") + path, max_redirects=0, fail_on_status_code=False)
    assert response.status in (301, 302, 307, 308), f"{path}: по http нет перенаправления, код {response.status}"
    assert response.headers.get("location", "").startswith("https://"), f"{path}: перенаправляет не на https"


def test_search_does_not_execute_injected_code(page):
    """Код, введённый в поиск, выводится как текст, а не выполняется (защита от XSS)."""
    base = BasePage(page)
    base.open("/")
    base.search('"><img src=x onerror="window.__qa_xss=1"><b id=qa-probe>qa</b>')
    page.wait_for_timeout(2500)
    assert not page.evaluate("() => !!window.__qa_xss"), "Код из строки поиска выполнился — уязвимость XSS"
    assert page.locator("#qa-probe").count() == 0, "HTML из строки поиска вставился в страницу"


@pytest.mark.parametrize("path", ["/.env", "/.git/config"])
def test_service_files_are_closed(page, base_url, path):
    """Служебные файлы с настройками не отдаются посетителям."""
    response = page.request.get(base_url + path, fail_on_status_code=False)
    assert response.status in (403, 404), f"{path} доступен всем: код {response.status}"
