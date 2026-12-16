"""Единая точка запуска: тесты + (по желанию) обходы каталога -> один HTML-отчёт.

    python run.py                 все проверки (регресс)
    python run.py --smoke         только критичные пути: можно ли сейчас купить
    python run.py --smoke --browsers=all       смоук в Chrome, Safari (WebKit), Opera и Яндекс Браузере
    python run.py --browsers=opera,yandex      проверки только в выбранных браузерах
    python run.py --fast          тесты параллельно (4 процесса) — примерно втрое быстрее
    python run.py --zeros         тесты + поиск товаров с нулевой ценой
    python run.py --only-zeros    только поиск нулевых цен
    python run.py --brands        тесты + какие бренды не ищутся по-русски
    python run.py --no-section=jacob_delafon   тесты + товары бренда без раздела (--no-section=all: весь каталог, часы)
    python run.py --skip-tests --brands        только выбранные проверки, без тестов
    python run.py --place-order   тесты, включая реальное оформление заказа (попадёт в CRM!)
    python run.py --no-open       не открывать отчёт в браузере
Всё, что не распознано, передаётся в pytest (например: -k basket).

Код возврата: 0 — новых ошибок нет, 1 — есть новые ошибки (известные дефекты не считаются).
Если заданы TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID, при ошибках приходит уведомление в Telegram.
"""

import os
import subprocess
import sys
import webbrowser
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

import browsers  # noqa: E402
from tools import brands_ru, build_report, history, no_section, notify, zero_prices  # noqa: E402

OWN_FLAGS = ("--zeros", "--only-zeros", "--no-open", "--fast", "--brands", "--skip-tests", "--smoke")
NO_SECTION = "--no-section="
BROWSERS = "--browsers="


def run_tests(pytest_args: list[str], names: list[str], smoke: bool) -> None:
    env = {**os.environ, "PYTHONUTF8": "1"}
    command = [sys.executable, "-m", "pytest", *pytest_args]
    if not names:
        subprocess.run(command + (["-m", "smoke"] if smoke else []), cwd=ROOT, env=env)
        return
    for old in (ROOT / "report").glob("results*.json"):
        old.unlink()
    # мобильные тесты идут в своей эмуляции телефона, повторять их в каждом браузере бессмысленно
    marks = ("smoke" if smoke else "not unit") + " and not mobile"
    for name in names:
        print(f"\n>>> Браузер: {browsers.TITLES[name]}\n", flush=True)
        if not browsers.installed(name):
            print("    не установлен, пропускаю")
            continue
        subprocess.run(
            command + ["-m", marks, "--browser", browsers.engine(name)],
            cwd=ROOT,
            env={**env, "SITE_BROWSER": name, "KEEP_RESULTS": "1"},
        )


def main(argv: list[str]) -> int:
    zeros, only_zeros = "--zeros" in argv, "--only-zeros" in argv
    skip_tests = only_zeros or "--skip-tests" in argv
    sections = [a.removeprefix(NO_SECTION) for a in argv if a.startswith(NO_SECTION)]
    pytest_args = [a for a in argv if a not in OWN_FLAGS and not a.startswith((NO_SECTION, BROWSERS))]
    names = browsers.parse(next((a.removeprefix(BROWSERS) for a in argv if a.startswith(BROWSERS)), ""))
    if names and "--place-order" in argv:
        sys.exit("--place-order нельзя вместе с --browsers: получится по заказу в CRM на каждый браузер")
    if "--fast" in argv:
        # тесты заказа делят корзину одного пользователя, поэтому они помечены общей группой и идут в одном процессе
        pytest_args += ["-n", "4", "--dist", "loadgroup"]

    exit_code = 0
    if not skip_tests:
        print(">>> Запускаю проверки сайта...\n")
        run_tests(pytest_args, names, smoke="--smoke" in argv)

        results = build_report.load_results()["results"]
        runs = history.append(results)
        summary = history.summarize(results)
        exit_code = 1 if summary["failed"] or not results else 0
        if summary["failed"]:
            new, _ = history.changes(runs)
            if notify.send(notify.format_summary(summary, new)):
                print(">>> Уведомление в Telegram отправлено")

    if zeros or only_zeros:
        print("\n>>> Ищу товары с нулевой ценой (несколько минут)...\n")
        items = zero_prices.scan(log=print)
        zero_prices.save(items)
        buy = sum(1 for i in items if i["status"].startswith("МОЖНО"))
        print(f"\nНайдено товаров с нулевой ценой: {len(items)} (можно купить за 0 ₽: {buy})")
        if buy:
            exit_code = 1  # купить за 0 ₽ — серьёзно, прогон не должен быть зелёным

    for scope in sections:
        needle = "" if scope == "all" else scope
        print(f"\n>>> Ищу товары без раздела ({scope})...\n")
        items, checked, _ = no_section.scan(needle, log=print)
        no_section.save(items, needle, checked)
        print(f"\nПроверено товаров: {checked}, без раздела: {len(items)}")

    if "--brands" in argv:
        print("\n>>> Проверяю бренды по-русски...\n")
        rows = brands_ru.scan(log=print)
        brands_ru.save(rows)
        print(f"\nНе находятся по-русски: {sum(r['status'] == 'НЕ находится' for r in rows)}")

    report = build_report.build()
    print(f"\n>>> Отчёт: {report}")
    if "--no-open" not in argv and not os.environ.get("CI"):
        webbrowser.open(report.as_uri())
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
