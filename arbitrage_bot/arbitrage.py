from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import product

from .models import OutcomeQuote, Opportunity, Quote
from .normalization import market_kind, participant_key

TIME_BUCKET_SECONDS = 15 * 60


@dataclass
class _Block:
    sport: str
    league: str
    participants: tuple[str, str]
    starts_at: datetime
    market: str
    line: float | None
    quotes: list[Quote]

    def key(self):
        return (self.sport, self.market, self.line, self.participants, int(self.starts_at.timestamp() // TIME_BUCKET_SECONDS))


def find_opportunities(quotes: list[Quote], bankroll: float = 100.0, min_profit_pct: float = 0.5) -> list[Opportunity]:
    blocks = _group_blocks(quotes)
    opportunities: list[Opportunity] = []
    for block in blocks.values():
        opp = _evaluate_block(block, bankroll=bankroll)
        if opp and opp.profit_pct >= min_profit_pct:
            opportunities.append(opp)
    opportunities.sort(key=lambda o: o.profit_pct, reverse=True)
    return opportunities


def _group_blocks(quotes: list[Quote]) -> dict[tuple, _Block]:
    blocks: dict[tuple, _Block] = {}
    for q in quotes:
        if q.odds <= 1.0:
            continue
        market = market_kind(q.market)
        if market not in {"h2h", "1x2", "totals"}:
            continue
        p1, p2 = sorted((participant_key(q.home), participant_key(q.away)))
        line = round(q.line, 2) if q.line is not None else None
        if market == "totals" and line is None:
            continue
        bucket = int(q.starts_at.astimezone(timezone.utc).timestamp() // TIME_BUCKET_SECONDS)
        key = (q.sport.lower(), market, line, (p1, p2), bucket)
        block = blocks.get(key)
        if block is None:
            blocks[key] = _Block(
                sport=q.sport,
                league=q.league,
                participants=(p1, p2),
                starts_at=q.starts_at.astimezone(timezone.utc),
                market=market,
                line=line,
                quotes=[q],
            )
        else:
            block.quotes.append(q)
            # Prefer a non-empty league display value.
            if not block.league and q.league:
                block.league = q.league
    return blocks


def _canonical_outcome(block: _Block, quote: Quote) -> str | None:
    selection = participant_key(quote.selection)
    if block.market == "totals":
        raw = selection or quote.selection.lower().strip()
        if raw.startswith("over") or raw == "o":
            return "Over"
        if raw.startswith("under") or raw == "u":
            return "Under"
        return None
    if selection in {"draw", "tie", "x"}:
        return "Draw"
    p1, p2 = block.participants
    s1, s2 = participant_key(quote.home), participant_key(quote.away)
    if selection == s1 or selection == s2:
        winner = selection
    else:
        # Some feeds send the selection as the underlying participant name with slightly
        # different punctuation; fuzzy containment handles it.
        if selection and (selection in s1 or s1 in selection):
            winner = s1
        elif selection and (selection in s2 or s2 in selection):
            winner = s2
        else:
            winner = None
    if winner in (p1, p2):
        return winner
    return None


def _expected_outcomes(block: _Block) -> list[str] | None:
    p1, p2 = block.participants
    if block.market == "totals":
        return ["Over", "Under"]
    if block.market == "1x2":
        return [p1, "Draw", p2]
    if block.market == "h2h":
        has_draw = any(participant_key(q.selection) in {"draw", "tie", "x"} for q in block.quotes)
        return [p1, "Draw", p2] if has_draw else [p1, p2]
    return None


def _pretty_name(normalized: str) -> str:
    return " ".join(part.capitalize() for part in normalized.split())


def _evaluate_block(block: _Block, bankroll: float) -> Opportunity | None:
    expected = _expected_outcomes(block)
    if not expected:
        return None
    candidates: dict[str, list[OutcomeQuote]] = {outcome: [] for outcome in expected}
    per_book: dict[tuple[str, str], OutcomeQuote] = {}
    for q in block.quotes:
        outcome = _canonical_outcome(block, q)
        if outcome is None or outcome not in expected:
            continue
        key = (outcome, q.bookmaker.lower())
        candidate = OutcomeQuote(outcome=outcome, bookmaker=q.bookmaker, odds=q.odds, url=q.url)
        current = per_book.get(key)
        if current is None or candidate.odds > current.odds:
            per_book[key] = candidate
    for (outcome, _), candidate in per_book.items():
        candidates[outcome].append(candidate)
    for outcome in expected:
        if not candidates[outcome]:
            return None
        candidates[outcome].sort(key=lambda c: c.odds, reverse=True)
        candidates[outcome] = candidates[outcome][:8]  # keep the top of each book; bound combinations

    best_combo: tuple[OutcomeQuote, ...] | None = None
    best_margin = float("inf")
    for combo in product(*(candidates[outcome] for outcome in expected)):
        books = {leg.bookmaker.lower() for leg in combo}
        if len(books) < 2:
            continue  # cross-bookmaker arbitrage requires at least two distinct accounts/books
        margin = sum(1.0 / leg.odds for leg in combo)
        if margin < best_margin:
            best_margin = margin
            best_combo = tuple(combo)
    if best_combo is None:
        return None

    margin = best_margin
    ordered_quotes = best_combo
    odds = [leg.odds for leg in ordered_quotes]
    inv = [1.0 / o for o in odds]
    if margin <= 0:
        return None
    payout = bankroll / margin
    stakes = tuple(round(bankroll * x / margin, 2) for x in inv)
    # Reconcile rounding so stakes sum exactly to bankroll.
    drift = round(bankroll - sum(stakes), 2)
    stakes = tuple(round(s + (drift if i == len(stakes) - 1 else 0.0), 2) for i, s in enumerate(stakes))
    profit = payout - bankroll
    profit_pct = (profit / bankroll) * 100.0 if bankroll else 0.0

    # Display names: canonical participants in human form; keep stable ordering.
    p1, p2 = block.participants
    home_disp = _pretty_name(p1)
    away_disp = _pretty_name(p2)
    return Opportunity(
        sport=block.sport,
        league=block.league,
        home=home_disp,
        away=away_disp,
        starts_at=block.starts_at,
        market=block.market,
        line=block.line,
        quotes=ordered_quotes,
        margin=margin,
        bankroll=bankroll,
        stakes=stakes,
        payout=round(payout, 2),
        profit=round(profit, 2),
        profit_pct=round(profit_pct, 3),
        combined_multiplier=round(1.0 / margin, 4),
    )


def outcome_label(opportunity: Opportunity, outcome: str) -> str:
    p1 = participant_key(opportunity.home)
    p2 = participant_key(opportunity.away)
    if outcome == "Draw":
        return "Draw"
    if outcome == "Over":
        return f"Over {_line_text(opportunity.line)}"
    if outcome == "Under":
        return f"Under {_line_text(opportunity.line)}"
    if outcome == p1:
        return f"{opportunity.home} win"
    if outcome == p2:
        return f"{opportunity.away} win"
    return _pretty_name(outcome)


def _line_text(line: float | None) -> str:
    if line is None:
        return ""
    return f"{line:g}"
