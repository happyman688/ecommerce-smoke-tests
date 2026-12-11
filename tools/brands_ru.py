"""Находит ли поиск бренды, написанные по-русски («жакоб делафон», «гроэ»).

    python -m tools.brands_ru            все бренды из списка BRANDS
    python run.py --brands               то же вместе с тестами, результат — в общем отчёте

Сначала бренд ищется латиницей: если так товаров нет, значит бренд не продаётся и русское написание не проверяется.
Список русских написаний можно дополнять прямо в BRANDS.
Результат: report/brands_ru.json и report/brands_ru.csv
"""

import csv
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

from tools.no_section import BASE_URL, WORKERS, get

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "report"

BRANDS = {
    "Jacob Delafon": ["жакоб делафон", "якоб делафон", "джейкоб делафон"],
    "Grohe": ["гроэ"],
    "Hansgrohe": ["хансгрое"],
    "Cezares": ["цезарес", "чезарес"],
    "Roca": ["рока"],
    "AM.PM": ["ам пм"],
    "Aquanet": ["акванет"],
    "Aqwella": ["аквелла"],
    "Abber": ["аббер"],
    "Art&Max": ["арт макс"],
    "Azario": ["азарио"],
    "BelBagno": ["бельбаньо", "белбагно"],
    "Bemeta": ["бемета"],
    "Blanco": ["бланко"],
    "Boheme": ["богема"],
    "Cersanit": ["церсанит"],
    "Damixa": ["дамикса"],
    "Duravit": ["дуравит"],
    "Electrolux": ["электролюкс"],
    "Franke": ["франке"],
    "Geberit": ["геберит"],
    "IDDIS": ["иддис"],
    "Ideal Standard": ["идеал стандарт"],
    "Kerasan": ["керасан"],
    "Kludi": ["клуди"],
    "Kolpa-San": ["колпа сан"],
    "Laufen": ["лауфен"],
    "Lemark": ["лемарк"],
    "Ravak": ["равак"],
    "Santek": ["сантек"],
    "Thermex": ["термекс"],
    "Timo": ["тимо"],
    "Triton": ["тритон"],
    "Vagnerplast": ["вагнерпласт"],
    "Villeroy & Boch": ["виллерой бох"],
    "Vitra": ["витра"],
    "WasserKraft": ["вассеркрафт"],
}


def normalize(text: str) -> str:
    """«Art&Max», «art max» и «ART-MAX» сравниваются одинаково."""
    return re.sub(r"[^0-9a-zа-яё]", "", text.lower())


def titles_for(query: str) -> list[str] | None:
    """Названия товаров на первой странице поиска. None — сайт не ответил."""
    page = get(f"{BASE_URL}/catalog/?" + urlencode({"q": query, "s": "Найти", "type": "catalog"}))
    if not page:
        return None
    found = re.findall(r"js-notice-block__title[^>]*>(.*?)</a>", page, re.S)
    return [html.unescape(re.sub(r"<[^>]+>", "", t)).strip() for t in found]


def has_brand(titles: list[str], brand: str) -> bool:
    return any(normalize(brand) in normalize(t) for t in titles)


def check_brand(brand: str, spellings: list[str]) -> list[dict]:
    latin = titles_for(brand)
    if latin is None:
        return [{"brand": brand, "query": brand, "status": "сайт не ответил"}]
    if not has_brand(latin, brand):
        return [{"brand": brand, "query": brand, "status": "латиницей не найден"}]
    rows = []
    for spelling in spellings:
        titles = titles_for(spelling)
        if titles is None:
            status = "сайт не ответил"
        else:
            status = "находится" if has_brand(titles, brand) else "НЕ находится"
        rows.append({"brand": brand, "query": spelling, "status": status})
    return rows


def scan(log=print) -> list[dict]:
    rows = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for result in pool.map(lambda item: check_brand(*item), BRANDS.items()):
            for row in result:
                log(f"  {row['brand']:18} «{row['query']}»: {row['status']}")
            rows += result
    order = {"НЕ находится": 0, "сайт не ответил": 1, "латиницей не найден": 2, "находится": 3}
    return sorted(rows, key=lambda r: (order[r["status"]], r["brand"]))


def save(rows: list[dict]) -> None:
    REPORT_DIR.mkdir(exist_ok=True)
    data = {"scanned_at": datetime.now().strftime("%d.%m.%Y %H:%M"), "items": rows}
    (REPORT_DIR / "brands_ru.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(REPORT_DIR / "brands_ru.csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["Бренд", "Запрос", "Результат"])
        writer.writerows([r["brand"], r["query"], r["status"]] for r in rows)


if __name__ == "__main__":
    result = scan()
    save(result)
    missing = [r for r in result if r["status"] == "НЕ находится"]
    print(f"\nНе находятся по-русски: {len(missing)} запросов")
    for r in missing:
        print(f"  {r['brand']:18} «{r['query']}»")
    print(f"Список: {REPORT_DIR / 'brands_ru.csv'}")
