from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(frozen=True)
class Quote:
    bookmaker: str
    sport: str
    league: str
    home: str
    away: str
    starts_at: datetime
    market: str          # "h2h", "1x2" or "totals"
    line: Optional[float]
    selection: str       # participant name, "draw", "over" or "under"
    odds: float
    url: str = ""
    source: str = ""


@dataclass(frozen=True)
class OutcomeQuote:
    outcome: str         # canonical outcome: home participant, away participant, draw, over, under
    bookmaker: str
    odds: float
    url: str = ""


@dataclass(frozen=True)
class Opportunity:
    sport: str
    league: str
    home: str
    away: str
    starts_at: datetime
    market: str
    line: Optional[float]
    quotes: tuple[OutcomeQuote, ...]
    margin: float        # sum(1 / odds); < 1.0 means arbitrage
    bankroll: float
    stakes: tuple[float, ...]
    payout: float
    profit: float
    profit_pct: float
    combined_multiplier: float  # 1 / margin

    @property
    def event_name(self) -> str:
        return f"{self.home} vs {self.away}"
