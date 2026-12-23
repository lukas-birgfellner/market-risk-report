import json

import numpy as np
import pandas as pd
import pytest

from riskreport import __main__ as cli
from riskreport.data import DataError, load
from riskreport.report import build, commentary, write_site


@pytest.fixture(scope="module")
def report(ecb, config):
    return build(ecb, config, ecb.index[-1] + pd.Timedelta(days=1))


def test_contributions_add_up_to_expected_shortfall(report):
    assert sum(r["es"] for r in report["risk"]) == pytest.approx(report["headline"]["es"])


def test_diversification_lowers_the_risk(report):
    assert report["headline"]["var"] < report["headline"]["sum_of_single_vars"]


def test_backtest_series_match_the_statistics(report):
    test = report["backtest"]
    for model in test["models"]:
        assert len(test["dates"]) == len(test["pnl"]) == len(test["var"][model["id"]]) == model["days"]
        assert len(model["hits"]) == model["exceptions"]


def test_conclusions_of_the_model_validation(report):
    """The README says so. If new data change the picture, this test fails and the text must be updated."""
    passed = {m["id"]: m["passed"] for m in report["backtest"]["models"]}
    assert passed == {"historical": False, "ewma": False, "filtered": True}


def test_commentary_mentions_breaches(report):
    changed = json.loads(json.dumps(report))
    changed["limits"][0].update(status="red", usage=1.2)
    text = " ".join(commentary(changed)["de"])
    assert "Limit überschritten: Value at Risk" in text and "Eskalation" in text


def test_commentary_flags_a_loss_above_var(report):
    changed = json.loads(json.dumps(report))
    changed["headline"]["pnl"] = -2 * changed["headline"]["var_previous"]
    assert "Die Ursache ist zu klären" in commentary(changed)["de"][2]


def test_commentary_puts_the_stress_limit_into_context(report):
    """The worst year since 2004 costs more than the stress limit allows. The reader has to know that."""
    longest = max(report["worst_windows"], key=lambda w: w["horizon"])
    limit = next(r["limit"] for r in report["limits"] if r["metric"] == "stress_worst")
    text = " ".join(commentary(report)["en"])
    assert ("which only covers the named scenarios" in text) == (-longest["total"] > limit)


def test_expected_shortfall_holds(report):
    assert report["backtest"]["shortfall"]["p_value"] > 0.05


def test_franc_shock_is_shown_in_ordinary_percent(report):
    """1.2010 to 1.0280 francs per euro is a fall of 14.4 %, not of 15.6 % (logarithmic)."""
    move = next(j["move"] for j in report["jumps"] if j["date"] == "2015-01-15")
    assert move == pytest.approx(100 * (1.0280 / 1.2010 - 1), abs=0.01)


def test_days_after_the_model_choice_are_counted_separately(ecb, config):
    today = ecb.index[-1] + pd.Timedelta(days=1)
    earlier = build(ecb, {**config, "model_chosen": f"{ecb.index[-251]:%Y-%m-%d}"}, today)["backtest"]
    chosen = next(m for m in earlier["models"] if m["id"] == config["headline_model"])
    assert earlier["since_choice"]["days"] == 250
    assert earlier["since_choice"]["exceptions"] == chosen["last_250"]


def test_bad_data_stop_the_report(ecb, config):
    broken = ecb.copy()
    broken.iloc[-1, 0] = np.nan
    with pytest.raises(DataError, match="complete"):
        build(broken, config, broken.index[-1] + pd.Timedelta(days=1))


def test_site_is_complete_and_readable(report, ecb, tmp_path):
    template = tmp_path / "template"
    template.mkdir()
    (template / "index.html").write_text("page")
    write_site(report, ecb, template, tmp_path / "out")
    text = (tmp_path / "out" / "data.js").read_text(encoding="utf-8")
    parsed = json.loads(text.removeprefix("window.REPORT=").rstrip().rstrip(";"))
    assert parsed["asof"] == report["asof"]
    pd.testing.assert_frame_equal(load(tmp_path / "out" / "market_data.csv"), ecb, check_freq=False)


def test_failed_download_keeps_the_last_report(tmp_path, monkeypatch, capsys):
    out = tmp_path / "site"
    out.mkdir()
    (out / "index.html").write_text("yesterday")

    def broken():
        raise DataError("Download failed")

    monkeypatch.setattr(cli, "fetch", broken)
    assert cli.main(["--out", str(out)]) == 2
    assert (out / "index.html").read_text() == "yesterday"
    assert "Download failed" in capsys.readouterr().err
