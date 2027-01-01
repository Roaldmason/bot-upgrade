from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone

from ..bookmakers import BOOKMAKER_BY_NAME
from ..models import Quote
from .base import OddsProvider

# Built-in demo fixtures. These are realistic-shaped examples for testing the full
# pipeline and Telegram delivery; they are NOT live odds.
_DEMO_FIXTURES = [
    ("basketball_nba", "NBA", "Los Angeles Lakers", "Detroit Pistons", "h2h", None, {"SportyBet": ("Los Angeles Lakers", 2.18), "1xBet": ("Detroit Pistons", 2.14)}),
    ("soccer_epl", "Premier League", "Arsenal", "Chelsea", "1x2", None, {"bet365": ("Arsenal", 2.55), "Betway": ("Draw", 3.60), "SportyBet": ("Chelsea", 3.55)}),
    ("volleyball_intl", "FIVB Nations League", "Ghana Women", "Nigeria Women", "h2h", None, {"Stake": ("Ghana Women", 1.98), "Betano": ("Nigeria Women", 2.10)}),
    ("darts_pdc", "PDC World Championship", "Luke Littler", "Michael van Gerwen", "h2h", None, {"bet365": ("Luke Littler", 1.82), "Stake": ("Michael van Gerwen", 2.32)}),
    ("basketball_euroleague", "EuroLeague", "Real Madrid", "Olympiacos", "h2h", None, {"Betano": ("Real Madrid", 1.74), "22Bet": ("Olympiacos", 2.45)}),
    ("soccer_ghana", "Ghana Premier League", "Accra Lions", "Tema Steel", "1x2", None, {"Soccabet": ("Accra Lions", 2.60), "Betpawa": ("Draw", 3.40), "MSport": ("Tema Steel", 3.60)}),
    ("totals_demo", "NBA Totals", "Boston Celtics", "Milwaukee Bucks", "totals", 224.5, {"Betwinner": ("Over", 2.02), "SportyBet": ("Under", 2.02)}),
]


class DemoOddsProvider(OddsProvider):
    name = "demo"

    def __init__(self, enabled_bookmakers: tuple[str, ...] | list[str]):
        self.enabled = list(enabled_bookmakers)

    def fetch_quotes(self) -> list[Quote]:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        minute_bucket = int(now.timestamp() // 60)
        rng = random.Random(minute_bucket)
        quotes: list[Quote] = []
        starts = now + timedelta(minutes=12)

        # 1) Seeded fixture quotes designed to produce positive-edge examples.
        for sport, league, home, away, market, line, picks in _DEMO_FIXTURES:
            for bookmaker, (selection, base_odds) in picks.items():
                if bookmaker not in self.enabled:
                    continue
                jitter = 1.0 + rng.uniform(-0.004, 0.004)
                odds = round(max(1.01, base_odds * jitter), 2)
                quotes.append(self._quote(bookmaker, sport, league, home, away, starts, market, line, selection, odds))

        # 2) Fill realistic surrounding boards for every enabled bookmaker.
        for bookmaker in self.enabled:
            if bookmaker not in BOOKMAKER_BY_NAME:
                continue
            for sport, league, home, away, market, line, _ in _DEMO_FIXTURES:
                if market == "totals":
                    over = round(1.90 + rng.uniform(-0.08, 0.10), 2)
                    under = round(1.90 + rng.uniform(-0.08, 0.10), 2)
                    quotes.append(self._quote(bookmaker, sport, league, home, away, starts, market, line, "Over", over))
                    quotes.append(self._quote(bookmaker, sport, league, home, away, starts, market, line, "Under", under))
                elif market == "1x2":
                    quotes.extend([
                        self._quote(bookmaker, sport, league, home, away, starts, market, line, home, round(2.05 + rng.uniform(-0.25, 0.35), 2)),
                        self._quote(bookmaker, sport, league, home, away, starts, market, line, "Draw", round(3.20 + rng.uniform(-0.25, 0.45), 2)),
                        self._quote(bookmaker, sport, league, home, away, starts, market, line, away, round(3.10 + rng.uniform(-0.35, 0.55), 2)),
                    ])
                else:
                    quotes.extend([
                        self._quote(bookmaker, sport, league, home, away, starts, market, line, home, round(1.78 + rng.uniform(-0.22, 0.42), 2)),
                        self._quote(bookmaker, sport, league, home, away, starts, market, line, away, round(2.02 + rng.uniform(-0.28, 0.48), 2)),
                    ])
        # Deduplicate exact same bookmaker/fixture/selection, keep best odds.
        best: dict[tuple, Quote] = {}
        for q in quotes:
            key = (q.bookmaker.lower(), q.sport, q.market, q.line, q.selection.lower(), q.home.lower(), q.away.lower())
            current = best.get(key)
            if current is None or q.odds > current.odds:
                best[key] = q
        return list(best.values())

    @staticmethod
    def _quote(bookmaker, sport, league, home, away, starts_at, market, line, selection, odds) -> Quote:
        return Quote(
            bookmaker=bookmaker,
            sport=sport,
            league=league,
            home=home,
            away=away,
            starts_at=starts_at,
            market=market,
            line=line,
            selection=selection,
            odds=odds,
            url="",
            source="demo",
        )
