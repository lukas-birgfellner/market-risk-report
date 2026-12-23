"""Model validation: does the preferred VaR model hold for other portfolios, levels and periods?

``python -m riskreport.validation`` prints the tables of docs/MODEL_VALIDATION.md.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import models
from .backtest import evaluate, shortfall_test
from .data import load
from .portfolio import Position, load_config, pnl_by_position

ROOT = Path(__file__).resolve().parent.parent
PERIODS = (("2006", "2012"), ("2013", "2019"), ("2020", "2026"))


def portfolios(config: dict) -> dict[str, list[Position]]:
    base = config["positions"]
    return {
        "Sample portfolio": base,
        "Bonds only": [p for p in base if p.is_bond],
        "Currencies only": [p for p in base if not p.is_bond],
        "10-year bond only": [Position("10Y", 1e8, "", "")],
        "US dollar only": [Position("USD", 1e8, "", "")],
        "Swiss franc loan": [Position("CHF", -1e8, "", "")],
        "Equal amounts": [Position(p.id, 1.25e7, "", "") for p in base],
    }


def _row(pnl: np.ndarray, var: np.ndarray, alpha: float) -> dict:
    r = evaluate(pnl, var, alpha)
    return {"days": r.days, "exceptions": r.exceptions, "expected": r.expected,
            "p_coverage": r.p_coverage, "p_independence": r.p_independence, "passed": r.passed}


def validate(data: pd.DataFrame, config: dict) -> pd.DataFrame:
    rows = []
    for name, positions in portfolios(config).items():
        frame = pnl_by_position(data, positions).sum(axis=1)
        pnl, days = frame.to_numpy(), frame.index[models.WINDOW:]
        for alpha in (0.99, 0.975, 0.95):
            for model in models.MODELS:
                var = models.rolling_var(pnl, model, alpha)
                rows.append({"portfolio": name, "alpha": alpha, "model": model, "period": "all", **_row(pnl[models.WINDOW:], var, alpha)})
                if name == "Sample portfolio" and alpha == 0.99:
                    for first, last in PERIODS:
                        mask = (days >= first) & (days <= f"{last}-12-31")
                        rows.append({"portfolio": name, "alpha": alpha, "model": model, "period": f"{first}-{last}",
                                     **_row(pnl[models.WINDOW:][mask], var[mask], alpha)})
    return pd.DataFrame(rows)


def validate_shortfall(data: pd.DataFrame, config: dict, alpha: float = 0.975) -> pd.DataFrame:
    rows = []
    for name, positions in portfolios(config).items():
        pnl = pnl_by_position(data, positions).sum(axis=1).to_numpy()
        days, ratio, p = shortfall_test(pnl[models.WINDOW:], models.rolling_var(pnl, "filtered", alpha), models.rolling_es(pnl, alpha))
        rows.append({"portfolio": name, "days_above_var": days, "loss_to_es": round(ratio, 3), "p_value": round(p, 3)})
    return pd.DataFrame(rows)


def main() -> None:
    data, config = load(ROOT / "data" / "ecb_market_data.csv"), load_config(ROOT / "config" / "portfolio.json")
    table = validate(data, config)
    show = table.assign(ratio=(table["exceptions"] / table["expected"]).round(2), expected=table["expected"].round(1),
                        p_coverage=table["p_coverage"].round(3), p_independence=table["p_independence"].round(3))
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(show.to_string(index=False))
        full = show[show["period"] == "all"]
        print("\nPassed both tests, all portfolios:")
        print(full.pivot_table(index="model", columns="alpha", values="passed", aggfunc="sum").to_string())
        print("\nExpected Shortfall of the filtered model, 97.5 %:")
        print(validate_shortfall(data, config).to_string(index=False))


if __name__ == "__main__":
    main()
