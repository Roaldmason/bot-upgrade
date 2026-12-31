"""CISD — Change in State of Delivery.

Delivery = price moving from one level to another. A CISD confirms the
direction of delivery has flipped:

- Bullish CISD: a green candle closes above the highs of the previous two
  candles, right after price was delivering down (one of those candles made
  the lowest low of the last 5).
- Bearish CISD: mirror image.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class CISD:
    index: int
    direction: str  # "bullish" | "bearish"


def detect_cisd(df: pd.DataFrame, lookback: int = 2) -> list[CISD]:
    opens = df["open"].to_numpy()
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    closes = df["close"].to_numpy()
    events: list[CISD] = []

    for i in range(lookback, len(df)):
        # Bullish CISD
        if closes[i] > opens[i] and closes[i] > highs[i - 1] and closes[i] > highs[i - 2]:
            recent_low = lows[max(0, i - 5): i].min()
            if lows[i - 1] <= recent_low or lows[i - 2] <= recent_low:
                events.append(CISD(i, "bullish"))
        # Bearish CISD
        elif closes[i] < opens[i] and closes[i] < lows[i - 1] and closes[i] < lows[i - 2]:
            recent_high = highs[max(0, i - 5): i].max()
            if highs[i - 1] >= recent_high or highs[i - 2] >= recent_high:
                events.append(CISD(i, "bearish"))

    return events
