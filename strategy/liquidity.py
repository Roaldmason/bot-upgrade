"""Liquidity pools (BSL / SSL) and liquidity sweep detection.

- Buy-side liquidity (BSL): swing highs — stops of shorts sit above them.
- Sell-side liquidity (SSL): swing lows — stops of longs sit below them.
- A sweep happens when price wicks through a pool and closes back inside it
  (the classic stop-hunt / liquidity grab before the real move).
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .swings import Swing


@dataclass
class LiquidityPool:
    price: float
    kind: str  # "BSL" | "SSL"
    index: int  # candle where the pool formed
    swept: bool = False
    sweep_index: int | None = None
    sweep_extreme: float | None = None


def build_pools(swings: list[Swing], atr_value: float, merge_atr_mult: float = 0.15) -> list[LiquidityPool]:
    """Turn swings into pools, merging equal highs/lows that sit within
    ``merge_atr_mult * ATR`` of each other into a single pool."""
    tol = atr_value * merge_atr_mult
    pools: list[LiquidityPool] = []
    for s in swings:
        kind = "BSL" if s.kind == "high" else "SSL"
        merged = False
        for p in pools:
            if p.kind == kind and abs(p.price - s.price) <= tol:
                # keep the most extreme price of the cluster
                p.price = max(p.price, s.price) if kind == "BSL" else min(p.price, s.price)
                p.index = s.index
                merged = True
                break
        if not merged:
            pools.append(LiquidityPool(s.price, kind, s.index))
    return pools


def detect_sweeps(df: pd.DataFrame, pools: list[LiquidityPool]) -> list[LiquidityPool]:
    """Mark pools that were swept: a later candle wicks beyond the level and
    closes back on the inside. Records the first sweep candle + extreme."""
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    closes = df["close"].to_numpy()
    for p in pools:
        for i in range(p.index + 1, len(df)):
            if p.kind == "SSL":
                if lows[i] < p.price and closes[i] > p.price:
                    p.swept = True
                    p.sweep_index = i
                    p.sweep_extreme = float(lows[i])
                    break
            else:  # BSL
                if highs[i] > p.price and closes[i] < p.price:
                    p.swept = True
                    p.sweep_index = i
                    p.sweep_extreme = float(highs[i])
                    break
    return pools
