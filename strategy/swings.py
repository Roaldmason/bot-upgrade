"""Fractal swing high / swing low detection — the raw material for
liquidity pools and market structure (BOS/MSS)."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class Swing:
    index: int
    price: float
    kind: str  # "high" | "low"


def find_swings(df: pd.DataFrame, left: int = 3, right: int = 3) -> list[Swing]:
    """A swing high is the highest high of its (left + right + 1) window and
    strictly greater than its immediate neighbours (same idea for lows)."""
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    n = len(df)
    swings: list[Swing] = []
    for i in range(left, n - right):
        window_h = highs[i - left: i + right + 1]
        if highs[i] == window_h.max() and highs[i] > highs[i - 1] and highs[i] > highs[i + 1]:
            swings.append(Swing(i, float(highs[i]), "high"))
        window_l = lows[i - left: i + right + 1]
        if lows[i] == window_l.min() and lows[i] < lows[i - 1] and lows[i] < lows[i + 1]:
            swings.append(Swing(i, float(lows[i]), "low"))
    return swings
