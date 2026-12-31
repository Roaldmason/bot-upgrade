"""SMC / ICT strategy engine.

Pure-Python detectors that work on an OHLC DataFrame (no MT5 dependency),
so they can be unit-tested anywhere and reused by any data source.
"""
from .indicators import atr
from .swings import Swing, find_swings
from .liquidity import LiquidityPool, build_pools, detect_sweeps
from .structure import StructureBreak, detect_structure_breaks
from .cisd import CISD, detect_cisd
from .order_blocks import OrderBlock, detect_order_blocks
from .demand_supply import Zone, detect_zones
from .fvg import FVG, detect_fvgs
from .confluence import AnalysisResult, CheckResult, TradeSignal, analyze

__all__ = [
    "atr",
    "Swing", "find_swings",
    "LiquidityPool", "build_pools", "detect_sweeps",
    "StructureBreak", "detect_structure_breaks",
    "CISD", "detect_cisd",
    "OrderBlock", "detect_order_blocks",
    "Zone", "detect_zones",
    "FVG", "detect_fvgs",
    "AnalysisResult", "CheckResult", "TradeSignal", "analyze",
]
