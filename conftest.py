"""Общие фикстуры и вывод места падения (скриншот + URL)."""

import os
import re
from pathlib import Path

import pytest
from dotenv import load_dotenv

import browsers

load_dotenv()

ROOT = Path(__file__).parent
FAILURES_DIR = ROOT / "failures"
_failed = []  # (тест, url, путь к скриншоту)


def pytest_make_parametrize_id(config, val, argname):
    """Русские значения параметров показываем как есть (по умолчанию pytest превращает их в \\u041a...)."""
    return val if isinstance(val, str) else None


def pytest_addoption(parser):
    parser.addoption(
        "--place-order",
        action="store_true",
        default=False,
        help="Реально оформить заказ (он попадёт в CRM!). Без флага тест останавливается перед финальной кнопкой.",
    )


@pytest.fixture(scope="session")
def base_url():
    return os.environ.get("BASE_URL", "https://shop.example")


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    """Chrome, Opera и Яндекс Браузер — это установленные программы, а не встроенный Chromium."""
    return {**browser_type_launch_args, **browsers.launch_args(os.environ.get("SITE_BROWSER"))}


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1440, "height": 900}, "locale": "ru-RU"}


@pytest.fixture(autouse=True)
def _timeouts(request):
    # сайт грузится долго из-за сторонних скриптов, поэтому ждём не событие load, а нужные элементы.
    # Браузер запускаем только тем тестам, которым он нужен (юнит-тесты идут без него).
    if "page" in request.fixturenames:
        page = request.getfixturevalue("page")
        page.set_default_timeout(20_000)
        page.set_default_navigation_timeout(45_000)


@pytest.fixture(scope="session")
def credentials():
    login, password = os.environ.get("TEST_LOGIN"), os.environ.get("TEST_PASSWORD")
    if not login or not password:
        pytest.skip("В .env не заданы TEST_LOGIN / TEST_PASSWORD")
    return login, password


@pytest.fixture
def place_order(request):
    """Пропускает тест сразу, если реальный заказ не разрешён флагом --place-order."""
    if not request.config.getoption("--place-order"):
        pytest.skip("Заказ не отправляем: запустите с флагом --place-order, чтобы оформить реальный заказ в CRM")
    return True


_results = []  # для единого HTML-отчёта (report/results.json)


def _short_message(report):
    if hasattr(report, "wasxfail"):  # известная проблема: reason = «BUG-00N: описание»
        return str(report.wasxfail)
    crash = getattr(report.longrepr, "reprcrash", None)
    if crash:
        msg = crash.message
        return msg.split("\n")[0][:600]
    if report.skipped and isinstance(report.longrepr, tuple):
        return str(report.longrepr[2])
    return str(report.longrepr or "")[:600]  # например, «XPASS(strict)»: дефект починили


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    # в итог идёт результат вызова теста, а также падение или пропуск на подготовке (фикстуры)
    if report.when == "call" or (report.when == "setup" and not report.passed):
        shot, url = None, ""
        if report.failed:
            page = item.funcargs.get("mobile_page") or item.funcargs.get("page")
            if page is not None and report.when == "call":
                FAILURES_DIR.mkdir(exist_ok=True)
                name = re.sub(r"[^\w\-]+", "_", item.nodeid)[:120] + "_" + os.environ.get("SITE_BROWSER", "")
                shot = FAILURES_DIR / f"{name}.png"
                try:
                    page.screenshot(path=str(shot), full_page=True)
                    url = page.url
                except Exception:
                    shot, url = None, "?"
            _failed.append((item.nodeid, url, shot))
        # pytest-playwright дописывает к имени теста «[chromium]»: в отчёте оставляем только полезную часть
        # (адрес страницы, устройство). Мобильные тесты на самом деле идут на своём устройстве, а не в Chromium.
        nodeid = re.sub(r"\[(chromium|webkit|firefox)\]", "", item.nodeid)
        nodeid = re.sub(r"\[(chromium|webkit|firefox)-", "[", nodeid)
        nodeid = re.sub(r"-(chromium|webkit|firefox)\]", "]", nodeid)
        browser = os.environ.get("SITE_BROWSER")
        if browser:
            nodeid += f" · {browsers.TITLES[browser]}"
        entry = {
            "nodeid": nodeid,
            "raw_id": item.nodeid,
            "title": (item.function.__doc__ or "").strip().split("\n")[0],
            "outcome": (
                "passed"
                if report.passed
                else "known"
                if hasattr(report, "wasxfail")
                else "skipped"
                if report.skipped
                else "failed"
            ),
            "duration": round(report.duration, 1),
            "message": _short_message(report) if not report.passed else "",
            "url": url,
            "screenshot": str(shot) if shot else "",
        }
        _add_result(entry)


def _add_result(entry):
    """Повтор упавшего теста заменяет первую попытку. Упал, а потом прошёл — значит, нестабильный."""
    first = next((r for r in _results if r["nodeid"] == entry["nodeid"]), None)
    if first:
        _results.remove(first)
        if entry["outcome"] == "passed" and first["outcome"] in ("failed", "flaky"):
            entry.update(outcome="flaky", message=first["message"])
            _failed[:] = [f for f in _failed if f[0] != entry["raw_id"]]
        elif entry["outcome"] == "failed":
            _failed[:] = [f for f in _failed if f[0] != entry["raw_id"]] + _failed[-1:]
    _results.append(entry)


def pytest_sessionstart(session):
    # старые результаты убираем один раз — в основном процессе (рабочие процессы xdist этого не делают)
    if "PYTEST_XDIST_WORKER" not in os.environ and "KEEP_RESULTS" not in os.environ:
        for old in (ROOT / "report").glob("results*.json"):
            old.unlink()


def pytest_sessionfinish(session, exitstatus):
    """Каждый процесс (основной или рабочий xdist) пишет свой файл results-<имя>.json; отчёт склеивает их."""
    import json
    from datetime import datetime

    if not _results:
        return
    worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
    (ROOT / "report").mkdir(exist_ok=True)
    data = {"finished_at": datetime.now().strftime("%d.%m.%Y %H:%M"), "results": _results}
    name = f"results-{os.environ.get('SITE_BROWSER', 'default')}-{worker}.json"
    (ROOT / "report" / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def pytest_terminal_summary(terminalreporter):
    if not _failed:
        return
    terminalreporter.section("ГДЕ УПАЛО")
    for nodeid, url, shot in _failed:
        terminalreporter.write_line(f"- {nodeid}")
        terminalreporter.write_line(f"    страница:  {url}")
        if shot:
            terminalreporter.write_line(f"    скриншот:  {shot}")
