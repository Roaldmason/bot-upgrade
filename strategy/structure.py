"""Market structure: Break of Structure (BOS) and Market Structure Shift (MSS).

A bullish break = a candle closes above the most recent swing high.
It is a BOS when the prior trend was already up, and an MSS when the prior
trend was down (i.e. the structure has shifted). Bearish is the mirror.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .swings import Swing


@dataclass
class StructureBreak:
    index: int
    direction: str  # "bullish" | "bearish"
    kind: str       # "BOS" | "MSS"
    level: float    # the swing level that was broken


def _prior_trend(ref_highs: list[Swing], ref_lows: list[Swing]) -> str:
    """Infer trend from the last two swing highs / lows."""
    if len(ref_highs) >= 2 and len(ref_lows) >= 2:
        highs_up = ref_highs[-1].price > ref_highs[-2].price
        lows_up = ref_lows[-1].price > ref_lows[-2].price
        if highs_up and lows_up:
            return "up"
        if not highs_up and not lows_up:
            return "down"
    return "unknown"


def detect_structure_breaks(df: pd.DataFrame, swings: list[Swing]) -> list[StructureBreak]:
    closes = df["close"].to_numpy()
    swing_highs = sorted([s for s in swings if s.kind == "high"], key=lambda s: s.index)
    swing_lows = sorted([s for s in swings if s.kind == "low"], key=lambda s: s.index)
    breaks: list[StructureBreak] = []

    for i in range(1, len(df)):
        ref_highs = [s for s in swing_highs if s.index < i]
        ref_lows = [s for s in swing_lows if s.index < i]
        if not ref_highs or not ref_lows:
            continue
        last_high = ref_highs[-1]
        last_low = ref_lows[-1]

        # Bullish break: close crosses above the last swing high.
        if closes[i - 1] <= last_high.price and closes[i] > last_high.price:
            prev_highs = [s for s in ref_highs if s.index < last_high.index]
            prev_lows = [s for s in ref_lows if s.index < last_low.index]
            trend = _prior_trend(prev_highs + [last_high], prev_lows + [last_low])
            kind = "MSS" if trend == "down" else "BOS"
            breaks.append(StructureBreak(i, "bullish", kind, last_high.price))
        # Bearish break: close crosses below the last swing low.
        elif closes[i - 1] >= last_low.price and closes[i] < last_low.price:
            prev_highs = [s for s in ref_highs if s.index < last_high.index]
            prev_lows = [s for s in ref_lows if s.index < last_low.index]
            trend = _prior_trend(prev_highs + [last_high], prev_lows + [last_low])
            kind = "MSS" if trend == "up" else "BOS"
            breaks.append(StructureBreak(i, "bearish", kind, last_low.price))

    return breaks
