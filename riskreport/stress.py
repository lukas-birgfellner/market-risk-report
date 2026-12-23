"""Stress tests: past crises, defined shocks and the question behind both, "what breaks us?"."""

from __future__ import annotations

import pandas as pd

from .data import CURRENCIES, MATURITIES
from .portfolio import Position, nav, pnl_by_position, revalue


def moves_between(data: pd.DataFrame, start: str, end: str) -> dict[str, float]:
    """Observed market moves between two published days, in the units of ``revalue``."""
    first, last = pd.Timestamp(start), pd.Timestamp(end)
    for day in (first, last):
        if day not in data.index:
            raise ValueError(f"No market data for {day:%Y-%m-%d}")
    a, b = data.loc[first], data.loc[last]
    moves = {m: float(b[m] - a[m]) for m in MATURITIES}
    moves.update({c: float(a[c] / b[c] - 1) for c in CURRENCIES})
    return moves


def run_scenarios(data: pd.DataFrame, positions: list[Position], scenarios: list[dict]) -> list[dict]:
    """Apply each scenario to today's portfolio as an immediate shock."""
    results = []
    for scenario in scenarios:
        moves = scenario["moves"] if "moves" in scenario else moves_between(data, scenario["start"], scenario["end"])
        by_position = revalue(positions, moves)
        results.append({
            "id": scenario["id"], "de": scenario["de"], "en": scenario["en"],
            "kind": "defined" if "moves" in scenario else "historical",
            "start": scenario.get("start"), "end": scenario.get("end"),
            "moves": moves, "by_position": by_position, "total": sum(by_position.values()),
        })
    return results


def worst_window(data: pd.DataFrame, positions: list[Position], horizon: int) -> dict:
    """The worst ``horizon``-day period since 2004 for today's portfolio. Found, not hand-picked."""
    pnl = pnl_by_position(data, positions, horizon)
    end = pnl.sum(axis=1).idxmin()
    start = data.index[data.index.get_loc(end) - horizon]
    by_position = {k: float(v) for k, v in pnl.loc[end].items()}
    return {"horizon": horizon, "start": f"{start:%Y-%m-%d}", "end": f"{end:%Y-%m-%d}",
            "by_position": by_position, "total": sum(by_position.values())}


def reverse_stress(positions: list[Position], loss_share: float) -> float | None:
    """Parallel rise in yields (basis points) that costs ``loss_share`` of the portfolio value.

    Returns None if even +1000 basis points do not cause that loss.
    """
    target = -loss_share * nav(positions)

    def pnl(bp: float) -> float:
        return sum(revalue(positions, {m: bp / 100 for m in MATURITIES}).values())

    low, high = 0.0, 1000.0
    if pnl(high) > target:
        return None
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (middle, high) if pnl(middle) > target else (low, middle)
    return high
