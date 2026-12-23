"""Value at Risk and Expected Shortfall. Losses are reported as positive numbers."""

from __future__ import annotations

import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.stats import norm

WINDOW = 500  # days of history behind each estimate
LAMBDA = 0.94  # RiskMetrics decay for daily data
SEED = 60  # days used to start the volatility estimate
MODELS = ("historical", "ewma", "filtered")


def tail_index(n: int, alpha: float) -> int:
    """Zero-based rank of the VaR scenario, counted from the worst P&L.

    With 500 scenarios and 99 % this is 5: exactly five scenarios are worse than the VaR.
    """
    return math.floor(round(n * (1 - alpha), 9))


def value_at_risk(pnl: np.ndarray, alpha: float = 0.99) -> float:
    pnl = np.asarray(pnl, dtype=float)
    k = tail_index(len(pnl), alpha)
    return float(-np.partition(pnl, k)[k])


def tail_weights(pnl: np.ndarray, alpha: float) -> np.ndarray:
    """Weight of each scenario in the Expected Shortfall. The weights add up to one."""
    pnl = np.asarray(pnl, dtype=float)
    mass = len(pnl) * (1 - alpha)
    k = tail_index(len(pnl), alpha)
    order = np.argsort(pnl, kind="stable")
    weights = np.zeros(len(pnl))
    weights[order[:k]] = 1 / mass
    if k < len(pnl):
        weights[order[k]] = max(mass - k, 0) / mass
    return weights


def expected_shortfall(pnl: np.ndarray, alpha: float = 0.975) -> float:
    """Average loss in the worst (1 - alpha) share of all scenarios."""
    return float(-(tail_weights(pnl, alpha) @ np.asarray(pnl, dtype=float)))


def ewma_volatility(pnl: np.ndarray, decay: float = LAMBDA, seed: int = SEED) -> np.ndarray:
    """Volatility forecast per day. Entry ``i`` uses data up to day ``i - 1``.

    The result has one entry more than the input: the last one is the forecast for tomorrow.
    The first ``seed`` days share the average of that period and must not be used for testing.
    """
    pnl = np.asarray(pnl, dtype=float)
    variance = np.empty(len(pnl) + 1)
    variance[0] = np.mean(pnl[:seed] ** 2)
    for i, x in enumerate(pnl):
        variance[i + 1] = decay * variance[i] + (1 - decay) * x * x
    return np.sqrt(variance)


def filtered_scenarios(pnl: np.ndarray, window: int = WINDOW) -> tuple[np.ndarray, np.ndarray]:
    """Filtered historical simulation: old P&L rescaled to today's volatility.

    Returns the rescaled P&L of the last ``window`` days and the factors that were applied.
    The same factor holds for every position on a day, so contributions still add up.
    """
    vol = ewma_volatility(pnl)
    factors = (vol[-1] / vol[:-1])[-window:]
    return np.asarray(pnl, dtype=float)[-window:] * factors, factors


def current_var(pnl: np.ndarray, model: str, alpha: float = 0.99, window: int = WINDOW) -> float:
    """VaR for the next day."""
    if model == "historical":
        return value_at_risk(np.asarray(pnl)[-window:], alpha)
    if model == "ewma":
        return float(norm.ppf(alpha) * ewma_volatility(pnl)[-1])
    if model == "filtered":
        return value_at_risk(filtered_scenarios(pnl, window)[0], alpha)
    raise ValueError(f"Unknown model: {model}")


def rolling_var(pnl: np.ndarray, model: str, alpha: float = 0.99, window: int = WINDOW) -> np.ndarray:
    """VaR forecast for each day from ``window`` on. Every forecast uses earlier days only."""
    pnl = np.asarray(pnl, dtype=float)
    if len(pnl) <= window:
        raise ValueError(f"Need more than {window} days, got {len(pnl)}")
    k = tail_index(window, alpha)
    if model == "historical":
        return -np.partition(sliding_window_view(pnl, window), k, axis=1)[:-1, k]
    vol = ewma_volatility(pnl)
    if model == "ewma":
        return norm.ppf(alpha) * vol[window:-1]
    if model == "filtered":
        scaled = pnl / vol[:-1]
        return -np.partition(sliding_window_view(scaled, window), k, axis=1)[:-1, k] * vol[window:-1]
    raise ValueError(f"Unknown model: {model}")


def rolling_es(pnl: np.ndarray, alpha: float = 0.975, window: int = WINDOW) -> np.ndarray:
    """Expected Shortfall forecast of the filtered model for each day from ``window`` on."""
    pnl = np.asarray(pnl, dtype=float)
    vol = ewma_volatility(pnl)
    k, mass = tail_index(window, alpha), window * (1 - alpha)
    worst = np.partition(sliding_window_view(pnl / vol[:-1], window)[:-1], k, axis=1)[:, : k + 1]
    return -(worst[:, :k].sum(axis=1) + (mass - k) * worst[:, k]) / mass * vol[window:-1]
