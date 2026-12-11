"""Поиск товаров, не привязанных к разделу каталога (из-за этого их не находит поиск, см. BUG-009).

    python -m tools.no_section jacob_delafon     товары, в адресе которых есть эта строка (бренд)
    python -m tools.no_section --all             весь каталог (десятки тысяч страниц, несколько часов)

Признак: в хлебных крошках товара только «Главная → товар», без разделов.
Найденные товары дополнительно проверяются поиском по артикулу.
Результат: report/no_section.csv
"""

import csv
import html
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

from tools.link_check import USER_AGENT

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "https://shop.example"
WORKERS = 5  # бережно: не нагружаем магазин


def get(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for _ in range(2):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read().decode("utf-8", errors="ignore")
        except OSError:
            continue
    return ""


def product_urls(needle: str) -> list[str]:
    """Адреса товаров из карты сайта."""
    maps = re.findall(r"<loc>(.*?)</loc>", get(f"{BASE_URL}/sitemap.xml"))
    urls = []
    for sitemap in maps:
        for url in re.findall(r"<loc>(.*?)</loc>", get(sitemap.replace("http://", "https://"))):
            if "/product/" in url and needle in url:
                urls.append(url.replace("http://", "https://"))
    return sorted(set(urls))


def parse_product(page: str) -> dict | None:
    """Название, артикул и признак «нет раздела». None — это не страница товара."""
    heading = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    crumbs = re.findall(r"breadcrumbs__item-name[^>]*>([^<]+)<", page)
    if not heading or not crumbs:
        return None
    article = re.search(r"(?:Артикул|Арт\.):?\s*(?:<[^>]+>\s*)*([A-Za-z0-9][A-Za-z0-9\-/.]{2,30})", page)
    return {
        "title": html.unescape(re.sub(r"<[^>]+>", "", heading.group(1))).strip(),
        "article": article.group(1) if article else "",
        "no_section": len(crumbs) <= 2,
    }


def found_by_search(article: str) -> bool:
    page = get(f"{BASE_URL}/catalog/?" + urlencode({"q": article, "s": "Найти", "type": "catalog"}))
    found = [html.unescape(a).lower() for a in re.findall(r'class="article_block"[^>]*data-value="([^"]*)"', page)]
    return article.lower() in found


def scan(needle: str, log=print) -> tuple[list[dict], int, int]:
    """(товары без раздела, сколько страниц проверено, сколько не удалось открыть)."""
    urls = product_urls(needle)
    log(f"Товаров в карте сайта: {len(urls)}")
    bad, checked, failed = [], 0, 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for number, (url, info) in enumerate(zip(urls, pool.map(lambda u: parse_product(get(u)), urls), strict=True), 1):
            if info is None:
                failed += 1
            else:
                checked += 1
                if info["no_section"]:
                    bad.append({**info, "url": url})
            if number % 100 == 0:
                log(f"  проверено {number} из {len(urls)}, без раздела: {len(bad)}")
    for item in bad:
        item["searchable"] = found_by_search(item["article"]) if item["article"] else None
    return bad, checked, failed


def save(items: list[dict], needle: str = "", checked: int = 0) -> Path:
    out = ROOT / "report" / "no_section.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig: Excel читает кириллицу
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["Артикул", "Название", "Находится поиском", "Ссылка"])
        for i in items:
            writer.writerow([i["article"], i["title"], {True: "да", False: "НЕТ", None: "?"}[i["searchable"]], i["url"]])
    data = {
        "scanned_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "scope": needle or "весь каталог",
        "checked": checked,
        "items": items,
    }
    out.with_suffix(".json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    needle = "" if sys.argv[1] == "--all" else sys.argv[1]
    items, checked, failed = scan(needle, log=lambda m: print(m, flush=True))
    path = save(items, needle, checked)
    hidden = sum(1 for i in items if i["searchable"] is False)
    print(f"\nПроверено товаров: {checked}, не открылись: {failed}")
    print(f"Без раздела: {len(items)}, из них не находятся поиском: {hidden}")
    for i in items[:30]:
        print(f"  {i['article']:22} поиском {'находится' if i['searchable'] else 'НЕ находится'}  {i['title']}")
    print(f"Список: {path}")
