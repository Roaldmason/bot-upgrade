"""Entry point — connect MT5, build the Telegram bot, start polling."""
from __future__ import annotations

import logging

from telegram import Update

from analyzer import Analyzer
from config import Config
from mt5_connector import MT5Connector
from telegram_bot import build_app

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def main() -> None:
    cfg = Config()
    if not cfg.TELEGRAM_BOT_TOKEN:
        print("ERROR: TELEGRAM_BOT_TOKEN is not set. Copy .env.example to .env and fill it in.")
        return

    connector = MT5Connector(cfg.MT5_LOGIN, cfg.MT5_PASSWORD, cfg.MT5_SERVER,
                             cfg.MT5_PATH, cfg.SYMBOL_SUFFIXES, cfg.MAX_SPREAD_POINTS)
    try:
        connected = connector.connect()
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
        return
    if not connected:
        print("ERROR: Could not connect to MT5. Check credentials, server name, "
              "and that the MT5 terminal is running with Algo Trading enabled.")
        return

    analyzer = Analyzer(connector, cfg)
    app = build_app(cfg, analyzer, connector)
    print("🤖 SMC Confluence Bot is running. Open Telegram and send /start.")
    try:
        app.run_polling(allowed_updates=Update.ALL_TYPES)
    finally:
        connector.shutdown()


if __name__ == "__main__":
    main()
