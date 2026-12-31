"""Confluence engine — combines every strategy into ONE checklist.

A trade is only triggered when EVERY required step is confirmed valid:

    1. Liquidity sweep      price swept a pool, then recovered
    2. Structure (BOS/MSS)  break in the trade direction, after the sweep
    3. CISD                 change in state of delivery, after the sweep
    4. Order block          active OB at the current price
    5. Demand / Supply      zone aligned with the order block / price
    6. Premium / Discount   longs only in discount, shorts only in premium
    7. Risk / RR            reward:risk >= MIN_RR to the opposite pool

FVG is reported as a bonus confluence factor (not blocking).

Entry = current price. Stop loss = just beyond the order block.
Take profit = nearest unswept opposite liquidity pool (or MIN_RR fallback).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .indicators import atr
from .swings import find_swings
from .liquidity import build_pools, detect_sweeps
from .structure import detect_structure_breaks
from .cisd import detect_cisd
from .order_blocks import detect_order_blocks
from .demand_supply import detect_zones
from .fvg import detect_fvgs

DEFAULT_PARAMS = {
    "swing_left": 3,
    "swing_right": 3,
    "atr_period": 14,
    "sweep_lookback": 15,
    "cisd_lookback": 10,
    "structure_lookback": 10,
    "ob_tolerance_atr": 0.5,
    "ob_max_age": 30,
    "displacement_mult": 1.5,
    "dealing_range_lookback": 50,
    "min_rr": 2.0,
    "sl_buffer_atr": 0.25,
    "pool_merge_atr": 0.1,
}


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str


@dataclass
class TradeSignal:
    symbol: str
    direction: str  # "long" | "short"
    entry: float
    stop_loss: float
    take_profit: float
    risk_reward: float
    checks: list[CheckResult] = field(default_factory=list)
    score: int = 0
    total: int = 0
    all_passed: bool = False


@dataclass
class AnalysisResult:
    symbol: str
    price: float
    direction: str | None
    checks: list[CheckResult]
    signal: TradeSignal | None
    score: int
    total: int
    all_passed: bool
    error: str | None = None


def analyze(df: pd.DataFrame, symbol: str, params: dict | None = None) -> AnalysisResult:
    """Run the full confluence checklist for both directions and return the
    best result. A signal is only produced when all required checks pass."""
    p = {**DEFAULT_PARAMS, **(params or {})}
    df = df.reset_index(drop=True)
    price = float(df["close"].iloc[-1])

    atr_s = atr(df, p["atr_period"])
    atr_last = float(atr_s.iloc[-1])
    if np.isnan(atr_last) or atr_last <= 0:
        return AnalysisResult(symbol, price, None, [], None, 0, 0, False,
                              error="Not enough data to compute ATR")

    swings = find_swings(df, p["swing_left"], p["swing_right"])
    pools = detect_sweeps(df, build_pools(swings, atr_last, p["pool_merge_atr"]))
    breaks = detect_structure_breaks(df, swings)
    cisds = detect_cisd(df)
    obs = detect_order_blocks(df, atr_s, p["displacement_mult"])
    zones = detect_zones(df, atr_s)
    fvgs = detect_fvgs(df)

    dr_high = float(df["high"].tail(p["dealing_range_lookback"]).max())
    dr_low = float(df["low"].tail(p["dealing_range_lookback"]).min())
    equilibrium = (dr_high + dr_low) / 2.0

    ctx = {
        "symbol": symbol, "n": len(df), "price": price, "atr": atr_last,
        "pools": pools, "breaks": breaks, "cisds": cisds, "obs": obs,
        "zones": zones, "fvgs": fvgs, "equilibrium": equilibrium, "p": p,
    }

    long_eval = _evaluate("long", ctx)
    short_eval = _evaluate("short", ctx)

    if long_eval.all_passed:
        return long_eval
    if short_eval.all_passed:
        return short_eval
    # Neither fully passed — show the direction with the higher score.
    return long_eval if long_eval.score >= short_eval.score else short_eval


def _evaluate(direction: str, ctx: dict) -> AnalysisResult:
    p = ctx["p"]
    n = ctx["n"]
    price = ctx["price"]
    atr_v = ctx["atr"]
    last = n - 1
    tol = atr_v * p["ob_tolerance_atr"]
    checks: list[CheckResult] = []

    is_long = direction == "long"
    sweep_kind = "SSL" if is_long else "BSL"
    break_dir = "bullish" if is_long else "bearish"
    ob_dir = "bullish" if is_long else "bearish"
    zone_kind = "demand" if is_long else "supply"

    # ---- 1. Liquidity sweep -------------------------------------------------
    sweeps = [pl for pl in ctx["pools"]
              if pl.kind == sweep_kind and pl.swept and pl.sweep_index is not None
              and (last - pl.sweep_index) <= p["sweep_lookback"]]
    sweep = max(sweeps, key=lambda pl: pl.sweep_index) if sweeps else None
    if sweep:
        checks.append(CheckResult(
            "Liquidity Sweep", True,
            f"{sweep_kind} {sweep.price:.5f} swept {last - sweep.sweep_index} candles ago, price recovered"))
    else:
        checks.append(CheckResult(
            "Liquidity Sweep", False,
            f"No recent {sweep_kind} sweep within {p['sweep_lookback']} candles"))
    sweep_idx = sweep.sweep_index if sweep else -1

    # ---- 2. Structure break (BOS / MSS) -------------------------------------
    # (>= allows the sweep, CISD and MSS to happen on the same candle —
    # a liquidity grab that flips delivery in one move is a valid setup.)
    brks = [b for b in ctx["breaks"]
            if b.direction == break_dir and b.index >= sweep_idx
            and (last - b.index) <= p["structure_lookback"]]
    brk = max(brks, key=lambda b: b.index) if brks else None
    if brk:
        level_word = "above" if is_long else "below"
        checks.append(CheckResult(
            "Structure (BOS/MSS)", True,
            f"{break_dir.capitalize()} {brk.kind} {level_word} {brk.level:.5f}"))
    else:
        checks.append(CheckResult(
            "Structure (BOS/MSS)", False,
            f"No {break_dir} BOS/MSS after the sweep"))

    # ---- 3. CISD -------------------------------------------------------------
    cisd_events = [c for c in ctx["cisds"]
                   if c.direction == break_dir and c.index >= sweep_idx
                   and (last - c.index) <= p["cisd_lookback"]]
    cisd = max(cisd_events, key=lambda c: c.index) if cisd_events else None
    if cisd:
        checks.append(CheckResult(
            "CISD", True,
            f"{break_dir.capitalize()} CISD confirmed {last - cisd.index} candles ago"))
    else:
        checks.append(CheckResult(
            "CISD", False, "No CISD confirmation after the sweep"))

    # ---- 4. Order block -------------------------------------------------------
    ob_cands = [ob for ob in ctx["obs"]
                if ob.direction == ob_dir and not ob.mitigated
                and (last - ob.index) <= p["ob_max_age"]
                and (ob.bottom - tol) <= price <= (ob.top + tol)]
    # Prefer the most recent (freshest) active OB near price.
    ob = max(ob_cands, key=lambda o: o.index) if ob_cands else None
    if ob:
        checks.append(CheckResult(
            "Order Block", True,
            f"{ob_dir.capitalize()} OB {ob.bottom:.5f}–{ob.top:.5f} (active, price inside)"))
    else:
        checks.append(CheckResult(
            "Order Block", False,
            f"No active {ob_dir} OB at current price"))

    # ---- 5. Demand / Supply ---------------------------------------------------
    zone_cands = [z for z in ctx["zones"]
                  if z.kind == zone_kind
                  and not (z.top < price - tol or z.bottom > price + tol)]
    zone = max(zone_cands, key=lambda z: z.strength) if zone_cands else None
    if zone:
        checks.append(CheckResult(
            "Demand/Supply", True,
            f"{zone_kind.capitalize()} zone {zone.bottom:.5f}–{zone.top:.5f} aligned with price"))
    else:
        checks.append(CheckResult(
            "Demand/Supply", False,
            f"No {zone_kind} zone near price"))

    # ---- 6. Premium / Discount -------------------------------------------------
    eq = ctx["equilibrium"]
    in_discount = price < eq
    if is_long:
        ok = in_discount
        detail = (f"Price {price:.5f} in DISCOUNT (below equilibrium {eq:.5f})" if ok
                  else f"Price {price:.5f} in PREMIUM (above equilibrium {eq:.5f}) — longs not allowed")
    else:
        ok = not in_discount
        detail = (f"Price {price:.5f} in PREMIUM (above equilibrium {eq:.5f})" if ok
                  else f"Price {price:.5f} in DISCOUNT (below equilibrium {eq:.5f}) — shorts not allowed")
    checks.append(CheckResult("Premium/Discount", ok, detail))

    # ---- 7. Risk / RR -----------------------------------------------------------
    signal: TradeSignal | None = None
    if ob:
        if is_long:
            sl = ob.bottom - atr_v * p["sl_buffer_atr"]
            risk = price - sl
            targets = [pl.price for pl in ctx["pools"]
                       if pl.kind == "BSL" and not pl.swept and pl.price > price]
            tp = min(targets) if targets else price + risk * p["min_rr"]
        else:
            sl = ob.top + atr_v * p["sl_buffer_atr"]
            risk = sl - price
            targets = [pl.price for pl in ctx["pools"]
                       if pl.kind == "SSL" and not pl.swept and pl.price < price]
            tp = max(targets) if targets else price - risk * p["min_rr"]
        reward = abs(tp - price)
        rr = reward / risk if risk > 0 else 0.0
        ok = risk > 0 and rr >= p["min_rr"]
        checks.append(CheckResult(
            "Risk / RR", ok,
            f"SL {sl:.5f} | TP {tp:.5f} | RR {rr:.2f} (min {p['min_rr']:.1f})"))
        if ok:
            signal = TradeSignal(symbol=ctx["symbol"], direction=direction,
                                 entry=price, stop_loss=sl, take_profit=tp,
                                 risk_reward=rr)
    else:
        checks.append(CheckResult("Risk / RR", False, "No order block — cannot size risk"))

    # ---- Bonus: FVG --------------------------------------------------------------
    fvg_dir = "bullish" if is_long else "bearish"
    fvg_cands = [f for f in ctx["fvgs"] if f.direction == fvg_dir and not f.filled
                 and (last - f.index) <= 30]
    if fvg_cands:
        f = fvg_cands[-1]
        checks.append(CheckResult(
            "FVG (bonus)", True,
            f"Unfilled {fvg_dir} FVG {f.bottom:.5f}–{f.top:.5f}"))
    else:
        checks.append(CheckResult("FVG (bonus)", False, "No unfilled FVG nearby"))

    required = checks[:7]
    score = sum(1 for c in required if c.passed)
    all_passed = score == len(required)
    if signal is not None:
        signal.checks = checks
        signal.score = score
        signal.total = len(required)
        signal.all_passed = all_passed

    return AnalysisResult(symbol=ctx["symbol"], price=price, direction=direction,
                          checks=checks, signal=signal if all_passed else None,
                          score=score, total=len(required), all_passed=all_passed)
