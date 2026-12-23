"""Turns market data and a portfolio into the figures, texts and files of the report."""

from __future__ import annotations

import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import __version__, backtest, limits, models, quality, stress
from .data import CURRENCIES, DataError, save
from .portfolio import dv01, nav, pnl_by_position, unit_returns

SIMULATOR_DAYS = models.WINDOW + 250  # 250 extra days let the volatility estimate settle
MODEL_NAMES = {
    "historical": ("Historische Simulation", "Historical simulation"),
    "ewma": ("Normalverteilung mit EWMA", "Normal distribution with EWMA"),
    "filtered": ("Gefilterte historische Simulation", "Filtered historical simulation"),
}


def build(data: pd.DataFrame, config: dict, today: pd.Timestamp, previous: pd.DataFrame | None = None) -> dict:
    checks = quality.run_checks(data, today, previous)
    if quality.worst(checks) == quality.FAIL:
        failed = "; ".join(f"{c.id}: {c.en}" for c in checks if c.status == quality.FAIL)
        raise DataError(f"Data check failed, report not published. {failed}")

    positions = config["positions"]
    alpha, es_alpha, model = config["var_alpha"], config["es_alpha"], config["headline_model"]
    by_position = pnl_by_position(data, positions)
    pnl = by_position.sum(axis=1).to_numpy()

    var = models.current_var(pnl, model, alpha)
    scenarios, factors = models.filtered_scenarios(pnl)
    weights = models.tail_weights(scenarios, es_alpha)
    es = models.expected_shortfall(scenarios, es_alpha)
    es_parts = {k: float(-(weights * factors) @ by_position[k].to_numpy()[-models.WINDOW:]) for k in by_position}

    stress_rows = stress.run_scenarios(data, positions, config["scenarios"])
    worst_stress = min(stress_rows, key=lambda r: r["total"])
    fx = {p.id: abs(p.value) for p in positions if p.id in CURRENCIES}
    metrics = {
        "var": var, "es": es, "dv01": dv01(positions),
        "fx_total": sum(fx.values()), "fx_largest": max(fx.values(), default=0.0),
        "stress_worst": -worst_stress["total"],
    }
    limit_rows = limits.evaluate(metrics, config["limits"])

    test_days = by_position.index[models.WINDOW:]
    test_pnl = pnl[models.WINDOW:]
    series, results = {}, []
    for name in models.MODELS:
        forecast = models.rolling_var(pnl, name, alpha)
        outcome = backtest.evaluate(test_pnl, forecast, alpha)
        series[name] = forecast
        results.append({
            "id": name, "de": MODEL_NAMES[name][0], "en": MODEL_NAMES[name][1],
            "days": outcome.days, "exceptions": outcome.exceptions, "expected": round(outcome.expected, 1),
            "p_coverage": round(outcome.p_coverage, 6), "p_independence": round(outcome.p_independence, 6),
            "excess": round(outcome.excess, 3), "last_250": outcome.last_250, "zone": outcome.zone,
            "passed": outcome.passed, "hits": np.flatnonzero(test_pnl < -forecast).tolist(),
        })

    # Only days after the model was chosen are a genuine test of it.
    fresh = test_days > pd.Timestamp(config["model_chosen"])
    since_choice = {"date": config["model_chosen"], "days": int(fresh.sum()),
                    "exceptions": int((test_pnl < -series[model])[fresh].sum())}

    es_days, es_ratio, es_p = backtest.shortfall_test(
        test_pnl, models.rolling_var(pnl, "filtered", es_alpha), models.rolling_es(pnl, es_alpha))

    total = nav(positions)
    headline = {
        "var": var, "es": es, "dv01": metrics["dv01"], "nav": total,
        "var_previous": models.current_var(pnl[:-1], model, alpha),
        "var_month_ago": models.current_var(pnl[:-20], model, alpha),
        "sum_of_single_vars": sum(models.current_var(by_position[k].to_numpy(), model, alpha) for k in by_position),
        "pnl": float(pnl[-1]), "stress_worst": worst_stress["total"],
        "stress_worst_de": worst_stress["de"], "stress_worst_en": worst_stress["en"],
    }
    risk = [{"id": p.id, "de": p.de, "en": p.en, "value": p.value, "es": es_parts[p.id]} for p in positions]
    last = data.index[-1]
    history = quality.jumps(data)
    report = {
        "version": __version__,
        "asof": f"{last:%Y-%m-%d}",
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "alpha": alpha, "es_alpha": es_alpha, "model": model, "window": models.WINDOW,
        "headline": headline,
        "limits": limit_rows,
        "risk": risk,
        "backtest": {
            "models": results,
            "since_choice": since_choice,
            "shortfall": {"days": es_days, "ratio": round(es_ratio, 3), "p_value": round(es_p, 6)},
            "dates": [f"{d:%Y-%m-%d}" for d in test_days],
            "pnl": np.rint(test_pnl).astype(int).tolist(),
            "var": {k: np.rint(v).astype(int).tolist() for k, v in series.items()},
        },
        "stress": stress_rows,
        "worst_windows": [stress.worst_window(data, positions, h) for h in (1, 10, 60, 250)],
        "reverse_stress": {"loss_share": config["reverse_stress_loss"],
                           "basis_points": stress.reverse_stress(positions, config["reverse_stress_loss"])},
        "checks": [c.as_dict() for c in checks],
        "jumps": [{"date": f"{r.date:%Y-%m-%d}", "factor": r.factor, "move": round(_simple_move(r.factor, r.move), 3), "sigmas": round(r.sigmas, 1)}
                  for r in history.itertuples()],
        "simulator": _simulator(data, positions),
    }
    report["commentary"] = commentary(report)
    return report


def _simple_move(factor: str, move: float) -> float:
    """The checks use logarithmic changes for currencies, readers expect ordinary percent."""
    return 100 * math.expm1(move / 100) if factor in CURRENCIES else move


def _simulator(data: pd.DataFrame, positions: list) -> dict:
    """Returns per invested euro, so that the page can recalculate the risk for other positions."""
    returns = unit_returns(data).iloc[-SIMULATOR_DAYS:]
    return {"seed": models.SEED, "decay": models.LAMBDA, "window": models.WINDOW,
            "returns": {p.id: [round(float(v), 9) for v in returns[p.id]] for p in positions}}


def _amount(value: float, lang: str) -> str:
    text = f"{abs(value):,.0f}"
    return f"{text.replace(',', '.')} €" if lang == "de" else f"€{text}"


def _millions(value: float, lang: str) -> str:
    text = f"{abs(value) / 1e6:.1f}"
    return f"{text.replace('.', ',')} Mio. €" if lang == "de" else f"€{text}m"


def _percent(value: float, lang: str, digits: int = 0) -> str:
    text = f"{abs(value) * 100:.{digits}f}"
    return f"{text.replace('.', ',')} %" if lang == "de" else f"{text}%"


def _change(now: float, before: float, lang: str) -> str:
    change = now / before - 1
    if abs(change) < 0.005:
        return "praktisch unverändert" if lang == "de" else "almost unchanged"
    if lang == "de":
        return f"{_percent(change, lang)} {'mehr' if change > 0 else 'weniger'}"
    return f"{_percent(change, lang)} {'more' if change > 0 else 'less'}"


def commentary(report: dict) -> dict[str, list[str]]:
    """Short text for the reader. Every sentence follows from a fixed rule, no language model."""
    head, rows = report["headline"], report["limits"]
    driver = max(report["risk"], key=lambda r: r["es"])
    share_risk, share_value = driver["es"] / head["es"], driver["value"] / head["nav"]
    red = [r for r in rows if r["status"] == "red"]
    amber = [r for r in rows if r["status"] == "amber"]
    exceeded = -head["pnl"] > head["var_previous"]
    gain = head["pnl"] >= 0
    month = head["var_month_ago"]

    de = [
        f"Mit 99 % Wahrscheinlichkeit verliert das Portfolio am nächsten Handelstag höchstens "
        f"{_amount(head['var'], 'de')}. Das ist {_change(head['var'], head['var_previous'], 'de')} als am Vortag "
        f"und {_change(head['var'], month, 'de')} als vor 20 Handelstagen.",
        f"Größter Risikotreiber: {driver['de']} mit {_percent(share_risk, 'de')} des Risikos "
        f"bei {_percent(share_value, 'de')} des Portfoliowerts.",
        f"Ergebnis am letzten Handelstag: {'Gewinn' if gain else 'Verlust'} von {_amount(head['pnl'], 'de')}"
        + (", mehr als der VaR vom Vortag. Die Ursache ist zu klären." if exceeded else ", innerhalb des VaR."),
    ]
    en = [
        f"With 99% probability the portfolio loses no more than {_amount(head['var'], 'en')} on the next business day. "
        f"That is {_change(head['var'], head['var_previous'], 'en')} than the day before "
        f"and {_change(head['var'], month, 'en')} than 20 business days ago.",
        f"Main risk driver: {driver['en']} with {_percent(share_risk, 'en')} of the risk "
        f"and {_percent(share_value, 'en')} of the portfolio value.",
        f"Result on the last business day: {'gain' if gain else 'loss'} of {_amount(head['pnl'], 'en')}"
        + (", more than the previous day's VaR. The cause needs an explanation." if exceeded else ", within the VaR."),
    ]
    # "almost unchanged than" would be wrong in both languages
    de = [s.replace("praktisch unverändert als", "praktisch unverändert gegenüber dem Stand") for s in de]
    en = [s.replace("almost unchanged than", "almost unchanged from") for s in en]
    if red:
        de.append("Limit überschritten: " + ", ".join(r["de"] for r in red) + ". Eskalation nötig.")
        en.append("Limit breached: " + ", ".join(r["en"] for r in red) + ". Escalation required.")
    if amber:
        de.append("Im gelben Bereich ab 80 % des Limits: " + "; ".join(f"{r['de']} ({_percent(r['usage'], 'de')})" for r in amber) + ".")
        en.append("In the amber zone from 80% of the limit: " + "; ".join(f"{r['en']} ({_percent(r['usage'], 'en')})" for r in amber) + ".")
    if not red and not amber:
        de.append("Alle Limits sind eingehalten.")
        en.append("All limits are respected.")
    longest = max(report["worst_windows"], key=lambda w: w["horizon"])
    limit = next((r["limit"] for r in rows if r["metric"] == "stress_worst"), None)
    if limit and -longest["total"] > limit:
        days, loss = longest["horizon"], longest["total"]
        de.append(f"Zur Einordnung: In den schlimmsten {days} Handelstagen seit 2004 hätte das Portfolio "
                  f"{_millions(loss, 'de')} verloren. Das ist mehr als das Stresslimit von {_millions(limit, 'de')}, "
                  f"das nur für die festgelegten Szenarien gilt.")
        en.append(f"For context: in the worst {days} business days since 2004 the portfolio would have lost "
                  f"{_millions(loss, 'en')}. That is more than the stress limit of {_millions(limit, 'en')}, "
                  f"which only covers the named scenarios.")
    return {"de": de, "en": en}


def write_site(report: dict, data: pd.DataFrame, template: str | Path, out: str | Path) -> None:
    """Static page plus the figures behind it. Works from a web server and from the file system."""
    template, out = Path(template), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for item in template.iterdir():
        shutil.copy2(item, out / item.name)
    text = json.dumps(report, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    (out / "data.js").write_text(f"window.REPORT={text};\n", encoding="utf-8", newline="\n")
    summary = {k: v for k, v in report.items() if k not in ("backtest", "simulator")}
    summary["backtest"] = {"models": [{k: v for k, v in m.items() if k != "hits"} for m in report["backtest"]["models"]],
                           "since_choice": report["backtest"]["since_choice"],
                           "shortfall": report["backtest"]["shortfall"]}
    (out / "report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8", newline="\n")
    save(data, out / "market_data.csv")
