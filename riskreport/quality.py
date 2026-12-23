"""Data checks that run before any risk number is calculated.

``fail`` stops the report: the last good version stays online.
``warn`` lets it through but is shown on the report, because a person has to look at it.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from .data import CURRENCIES, FACTORS, MATURITIES
from .models import ewma_volatility

OK, WARN, FAIL = "ok", "warn", "fail"

FRESH_WARN_DAYS = 6  # longest normal gap: Christmas or Easter plus one day until publication
FRESH_FAIL_DAYS = 12
STALE_RUN = 5  # identical values in a row
JUMP_SIGMA = 8.0  # move compared with the volatility estimated up to the day before
RECENT = 250


@dataclass
class Check:
    id: str
    status: str
    de: str
    en: str

    def as_dict(self) -> dict:
        return asdict(self)


def factor_moves(data: pd.DataFrame) -> pd.DataFrame:
    """Daily moves: percentage points for yields, percent for currencies."""
    moves = pd.DataFrame(index=data.index[1:])
    for m in MATURITIES:
        moves[m] = data[m].diff().iloc[1:]
    for c in CURRENCIES:
        moves[c] = 100 * np.log(data[c]).diff().iloc[1:]
    return moves


def jumps(data: pd.DataFrame, sigma: float = JUMP_SIGMA) -> pd.DataFrame:
    """Moves larger than ``sigma`` times the volatility known the day before."""
    moves = factor_moves(data)
    rows = []
    for name in moves.columns:
        x = moves[name].to_numpy()
        vol = ewma_volatility(x)[:-1]
        for i in np.flatnonzero(np.abs(x) > sigma * vol):
            if i >= 60:  # the first 60 days only seed the volatility
                rows.append((moves.index[i], name, x[i], abs(x[i]) / vol[i]))
    return pd.DataFrame(rows, columns=["date", "factor", "move", "sigmas"]).sort_values("date", ignore_index=True)


def run_checks(data: pd.DataFrame, today: pd.Timestamp, previous: pd.DataFrame | None = None) -> list[Check]:
    return [
        _structure(data),
        _complete(data),
        _range(data),
        _fresh(data, today),
        _stale(data),
        _jumps(data),
        _revisions(data, previous),
    ]


def worst(checks: list[Check]) -> str:
    states = {c.status for c in checks}
    return FAIL if FAIL in states else WARN if WARN in states else OK


def _structure(data: pd.DataFrame) -> Check:
    index = data.index
    problems = int(index.duplicated().sum()) + int((index.dayofweek >= 5).sum())
    if not index.is_monotonic_increasing or problems:
        return Check("structure", FAIL, f"{problems} doppelte Tage oder Wochenenden, Reihenfolge prüfen",
                     f"{problems} duplicate days or weekends, check the order")
    count = f"{len(index):,}"
    return Check("structure", OK, f"{count.replace(',', '.')} Handelstage, keine doppelten Tage, keine Wochenenden",
                 f"{count} business days, no duplicates, no weekends")


def _complete(data: pd.DataFrame) -> Check:
    missing = data.isna().sum()
    if missing.sum():
        names = ", ".join(f"{k} ({v})" for k, v in missing[missing > 0].items())
        return Check("complete", FAIL, f"Fehlende Werte: {names}", f"Missing values: {names}")
    return Check("complete", OK, f"Alle {len(FACTORS)} Zeitreihen ohne Lücken", f"All {len(FACTORS)} series without gaps")


def _range(data: pd.DataFrame) -> Check:
    bad = [m for m in MATURITIES if not data[m].between(-3, 15).all()]
    bad += [c for c in CURRENCIES if not (data[c] > 0).all()]
    # A factor of 10 or 100 is the usual unit mistake. No currency pair here moved by 40 % in a day.
    bad += [c for c in CURRENCIES if c not in bad and (np.log(data[c]).diff().abs() > 0.4).any()]
    if bad:
        return Check("range", FAIL, f"Unplausible Werte: {', '.join(bad)}", f"Implausible values: {', '.join(bad)}")
    return Check("range", OK, "Zinsen zwischen −3 % und 15 %, Wechselkurse positiv und ohne Einheitenfehler",
                 "Yields between −3% and 15%, exchange rates positive and without unit errors")


def _fresh(data: pd.DataFrame, today: pd.Timestamp) -> Check:
    last = data.index[-1]
    age = (today.normalize() - last).days
    status = FAIL if age > FRESH_FAIL_DAYS or age < 0 else WARN if age > FRESH_WARN_DAYS else OK
    return Check("fresh", status, f"Letzter Datenstand {last:%d.%m.%Y}, {age} {'Tag' if age == 1 else 'Tage'} alt",
                 f"Latest data {last:%d %b %Y}, {age} {'day' if age == 1 else 'days'} old")


def _stale(data: pd.DataFrame) -> Check:
    recent = data.iloc[-RECENT:]
    frozen = []
    for name in recent.columns:
        unchanged = recent[name].diff().eq(0).to_numpy()
        run = longest = 0
        for flag in unchanged:
            run = run + 1 if flag else 0
            longest = max(longest, run)
        if longest + 1 >= STALE_RUN:
            frozen.append(name)
    if frozen:
        return Check("stale", WARN, f"Mindestens {STALE_RUN} Tage unverändert: {', '.join(frozen)}",
                     f"Unchanged for at least {STALE_RUN} days: {', '.join(frozen)}")
    return Check("stale", OK, f"Keine eingefrorenen Kurse in den letzten {RECENT} Tagen",
                 f"No frozen prices in the last {RECENT} days")


def _jumps(data: pd.DataFrame) -> Check:
    found = jumps(data)
    recent = found[found["date"] >= data.index[-min(RECENT, len(data))]]
    if len(recent):
        de = ", ".join(f"{r.factor} am {r.date:%d.%m.%Y} ({r.sigmas:.0f}-mal die übliche Schwankung)" for r in recent.itertuples())
        en = ", ".join(f"{r.factor} on {r.date:%d %b %Y} ({r.sigmas:.0f} times normal volatility)" for r in recent.itertuples())
        return Check("jumps", WARN, f"Ungewöhnliche Sprünge, bitte mit zweiter Quelle prüfen: {de}",
                     f"Unusual jumps, please confirm with a second source: {en}")
    return Check("jumps", OK, f"Kein Sprung über dem {JUMP_SIGMA:.0f}-Fachen der üblichen Schwankung in den letzten {RECENT} Tagen",
                 f"No jump above {JUMP_SIGMA:.0f} times normal volatility in the last {RECENT} days")


def _revisions(data: pd.DataFrame, previous: pd.DataFrame | None) -> Check:
    if previous is None or previous.empty:
        return Check("revisions", OK, "Kein früherer Stand zum Vergleichen", "No earlier version to compare with")
    common = data.index.intersection(previous.index)
    same = f"{len(common):,}"
    lost = len(previous.index.difference(data.index))
    changed = int((~np.isclose(data.loc[common], previous.loc[common], rtol=0, atol=1e-9)).sum())
    if changed or lost:
        return Check("revisions", WARN, f"Gegenüber dem letzten Stand: {changed} Werte geändert, {lost} Tage entfallen",
                     f"Compared with the last version: {changed} values changed, {lost} days dropped")
    return Check("revisions", OK, f"{same.replace(',', '.')} Tage unverändert gegenüber dem letzten Stand",
                 f"{same} days unchanged compared with the last version")
