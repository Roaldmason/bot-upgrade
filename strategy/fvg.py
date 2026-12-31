"""Fair Value Gaps (FVG) — 3-candle inefficiencies price tends to revisit.

Bullish FVG: candle i's low is above candle (i-2)'s high — the gap between
them was skipped by the fast move. Bearish FVG is the mirror. A gap is
"filled" once price closes through it.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class FVG:
    top: float
    bottom: float
    direction: str  # "bullish" | "bearish"
    index: int      # middle candle of the 3-candle pattern
    filled: bool = False


def detect_fvgs(df: pd.DataFrame) -> list[FVG]:
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    closes = df["close"].to_numpy()
    fvgs: list[FVG] = []

    for i in range(2, len(df)):
        if lows[i] > highs[i - 2]:
            fvgs.append(FVG(float(lows[i]), float(highs[i - 2]), "bullish", i - 1))
        elif highs[i] < lows[i - 2]:
            fvgs.append(FVG(float(lows[i - 2]), float(highs[i]), "bearish", i - 1))

    for f in fvgs:
        for k in range(f.index + 1, len(df)):
            if f.direction == "bullish" and closes[k] < f.bottom:
                f.filled = True
                break
            if f.direction == "bearish" and closes[k] > f.top:
                f.filled = True
                break

    return fvgs
