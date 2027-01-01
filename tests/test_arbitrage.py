from datetime import datetime, timezone

from arbitrage_bot.arbitrage import find_opportunities, outcome_label
from arbitrage_bot.models import Quote

NOW = datetime(2027, 1, 1, 20, 0, tzinfo=timezone.utc)


def q(book, sport, home, away, market, selection, odds, line=None):
    return Quote(bookmaker=book, sport=sport, league="Test League", home=home, away=away,
                 starts_at=NOW, market=market, line=line, selection=selection, odds=odds, source="test")


def test_two_way_arbitrage_detected_and_stakes_sum_bankroll():
    quotes = [
        q("SportyBet", "basketball_nba", "Los Angeles Lakers", "Detroit Pistons", "h2h", "Los Angeles Lakers", 2.18),
        q("1xBet", "basketball_nba", "Detroit Pistons", "Los Angeles Lakers", "h2h", "Detroit Pistons", 2.14),  # reversed fixture order
    ]
    opps = find_opportunities(quotes, bankroll=100.0, min_profit_pct=0.0)
    assert len(opps) == 1
    opp = opps[0]
    assert opp.profit > 0
    assert abs(sum(opp.stakes) - 100.0) < 0.02
    assert outcome_label(opp, opp.quotes[0].outcome).endswith("win")


def test_three_way_soccer_arbitrage_detected():
    quotes = [
        q("bet365", "soccer_epl", "Arsenal", "Chelsea", "1x2", "Arsenal", 2.55),
        q("Betway", "soccer_epl", "Arsenal", "Chelsea", "1x2", "Draw", 3.55),
        q("SportyBet", "soccer_epl", "Arsenal", "Chelsea", "1x2", "Chelsea", 3.30),
    ]
    opps = find_opportunities(quotes, bankroll=100.0, min_profit_pct=0.0)
    assert len(opps) == 1
    assert len(opps[0].quotes) == 3
    assert opps[0].profit_pct > 0


def test_totals_arbitrage_detected():
    quotes = [
        q("Betwinner", "basketball_nba", "Boston Celtics", "Milwaukee Bucks", "totals", "Over", 2.02, line=224.5),
        q("SportyBet", "basketball_nba", "Boston Celtics", "Milwaukee Bucks", "totals", "Under", 2.02, line=224.5),
    ]
    opps = find_opportunities(quotes, bankroll=100.0, min_profit_pct=0.0)
    assert len(opps) == 1
    assert opps[0].market == "totals"
    assert outcome_label(opps[0], "Over") == "Over 224.5"


def test_no_arbitrage_when_margin_above_one():
    quotes = [
        q("SportyBet", "basketball_nba", "Los Angeles Lakers", "Detroit Pistons", "h2h", "Los Angeles Lakers", 1.70),
        q("1xBet", "basketball_nba", "Detroit Pistons", "Los Angeles Lakers", "h2h", "Detroit Pistons", 1.80),
    ]
    assert find_opportunities(quotes, bankroll=100.0, min_profit_pct=0.0) == []
