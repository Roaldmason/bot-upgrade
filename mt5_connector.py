"""MetaTrader 5 connector — connection, candle data, order placement with
SL/TP, risk-based volume sizing, and position management.

NOTE: the ``MetaTrader5`` Python package only works on Windows with the MT5
terminal installed. The import is guarded so the strategy engine and tests
still run on other platforms; calling any MT5 method without the package
raises a clear error.
"""
from __future__ import annotations

import logging
import math

import pandas as pd

try:
    import MetaTrader5 as mt5
except ImportError:  # pragma: no cover - non-Windows / not installed
    mt5 = None

log = logging.getLogger(__name__)

MAGIC = 20240001  # magic number stamped on every order this bot places


def _timeframes() -> dict:
    if mt5 is None:
        return {}
    return {
        "M1": mt5.TIMEFRAME_M1, "M2": mt5.TIMEFRAME_M2, "M3": mt5.TIMEFRAME_M3,
        "M4": mt5.TIMEFRAME_M4, "M5": mt5.TIMEFRAME_M5, "M6": mt5.TIMEFRAME_M6,
        "M10": mt5.TIMEFRAME_M10, "M12": mt5.TIMEFRAME_M12, "M15": mt5.TIMEFRAME_M15,
        "M20": mt5.TIMEFRAME_M20, "M30": mt5.TIMEFRAME_M30,
        "H1": mt5.TIMEFRAME_H1, "H2": mt5.TIMEFRAME_H2, "H3": mt5.TIMEFRAME_H3,
        "H4": mt5.TIMEFRAME_H4, "H6": mt5.TIMEFRAME_H6, "H8": mt5.TIMEFRAME_H8,
        "H12": mt5.TIMEFRAME_H12, "D1": mt5.TIMEFRAME_D1, "W1": mt5.TIMEFRAME_W1,
        "MN1": mt5.TIMEFRAME_MN1,
    }


class MT5Connector:
    def __init__(self, login: int, password: str, server: str,
                 path: str = "", suffixes: list[str] | None = None,
                 max_spread_points: int = 50):
        self.login = login
        self.password = password
        self.server = server
        self.path = path
        self.suffixes = suffixes or []
        self.max_spread_points = max_spread_points
        self.connected = False
        self._symbol_map: dict[str, str] = {}

    # ------------------------------------------------------------------ lifecycle
    def connect(self) -> bool:
        if mt5 is None:
            raise RuntimeError(
                "The 'MetaTrader5' package is not installed. It only works on Windows "
                "with the MT5 terminal installed. Run: pip install MetaTrader5")
        ok = mt5.initialize(path=self.path or None)
        if not ok:
            log.error("mt5.initialize() failed: %s", mt5.last_error())
            return False
        if self.login:
            ok = mt5.login(self.login, self.password, self.server)
            if not ok:
                log.error("mt5.login() failed: %s", mt5.last_error())
                return False
        self.connected = True
        log.info("Connected to MT5 (%s)", self.server)
        return True

    def shutdown(self) -> None:
        if mt5 is not None and self.connected:
            mt5.shutdown()
            self.connected = False

    def _require(self) -> None:
        if mt5 is None or not self.connected:
            raise RuntimeError("MT5 is not connected")

    # ------------------------------------------------------------------ symbols & data
    def resolve_symbol(self, symbol: str) -> str:
        """Find the broker's actual symbol name (handles suffixes like 'm', '.pro')."""
        self._require()
        if symbol in self._symbol_map:
            return self._symbol_map[symbol]
        for candidate in [symbol] + [symbol + s for s in self.suffixes]:
            if mt5.symbol_info(candidate) is not None:
                mt5.symbol_select(candidate, True)
                self._symbol_map[symbol] = candidate
                return candidate
        raise ValueError(f"Symbol '{symbol}' not found on this broker (tried suffixes {self.suffixes})")

    def get_candles(self, symbol: str, timeframe: str, count: int) -> pd.DataFrame | None:
        self._require()
        sym = self.resolve_symbol(symbol)
        tf = _timeframes().get(timeframe.upper())
        if tf is None:
            raise ValueError(f"Unknown timeframe '{timeframe}'")
        rates = mt5.copy_rates_from_pos(sym, tf, 0, count)
        if rates is None or len(rates) == 0:
            log.warning("No candle data for %s %s", sym, timeframe)
            return None
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        return df[["time", "open", "high", "low", "close", "tick_volume"]]

    def get_symbol_info(self, symbol: str) -> dict:
        self._require()
        sym = self.resolve_symbol(symbol)
        info = mt5.symbol_info(sym)
        if info is None:
            raise ValueError(f"No symbol info for {sym}")
        return {
            "symbol": sym,
            "digits": info.digits,
            "point": info.point,
            "tick_size": info.trade_tick_size,
            "tick_value": info.trade_tick_value,
            "vol_min": info.volume_min,
            "vol_max": info.volume_max,
            "vol_step": info.volume_step,
        }

    def account_info(self) -> dict | None:
        self._require()
        acc = mt5.account_info()
        if acc is None:
            return None
        return {"login": acc.login, "balance": acc.balance, "equity": acc.equity,
                "margin_free": acc.margin_free, "currency": acc.currency}

    # ------------------------------------------------------------------ trading
    def calculate_volume(self, symbol: str, sl_distance: float, risk_percent: float) -> float:
        """Volume so that a stop-out at SL loses exactly ``risk_percent`` of balance."""
        info = self.get_symbol_info(symbol)
        acc = mt5.account_info()
        if acc is None or sl_distance <= 0 or info["tick_value"] <= 0 or info["tick_size"] <= 0:
            return info["vol_min"]
        risk_money = acc.balance * risk_percent / 100.0
        ticks = sl_distance / info["tick_size"]
        volume = risk_money / (ticks * info["tick_value"])
        step = info["vol_step"] or 0.01
        volume = math.floor(volume / step) * step
        volume = max(info["vol_min"], min(info["vol_max"], volume))
        return round(volume, 2)

    def place_order(self, symbol: str, direction: str, volume: float,
                    stop_loss: float, take_profit: float, comment: str = "") -> dict:
        """Place a market order with SL/TP attached. Returns a result dict."""
        self._require()
        sym = self.resolve_symbol(symbol)
        info = self.get_symbol_info(symbol)
        tick = mt5.symbol_info_tick(sym)
        if tick is None:
            return {"success": False, "message": "No tick data", "ticket": None}

        spread_points = (tick.ask - tick.bid) / info["point"] if info["point"] else 0
        if spread_points > self.max_spread_points:
            return {"success": False,
                    "message": f"Spread too wide ({spread_points:.0f} pts > {self.max_spread_points})",
                    "ticket": None}

        is_long = direction == "long"
        price = tick.ask if is_long else tick.bid
        digits = info["digits"]
        sl = round(stop_loss, digits)
        tp = round(take_profit, digits)

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": sym,
            "volume": volume,
            "type": mt5.ORDER_TYPE_BUY if is_long else mt5.ORDER_TYPE_SELL,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 20,
            "magic": MAGIC,
            "comment": comment[:31],
            "type_time": mt5.ORDER_TIME_GTC,
        }
        # Brokers differ in supported filling modes — try them in order.
        for filling in (mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_RETURN):
            request["type_filling"] = filling
            result = mt5.order_send(request)
            if result is not None and result.retcode in (mt5.TRADE_RETCODE_DONE, mt5.TRADE_RETCODE_PLACED):
                log.info("Order placed: %s %s %.2f @ %s (ticket %s)",
                         direction, sym, volume, price, result.order)
                return {"success": True, "message": result.message,
                        "ticket": result.order, "volume": volume,
                        "price": price, "sl": sl, "tp": tp}
        err = mt5.last_error()
        log.error("order_send failed: %s", err)
        return {"success": False, "message": f"order_send failed: {err}", "ticket": None}

    def get_positions(self, symbol: str | None = None) -> list[dict]:
        self._require()
        if symbol:
            positions = mt5.positions_get(symbol=self.resolve_symbol(symbol))
        else:
            positions = mt5.positions_get()
        if not positions:
            return []
        return [{
            "ticket": p.ticket, "symbol": p.symbol,
            "type": "buy" if p.type == mt5.POSITION_TYPE_BUY else "sell",
            "volume": p.volume, "open_price": p.price_open,
            "sl": p.sl, "tp": p.tp, "profit": p.profit,
        } for p in positions]

    def close_position(self, ticket: int) -> dict:
        self._require()
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            return {"success": False, "message": "Position not found"}
        p = positions[0]
        tick = mt5.symbol_info_tick(p.symbol)
        if tick is None:
            return {"success": False, "message": "No tick data"}
        is_buy = p.type == mt5.POSITION_TYPE_BUY
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": p.symbol,
            "volume": p.volume,
            "type": mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY,
            "position": ticket,
            "price": tick.bid if is_buy else tick.ask,
            "deviation": 20,
            "magic": MAGIC,
            "type_time": mt5.ORDER_TIME_GTC,
        }
        for filling in (mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_RETURN):
            request["type_filling"] = filling
            result = mt5.order_send(request)
            if result is not None and result.retcode in (mt5.TRADE_RETCODE_DONE, mt5.TRADE_RETCODE_PLACED):
                return {"success": True, "message": result.message, "ticket": ticket}
        return {"success": False, "message": f"close failed: {mt5.last_error()}"}
