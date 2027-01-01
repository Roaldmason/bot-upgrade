from __future__ import annotations

from .arbitrage import outcome_label
from .models import Opportunity
from .notifier import esc


def sport_title(sport: str) -> str:
    clean = sport.replace("_", " ").strip()
    return " ".join(part.capitalize() for part in clean.split()) or "Unknown Sport"


def format_opportunity(opp: Opportunity) -> str:
    market = _market_label(opp)
    lines = [
        f"🚨 <b>ARBITRAGE FOUND — {esc(sport_title(opp.sport).upper())}</b>",
        f"<b>{esc(opp.event_name)}</b> · {esc(opp.league or 'Unknown league')} · {esc(market)}",
        f"Starts: {opp.starts_at.strftime('%d %b %Y %H:%M')} WAT",
        "",
        "<b>Legs found:</b>",
    ]
    for quote, stake in zip(opp.quotes, opp.stakes):
        label = outcome_label(opp, quote.outcome)
        returns = stake * quote.odds
        url = f' <a href="{esc(quote.url)}">open</a>' if quote.url else ""
        lines.append(f"<b>{esc(quote.bookmaker)}</b>: {esc(label)} @ <b>{quote.odds:.2f}</b> — stake GH₵{stake:.2f} → returns ≈ GH₵{returns:.2f}{url}")
    lines += [
        "",
        f"<b>Arb maths</b>",
        f"Combined odds (1 / implied margin): <b>{opp.combined_multiplier:.4f}x</b>",
        f"Total implied probability: <b>{opp.margin * 100:.2f}%</b>",
        f"Bankroll: <b>GH₵{opp.bankroll:.2f}</b>",
        f"Guaranteed payout: <b>GH₵{opp.payout:.2f}</b>",
        f"<b>Profit: GH₵{opp.profit:.2f} ({opp.profit_pct:.2f}%)</b>",
        "<i>Assumes both legs accepted, odds stand, full payout, no commission/limits/voids. Stake before odds move.</i>",
    ]
    return "\n".join(lines)


def _market_label(opp: Opportunity) -> str:
    if opp.market == "h2h":
        return "Moneyline / Match winner"
    if opp.market == "1x2":
        return "1X2 / Full-time result"
    if opp.market == "totals":
        return f"Totals over/under {opp.line:g}" if opp.line is not None else "Totals"
    return opp.market
