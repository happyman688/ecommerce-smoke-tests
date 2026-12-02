"""Единая точка запуска: тесты + (по желанию) поиск нулевых цен -> один HTML-отчёт.

    python run.py                 тесты
    python run.py --fast          тесты параллельно (4 процесса) — примерно втрое быстрее
    python run.py --zeros         тесты + поиск товаров с нулевой ценой
    python run.py --only-zeros    только поиск нулевых цен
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

from tools import build_report, history, notify, zero_prices  # noqa: E402

OWN_FLAGS = ("--zeros", "--only-zeros", "--no-open", "--fast")


def main(argv: list[str]) -> int:
    zeros, only_zeros = "--zeros" in argv, "--only-zeros" in argv
    pytest_args = [a for a in argv if a not in OWN_FLAGS]
    if "--fast" in argv:
        # тесты заказа делят корзину одного пользователя, поэтому они помечены общей группой и идут в одном процессе
        pytest_args += ["-n", "4", "--dist", "loadgroup"]

    exit_code = 0
    if not only_zeros:
        print(">>> Запускаю проверки сайта...\n")
        env = {**os.environ, "PYTHONUTF8": "1"}
        subprocess.run([sys.executable, "-m", "pytest", *pytest_args], cwd=ROOT, env=env)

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

    report = build_report.build()
    print(f"\n>>> Отчёт: {report}")
    if "--no-open" not in argv and not os.environ.get("CI"):
        webbrowser.open(report.as_uri())
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
