"""Does the VaR model hold? Statistical tests on the days on which the loss was larger."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import chi2


@dataclass(frozen=True)
class BacktestResult:
    days: int
    exceptions: int
    expected: float
    p_coverage: float  # Kupiec: is the number of exceptions right?
    p_independence: float  # Christoffersen: do exceptions come in clusters?
    excess: float  # average loss on exception days divided by the VaR of those days
    last_250: int
    zone: str  # Basel traffic light, defined for a 99 % VaR and 250 days

    @property
    def passed(self) -> bool:
        return self.p_coverage >= 0.05 and self.p_independence >= 0.05


def _xlogy(x: float, y: float) -> float:
    return 0.0 if x == 0 else x * np.log(y)


def kupiec(exceptions: int, days: int, alpha: float) -> float:
    """p-value of the proportion-of-failures test (Kupiec 1995)."""
    p, x, n = 1 - alpha, exceptions, days
    rate = x / n
    log_null = _xlogy(n - x, 1 - p) + _xlogy(x, p)
    log_seen = _xlogy(n - x, 1 - rate) + _xlogy(x, rate)
    return float(chi2.sf(max(-2 * (log_null - log_seen), 0.0), df=1))


def christoffersen(hits: np.ndarray) -> float:
    """p-value of the independence test (Christoffersen 1998).

    Compares the chance of an exception after a normal day with the chance after an exception.
    """
    hits = np.asarray(hits, dtype=int)
    before, after = hits[:-1], hits[1:]
    n00 = int(((before == 0) & (after == 0)).sum())
    n01 = int(((before == 0) & (after == 1)).sum())
    n10 = int(((before == 1) & (after == 0)).sum())
    n11 = int(((before == 1) & (after == 1)).sum())
    if n01 + n11 == 0 or n10 + n11 == 0:
        return 1.0  # no exceptions: nothing that could cluster
    pooled = (n01 + n11) / (n00 + n01 + n10 + n11)
    calm, stressed = n01 / (n00 + n01), n11 / (n10 + n11)
    log_null = _xlogy(n00 + n10, 1 - pooled) + _xlogy(n01 + n11, pooled)
    log_seen = _xlogy(n00, 1 - calm) + _xlogy(n01, calm) + _xlogy(n10, 1 - stressed) + _xlogy(n11, stressed)
    return float(chi2.sf(max(-2 * (log_null - log_seen), 0.0), df=1))


def shortfall_test(pnl: np.ndarray, var: np.ndarray, es: np.ndarray, draws: int = 10_000) -> tuple[int, float, float]:
    """Is the Expected Shortfall large enough? Test on the exceptions, after McNeil and Frey (2000).

    On days with a loss above the VaR the loss should equal the Expected Shortfall on average.
    Returns the number of those days, the average of loss / Expected Shortfall and the one-sided
    bootstrap p-value. A small p-value means that the Expected Shortfall is too low.
    """
    pnl, var, es = (np.asarray(x, dtype=float) for x in (pnl, var, es))
    hits = pnl < -var
    excess = -pnl[hits] / es[hits] - 1
    n = len(excess)
    if n < 2:
        return n, float("nan"), float("nan")

    def statistic(x: np.ndarray) -> np.ndarray:
        with np.errstate(divide="ignore", invalid="ignore"):  # tiny samples can consist of one repeated value
            return x.mean(axis=-1) / (x.std(axis=-1, ddof=1) / np.sqrt(n))

    sample = np.random.default_rng(0).choice(excess - excess.mean(), size=(draws, n))
    p_value = (1 + int((statistic(sample) >= statistic(excess)).sum())) / (draws + 1)
    return n, float(1 + excess.mean()), p_value


def traffic_light(exceptions_250: int) -> str:
    """Basel zones for a 99 % one-day VaR over 250 days."""
    return "green" if exceptions_250 <= 4 else "yellow" if exceptions_250 <= 9 else "red"


def evaluate(pnl: np.ndarray, var: np.ndarray, alpha: float = 0.99) -> BacktestResult:
    pnl, var = np.asarray(pnl, dtype=float), np.asarray(var, dtype=float)
    if len(pnl) != len(var):
        raise ValueError("P&L and VaR must cover the same days")
    hits = pnl < -var
    count, last = int(hits.sum()), int(hits[-250:].sum())
    return BacktestResult(
        days=len(pnl),
        exceptions=count,
        expected=len(pnl) * (1 - alpha),
        p_coverage=kupiec(count, len(pnl), alpha),
        p_independence=christoffersen(hits),
        excess=float(np.mean(-pnl[hits] / var[hits])) if count else float("nan"),
        last_250=last,
        zone=traffic_light(last),
    )
