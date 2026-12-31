# SMC Confluence Telegram Bot

A Telegram bot that combines **Liquidity Sweep + BOS/MSS + CISD + Order Block + Demand/Supply**
into one checklist, analyzes MT5 charts, and places trades with stop loss & take profit
**only when every step of the strategy is confirmed valid**.

## How it works

For each symbol/timeframe the bot runs a 7-step confluence checklist. **All 7 must pass**
before a trade can trigger — there is no partial execution.

| # | Check | What it confirms |
|---|-------|------------------|
| 1 | **Liquidity Sweep** | Price swept a buy-side/sell-side liquidity pool and recovered (stop hunt) |
| 2 | **Structure (BOS/MSS)** | Break of Structure / Market Structure Shift in the trade direction, after the sweep |
| 3 | **CISD** | Change in State of Delivery — delivery direction has flipped |
| 4 | **Order Block** | An active (unmitigated) order block sits at the current price |
| 5 | **Demand/Supply** | A demand/supply zone is aligned with the order block / price |
| 6 | **Premium/Discount** | Longs only in discount, shorts only in premium (dealing-range equilibrium) |
| 7 | **Risk / RR** | Reward:risk ≥ `MIN_RR` to the opposite liquidity pool |

Bonus: an unfilled **Fair Value Gap** near price is reported as extra confluence.

- **Entry:** current market price
- **Stop loss:** just beyond the order block (ATR buffer)
- **Take profit:** nearest unswept opposite liquidity pool (or `MIN_RR` fallback)
- **Volume:** sized automatically from `RISK_PERCENT` of your balance

When all checks pass, the bot shows the full checklist in Telegram and asks for
**one confirmation** (✅ Confirm Trade / ❌ Cancel) before placing the order.

## Setup (Windows required)

The `MetaTrader5` Python package only works on **Windows** with the MT5 terminal installed.

1. Install the MT5 terminal, log in, and enable **Algo Trading** (the "Algo Trading" button).
2. Clone this repo and install dependencies:
   ```bat
   pip install -r requirements.txt
   ```
3. Create your bot: message [@BotFather](https://t.me/BotFather) → `/newbot` → copy the token.
   Message [@userinfobot](https://t.me/userinfobot) to get your chat id.
4. Configure:
   ```bat
   copy .env.example .env
   ```
   Fill in `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `MT5_LOGIN`, `MT5_PASSWORD`, `MT5_SERVER`.
   > ⚠️ Use a **demo account** first. Only this chat id can control the bot.
5. Run:
   ```bat
   python main.py
   ```
6. Open Telegram, send `/start` to your bot.

## Commands

| Command | Description |
|---------|-------------|
| `/analyze SYMBOL` | Run the checklist and show every step (no trade) |
| `/trade SYMBOL` | Checklist → if all pass, confirm button → execute |
| `/status` | MT5 connection, balance/equity, open positions |
| `/positions` | List open positions with P/L |
| `/close SYMBOL` | Close all positions of a symbol |
| `/watch` | Auto-scan all symbols every `WATCH_INTERVAL_MIN` minutes |
| `/stopwatch` | Stop the auto-scan |
| `/settings` | Show current configuration |

## Configuration (`.env`)

| Variable | Default | Meaning |
|----------|---------|---------|
| `SYMBOLS` | `EURUSD,GBPUSD,XAUUSD` | Symbols to scan |
| `TIMEFRAME` | `M15` | Chart timeframe |
| `CANDLES` | `300` | Candles fetched per analysis |
| `RISK_PERCENT` | `1.0` | % of balance risked per trade |
| `MAX_POSITIONS` | `3` | Hard cap on open positions |
| `MIN_RR` | `2.0` | Minimum reward:risk to take a trade |
| `MAX_SPREAD_POINTS` | `50` | Skip trades when spread is wider |
| `AUTO_TRADE` | `false` | Place trades without asking (watch mode) |
| `REQUIRE_CONFIRM` | `true` | Require the one-tap confirm button |
| `WATCH_INTERVAL_MIN` | `5` | Auto-scan interval |
| `SYMBOL_SUFFIXES` | `m,.m,pro,.pro` | Broker symbol suffixes tried automatically |

Strategy tuning (`SWING_LEFT/RIGHT`, `SWEEP_LOOKBACK`, `CISD_LOOKBACK`,
`STRUCTURE_LOOKBACK`, `OB_TOLERANCE_ATR`, `OB_MAX_AGE`, `DISPLACEMENT_MULT`,
`DEALING_RANGE_LOOKBACK`, `ATR_PERIOD`) is also in `.env` — see `.env.example`.

## Project structure

```
config.py            environment-based configuration
main.py              entry point
mt5_connector.py     MT5 connection, candles, order placement, position management
analyzer.py          glues MT5 to the strategy engine, executes confirmed signals
telegram_bot.py      Telegram commands, checklist reports, confirm buttons, watch loop
strategy/
  swings.py          fractal swing highs/lows
  liquidity.py       BSL/SSL pools + sweep detection
  structure.py       BOS / MSS detection
  cisd.py            Change in State of Delivery
  order_blocks.py    order blocks (+ mitigation)
  demand_supply.py   demand/supply zones
  fvg.py             fair value gaps (bonus confluence)
  confluence.py      the 7-step checklist that gates every trade
tests/               pytest suite (synthetic candles, no MT5 needed)
```

## Tests

```bash
pip install pytest pandas numpy
pytest tests/ -v
```

## ⚠️ Risk disclaimer

This bot automates a discretionary price-action strategy. It is **not financial advice**.
Backtest and forward-test on a demo account before risking real money. Trading involves
substantial risk of loss; never risk more than you can afford to lose.
