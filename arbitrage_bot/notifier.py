from __future__ import annotations

import html

import requests


class TelegramNotifier:
    name = "telegram"

    def __init__(self, bot_token: str, chat_id: str, parse_mode: str = "HTML", timeout: int = 12):
        if not bot_token:
            raise ValueError("TELEGRAM_BOT_TOKEN is missing")
        if not chat_id:
            raise ValueError("TELEGRAM_CHAT_ID is missing")
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.parse_mode = parse_mode
        self.timeout = timeout

    def send(self, text: str) -> dict:
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": self.parse_mode,
            "disable_web_page_preview": True,
        }
        response = requests.post(url, json=payload, timeout=self.timeout)
        data = response.json()
        if not response.ok or not data.get("ok", False):
            raise RuntimeError(f"Telegram sendMessage failed: HTTP {response.status_code} {data}")
        return data


class ConsoleNotifier:
    name = "console"

    def send(self, text: str) -> dict:
        print(text + "\n")
        return {"ok": True, "console": True}


def esc(value: object) -> str:
    return html.escape(str(value), quote=False)
