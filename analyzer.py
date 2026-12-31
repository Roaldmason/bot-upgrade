"""Analyzer — glues the MT5 connector to the strategy engine and executes
trades only when the full confluence checklist has passed."""
from __future__ import annotations

import logging

from config import Config
from mt5_connector import MT5Connector
from strategy import TradeSignal, analyze as run_analysis
from strategy.confluence import AnalysisResult

log = logging.getLogger(__name__)


class Analyzer:
    def __init__(self, connector: MT5Connector, cfg: Config):
        self.connector = connector
        self.cfg = cfg
        self.params = cfg.strategy_params()

    def analyze(self, symbol: str) -> AnalysisResult:
        df = self.connector.get_candles(symbol, self.cfg.TIMEFRAME, self.cfg.CANDLES)
        if df is None or len(df) < 60:
            return AnalysisResult(symbol=symbol, price=0.0, direction=None, checks=[],
                                  signal=None, score=0, total=0, all_passed=False,
                                  error="Not enough candle data from MT5")
        return run_analysis(df, symbol, self.params)

    def execute(self, symbol: str, signal: TradeSignal) -> dict:
        """Place the trade for a fully-confirmed signal, with safety guards."""
        open_positions = self.connector.get_positions()
        if len(open_positions) >= self.cfg.MAX_POSITIONS:
            return {"success": False,
                    "message": f"Max positions reached ({self.cfg.MAX_POSITIONS})",
                    "ticket": None}

        sl_distance = abs(signal.entry - signal.stop_loss)
        volume = self.connector.calculate_volume(symbol, sl_distance, self.cfg.RISK_PERCENT)
        result = self.connector.place_order(
            symbol, signal.direction, volume,
            signal.stop_loss, signal.take_profit,
            comment=f"SMC-{signal.direction[:1].upper()}-RR{signal.risk_reward:.1f}",
        )
        log.info("Execute %s %s -> %s", symbol, signal.direction, result)
        return result
