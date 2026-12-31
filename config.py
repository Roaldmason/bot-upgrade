"""Central configuration — everything is driven by environment variables (.env)."""
from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    # ------------------------------------------------------------------ Telegram
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
    # Only this chat may control the bot. Leave empty to allow any chat (not recommended).
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

    # ------------------------------------------------------------------ MT5
    MT5_LOGIN = int(os.getenv("MT5_LOGIN", "0"))
    MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")
    MT5_SERVER = os.getenv("MT5_SERVER", "")
    MT5_PATH = os.getenv("MT5_PATH", "")  # optional full path to terminal64.exe

    # ------------------------------------------------------------------ Trading
    SYMBOLS = [s.strip() for s in os.getenv("SYMBOLS", "EURUSD,GBPUSD,XAUUSD").split(",") if s.strip()]
    TIMEFRAME = os.getenv("TIMEFRAME", "M15")
    CANDLES = int(os.getenv("CANDLES", "300"))
    RISK_PERCENT = float(os.getenv("RISK_PERCENT", "1.0"))       # % of balance risked per trade
    MAX_POSITIONS = int(os.getenv("MAX_POSITIONS", "3"))
    MIN_RR = float(os.getenv("MIN_RR", "2.0"))                  # minimum reward:risk
    MAX_SPREAD_POINTS = int(os.getenv("MAX_SPREAD_POINTS", "50"))
    AUTO_TRADE = os.getenv("AUTO_TRADE", "false").lower() == "true"
    REQUIRE_CONFIRM = os.getenv("REQUIRE_CONFIRM", "true").lower() == "true"
    WATCH_INTERVAL_MIN = int(os.getenv("WATCH_INTERVAL_MIN", "5"))
    # Broker symbol suffixes tried when the plain symbol is not found (e.g. EURUSDm, XAUUSD.pro)
    SYMBOL_SUFFIXES = [s.strip() for s in os.getenv("SYMBOL_SUFFIXES", "m,.m,pro,.pro").split(",") if s.strip()]

    # ------------------------------------------------------------------ Strategy params
    SWING_LEFT = int(os.getenv("SWING_LEFT", "3"))
    SWING_RIGHT = int(os.getenv("SWING_RIGHT", "3"))
    SWEEP_LOOKBACK = int(os.getenv("SWEEP_LOOKBACK", "15"))     # candles the sweep may be old
    CISD_LOOKBACK = int(os.getenv("CISD_LOOKBACK", "10"))
    STRUCTURE_LOOKBACK = int(os.getenv("STRUCTURE_LOOKBACK", "10"))
    OB_TOLERANCE_ATR = float(os.getenv("OB_TOLERANCE_ATR", "0.5"))
    OB_MAX_AGE = int(os.getenv("OB_MAX_AGE", "30"))
    DISPLACEMENT_MULT = float(os.getenv("DISPLACEMENT_MULT", "1.5"))
    DEALING_RANGE_LOOKBACK = int(os.getenv("DEALING_RANGE_LOOKBACK", "50"))
    ATR_PERIOD = int(os.getenv("ATR_PERIOD", "14"))

    def strategy_params(self) -> dict:
        """Params dict consumed by strategy.confluence.analyze()."""
        return {
            "swing_left": self.SWING_LEFT,
            "swing_right": self.SWING_RIGHT,
            "atr_period": self.ATR_PERIOD,
            "sweep_lookback": self.SWEEP_LOOKBACK,
            "cisd_lookback": self.CISD_LOOKBACK,
            "structure_lookback": self.STRUCTURE_LOOKBACK,
            "ob_tolerance_atr": self.OB_TOLERANCE_ATR,
            "ob_max_age": self.OB_MAX_AGE,
            "displacement_mult": self.DISPLACEMENT_MULT,
            "dealing_range_lookback": self.DEALING_RANGE_LOOKBACK,
            "min_rr": self.MIN_RR,
        }
