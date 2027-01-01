from __future__ import annotations

from datetime import datetime, timezone

import requests

from ..bookmakers import DEFAULT_BOOKMAKERS
from ..models import Quote
from ..normalization import market_kind
from .base import OddsProvider


class AggregatorOddsProvider(OddsProvider):
    """ToS-friendly generic aggregator adapter.

    Expected JSON response (list):
    [{"bookmaker": "SportyBet", "sport": "basketball_nba", "league": "NBA",
      "home": "Los Angeles Lakers", "away": "Detroit Pistons",
      "starts_at": "2027-01-01T20:00:00Z", "market": "h2h", "line": null,
      "selection": "Los Angeles Lakers", "odds": 2.15, "url": "https://..."}]
    """

    name = "aggregator"

    def __init__(self, aggregator_url: str, api_key: str = "", timeout: int = 12):
        self.aggregator_url = aggregator_url
        self.api_key = api_key
        self.timeout = timeout

    def fetch_quotes(self) -> list[Quote]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        response = requests.get(self.aggregator_url, headers=headers, timeout=self.timeout)
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, dict):
            payload = payload.get("odds") or payload.get("quotes") or payload.get("data") or []
        quotes: list[Quote] = []
        for row in payload:
            try:
                odds = float(row["odds"])
                if odds <= 1.0:
                    continue
                bookmaker = str(row.get("bookmaker") or row.get("book") or "").strip()
                if not bookmaker:
                    continue
                starts = _parse_time(str(row.get("starts_at") or row.get("start_time") or ""))
                quotes.append(Quote(
                    bookmaker=_canonical_bookmaker(bookmaker),
                    sport=str(row.get("sport") or "unknown"),
                    league=str(row.get("league") or row.get("competition") or ""),
                    home=str(row["home"]),
                    away=str(row["away"]),
                    starts_at=starts,
                    market=market_kind(str(row.get("market") or "h2h")),
                    line=_parse_line(row.get("line")),
                    selection=normalize_selection(row.get("selection") or row.get("outcome") or "", row),
                    odds=odds,
                    url=str(row.get("url") or ""),
                    source="aggregator",
                ))
            except (KeyError, TypeError, ValueError):
                continue
        return quotes


def _parse_time(value: str) -> datetime:
    value = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        parsed = datetime.now(timezone.utc)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _parse_line(value):
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _canonical_bookmaker(name: str) -> str:
    lowered = name.strip().lower().replace(" ", "")
    for known in DEFAULT_BOOKMAKERS:
        if known.lower().replace(".", "").replace(" ", "") == lowered:
            return known
    return name.strip()


def normalize_selection(selection, row) -> str:
    raw = str(selection or "").strip()
    low = raw.lower()
    if low in {"draw", "tie", "x"}:
        return "Draw"
    if low in {"over", "o"}:
        return "Over"
    if low in {"under", "u"}:
        return "Under"
    # Some feeds send the home/away flag instead of participant name.
    if low in {"home", "1"}:
        return str(row.get("home") or raw)
    if low in {"away", "2"}:
        return str(row.get("away") or raw)
    return raw
