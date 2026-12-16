"""История запусков: report/history.json (последние 50). Нужна, чтобы видеть «что сломалось с прошлого раза»."""

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY_FILE = ROOT / "report" / "history.json"
MAX_RUNS = 50


def summarize(results: list[dict]) -> dict:
    count = lambda outcome: sum(1 for r in results if r["outcome"] == outcome)  # noqa: E731
    return {
        "at": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "total": len(results),
        "passed": count("passed"),
        "failed": count("failed"),
        "known": count("known"),
        "skipped": count("skipped"),
        "flaky": count("flaky"),
        "failed_ids": sorted(r["nodeid"] for r in results if r["outcome"] == "failed"),
    }


def load() -> list[dict]:
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def append(results: list[dict]) -> list[dict]:
    runs = (load() + [summarize(results)])[-MAX_RUNS:]
    HISTORY_FILE.parent.mkdir(exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(runs, ensure_ascii=False, indent=1), encoding="utf-8")
    return runs


def changes(runs: list[dict]) -> tuple[list[str], list[str]]:
    """(новые падения, починено) относительно предыдущего запуска."""
    if len(runs) < 2:
        return [], []
    prev, last = set(runs[-2]["failed_ids"]), set(runs[-1]["failed_ids"])
    return sorted(last - prev), sorted(prev - last)
