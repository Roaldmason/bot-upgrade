# arbitrage-bot

Python scanner that watches the bookmaker universe Ghana bettors use, detects **live cross-bookmaker arbitrage** (football, basketball, volleyball, darts, tennis — anything your odds feed provides), and pushes **Telegram alerts** with legs, odds, stake split for a GH₵ bankroll (default 100) and expected profit.

> Reality check: this tool does **not** magically scrape 20 bookmakers for free. Most bookmakers prohibit scraping, geo-block Ghana, move odds in-play, cap winning accounts, or expose only paid/partner APIs. To run it for real money you need a ToS-compliant odds feed (licensed aggregator/partner API) or manual/self-hosted quotes. The built-in `demo` source is deterministic fake data for testing the pipeline and Telegram delivery only.

## What it does

- Monitors a configurable 20-bookmaker universe: SportyBet, Betway, Betika, 1xBet, Betwinner, MSport, Soccabet, Betpawa, 22Bet, BC.Game, Melbet, Betano, Stake, bet365, Paripesa, Bangbet, Premier Bet, Odibets, Mybet.Africa, BetKing.
- Normalises teams/players/selections across messy feeds, groups by sport + fixture + market + line + time window.
- Detects 2-way moneylines, soccer 1X2, and over/under totals.
- Computes: summed implied probability, combined arb multiplier, GH₵ stake split (default GH₵100), guaranteed payout, profit.
- Deduplicates alerts with a TTL so your phone is not spammed every poll.
- Sends Telegram HTML messages or prints to console for dry runs.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID

python -m arbitrage_bot.main list-bookmakers
python -m arbitrage_bot.main scan-once --dry-run   # no Telegram, prints demo arbs
python -m arbitrage_bot.main run                   # polls forever per POLL_SECONDS
```

Create a bot with **@BotFather**, copy the token into `TELEGRAM_BOT_TOKEN`, message your bot once, then get your chat id (e.g. via `getUpdates`) into `TELEGRAM_CHAT_ID`.

## Production odds feeds

Two supported adapters (plus `demo` for tests):

1. **`ODDS_SOURCE=aggregator`** — recommended. Point `AGGREGATOR_URL` at any licensed/partner feed you may use. Expected JSON rows:
   ```json
   [{"bookmaker":"SportyBet","sport":"basketball_nba","league":"NBA","home":"Los Angeles Lakers","away":"Detroit Pistons","starts_at":"2027-01-01T20:00:00Z","market":"h2h","line":null,"selection":"Los Angeles Lakers","odds":2.18,"url":"https://..."}]
   ```
   Markets: `h2h`, `1x2`, `totals`.

2. **`ODDS_SOURCE=odds_api`** — optional The Odds API adapter for international books/lines. Set `ODDS_API_KEY`, `ODDS_API_REGIONS`, `ODDS_API_SPORTS`. Ghana-specific books are usually not present; use it to complement an aggregator.

Direct scraping of bookmaker sites is deliberately **not** built in: it is brittle and frequently breaches terms. If you own/operate under a bookmaker partner agreement, add a new provider in `arbitrage_bot/providers/` implementing `OddsProvider.fetch_quotes() -> list[Quote]`.

## Message format

Example alert (demo data):

```
🚨 ARBITRAGE FOUND — BASKETBALL NBA
Los Angeles Lakers vs Detroit Pistons · NBA · Moneyline / Match winner
Legs found:
SportyBet: Los Angeles Lakers win @ 2.18 — stake GH₵50.36 → returns ≈ GH₵109.79
1xBet: Detroit Pistons win @ 2.14 — stake GH₵49.64 → returns ≈ GH₵106.23
Arb maths: Combined odds 1.0796x · Total implied 92.62% · Guaranteed payout GH₵108.01 · Profit GH₵8.01 (8.01%)
```

Figures are rounded for display; the engine stakes are reconciled to sum to the bankroll.

## Legal / risk notes

- Ghana licences are annual; verify the current Gaming Commission of Ghana register before staking. Matching list names are not an endorsement.
- Arbitrage profit can vanish from odds movement, stake caps, palpable-error voids, commission, currency/withdrawal fees, account limits and settlement rules.
- The bot performs **no auto-betting** by design. It tells you what to bet, where, for how much. Clicking the bet is on you — and only if every leg is accepted at the displayed odds.
- Gambling can harm. Set deposit limits; never fund the bot with money you cannot lose.
