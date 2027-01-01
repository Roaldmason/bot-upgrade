from __future__ import annotations

import os
from dataclasses import dataclass, field

from .bookmakers import DEFAULT_BOOKMAKERS


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "")
    telegram_parse_mode: str = os.getenv("TELEGRAM_PARSE_MODE", "HTML")

    bankroll_ghs: float = float(os.getenv("BANKROLL_GHS", "100"))
    min_profit_pct: float = float(os.getenv("MIN_PROFIT_PCT", "0.5"))
    max_alerts_per_run: int = int(os.getenv("MAX_ALERTS_PER_RUN", "10"))
    poll_seconds: int = int(os.getenv("POLL_SECONDS", "30"))
    request_timeout: int = int(os.getenv("REQUEST_TIMEOUT", "12"))

    odds_source: str = os.getenv("ODDS_SOURCE", "demo").lower()  # demo | aggregator | odds_api
    aggregator_url: str = os.getenv("AGGREGATOR_URL", "")
    aggregator_key: str = os.getenv("AGGREGATOR_KEY", "")
    odds_api_key: str = os.getenv("ODDS_API_KEY", "")
    odds_api_regions: str = os.getenv("ODDS_API_REGIONS", "eu,uk")
    odds_api_sports: str = os.getenv("ODDS_API_SPORTS", "soccer_epl,basketball_nba,volleyball,darts_pdc")

    enabled_bookmakers: tuple[str, ...] = field(default_factory=lambda: tuple(
        _split_csv(os.getenv("ENABLED_BOOKMAKERS", ",".join(DEFAULT_BOOKMAKERS)))
    ))

    state_file: str = os.getenv("STATE_FILE", ".arbitrage_state.json")
    dedup_ttl_seconds: int = int(os.getenv("DEDUP_TTL_SECONDS", "900"))

    @property
    def telegram_configured(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)
