from __future__ import annotations

from datetime import datetime, timezone

import requests

from ..models import Quote
from ..normalization import market_kind
from .base import OddsProvider


class TheOddsApiProvider(OddsProvider):
    """Optional adapter for The Odds API (the-odds-api.com).

    Note: its bookmaker keys are mostly international; Ghana-specific pricing is
    usually NOT represented. Use this as one odds source and keep the aggregator/
    demo provider for the Ghana book set. Does not scrape any site.
    """

    name = "odds_api"

    def __init__(self, api_key: str, regions: str, sports: list[str], timeout: int = 12):
        self.api_key = api_key
        self.regions = regions
        self.sports = sports
        self.timeout = timeout

    def fetch_quotes(self) -> list[Quote]:
        quotes: list[Quote] = []
        for sport in self.sports:
            try:
                quotes.extend(self._fetch_sport(sport))
            except Exception:
                # One dead sport feed must not kill the whole scan.
                continue
        return quotes

    def _fetch_sport(self, sport: str) -> list[Quote]:
        url = f"https://api.the-odds-api.com/v4/sports/{sport}/odds/"
        params = {
            "apiKey": self.api_key,
            "regions": self.regions,
            "markets": "h2h,totals",
            "oddsFormat": "decimal",
            "dateFormat": "iso",
        }
        response = requests.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        quotes: list[Quote] = []
        for event in response.json():
            commence = _parse_time(str(event.get("commence_time") or ""))
            home = str(event.get("home_team") or "")
            away = str(event.get("away_team") or "")
            for book in event.get("bookmakers", []):
                bookmaker = str(book.get("title") or book.get("key") or "").strip()
                for market in book.get("markets", []):
                    market_key = market_kind(str(market.get("key") or "h2h"))
                    line = None
                    outcomes = market.get("outcomes", [])
                    for outcome in outcomes:
                        name = str(outcome.get("name") or "")
                        price = outcome.get("price")
                        point = outcome.get("point")
                        try:
                            odds = float(price)
                        except (TypeError, ValueError):
                            continue
                        if market_key == "totals":
                            line = float(point) if point is not None else None
                            selection = name.title()  # Over / Under
                        else:
                            selection = name
                        if odds <= 1.0:
                            continue
                        quotes.append(Quote(
                            bookmaker=_display_book(bookmaker),
                            sport=sport,
                            league=str(event.get("sport_title") or sport),
                            home=home,
                            away=away,
                            starts_at=commence,
                            market=market_key,
                            line=line,
                            selection=selection,
                            odds=odds,
                            url=str(book.get("last_update") and event.get("sites") and "" or ""),
                            source="odds_api",
                        ))
        return quotes


def _parse_time(value: str) -> datetime:
    value = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        parsed = datetime.now(timezone.utc)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _display_book(name: str) -> str:
    table = {
        "stake": "Stake", "betfair_ex_uk": "Betfair Exchange", "bet365": "bet365",
        "unibet_eu": "Unibet", "pinnacle": "Pinnacle", "draftkings": "DraftKings",
    }
    return table.get(name.lower(), name)
