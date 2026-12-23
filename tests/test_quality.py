import numpy as np
import pandas as pd
import pytest

from riskreport import quality
from riskreport.data import DataError, align, parse_curve, parse_fx


def status(data, check, today=None, previous=None):
    today = today if today is not None else data.index[-1] + pd.Timedelta(days=1)
    return {c.id: c.status for c in quality.run_checks(data, today, previous)}[check]


def test_clean_data_passes(synthetic):
    checks = quality.run_checks(synthetic, synthetic.index[-1] + pd.Timedelta(days=1))
    assert quality.worst(checks) == quality.OK


def test_gap_stops_the_report(synthetic):
    synthetic.iloc[50, 2] = np.nan
    assert status(synthetic, "complete") == "fail"


def test_unit_error_stops_the_report(synthetic):
    synthetic.iloc[-1, synthetic.columns.get_loc("JPY")] *= 100
    assert status(synthetic, "range") == "fail"


def test_yield_as_basis_points_stops_the_report(synthetic):
    synthetic["10Y"] *= 100
    assert status(synthetic, "range") == "fail"


def test_weekend_and_duplicate_days_stop_the_report(synthetic):
    doubled = pd.concat([synthetic, synthetic.iloc[[-1]]])
    assert status(doubled, "structure") == "fail"
    weekend = synthetic.rename(index={synthetic.index[-1]: pd.Timestamp("2024-08-10")})
    assert status(weekend, "structure") == "fail"


@pytest.mark.parametrize("age, expected", [(1, "ok"), (6, "ok"), (7, "warn"), (12, "warn"), (13, "fail"), (-1, "fail")])
def test_freshness(synthetic, age, expected):
    assert status(synthetic, "fresh", today=synthetic.index[-1] + pd.Timedelta(days=age)) == expected


def test_frozen_price_is_reported(synthetic):
    column = synthetic.columns.get_loc("GBP")
    synthetic.iloc[-5:, column] = synthetic.iloc[-5, column]
    assert status(synthetic, "stale") == "warn"


def test_jump_is_reported_but_not_removed(synthetic):
    column = synthetic.columns.get_loc("CHF")
    synthetic.iloc[-3:, column] *= 0.85
    assert status(synthetic, "jumps") == "warn"
    assert len(quality.jumps(synthetic)) == 1


def test_revisions_are_counted(synthetic):
    previous = synthetic.copy()
    previous.iloc[10, 0] += 0.01
    assert status(synthetic, "revisions", previous=synthetic.copy()) == "ok"
    assert status(synthetic, "revisions", previous=previous) == "warn"
    assert status(synthetic.iloc[1:], "revisions", previous=synthetic) == "warn"


def test_franc_shock_is_the_largest_jump_in_the_real_data(ecb):
    found = quality.jumps(ecb)
    largest = found.loc[found["sigmas"].idxmax()]
    assert (largest["factor"], largest["date"]) == ("CHF", pd.Timestamp("2015-01-15"))


CURVE = "DATA_TYPE_FM,TIME_PERIOD,OBS_VALUE\n" + "\n".join(
    f"SR_{m},{d},{v}" for d in ("2024-01-02", "2024-01-03") for m, v in (("2Y", 2.5), ("5Y", 2.1), ("10Y", 2.2), ("30Y", 2.4)))
FX = "CURRENCY,TIME_PERIOD,OBS_VALUE\n" + "\n".join(
    f"{c},{d},{v}" for d in ("2024-01-01", "2024-01-02", "2024-01-03")
    for c, v in (("USD", "" if d.endswith("01-01") else 1.09), ("CHF", "" if d.endswith("01-01") else 0.93),
                 ("GBP", "" if d.endswith("01-01") else 0.86), ("JPY", "" if d.endswith("01-01") else 155.0)))


def test_parser_reads_the_ecb_layout_and_drops_holidays():
    data = align(parse_curve(CURVE), parse_fx(FX))
    assert list(data.index.strftime("%Y-%m-%d")) == ["2024-01-02", "2024-01-03"]
    assert data.loc["2024-01-03", "USD"] == 1.09


def test_missing_series_is_an_error():
    with pytest.raises(DataError, match="30Y"):
        parse_curve(CURVE.replace("SR_30Y", "SR_20Y"))


def test_changed_file_layout_is_an_error():
    with pytest.raises(DataError, match="layout"):
        parse_fx("<html>maintenance</html>")
