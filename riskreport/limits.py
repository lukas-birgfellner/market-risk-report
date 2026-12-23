"""Limits and their use. Amber from 80 %, red above 100 %."""

from __future__ import annotations

AMBER = 0.8


def status(usage: float) -> str:
    return "red" if usage > 1 + 1e-9 else "amber" if usage >= AMBER - 1e-9 else "green"


def evaluate(metrics: dict[str, float], limits: list[dict]) -> list[dict]:
    """Compare each metric with its limit. An unknown metric is an error, never a silent pass."""
    rows = []
    for limit in limits:
        if limit["metric"] not in metrics:
            raise KeyError(f"No metric for limit {limit['metric']!r}")
        if limit["limit"] <= 0:
            raise ValueError(f"Limit must be positive: {limit['metric']}")
        value = float(metrics[limit["metric"]])
        usage = max(value, 0.0) / limit["limit"]
        rows.append({**limit, "value": value, "usage": usage, "status": status(usage)})
    return rows
