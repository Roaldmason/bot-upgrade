from __future__ import annotations

import argparse
import logging
import sys

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from .bookmakers import BOOKMAKERS
from .config import Settings
from .formatter import format_opportunity
from .scanner import run_forever, scan_once, with_overrides
from .notifier import TelegramNotifier, esc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Live sports arbitrage scanner with Telegram alerts")
    parser.add_argument("--verbose", action="store_true", help="debug logging")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list-bookmakers", help="show the monitored 20-bookmaker universe")
    p_list.set_defaults(func=cmd_list)

    p_scan = sub.add_parser("scan-once", help="run one scan and send alerts")
    p_scan.add_argument("--dry-run", action="store_true", help="print alerts instead of sending them")
    p_scan.add_argument("--bankroll", type=float, default=None, help="bankroll in GHS, default BANKROLL_GHS=100")
    p_scan.add_argument("--source", choices=["demo", "aggregator", "odds_api"], default=None, help="override ODDS_SOURCE")
    p_scan.set_defaults(func=cmd_scan_once)

    p_run = sub.add_parser("run", help="poll forever and alert on new opportunities")
    p_run.add_argument("--dry-run", action="store_true", help="print alerts instead of sending them")
    p_run.add_argument("--bankroll", type=float, default=None, help="bankroll in GHS, default BANKROLL_GHS=100")
    p_run.add_argument("--source", choices=["demo", "aggregator", "odds_api"], default=None, help="override ODDS_SOURCE")
    p_run.set_defaults(func=cmd_run)

    p_test = sub.add_parser("test-message", help="send a test Telegram message using demo data")
    p_test.add_argument("--bankroll", type=float, default=100.0)
    p_test.set_defaults(func=cmd_test_message)

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return args.func(args)


def _settings_from_args(args) -> Settings:
    settings = Settings()
    return with_overrides(settings, bankroll_ghs=getattr(args, "bankroll", None), odds_source=getattr(args, "source", None))


def cmd_list(args) -> int:
    print("Monitored bookmaker universe (20):")
    for idx, book in enumerate(BOOKMAKERS, 1):
        print(f"{idx:>2}. {book.name:<12} [{book.scope}] — {book.note}")
    print("\nNote: monitoring list ≠ endorsement. Licences are annual; verify the GCG register and availability in GHS before staking.")
    return 0


def cmd_scan_once(args) -> int:
    settings = _settings_from_args(args)
    opportunities, sent = scan_once(settings, dry_run=args.dry_run)
    print(f"scan complete: {len(opportunities)} opportunity(ies) found, {len(sent)} alert(s) sent")
    return 0


def cmd_run(args) -> int:
    settings = _settings_from_args(args)
    run_forever(settings, dry_run=args.dry_run)
    return 0


def cmd_test_message(args) -> int:
    settings = with_overrides(Settings(), bankroll_ghs=args.bankroll, odds_source="demo")
    settings = with_overrides(settings, max_alerts_per_run=1)
    # Use scan-once dry-run path for message construction, but send to Telegram if configured.
    opportunities, _ = scan_once(settings, dry_run=True)
    if not opportunities:
        print("demo engine produced no opportunity; check configuration", file=sys.stderr)
        return 1
    from .notifier import ConsoleNotifier
    message = format_opportunity(opportunities[0])
    if settings.telegram_configured:
        TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id, settings.telegram_parse_mode, settings.request_timeout).send(
            "<b>Arbitrage bot test message</b>\n\n" + message
        )
        print("test message sent to Telegram")
    else:
        ConsoleNotifier().send("<b>Arbitrage bot test message</b>\n\n" + message)
        print("TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID not configured; printed to console")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
