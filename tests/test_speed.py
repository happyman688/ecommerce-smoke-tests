"""Скорость: страницы не должны становиться заметно медленнее. Подробный замер: python -m tools.speed"""

import pytest

from tools.speed import PAGES, measure_once

pytestmark = pytest.mark.smoke

# пороги с большим запасом: сейчас сервер отвечает за 0,2–0,5 с, страницей можно пользоваться через 1–3 с
MAX_SERVER_S = 3.0
MAX_READY_S = 8.0


@pytest.mark.parametrize("title", list(PAGES))
def test_page_loads_fast_enough(browser, base_url, title):
    """Сервер отвечает быстро, и страницей можно пользоваться без долгого ожидания."""
    metrics = measure_once(browser, base_url + PAGES[title], {"viewport": {"width": 1440, "height": 900}})
    assert metrics["server_s"] <= MAX_SERVER_S, f"{title}: сервер отвечал {metrics['server_s']:.1f} с"
    assert metrics["ready_s"] <= MAX_READY_S, f"{title}: страница стала доступна только через {metrics['ready_s']:.1f} с"
