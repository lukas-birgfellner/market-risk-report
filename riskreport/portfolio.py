"""Positions and their daily profit and loss in euro.

Bonds are zero-coupon positions held at constant maturity and are fully revalued with the
continuously compounded spot rate, so convexity is included. Currency positions are cash.
Interest earned over time (carry) is not part of the P&L.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .data import CURRENCIES, MATURITIES


@dataclass(frozen=True)
class Position:
    id: str
    value: float  # market value in euro, negative for a liability
    de: str
    en: str

    def __post_init__(self) -> None:
        if self.id not in MATURITIES and self.id not in CURRENCIES:
            raise ValueError(f"Unknown risk factor: {self.id}")

    @property
    def is_bond(self) -> bool:
        return self.id in MATURITIES


def load_config(path: str | Path) -> dict:
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    config["positions"] = [Position(**p) for p in config["positions"]]
    ids = [p.id for p in config["positions"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Each risk factor may appear only once in the portfolio")
    return config


def nav(positions: list[Position]) -> float:
    return sum(p.value for p in positions)


def unit_returns(data: pd.DataFrame, horizon: int = 1) -> pd.DataFrame:
    """Change in value of one euro invested in each risk factor over ``horizon`` days."""
    out = pd.DataFrame(index=data.index[horizon:])
    for name, years in MATURITIES.items():
        shift = data[name].diff(horizon).iloc[horizon:]
        out[name] = np.exp(-years * shift / 100) - 1
    for name in CURRENCIES:
        out[name] = (data[name].shift(horizon) / data[name]).iloc[horizon:] - 1
    return out


def pnl_by_position(data: pd.DataFrame, positions: list[Position], horizon: int = 1) -> pd.DataFrame:
    """P&L of today's portfolio under every historical ``horizon``-day move."""
    returns = unit_returns(data, horizon)
    return pd.DataFrame({p.id: p.value * returns[p.id] for p in positions})


def revalue(positions: list[Position], moves: dict[str, float]) -> dict[str, float]:
    """P&L per position for given moves.

    Yields: change in percentage points. Currencies: change of the currency against the euro
    as a fraction, for example -0.10 for a currency that loses 10 %.
    """
    result = {}
    for p in positions:
        move = moves.get(p.id, 0.0)
        change = np.exp(-MATURITIES[p.id] * move / 100) - 1 if p.is_bond else move
        result[p.id] = float(p.value * change)
    return result


def dv01(positions: list[Position]) -> float:
    """Loss in euro if all yields rise by one basis point."""
    return -sum(revalue([p], {p.id: 0.01})[p.id] for p in positions if p.is_bond)
