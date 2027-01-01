from __future__ import annotations

import logging
import time
from dataclasses import replace

from .arbitrage import find_opportunities
from .bookmakers import resolve_enabled, unknown_enabled
from .config import Settings
from .formatter import format_opportunity
from .notifier import ConsoleNotifier, TelegramNotifier
from .providers import build_providers
from .state import DedupStore, opportunity_key

log = logging.getLogger("arbitrage_bot")


def enabled_set(settings: Settings) -> set[str]:
    resolved = resolve_enabled(settings.enabled_bookmakers)
    missing = unknown_enabled(list(settings.enabled_bookmakers))
    for name in missing:
        log.warning("ENABLED_BOOKMAKERS contains unrecognised bookmaker: %s", name)
    return {n.lower() for n in resolved}


def scan_once(settings: Settings, notifier=None, dry_run: bool = False):
    providers = build_providers(settings)
    quotes = []
    for provider in providers:
        try:
            provider_quotes = provider.fetch_quotes()
            quotes.extend(provider_quotes)
            log.info("%s returned %d quotes", provider.name, len(provider_quotes))
        except Exception as exc:
            log.warning("provider %s failed: %s", provider.name, exc)

    wanted = enabled_set(settings)
    if wanted:
        quotes = [q for q in quotes if q.bookmaker.lower() in wanted]
    log.info("evaluating %d quotes from %d enabled bookmakers", len(quotes), len(wanted))

    opportunities = find_opportunities(quotes, bankroll=settings.bankroll_ghs, min_profit_pct=settings.min_profit_pct)
    opportunities = opportunities[: settings.max_alerts_per_run]

    store = DedupStore(settings.state_file, settings.dedup_ttl_seconds)
    active_notifier = notifier or _notifier(settings)
    sent = []
    for opp in opportunities:
        key = opportunity_key(opp)
        if store.seen_recently(key):
            log.info("skipping duplicate opportunity %s", key)
            continue
        message = format_opportunity(opp)
        if dry_run:
            ConsoleNotifier().send(message)
        else:
            active_notifier.send(message)
        store.mark(key)
        sent.append(opp)
    return opportunities, sent


def run_forever(settings: Settings, dry_run: bool = False) -> None:
    notifier = _notifier(settings) if not dry_run else ConsoleNotifier()
    log.info("starting arbitrage scanner source=%s bookmakers=%d bankroll=GH₵%.2f min_profit=%.2f%% every %ds",
             settings.odds_source, len(settings.enabled_bookmakers), settings.bankroll_ghs, settings.min_profit_pct, settings.poll_seconds)
    while True:
        started = time.time()
        try:
            scan_once(settings, notifier=notifier, dry_run=dry_run)
        except Exception:
            log.exception("scan cycle failed")
        elapsed = time.time() - started
        time.sleep(max(1, settings.poll_seconds - int(elapsed)))


def _notifier(settings: Settings):
    if settings.telegram_configured:
        return TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id, settings.telegram_parse_mode, settings.request_timeout)
    log.warning("TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID not set; logging alerts to console instead")
    return ConsoleNotifier()


def with_overrides(settings: Settings, **kwargs) -> Settings:
    clean = {k: v for k, v in kwargs.items() if v is not None}
    return replace(settings, **clean)
