"""Unit tests for the SMC strategy engine.

The full-scenario tests use a hand-crafted 30-candle bullish setup:
downtrend -> SSL sweep -> base -> CISD + displacement + MSS -> retrace into
the order block / demand zone in discount, with an unswept BSL pool above.
The bearish test mirrors the same data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from strategy import (analyze, atr, build_pools, detect_cisd, detect_fvgs,
                      detect_order_blocks, detect_structure_breaks, detect_sweeps,
                      detect_zones, find_swings)

PARAMS = {"swing_left": 2, "swing_right": 2}


def make_df(candles: list[tuple[float, float, float, float]]) -> pd.DataFrame:
    return pd.DataFrame(candles, columns=["open", "high", "low", "close"])


# --------------------------------------------------------------------- swings
def test_find_swings():
    df = make_df([
        (1.00, 1.01, 0.99, 1.005),
        (1.005, 1.02, 1.00, 1.015),   # swing high 1.02
        (1.015, 1.015, 1.005, 1.008),
        (1.008, 1.01, 1.00, 1.002),
        (1.002, 1.005, 0.99, 1.00),   # swing low 0.99
        (1.00, 1.005, 0.995, 1.002),
    ])
    swings = find_swings(df, left=1, right=1)
    highs = [s for s in swings if s.kind == "high"]
    lows = [s for s in swings if s.kind == "low"]
    assert len(highs) == 1 and highs[0].price == pytest.approx(1.02) and highs[0].index == 1
    assert len(lows) == 1 and lows[0].price == pytest.approx(0.99) and lows[0].index == 4


# ----------------------------------------------------------------- liquidity
def test_liquidity_sweep():
    df = make_df([
        (1.00, 1.01, 0.995, 1.005),
        (1.005, 1.01, 1.00, 1.008),
        (1.008, 1.01, 0.99, 1.002),    # swing low 0.99 -> SSL pool
        (1.002, 1.005, 0.995, 1.003),
        (1.003, 1.006, 0.985, 0.995),  # sweep: wick below 0.99, close back above
        (0.995, 1.00, 0.99, 0.998),
    ])
    swings = find_swings(df, left=1, right=1)
    pools = detect_sweeps(df, build_pools(swings, atr_value=0.01))
    ssl = [p for p in pools if p.kind == "SSL" and p.price == pytest.approx(0.99)]
    assert len(ssl) == 1
    assert ssl[0].swept is True
    assert ssl[0].sweep_index == 4
    assert ssl[0].sweep_extreme == pytest.approx(0.985)


# ----------------------------------------------------------------------- CISD
def test_cisd_bullish():
    df = make_df([
        (1.010, 1.012, 1.000, 1.002),
        (1.002, 1.004, 0.992, 0.994),
        (0.994, 0.996, 0.990, 0.991),
        (0.991, 0.995, 0.989, 0.993),   # lowest low of last 5
        (0.993, 1.010, 0.992, 1.008),  # closes above previous two highs
    ])
    events = detect_cisd(df)
    bullish = [e for e in events if e.direction == "bullish"]
    assert len(bullish) == 1 and bullish[0].index == 4


# -------------------------------------------------------------- order blocks
def test_order_block_bullish():
    df = make_df([
        (1.000, 1.002, 0.998, 1.001),
        (1.001, 1.003, 0.999, 1.002),
        (1.002, 1.004, 1.000, 1.003),
        (1.003, 1.004, 0.999, 1.000),   # bearish candle -> OB candidate
        (1.000, 1.010, 0.999, 1.009),  # displacement up, closes above 1.004
        (1.009, 1.011, 1.007, 1.010),
    ])
    obs = detect_order_blocks(df, atr(df, period=3))
    bullish = [o for o in obs if o.direction == "bullish"]
    assert len(bullish) == 1
    assert bullish[0].index == 3
    assert bullish[0].bottom == pytest.approx(0.999)
    assert bullish[0].top == pytest.approx(1.004)
    assert bullish[0].mitigated is False


# ----------------------------------------------------------------- structure
def test_structure_break_mss():
    df = make_df([
        (1.020, 1.022, 1.018, 1.021),
        (1.021, 1.023, 1.019, 1.020),
        (1.020, 1.021, 1.012, 1.013),   # swing low 1.012
        (1.013, 1.016, 1.013, 1.015),
        (1.015, 1.018, 1.013, 1.017),   # swing high 1.018
        (1.017, 1.017, 1.010, 1.011),
        (1.011, 1.012, 1.000, 1.001),   # swing low 1.000
        (1.001, 1.004, 1.001, 1.003),
        (1.003, 1.006, 1.001, 1.005),   # swing high 1.006
        (1.005, 1.005, 1.003, 1.004),
        (1.004, 1.005, 0.998, 0.999),   # swing low 0.998 (lower low)
        (0.999, 1.002, 0.999, 1.001),
        (1.001, 1.008, 1.000, 1.007),   # closes above 1.006 -> bullish MSS
    ])
    swings = find_swings(df, left=1, right=1)
    breaks = detect_structure_breaks(df, swings)
    bullish = [b for b in breaks if b.direction == "bullish"]
    assert len(bullish) == 1
    assert bullish[0].kind == "MSS"          # prior trend was down
    assert bullish[0].index == 12
    assert bullish[0].level == pytest.approx(1.006)


# ------------------------------------------------------------ demand/supply
def test_demand_zone():
    df = make_df([
        (1.000, 1.002, 0.998, 1.001),
        (1.001, 1.003, 0.999, 1.002),
        (1.002, 1.004, 1.000, 1.003),
        (1.003, 1.004, 1.001, 1.003),   # base 1
        (1.003, 1.004, 1.002, 1.003),   # base 2
        (1.003, 1.004, 1.001, 1.002),   # base 3 -> zone [1.001, 1.004]
        (1.002, 1.012, 1.001, 1.011),   # rally out of the base
        (1.011, 1.013, 1.009, 1.012),
    ])
    zones = detect_zones(df, atr(df, period=3))
    demand = [z for z in zones if z.kind == "demand"]
    assert len(demand) == 1
    assert demand[0].bottom == pytest.approx(1.001)
    assert demand[0].top == pytest.approx(1.004)


# ------------------------------------------------------------------------ FVG
def test_fvg_bullish():
    df = make_df([
        (1.000, 1.002, 0.998, 1.001),
        (1.001, 1.003, 0.999, 1.002),
        (1.002, 1.010, 1.005, 1.009),   # low 1.005 > high of candle 0 (1.002)
        (1.009, 1.011, 1.002, 1.010),   # low 1.002 not above candle 1 high (1.003)
    ])
    fvgs = detect_fvgs(df)
    bullish = [f for f in fvgs if f.direction == "bullish"]
    assert len(bullish) == 1
    assert bullish[0].bottom == pytest.approx(1.002)
    assert bullish[0].top == pytest.approx(1.005)
    assert bullish[0].filled is False


# ------------------------------------------------------- full confluence run
BULLISH_CANDLES = [
    (1.1000, 1.1002, 1.0992, 1.0994),
    (1.0994, 1.0995, 1.0984, 1.0986),
    (1.0986, 1.0987, 1.0976, 1.0978),
    (1.0978, 1.0997, 1.0977, 1.0995),   # bounce -> swing high
    (1.0995, 1.0996, 1.0982, 1.0984),
    (1.0984, 1.0985, 1.0972, 1.0974),
    (1.0974, 1.0975, 1.0962, 1.0964),
    (1.0964, 1.0981, 1.0963, 1.0979),   # bounce -> swing high
    (1.0979, 1.0980, 1.0966, 1.0968),
    (1.0968, 1.0969, 1.0956, 1.0958),
    (1.0958, 1.0959, 1.0946, 1.0948),
    (1.0948, 1.0965, 1.0947, 1.0963),   # bounce -> swing high
    (1.0963, 1.0964, 1.0950, 1.0952),
    (1.0944, 1.0945, 1.0940, 1.0942),
    (1.0942, 1.0943, 1.0930, 1.0932),
    (1.0932, 1.0949, 1.0931, 1.0947),   # bounce -> swing high 1.0949
    (1.0947, 1.0948, 1.0934, 1.0936),
    (1.0936, 1.0937, 1.0924, 1.0926),
    (1.0926, 1.0927, 1.0914, 1.0916),
    (1.0916, 1.0917, 1.0900, 1.0902),   # swing low 1.0900 -> SSL pool
    (1.0902, 1.0908, 1.0901, 1.0906),
    (1.0906, 1.0910, 1.0902, 1.0908),
    (1.0908, 1.0912, 1.0903, 1.0910),   # swing low confirmed
    (1.0910, 1.0912, 1.0906, 1.0911),   # base 1
    (1.0904, 1.0913, 1.0898, 1.0908),   # base 2 -> SWEEP of the SSL pool
    (1.0912, 1.0913, 1.0907, 1.0908),   # base 3 (red) -> bullish OB [1.0907, 1.0913]
    (1.0908, 1.0956, 1.0907, 1.0955),   # CISD + displacement + MSS above 1.0949
    (1.0955, 1.0962, 1.0948, 1.0960),   # continuation, leaves bullish FVG
    (1.0960, 1.0961, 1.0930, 1.0932),   # retrace
    (1.0932, 1.0934, 1.0912, 1.0913),   # retrace into OB / demand, price 1.0913
]


def invert(candles: list[tuple[float, float, float, float]], k: float = 2.2):
    """Mirror a candle list vertically (bullish scenario -> bearish scenario).

    Open maps to open and close to close so close-based conditions
    (sweeps, CISD, structure breaks) mirror exactly.
    """
    return [(k - o, k - l, k - h, k - c) for (o, h, l, c) in candles]


def test_full_bullish_confluence():
    result = analyze(make_df(BULLISH_CANDLES), "EURUSD", PARAMS)
    assert result.error is None
    assert result.direction == "long"
    assert result.all_passed is True
    assert result.score == 7 and result.total == 7
    assert result.signal is not None
    s = result.signal
    assert s.stop_loss < s.entry < s.take_profit
    assert s.risk_reward >= 2.0
    # Every required check must be individually confirmed.
    for check in result.checks[:7]:
        assert check.passed, f"check failed: {check.name} — {check.detail}"


def test_full_bearish_confluence():
    result = analyze(make_df(invert(BULLISH_CANDLES)), "EURUSD", PARAMS)
    assert result.error is None
    assert result.direction == "short"
    assert result.all_passed is True
    assert result.score == 7 and result.total == 7
    assert result.signal is not None
    s = result.signal
    assert s.take_profit < s.entry < s.stop_loss
    assert s.risk_reward >= 2.0
    for check in result.checks[:7]:
        assert check.passed, f"check failed: {check.name} — {check.detail}"


def test_no_signal_on_noise():
    rng = np.random.default_rng(42)
    closes = 1.1000 + np.cumsum(rng.normal(0, 0.001, 200))
    candles = []
    prev = 1.1000
    for c in closes:
        o = prev
        h = max(o, c) + abs(rng.normal(0, 0.0004))
        l = min(o, c) - abs(rng.normal(0, 0.0004))
        candles.append((o, h, l, c))
        prev = c
    result = analyze(make_df(candles), "EURUSD", PARAMS)
    assert result.all_passed is False
    assert result.signal is None
