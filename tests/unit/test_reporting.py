"""Юнит-тесты отчёта, истории запусков и уведомлений."""

import json

import pytest

from tools import brands_ru, build_report, history, no_section, notify, zero_prices

pytestmark = pytest.mark.unit


def result(nodeid, outcome="passed", message=""):
    return {"nodeid": nodeid, "title": "", "outcome": outcome, "duration": 0.1, "message": message, "url": "", "screenshot": ""}


RESULTS = [
    result("tests/test_a.py::test_ok"),
    result("tests/test_a.py::test_bad", "failed", "AssertionError: сломалось <b>"),
    result("tests/test_a.py::test_known", "known", "BUG-001: страница сравнения"),
    result("tests/test_a.py::test_skip", "skipped", "нет флага"),
]


def test_summarize_counts_outcomes():
    """Сводка запуска считает прошедшие, упавшие, известные и пропущенные."""
    s = history.summarize(RESULTS)
    assert (s["total"], s["passed"], s["failed"], s["known"], s["skipped"]) == (4, 1, 1, 1, 1)
    assert s["failed_ids"] == ["tests/test_a.py::test_bad"]


def test_history_changes_between_runs():
    """История находит новые падения и починенные тесты относительно прошлого запуска."""
    before = {"failed_ids": ["t::a", "t::b"]}
    after = {"failed_ids": ["t::b", "t::c"]}
    assert history.changes([before, after]) == (["t::c"], ["t::a"])
    assert history.changes([after]) == ([], [])


def test_notify_message_variants():
    """Текст уведомления различает ошибки, известные проблемы и чистый прогон."""
    base = {"total": 10, "passed": 8, "skipped": 1, "failed": 0, "known": 0, "failed_ids": []}
    assert "всё хорошо" in notify.format_summary(base)
    assert "известных проблем: 2" in notify.format_summary({**base, "known": 2})
    text = notify.format_summary({**base, "failed": 1, "failed_ids": ["tests/x.py::test_boom"]})
    assert "❌" in text and "test_boom" in text


def test_notify_send_without_settings_does_nothing(monkeypatch):
    """Без токена Telegram отправка тихо отключена."""
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert notify.send("привет") is False


def test_notify_send_posts_to_telegram(monkeypatch):
    """С настройками сообщение уходит запросом к API Telegram."""
    sent = {}

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout):
        sent["url"], sent["body"] = req.full_url, json.loads(req.data)
        return FakeResponse()

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "T0KEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    monkeypatch.setattr(notify.urllib.request, "urlopen", fake_urlopen)
    assert notify.send("привет") is True
    assert sent["url"].endswith("/botT0KEN/sendMessage") and sent["body"] == {"chat_id": "42", "text": "привет"}


def test_report_is_built_and_escapes_html(tmp_path, monkeypatch):
    """Отчёт собирается из results-*.json, показывает итог и экранирует чужой текст."""
    monkeypatch.setattr(build_report, "REPORT_DIR", tmp_path)
    monkeypatch.setattr(history, "HISTORY_FILE", tmp_path / "history.json")
    payload = {"finished_at": "01.01.2026 10:00", "results": RESULTS}
    (tmp_path / "results-main.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    page = build_report.build().read_text(encoding="utf-8")
    assert "Найдено новых ошибок: 1" in page
    assert "Известные проблемы сайта" in page and "BUG-001" in page
    # HTML из сообщения об ошибке не должен исполняться
    assert "сломалось <b>" not in page and "сломалось &lt;b&gt;" in page


def test_report_merges_parallel_workers(tmp_path, monkeypatch):
    """При параллельном запуске результаты всех процессов склеиваются в один отчёт."""
    monkeypatch.setattr(build_report, "REPORT_DIR", tmp_path)
    for name, nodeid in (("gw0", "t::b"), ("gw1", "t::a")):
        data = {"finished_at": "01.01.2026 10:00", "results": [result(nodeid)]}
        (tmp_path / f"results-{name}.json").write_text(json.dumps(data), encoding="utf-8")
    merged = build_report.load_results()
    assert [r["nodeid"] for r in merged["results"]] == ["t::a", "t::b"]


def test_zero_prices_csv_opens_in_excel(tmp_path, monkeypatch):
    """CSV с нулевыми ценами пишется в UTF-8 с BOM и разделителем «;» — Excel читает кириллицу."""
    monkeypatch.setattr(zero_prices, "REPORT_DIR", tmp_path)
    item = {"status": "под заказ", "section": "/catalog/x/", "title": "Ванна", "article": "A1", "url": "/product/x/"}
    zero_prices.save([item])
    raw = (tmp_path / "zero_prices.csv").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and "Ванна;A1".encode() in raw


def test_brand_match_ignores_punctuation():
    """«Art&Max» в названии товара совпадает с брендом, как бы он ни был записан."""
    assert brands_ru.has_brand(["Раковина Art&Max AM-102"], "art max")
    assert brands_ru.has_brand(["Ванна Kolpa-San Dream"], "Kolpa-San")
    assert not brands_ru.has_brand(["Раковина Abber"], "Roca")


def test_product_without_section_is_detected():
    """Товар с крошками «Главная → товар» считается не привязанным к разделу."""
    crumb = '<span class="breadcrumbs__item-name">{}</span>'
    lonely = "<h1>Гарнитур X</h1>" + crumb.format("Главная") + crumb.format("Гарнитур X")
    normal = lonely + crumb.format("Душевые") + crumb.format("Стойки")
    assert no_section.parse_product(lonely)["no_section"] is True
    assert no_section.parse_product(normal)["no_section"] is False
    assert no_section.parse_product("<html>не товар</html>") is None


def test_report_shows_brand_and_section_results(tmp_path, monkeypatch):
    """Результаты обеих проверок попадают в общий отчёт."""
    monkeypatch.setattr(build_report, "REPORT_DIR", tmp_path)
    monkeypatch.setattr(history, "HISTORY_FILE", tmp_path / "history.json")
    brands = {"scanned_at": "x", "items": [{"brand": "Roca", "query": "рока", "status": "НЕ находится"}]}
    (tmp_path / "brands_ru.json").write_text(json.dumps(brands), encoding="utf-8")
    item = {"article": "A-1", "title": "Гарнитур", "url": "https://shop.example/p/", "searchable": False}
    sections = {"scanned_at": "x", "scope": "тест", "checked": 5, "items": [item]}
    (tmp_path / "no_section.json").write_text(json.dumps(sections), encoding="utf-8")
    page = build_report.build().read_text(encoding="utf-8")
    assert "не находятся: 1 из 1" in page and "рока" in page
    assert "без раздела: 1" in page and "A-1" in page
