"""Уведомление в Telegram о результатах прогона.

Включается, если заданы переменные окружения TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID (в .env или в секретах CI).
Токен: создать бота у @BotFather; chat id: написать боту и открыть https://api.telegram.org/bot<TOKEN>/getUpdates
"""

import json
import os
import urllib.request


def format_summary(summary: dict, new_failures: list[str] | None = None, site: str = "shop.example") -> str:
    head = f"{site}: "
    if summary["failed"]:
        head += f"❌ новых ошибок: {summary['failed']}"
    elif summary["known"]:
        head += f"✅ новых ошибок нет (известных проблем: {summary['known']})"
    else:
        head += "✅ всё хорошо"
    lines = [head, f"Проверок: {summary['total']}, прошли: {summary['passed']}, пропущены: {summary['skipped']}"]
    if summary.get("flaky"):
        lines.append(f"Нестабильные (прошли со второго раза): {summary['flaky']}")
    if summary["failed_ids"]:
        lines.append("Упало:")
        lines += [f"• {i.split('::', 1)[-1]}" for i in summary["failed_ids"][:10]]
    if new_failures:
        lines.append(f"Новое с прошлого раза: {len(new_failures)}")
    return "\n".join(lines)


def send(text: str) -> bool:
    """Отправить сообщение. Возвращает False, если Telegram не настроен или отправка не удалась."""
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps({"chat_id": chat, "text": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status == 200
    except Exception:
        return False
