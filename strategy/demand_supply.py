"""Demand & Supply zones.

A demand zone is a tight base (consolidation) that price leaves with a
strong rally; a supply zone is a tight base that price leaves with a strong
drop. Fresher zones (tested fewer times) and zones left with bigger
displacement are stronger.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Zone:
    top: float
    bottom: float
    kind: str  # "demand" | "supply"
    index: int
    strength: float = 0.0   # rally/drop size in ATR multiples
    tested: int = 0         # how many times price returned into the zone


def detect_zones(
    df: pd.DataFrame,
    atr_values: pd.Series,
    base_len: int = 3,
    base_range_mult: float = 1.5,
    rally_mult: float = 1.5,
) -> list[Zone]:
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    closes = df["close"].to_numpy()
    atr_arr = np.asarray(atr_values, dtype=float)
    n = len(df)
    zones: list[Zone] = []

    for i in range(n - base_len - 1):
        atr_i = atr_arr[i]
        if np.isnan(atr_i) or atr_i <= 0:
            continue
        base_top = float(highs[i: i + base_len].max())
        base_bottom = float(lows[i: i + base_len].min())
        if base_top - base_bottom > atr_i * base_range_mult:
            continue  # not a tight base

        # Demand: strong rally out of the base.
        for j in range(i + base_len, min(i + base_len + 3, n)):
            if closes[j] > base_top + atr_i * rally_mult:
                zones.append(Zone(base_top, base_bottom, "demand", i,
                                  strength=float((closes[j] - base_top) / atr_i)))
                break
        # Supply: strong drop out of the base.
        for j in range(i + base_len, min(i + base_len + 3, n)):
            if closes[j] < base_bottom - atr_i * rally_mult:
                zones.append(Zone(base_top, base_bottom, "supply", i,
                                  strength=float((base_bottom - closes[j]) / atr_i)))
                break

    # Dedupe overlapping zones of the same kind (keep the stronger one).
    deduped: list[Zone] = []
    for z in sorted(zones, key=lambda z: -z.strength):
        if any(z.kind == d.kind and not (z.top < d.bottom or z.bottom > d.top) for d in deduped):
            continue
        deduped.append(z)

    # Count how many times price returned into each zone after it formed.
    for z in deduped:
        for k in range(z.index + base_len, n):
            if lows[k] <= z.top and highs[k] >= z.bottom:
                z.tested += 1

    return sorted(deduped, key=lambda z: z.index)
