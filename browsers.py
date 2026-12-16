"""Браузеры, в которых можно прогнать проверки.

Chrome, Opera и Яндекс Браузер берутся установленные на компьютере. Safari под Windows не существует:
вместо него идёт WebKit — движок Safari из поставки Playwright. Отличия настоящего Safari на Mac он не покажет.
"""

import os
from pathlib import Path

TITLES = {"chrome": "Chrome", "safari": "Safari (WebKit)", "opera": "Opera", "yandex": "Яндекс Браузер"}

_LOCAL = os.environ.get("LOCALAPPDATA", "")
_PROGRAMS = [os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")]
_PATHS = {
    "opera": [Path(_LOCAL, "Programs/Opera/opera.exe")] + [Path(p, "Opera/opera.exe") for p in _PROGRAMS],
    "yandex": [Path(p, "Yandex/YandexBrowser/Application/browser.exe") for p in [_LOCAL, *_PROGRAMS]],
}


def parse(value: str) -> list[str]:
    """«all» или список через запятую -> имена браузеров."""
    if not value:
        return []
    names = list(TITLES) if value == "all" else [n.strip().lower() for n in value.split(",")]
    unknown = [n for n in names if n not in TITLES]
    if unknown:
        raise SystemExit(f"Неизвестный браузер: {', '.join(unknown)}. Есть: {', '.join(TITLES)}, all")
    return names


def engine(name: str) -> str:
    return "webkit" if name == "safari" else "chromium"


def _executable(name: str) -> Path | None:
    return next((path for path in _PATHS.get(name, []) if path.exists()), None)


def installed(name: str) -> bool:
    return name not in _PATHS or _executable(name) is not None


def launch_args(name: str | None) -> dict:
    """Что добавить к запуску браузера Playwright."""
    if name == "chrome":
        return {"channel": "chrome"}
    if name in _PATHS:
        path = _executable(name)
        if not path:
            raise RuntimeError(f"{TITLES[name]} не установлен")
        return {"executable_path": str(path)}
    return {}
