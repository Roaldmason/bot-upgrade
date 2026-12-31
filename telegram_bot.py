"""Telegram bot — control the SMC confluence bot from your phone.

Commands:
    /analyze SYMBOL   run the checklist, show every step, no trade
    /trade SYMBOL     run the checklist; if ALL steps pass, ask for one-tap confirm
    /status           MT5 connection + account + open positions
    /positions        list open positions
    /close SYMBOL     close all positions of a symbol
    /watch            auto-scan symbols every WATCH_INTERVAL_MIN minutes
    /stopwatch        stop the auto-scan
    /settings         show current configuration

Safety: only the chat id in TELEGRAM_CHAT_ID may control the bot.
"""
from __future__ import annotations

import logging
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,
                          ContextTypes)

from config import Config
from strategy.confluence import AnalysisResult

log = logging.getLogger(__name__)

ALERT_COOLDOWN_SEC = 3600  # don't re-alert the same symbol+direction more than hourly


# ---------------------------------------------------------------------- helpers
def _authorized(update: Update, cfg: Config) -> bool:
    if not cfg.TELEGRAM_CHAT_ID:
        return True
    return str(update.effective_chat.id) == str(cfg.TELEGRAM_CHAT_ID)


async def _deny(update: Update) -> None:
    await update.message.reply_text("⛔ Not authorized. Set TELEGRAM_CHAT_ID in .env.")


def _confirm_keyboard(symbol: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Confirm Trade", callback_data=f"confirm:{symbol}")],
        [InlineKeyboardButton("❌ Cancel", callback_data=f"cancel:{symbol}")],
    ])


def format_analysis(result: AnalysisResult, timeframe: str) -> str:
    lines = [f"📊 <b>{result.symbol}</b> {timeframe} — price {result.price:.5f}"]
    if result.error:
        lines.append(f"⚠️ {result.error}")
        return "\n".join(lines)
    lines.append(f"Direction bias: <b>{result.direction.upper()}</b>")
    for c in result.checks:
        icon = "✅" if c.passed else "❌"
        lines.append(f"{icon} <b>{c.name}</b>: {c.detail}")
    lines.append(f"\nScore: {result.score}/{result.total} required checks passed")
    if result.signal:
        s = result.signal
        lines.append(f"🎯 Entry {s.entry:.5f} | SL {s.stop_loss:.5f} | TP {s.take_profit:.5f} | RR {s.risk_reward:.2f}")
        lines.append("🟢 <b>ALL CHECKS PASSED</b> — ready to trade")
    else:
        lines.append("⛔ Not all checks passed — no trade")
    return "\n".join(lines)


async def _run_trade_flow(update: Update, context: ContextTypes.DEFAULT_TYPE, symbol: str) -> None:
    """Shared flow for /trade and /watch alerts."""
    cfg: Config = context.bot_data["cfg"]
    analyzer = context.bot_data["analyzer"]
    result = analyzer.analyze(symbol)
    text = format_analysis(result, cfg.TIMEFRAME)

    if not result.all_passed or result.signal is None:
        await update.message.reply_text(text, parse_mode="HTML")
        return

    if cfg.REQUIRE_CONFIRM:
        key = f"{update.effective_chat.id}:{symbol}"
        context.bot_data["pending"][key] = result.signal
        await update.message.reply_text(
            text + "\n\n⚠️ One confirmation needed before this trade is placed:",
            parse_mode="HTML", reply_markup=_confirm_keyboard(symbol))
    else:
        exec_result = analyzer.execute(symbol, result.signal)
        await update.message.reply_text(
            text + "\n\n" + _exec_text(exec_result), parse_mode="HTML")


def _exec_text(res: dict) -> str:
    if res.get("success"):
        return (f"✅ <b>Order placed!</b> Ticket {res.get('ticket')} | "
                f"{res.get('volume')} lots @ {res.get('price')} | "
                f"SL {res.get('sl')} | TP {res.get('tp')}")
    return f"❌ Order failed: {res.get('message')}"


# ---------------------------------------------------------------------- commands
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await _deny(update)
        return
    await update.message.reply_text(
        "🤖 <b>SMC Confluence Bot</b>\n\n"
        "Combines Liquidity Sweep + BOS/MSS + CISD + Order Block + Demand/Supply "
        "into one checklist. A trade only fires when <b>every step passes</b>.\n\n"
        "<b>Commands</b>\n"
        "/analyze SYMBOL — checklist only\n"
        "/trade SYMBOL — checklist + confirm + execute\n"
        "/status — MT5 + account status\n"
        "/positions — open positions\n"
        "/close SYMBOL — close positions\n"
        "/watch — auto-scan every few minutes\n"
        "/stopwatch — stop auto-scan\n"
        "/settings — current config",
        parse_mode="HTML")


async def analyze_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await _deny(update)
        return
    symbol = (context.args[0] if context.args else cfg.SYMBOLS[0]).upper()
    result = context.bot_data["analyzer"].analyze(symbol)
    await update.message.reply_text(format_analysis(result, cfg.TIMEFRAME), parse_mode="HTML")


async def trade_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await _deny(update)
        return
    symbol = (context.args[0] if context.args else cfg.SYMBOLS[0]).upper()
    await _run_trade_flow(update, context, symbol)


async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await _deny(update)
        return
    connector = context.bot_data["connector"]
    if not connector.connected:
        await update.message.reply_text("❌ MT5 not connected.")
        return
    acc = connector.account_info()
    positions = connector.get_positions()
    text = ("🟢 <b>MT5 connected</b>\n"
            f"Account: {acc['login']} ({acc['currency']})\n"
            f"Balance: {acc['balance']:.2f} | Equity: {acc['equity']:.2f}\n"
            f"Open positions: {len(positions)}/{cfg.MAX_POSITIONS}")
    await update.message.reply_text(text, parse_mode="HTML")


async def positions_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await _deny(update)
        return
    positions = context.bot_data["connector"].get_positions()
    if not positions:
        await update.message.reply_text("No open positions.")
        return
    lines = ["📂 <b>Open positions</b>"]
    for p in positions:
        lines.append(f"• {p['symbol']} {p['type'].upper()} {p['volume']} @ {p['open_price']:.5f} "
                     f"| SL {p['sl']:.5f} TP {p['tp']:.5f} | P/L {p['profit']:+.2f}")
    await update.message.reply_text("\n".join(lines), parse_mode="HTML")


async def close_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await _deny(update)
        return
    if not context.args:
        await update.message.reply_text("Usage: /close SYMBOL")
        return
    symbol = context.args[0].upper()
    connector = context.bot_data["connector"]
    positions = connector.get_positions(symbol)
    if not positions:
        await update.message.reply_text(f"No open positions for {symbol}.")
        return
    results = [connector.close_position(p["ticket"]) for p in positions]
    ok = sum(1 for r in results if r.get("success"))
    await update.message.reply_text(f"Closed {ok}/{len(positions)} position(s) for {symbol}.")


async def watch_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await _deny(update)
        return
    if context.bot_data.get("watch_job"):
        await update.message.reply_text("👀 Auto-scan is already running.")
        return
    job = context.job_queue.run_repeating(
        watch_job, interval=cfg.WATCH_INTERVAL_MIN * 60, first=10)
    context.bot_data["watch_job"] = job
    await update.message.reply_text(
        f"👀 Auto-scan started — checking {', '.join(cfg.SYMBOLS)} every {cfg.WATCH_INTERVAL_MIN} min.")


async def stopwatch_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await _deny(update)
        return
    job = context.bot_data.pop("watch_job", None)
    if job:
        job.schedule_removal()
        await update.message.reply_text("⏹ Auto-scan stopped.")
    else:
        await update.message.reply_text("Auto-scan wasn't running.")


async def settings_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await _deny(update)
        return
    await update.message.reply_text(
        "⚙️ <b>Settings</b>\n"
        f"Symbols: {', '.join(cfg.SYMBOLS)}\n"
        f"Timeframe: {cfg.TIMEFRAME} | Candles: {cfg.CANDLES}\n"
        f"Risk per trade: {cfg.RISK_PERCENT}%\n"
        f"Min RR: {cfg.MIN_RR} | Max positions: {cfg.MAX_POSITIONS}\n"
        f"Auto trade: {cfg.AUTO_TRADE} | Require confirm: {cfg.REQUIRE_CONFIRM}\n"
        f"Watch interval: {cfg.WATCH_INTERVAL_MIN} min",
        parse_mode="HTML")


# ---------------------------------------------------------------------- callbacks
async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    cfg: Config = context.bot_data["cfg"]
    if not _authorized(update, cfg):
        await query.edit_message_text("⛔ Not authorized.")
        return
    action, symbol = query.data.split(":", 1)
    key = f"{update.effective_chat.id}:{symbol}"
    pending = context.bot_data["pending"]

    if action == "cancel":
        pending.pop(key, None)
        await query.edit_message_text("❌ Trade cancelled.")
        return

    signal = pending.pop(key, None)
    if signal is None:
        await query.edit_message_text("⚠️ Signal expired or already used. Run /trade again.")
        return

    await query.edit_message_text("⏳ Placing order...")
    res = context.bot_data["analyzer"].execute(symbol, signal)
    await query.edit_message_text(_exec_text(res), parse_mode="HTML")


# ---------------------------------------------------------------------- watch job
async def watch_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg: Config = context.bot_data["cfg"]
    analyzer = context.bot_data["analyzer"]
    cooldown: dict = context.bot_data["alert_cooldown"]
    chat_id = cfg.TELEGRAM_CHAT_ID
    if not chat_id:
        log.warning("Watch job skipped: TELEGRAM_CHAT_ID not set")
        return

    for symbol in cfg.SYMBOLS:
        try:
            result = analyzer.analyze(symbol)
        except Exception as exc:  # keep the loop alive on any single-symbol failure
            log.warning("Watch analysis failed for %s: %s", symbol, exc)
            continue
        if not result.all_passed or result.signal is None:
            continue
        key = f"{symbol}:{result.direction}"
        now = time.time()
        if now - cooldown.get(key, 0) < ALERT_COOLDOWN_SEC:
            continue
        cooldown[key] = now
        text = format_analysis(result, cfg.TIMEFRAME)
        if cfg.AUTO_TRADE and not cfg.REQUIRE_CONFIRM:
            res = analyzer.execute(symbol, result.signal)
            await context.bot.send_message(chat_id, text + "\n\n" + _exec_text(res),
                                           parse_mode="HTML")
        else:
            context.bot_data["pending"][f"{chat_id}:{symbol}"] = result.signal
            await context.bot.send_message(
                chat_id, text + "\n\n⚠️ One confirmation needed before this trade is placed:",
                parse_mode="HTML", reply_markup=_confirm_keyboard(symbol))


# ---------------------------------------------------------------------- builder
def build_app(cfg: Config, analyzer, connector) -> Application:
    app = Application.builder().token(cfg.TELEGRAM_BOT_TOKEN).build()
    app.bot_data["cfg"] = cfg
    app.bot_data["analyzer"] = analyzer
    app.bot_data["connector"] = connector
    app.bot_data["pending"] = {}
    app.bot_data["alert_cooldown"] = {}
    app.bot_data["watch_job"] = None

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("analyze", analyze_cmd))
    app.add_handler(CommandHandler("trade", trade_cmd))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(CommandHandler("positions", positions_cmd))
    app.add_handler(CommandHandler("close", close_cmd))
    app.add_handler(CommandHandler("watch", watch_cmd))
    app.add_handler(CommandHandler("stopwatch", stopwatch_cmd))
    app.add_handler(CommandHandler("settings", settings_cmd))
    app.add_handler(CallbackQueryHandler(on_callback))
    return app
