"""Поиск товаров с нулевой ценой по всему каталогу.

Сайт при сортировке по возрастанию цены ставит товары с 0 ₽ первыми, поэтому в каждом разделе
читаем страницы, пока не пойдут товары с ценой — весь каталог обходить не нужно.

Запуск отдельно:  python -m tools.zero_prices
Результат:        report/zero_prices.json и report/zero_prices.csv
"""

import csv
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from pages.base import to_int

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "report"
load_dotenv(ROOT / ".env")

CARD_JS = """cards => cards.map(c => {
    const a = c.querySelector('a.dark_link');
    const prices = [...c.querySelectorAll('.price_value')].map(e => e.innerText);
    const art = c.querySelector('.article_block');
    return {
        title: a ? a.innerText.trim() : '',
        href: a ? a.getAttribute('href') : '',
        price: prices.length ? prices[0] : '',
        article: art ? (art.getAttribute('data-value') || '') : '',
        can_buy: !!c.querySelector('.btn.to-cart, .btn.in-cart'),
        on_order: !!c.querySelector('.btn.to-order'),
    };
})"""


def find_sections(page, base):
    page.goto(f"{base}/catalog/", wait_until="domcontentloaded")
    page.wait_for_selector("a[href^='/catalog/']", state="attached")
    hrefs = page.eval_on_selector_all("a[href^='/catalog/']", "els => els.map(e => e.getAttribute('href'))")
    sections = sorted({h for h in hrefs if re.fullmatch(r"/catalog/[^/?#]+/", h)})
    return sections


def scan_section(page, base, section, log, max_pages=300):
    found, seen_priced = [], False
    for n in range(1, max_pages + 1):
        page.goto(f"{base}{section}?sort=price&order=asc&PAGEN_1={n}", wait_until="domcontentloaded")
        try:
            page.wait_for_selector(".catalog-block-view__item", timeout=15_000)
        except Exception:
            break  # страницы кончились
        cards = page.locator(".catalog-block-view__item").evaluate_all(CARD_JS)
        zeros = [c for c in cards if to_int(c["price"]) == 0]
        for c in zeros:
            found.append(
                {
                    "section": section,
                    "title": c["title"],
                    "url": c["href"],
                    "article": c["article"],
                    "status": "МОЖНО КУПИТЬ ЗА 0 ₽" if c["can_buy"] else ("под заказ" if c["on_order"] else "нет цены и кнопок"),
                }
            )
        if len(zeros) < len(cards):
            seen_priced = True
        log(f"  {section} стр.{n}: карточек {len(cards)}, с нулём {len(zeros)}")
        if seen_priced:
            break  # дальше пойдут только товары с ценой
    return found


def scan(log=print, base=None, sections=None):
    base = base or os.environ.get("BASE_URL", "https://shop.example")
    all_found = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(locale="ru-RU", viewport={"width": 1440, "height": 900})
        page.set_default_timeout(20_000)
        sections = sections or find_sections(page, base)
        log(f"Разделов каталога: {len(sections)}")
        for s in sections:
            all_found += scan_section(page, base, s, log)
        browser.close()
    # дубли (один товар виден в нескольких разделах)
    unique = {f["url"]: f for f in all_found}
    return sorted(unique.values(), key=lambda f: (f["status"] != "МОЖНО КУПИТЬ ЗА 0 ₽", f["section"], f["title"]))


def save(items):
    REPORT_DIR.mkdir(exist_ok=True)
    data = {"scanned_at": datetime.now().strftime("%d.%m.%Y %H:%M"), "items": items}
    (REPORT_DIR / "zero_prices.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(REPORT_DIR / "zero_prices.csv", "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig: Excel читает кириллицу
        w = csv.writer(f, delimiter=";")
        w.writerow(["Статус", "Раздел", "Название", "Артикул", "Ссылка"])
        for i in items:
            w.writerow([i["status"], i["section"], i["title"], i["article"], "https://shop.example" + i["url"]])


if __name__ == "__main__":
    only = sys.argv[1:] or None  # можно указать разделы: python -m tools.zero_prices /catalog/aksessuary/
    items = scan(sections=only)
    save(items)
    buy = sum(1 for i in items if i["status"].startswith("МОЖНО"))
    print(f"\nТоваров с нулевой ценой: {len(items)} (из них можно положить в корзину: {buy})")
    print(f"Файлы: {REPORT_DIR / 'zero_prices.csv'}")
