"""Registry of bookmakers that Ghana users commonly bet with.

This is a monitoring universe, not an endorsement. Some brands are listed on the
Gaming Commission of Ghana register for some products/years only, some are
international and only serve Ghana under foreign licences, and availability can
change. Verify the current register and each site's GHS/Mobile-Money terms
before staking real money.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Bookmaker:
    name: str
    scope: str          # "ghana" or "international"
    note: str


BOOKMAKERS: tuple[Bookmaker, ...] = (
    Bookmaker("SportyBet", "ghana", "GCG-listed sports/casino in 2026; MTN/Telecel/AirtelTigo MoMo."),
    Bookmaker("Betway", "ghana", "GCG-listed sports/casino in 2026; MoMo + cards; NYSE-listed parent."),
    Bookmaker("Betika", "ghana", "GCG-listed online sports in 2026; strong football/aviator profile."),
    Bookmaker("1xBet", "ghana", "GCG register entries in 2026; unusually wide markets and low measured margins."),
    Bookmaker("Betwinner", "ghana", "GCG-listed sports/casino in 2026; MoMo and crypto; 1xBet-family platform."),
    Bookmaker("MSport", "ghana", "GCG-listed sports/casino in 2026; mobile-first MoMo."),
    Bookmaker("Soccabet", "ghana", "GCG-listed sports in 2026; Ghana-rooted retail/online brand."),
    Bookmaker("Betpawa", "ghana", "GCG-listed in 2026; very low stakes; multi-bet win bonus."),
    Bookmaker("22Bet", "ghana", "GCG sports licence in 2026; market-depth competitor."),
    Bookmaker("BC.Game", "ghana", "GCG-listed in 2026; crypto-first; sports+casino entries reported."),
    Bookmaker("Melbet", "ghana", "GCG sports listing in 2026; 1xBet-family platform."),
    Bookmaker("Betano", "international", "International brand; appears on GCG 2026 lists as sports/casino."),
    Bookmaker("Stake", "international", "International crypto sportsbook serving many markets incl. Ghana demand; very sharp live pricing."),
    Bookmaker("bet365", "international", "Major global sportsbook; Ghana access/licensing and MoMo availability must be verified in-app."),
    Bookmaker("Paripesa", "international", "International/curacao-roots brand visible in Ghana-facing review lists; verify GCG before staking."),
    Bookmaker("Bangbet", "ghana", "GCG-listed online sports/casino in 2026; less market-depth coverage."),
    Bookmaker("Premier Bet", "ghana", "GCG sports-listed in 2026; local retail presence."),
    Bookmaker("Odibets", "ghana", "GCG online sports-listed in 2026."),
    Bookmaker("Mybet.Africa", "ghana", "GCG online & land-based sports-listed in 2026."),
    Bookmaker("BetKing", "ghana", "GCG sports-listed in 2026 register."),
)

DEFAULT_BOOKMAKERS: tuple[str, ...] = tuple(b.name for b in BOOKMAKERS)
BOOKMAKER_BY_NAME = {b.name.lower(): b for b in BOOKMAKERS}


def resolve_enabled(names: list[str] | tuple[str, ...]) -> list[str]:
    wanted = {n.strip().lower() for n in names if n.strip()}
    return [b.name for b in BOOKMAKERS if b.name.lower() in wanted]


def unknown_enabled(names: list[str] | tuple[str, ...]) -> list[str]:
    known = set(DEFAULT_BOOKMAKERS)
    return [n for n in names if n not in known and n.lower() not in BOOKMAKER_BY_NAME]
