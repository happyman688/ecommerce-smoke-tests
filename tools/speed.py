"""Замер скорости загрузки страниц на компьютере и телефоне.

    python -m tools.speed          по 3 замера каждой страницы, берётся медиана; результат в report/speed.json

Телефон — эмуляция Pixel 7 (экран и User-Agent) на той же сети, что и компьютер:
медленный мобильный интернет не имитируется, на настоящем телефоне будет не быстрее.
"""

import json
import statistics
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Browser, sync_playwright
from playwright.sync_api import Error as PlaywrightError

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "https://shop.example"
PAGES = {
    "Главная": "/",
    "Каталог раковин": "/catalog/keramika/rakoviny/",
    "Карточка товара": "/product/rakovina_art_max_am_lav_400_mr_a_40_sm/",
}

METRICS_JS = """() => new Promise(resolve => {
  const nav = performance.getEntriesByType('navigation')[0];
  const res = performance.getEntriesByType('resource');
  let lcp = 0;
  new PerformanceObserver(list => { for (const e of list.getEntries()) lcp = e.startTime; })
    .observe({type: 'largest-contentful-paint', buffered: true});
  setTimeout(() => resolve({
    server_s: nav.responseStart / 1000,
    ready_s: nav.domContentLoadedEventEnd / 1000,
    content_s: lcp / 1000,
    full_s: nav.loadEventEnd / 1000,
    requests: res.length + 1,
    mb: (res.reduce((s, r) => s + (r.transferSize || 0), nav.transferSize || 0)) / 1048576,
  }), 300);
})"""


def measure_once(browser: Browser, url: str, device: dict) -> dict:
    context = browser.new_context(**device, locale="ru-RU")
    try:
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=90_000)
        try:
            page.wait_for_load_state("load", timeout=60_000)
        except PlaywrightError:
            pass  # страница так и не догрузилась за минуту: full_s будет 0
        page.wait_for_timeout(1000)
        return page.evaluate(METRICS_JS)
    finally:
        context.close()


def measure(runs: int = 3, log=print) -> list[dict]:
    rows = []
    with sync_playwright() as p:
        phone = dict(p.devices["Pixel 7"])
        phone.pop("default_browser_type")
        browser = p.chromium.launch()
        for device_name, device in (("Компьютер", {"viewport": {"width": 1440, "height": 900}}), ("Телефон", phone)):
            for title, path in PAGES.items():
                samples = [measure_once(browser, BASE_URL + path, device) for _ in range(runs)]
                row = {"device": device_name, "page": title}
                row |= {key: round(statistics.median(s[key] for s in samples), 2) for key in samples[0]}
                rows.append(row)
                log(
                    f"{device_name:10} {title:17} сервер {row['server_s']:5.1f}с | можно пользоваться {row['ready_s']:5.1f}с | "
                    f"главное на экране {row['content_s']:5.1f}с | всё загружено {row['full_s']:5.1f}с | "
                    f"{row['requests']:.0f} запросов, {row['mb']:.1f} МБ"
                )
        browser.close()
    return rows


if __name__ == "__main__":
    rows = measure()
    out = ROOT / "report" / "speed.json"
    out.parent.mkdir(exist_ok=True)
    data = {"measured_at": datetime.now().strftime("%d.%m.%Y %H:%M"), "rows": rows}
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nСохранено: {out}")
