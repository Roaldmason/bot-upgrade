from datetime import datetime, timezone

from arbitrage_bot.arbitrage import find_opportunities
from arbitrage_bot.models import Quote

NOW = datetime(2027, 1, 1, 20, 0, tzinfo=timezone.utc)


def test_same_bookmaker_two_way_is_not_cross_book_arbitrage():
    quotes = [
        Quote(bookmaker="SportyBet", sport="basketball_nba", league="NBA", home="Los Angeles Lakers", away="Detroit Pistons",
              starts_at=NOW, market="h2h", line=None, selection="Los Angeles Lakers", odds=2.10, source="test"),
        Quote(bookmaker="SportyBet", sport="basketball_nba", league="NBA", home="Detroit Pistons", away="Los Angeles Lakers",
              starts_at=NOW, market="h2h", line=None, selection="Detroit Pistons", odds=2.10, source="test"),
    ]
    assert find_opportunities(quotes, bankroll=100.0, min_profit_pct=0.0) == []
