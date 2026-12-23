"""Market data: euro area AAA government yield curve and euro reference rates (source: ECB).

Units
-----
2Y, 5Y, 10Y, 30Y   spot rates in percent per year, continuously compounded
USD, CHF, GBP, JPY units of foreign currency for one euro
"""

from __future__ import annotations

import gzip
import io
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

BASE = "https://data-api.ecb.europa.eu/service/data"
MATURITIES = {"2Y": 2.0, "5Y": 5.0, "10Y": 10.0, "30Y": 30.0}
CURRENCIES = ("USD", "CHF", "GBP", "JPY")
FACTORS = (*MATURITIES, *CURRENCIES)

URL_CURVE = (
    f"{BASE}/YC/B.U2.EUR.4F.G_N_A.SV_C_YM."
    + "+".join(f"SR_{m}" for m in MATURITIES)
    + "?format=csvdata&detail=dataonly"
)
URL_FX = (
    f"{BASE}/EXR/D." + "+".join(CURRENCIES) + ".EUR.SP00.A"
    "?format=csvdata&detail=dataonly&startPeriod=2004-09-06"
)


class DataError(RuntimeError):
    """The market data cannot be used. The report must not be published."""


def _download(url: str, attempts: int = 3, timeout: int = 120) -> str:
    error: Exception | None = None
    for attempt in range(attempts):
        try:
            headers = {"User-Agent": "market-risk-report", "Accept-Encoding": "gzip"}
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as response:
                body = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return body.decode("utf-8")
        except OSError as exc:  # network errors and HTTP errors
            error = exc
            if attempt < attempts - 1:
                time.sleep(5 * (attempt + 1))
    raise DataError(f"Download failed after {attempts} attempts: {url} ({error})")


def parse_curve(text: str) -> pd.DataFrame:
    return _pivot(text, "DATA_TYPE_FM", {f"SR_{m}": m for m in MATURITIES})


def parse_fx(text: str) -> pd.DataFrame:
    return _pivot(text, "CURRENCY", {c: c for c in CURRENCIES})


def _pivot(text: str, column: str, names: dict[str, str]) -> pd.DataFrame:
    raw = pd.read_csv(io.StringIO(text), float_precision="round_trip")
    needed = {column, "TIME_PERIOD", "OBS_VALUE"}
    if not needed <= set(raw.columns):
        raise DataError(f"Unexpected file layout, missing columns: {sorted(needed - set(raw.columns))}")
    wide = raw.pivot(index="TIME_PERIOD", columns=column, values="OBS_VALUE").rename(columns=names)
    missing = [n for n in names.values() if n not in wide.columns]
    if missing:
        raise DataError(f"Series missing in download: {missing}")
    wide.index = pd.to_datetime(wide.index)
    wide.index.name = "date"
    wide.columns.name = None
    return wide[list(names.values())].dropna(how="all")


def fetch() -> pd.DataFrame:
    """Download both data sets and keep the days on which the ECB published both."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        curve, fx = pool.map(_download, (URL_CURVE, URL_FX))
    return align(parse_curve(curve), parse_fx(fx))


def align(curve: pd.DataFrame, fx: pd.DataFrame) -> pd.DataFrame:
    # The curve starts on 2004-09-06 and is not published on a few days (such as 24 December)
    # for which reference rates exist. A P&L needs both, so those days are left out.
    return curve.join(fx, how="inner").sort_index()


def load(path: str | Path) -> pd.DataFrame:
    frame = pd.read_csv(path, parse_dates=["date"], index_col="date", comment="#", float_precision="round_trip")
    missing = [f for f in FACTORS if f not in frame.columns]
    if missing:
        raise DataError(f"Series missing in {path}: {missing}")
    return frame[list(FACTORS)]


def save(frame: pd.DataFrame, path: str | Path) -> None:
    header = (
        "# Source: European Central Bank, ECB Data Portal (data-api.ecb.europa.eu), free of charge.\n"
        "# 2Y-30Y: AAA euro area government spot rates in percent (series YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_*).\n"
        "# USD-JPY: euro foreign exchange reference rates, units per euro (series EXR.D.*.EUR.SP00.A).\n"
        "# Values as published. Changed by this project: only days with both data sets are kept.\n"
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(header)
        frame.to_csv(handle, date_format="%Y-%m-%d", lineterminator="\n")
