from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

_PUNCT = re.compile(r"[^a-z0-9 ]+")
_SPACES = re.compile(r"\s+")

# Lightweight alias map. Extend freely; anything unknown still falls back to fuzzy match.
_ALIASES = {
    "man utd": "manchester united", "man united": "manchester united", "mufc": "manchester united",
    "man city": "manchester city", "mcfc": "manchester city",
    "spurs": "tottenham hotspur", "tottenham": "tottenham hotspur",
    "lakers": "los angeles lakers", "la lakers": "los angeles lakers",
    "pistons": "detroit pistons", "detroit": "detroit pistons",
    "nuggets": "denver nuggets", "bucks": "milwaukee bucks", "warriors": "golden state warriors",
    "real madrid": "real madrid", "barca": "fc barcelona", "barcelona": "fc barcelona",
    "psg": "paris saint germain", "man of the match": "man of the match",
    "avfc": "aston villa", "cfc": "chelsea", "afc": "afc",
}


def normalize_text(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().replace("&", " and ")
    text = _PUNCT.sub(" ", text)
    text = _SPACES.sub(" ", text).strip()
    return _ALIASES.get(text, text)


def participant_key(value: str) -> str:
    """Canonical key for a team/player/selection participant."""
    return normalize_text(value)


def same_participant(a: str, b: str, threshold: float = 0.84) -> bool:
    a_key, b_key = participant_key(a), participant_key(b)
    if not a_key or not b_key:
        return False
    if a_key == b_key:
        return True
    if a_key in b_key or b_key in a_key:
        return min(len(a_key), len(b_key)) / max(len(a_key), len(b_key)) >= 0.6
    return SequenceMatcher(None, a_key, b_key).ratio() >= threshold


def fixture_key(home: str, away: str) -> tuple[str, str]:
    return tuple(sorted((participant_key(home), participant_key(away))))  # type: ignore[return-value]


def display_fixture(home: str, away: str) -> tuple[str, str]:
    # Stable, human-readable ordering: alphabetical by canonical key.
    a, b = fixture_key(home, away)
    # Keep original capitalization from the first matching side.
    def _pretty(raw: str) -> str:
        return " ".join(part.capitalize() for part in raw.split())
    return _pretty(a), _pretty(b)


def market_kind(market: str) -> str:
    m = normalize_text(market)
    if m in {"h2h", "moneyline", "match winner", "winner", "money line", "2 way"}:
        return "h2h"
    if m in {"1x2", "3 way", "fulltime result", "ft result", "match result", "1 x 2"}:
        return "1x2"
    if m in {"totals", "total", "over under", "ou", "goals over under", "points over under"}:
        return "totals"
    if "moneyline" in m:
        return "h2h"
    if "total" in m or "over under" in m:
        return "totals"
    return m
