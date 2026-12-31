"""Order Blocks — the last opposing candle before a strong impulsive
(displacement) move that breaks structure. Price tends to return to these
zones to re-fill the institutional orders that started the move.

An order block is marked mitigated once a later candle closes through it.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class OrderBlock:
    top: float
    bottom: float
    direction: str  # "bullish" | "bearish"
    index: int
    mitigated: bool = False
    displacement_index: int | None = None


def detect_order_blocks(
    df: pd.DataFrame,
    atr_values: pd.Series,
    displacement_mult: float = 1.5,
    lookahead: int = 5,
) -> list[OrderBlock]:
    opens = df["open"].to_numpy()
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    closes = df["close"].to_numpy()
    atr_arr = np.asarray(atr_values, dtype=float)
    n = len(df)
    obs: list[OrderBlock] = []

    for i in range(n - 1):
        atr_i = atr_arr[i]
        if np.isnan(atr_i) or atr_i <= 0:
            continue

        # Bullish OB: bearish candle i, then a bullish displacement candle
        # (body > ATR * mult) that closes above candle i's high.
        if closes[i] < opens[i]:
            for j in range(i + 1, min(i + 1 + lookahead, n)):
                body = abs(closes[j] - opens[j])
                if closes[j] > opens[j] and body > atr_i * displacement_mult and closes[j] > highs[i]:
                    obs.append(OrderBlock(float(highs[i]), float(lows[i]), "bullish", i, displacement_index=j))
                    break
        # Bearish OB: mirror image.
        elif closes[i] > opens[i]:
            for j in range(i + 1, min(i + 1 + lookahead, n)):
                body = abs(closes[j] - opens[j])
                if closes[j] < opens[j] and body > atr_i * displacement_mult and closes[j] < lows[i]:
                    obs.append(OrderBlock(float(highs[i]), float(lows[i]), "bearish", i, displacement_index=j))
                    break

    # Mitigation: a later close through the zone invalidates it.
    for ob in obs:
        for k in range(ob.index + 1, n):
            if ob.direction == "bullish" and closes[k] < ob.bottom:
                ob.mitigated = True
                break
            if ob.direction == "bearish" and closes[k] > ob.top:
                ob.mitigated = True
                break

    return obs
