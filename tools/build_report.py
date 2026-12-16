"""Собирает единый HTML-отчёт report/index.html из results.json и zero_prices.json."""

import base64
import html
import json
from pathlib import Path

from tools import history

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "report"

CSS = """
:root{--bg:#f5f7fa;--card:#fff;--text:#1d2733;--muted:#6b7785;--line:#e3e8ee;--ok:#1a8f4c;--bad:#d1342f;--warn:#b7791f;--okbg:#e6f6ec;--badbg:#fdecea;--warnbg:#fdf3dc}
@media (prefers-color-scheme:dark){:root{--bg:#14181d;--card:#1d232b;--text:#e6eaef;--muted:#93a0ae;--line:#2c3540;--ok:#4cc27f;--bad:#f0645f;--warn:#e3b04b;--okbg:#17301f;--badbg:#3a1c1b;--warnbg:#3a2f14}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,Segoe UI,Arial,sans-serif}
.wrap{max-width:1100px;margin:0 auto;padding:24px 16px 60px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 12px}.muted{color:var(--muted);font-size:13px}
.banner{border-radius:12px;padding:18px 20px;margin:16px 0;font-size:18px;font-weight:600}
.banner.ok{background:var(--okbg);color:var(--ok)}.banner.bad{background:var(--badbg);color:var(--bad)}
.stats{display:flex;gap:12px;flex-wrap:wrap}.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 18px;min-width:120px}
.stat b{display:block;font-size:26px}.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;margin-bottom:12px}
.card.fail{border-left:5px solid var(--bad)}.card h3{margin:0 0 6px;font-size:16px}
.msg{background:var(--badbg);color:var(--bad);border-radius:6px;padding:8px 10px;margin:8px 0;white-space:pre-wrap;word-break:break-word}
.card img{max-width:100%;border:1px solid var(--line);border-radius:6px;margin-top:8px;cursor:zoom-in}
img.zoom{position:fixed;inset:0;margin:auto;max-width:96vw;max-height:96vh;z-index:9;background:#000;cursor:zoom-out}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{padding:8px 12px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:12px;text-transform:uppercase;color:var(--muted);background:var(--bg)}
.tag{display:inline-block;border-radius:20px;padding:1px 10px;font-size:12px;font-weight:600}
.tag.passed{background:var(--okbg);color:var(--ok)}.tag.failed{background:var(--badbg);color:var(--bad)}.tag.skipped,.tag.known,.tag.flaky{background:var(--warnbg);color:var(--warn)}
.banner.warn{background:var(--warnbg);color:var(--warn)}.card.known{border-left:5px solid var(--warn)}
tr.hot td{background:var(--badbg)}a{color:#2b7de9}input[type=search]{width:100%;padding:9px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text);margin-bottom:10px;font-size:15px}
.scroll{overflow-x:auto}
"""

JS = """
document.querySelectorAll('.card img').forEach(i=>i.onclick=()=>i.classList.toggle('zoom'));
const q=document.getElementById('zq');if(q)q.oninput=()=>{const v=q.value.toLowerCase();
document.querySelectorAll('#ztable tbody tr').forEach(r=>r.style.display=r.textContent.toLowerCase().includes(v)?'':'none')};
"""

LABEL = {"passed": "прошёл", "failed": "ОШИБКА", "skipped": "пропущен", "known": "известная проблема", "flaky": "нестабильный"}


def esc(s):
    return html.escape(str(s))


def _img(path):
    try:
        data = base64.b64encode(Path(path).read_bytes()).decode()
        return f'<img alt="скриншот" src="data:image/png;base64,{data}">'
    except Exception:
        return ""


def _tests_section(results):
    failed = [r for r in results if r["outcome"] == "failed"]
    out = []
    if failed:
        out.append("<h2>Ошибки</h2>")
        for r in failed:
            title = r["title"] or r["nodeid"].split("::")[-1]
            link = f'<div>Страница: <a href="{esc(r["url"])}">{esc(r["url"])}</a></div>' if r["url"] not in ("", "?") else ""
            out.append(
                f'<div class="card fail"><h3>{esc(title)}</h3><div class="muted">{esc(r["nodeid"])}</div>'
                f'<div class="msg">{esc(r["message"])}</div>{link}{_img(r["screenshot"]) if r["screenshot"] else ""}</div>'
            )
    known = [r for r in results if r["outcome"] == "known"]
    if known:
        out.append(
            "<h2>Известные проблемы сайта</h2>"
            '<div class="muted">Дефекты, уже заведённые в docs/bugs. Пока они есть, прогон не считается проваленным; '
            "когда сайт починят, тест сам сообщит об этом.</div>"
        )
        for r in known:
            title = r["title"] or r["nodeid"].split("::")[-1]
            out.append(
                f'<div class="card known"><h3>{esc(title)}</h3><div class="muted">{esc(r["message"])}</div>'
                f'<div class="muted">{esc(r["nodeid"])}</div></div>'
            )
    flaky = [r for r in results if r["outcome"] == "flaky"]
    if flaky:
        out.append(
            "<h2>Нестабильные проверки</h2>"
            '<div class="muted">Упали, а при повторе прошли. Ошибкой не считаются, но если тест здесь часто — разберитесь.</div>'
        )
        for r in flaky:
            title = r["title"] or r["nodeid"].split("::")[-1]
            out.append(
                f'<div class="card known"><h3>{esc(title)}</h3><div class="muted">{esc(r["message"])}</div>'
                f'<div class="muted">{esc(r["nodeid"])}</div></div>'
            )
    rows = []
    for r in results:
        title = r["title"] or r["nodeid"].split("::")[-1]
        extra = f'<div class="muted">{esc(r["message"])}</div>' if r["outcome"] != "passed" and r["message"] else ""
        rows.append(
            f'<tr><td><span class="tag {r["outcome"]}">{LABEL[r["outcome"]]}</span></td>'
            f'<td>{esc(title)}{extra}<div class="muted">{esc(r["nodeid"])}</div></td><td>{r["duration"]} с</td></tr>'
        )
    out.append(
        '<h2>Все проверки</h2><div class="scroll"><table><thead><tr><th>Итог</th><th>Проверка</th><th>Время</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
    )
    return "".join(out)


def _zero_section(zero):
    if not zero:
        return (
            '<h2>Товары с нулевой ценой</h2><div class="card">Поиск ещё не запускался. '
            "Запустите <b>run.bat zeros</b> (или <code>python run.py --zeros</code>).</div>"
        )
    items = zero["items"]
    buy = [i for i in items if i["status"].startswith("МОЖНО")]
    rows = []
    for i in items:
        hot = ' class="hot"' if i["status"].startswith("МОЖНО") else ""
        rows.append(
            f"<tr{hot}><td>{esc(i['status'])}</td><td>{esc(i['section'])}</td>"
            f'<td><a href="https://shop.example{esc(i["url"])}" target="_blank">{esc(i["title"])}</a></td><td>{esc(i["article"])}</td></tr>'
        )
    warn = f'<div class="banner bad">Есть товары, которые можно купить за 0 ₽: {len(buy)}</div>' if buy else ""
    return (
        f'<h2>Товары с нулевой ценой</h2><div class="muted">Проверено: {esc(zero["scanned_at"])} · найдено {len(items)} · '
        f'<a href="zero_prices.csv">скачать CSV (Excel)</a></div>{warn}'
        '<input type="search" id="zq" placeholder="Поиск по названию, разделу, артикулу…">'
        '<div class="scroll"><table id="ztable"><thead><tr><th>Статус</th><th>Раздел</th><th>Товар</th><th>Артикул</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _read(name: str):
    path = REPORT_DIR / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _table(headers: list[str], rows: list[str]) -> str:
    head = "".join(f"<th>{h}</th>" for h in headers)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def _brands_section(data):
    title = "<h2>Бренды по-русски в поиске</h2>"
    if not data:
        return title + '<div class="card">Ещё не проверялись. Запустите <b>run.bat brands</b>.</div>'
    items = data["items"]
    missing = sum(1 for i in items if i["status"] == "НЕ находится")
    rows = []
    for i in items:
        hot = ' class="hot"' if i["status"] == "НЕ находится" else ""
        rows.append(f"<tr{hot}><td>{esc(i['brand'])}</td><td>{esc(i['query'])}</td><td>{esc(i['status'])}</td></tr>")
    note = f'<div class="muted">Проверено: {esc(data["scanned_at"])} · не находятся: {missing} из {len(items)} · '
    return title + note + '<a href="brands_ru.csv">скачать CSV (Excel)</a></div>' + _table(["Бренд", "Запрос", "Результат"], rows)


def _no_section_section(data):
    title = "<h2>Товары без раздела каталога</h2>"
    if not data:
        return title + '<div class="card">Ещё не проверялись. Запустите <b>run.bat sections</b>.</div>'
    note = (
        f'<div class="muted">Проверено: {esc(data["scanned_at"])} · {esc(data["scope"])} · товаров: {data["checked"]} · '
        f'без раздела: {len(data["items"])} · <a href="no_section.csv">скачать CSV (Excel)</a></div>'
    )
    if not data["items"]:
        return title + note + '<div class="banner ok">Все проверенные товары привязаны к разделам</div>'
    rows = [
        f'<tr class="hot"><td>{esc(i["article"])}</td><td><a href="{esc(i["url"])}" target="_blank">{esc(i["title"])}</a></td>'
        f"<td>{ {True: 'да', False: 'НЕТ', None: '?'}[i['searchable']] }</td></tr>"
        for i in data["items"]
    ]
    return title + note + _table(["Артикул", "Товар", "Находится поиском"], rows)


def load_results():
    """Склеивает results-*.json (при параллельном запуске у каждого процесса свой файл)."""
    files = sorted(REPORT_DIR.glob("results-*.json"))
    results, finished = [], "—"
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        results += data["results"]
        finished = max(finished, data["finished_at"]) if finished != "—" else data["finished_at"]
    results.sort(key=lambda r: r["nodeid"])
    return {"results": results, "finished_at": finished}


def _history_section():
    runs = history.load()
    if len(runs) < 2:
        return ""
    new, fixed = history.changes(runs)
    notes = ""
    if new:
        notes += f'<div class="msg">Новые падения с прошлого запуска: {esc(", ".join(i.split("::", 1)[-1] for i in new))}</div>'
    if fixed:
        notes += f'<div class="card">Починилось с прошлого запуска: {esc(", ".join(i.split("::", 1)[-1] for i in fixed))}</div>'
    rows = "".join(
        f"<tr><td>{esc(r['at'])}</td><td>{r['total']}</td><td>{r['passed']}</td><td>{r['failed']}</td><td>{r['known']}</td></tr>"
        for r in reversed(runs[-10:])
    )
    return (
        "<h2>История запусков</h2>"
        + notes
        + '<div class="scroll"><table><thead><tr><th>Когда</th><th>Всего</th><th>Прошли</th><th>Ошибки</th><th>Известные</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
    )


def build():
    zero_file = REPORT_DIR / "zero_prices.json"
    res = load_results()
    zero = json.loads(zero_file.read_text(encoding="utf-8")) if zero_file.exists() else None
    results = res["results"]
    cnt = {k: sum(1 for r in results if r["outcome"] == k) for k in ("passed", "failed", "skipped", "known", "flaky")}
    if not results:
        banner = ""
    elif cnt["failed"]:
        banner = f'<div class="banner bad">Найдено новых ошибок: {cnt["failed"]}</div>'
    elif cnt["known"]:
        banner = f'<div class="banner warn">Новых ошибок нет. Известных проблем сайта: {cnt["known"]}</div>'
    else:
        banner = '<div class="banner ok">Все проверки пройдены</div>'
    body = (
        f'<h1>Отчёт проверки shop.example</h1><div class="muted">Тесты запущены: {esc(res["finished_at"])}</div>{banner}'
        f'<div class="stats"><div class="stat"><b>{len(results)}</b>всего</div><div class="stat"><b style="color:var(--ok)">{cnt["passed"]}</b>прошли</div>'
        f'<div class="stat"><b style="color:var(--bad)">{cnt["failed"]}</b>новые ошибки</div>'
        f'<div class="stat"><b style="color:var(--warn)">{cnt["known"]}</b>известные проблемы</div>'
        f'<div class="stat"><b style="color:var(--warn)">{cnt["flaky"]}</b>нестабильные</div>'
        f'<div class="stat"><b style="color:var(--muted)">{cnt["skipped"]}</b>пропущены</div></div>'
        + (_tests_section(results) if results else "")
        + _history_section()
        + _zero_section(zero)
        + _no_section_section(_read("no_section.json"))
        + _brands_section(_read("brands_ru.json"))
    )
    page = (
        f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>Отчёт shop.example</title><style>{CSS}</style></head><body><div class="wrap">{body}</div><script>{JS}</script></body></html>'
    )
    REPORT_DIR.mkdir(exist_ok=True)
    out = REPORT_DIR / "index.html"
    out.write_text(page, encoding="utf-8")
    return out


if __name__ == "__main__":
    print(build())
