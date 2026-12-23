import pytest

from riskreport import limits, stress
from riskreport.portfolio import Position, nav, revalue


def test_scenario_from_history(ecb):
    moves = stress.moves_between(ecb, "2015-01-14", "2015-01-16")
    assert moves["CHF"] == pytest.approx(1.2010 / 1.0128 - 1)


def test_historical_scenario_needs_a_published_day(ecb):
    with pytest.raises(ValueError, match="No market data"):
        stress.moves_between(ecb, "2015-01-17", "2015-01-20")


def test_positions_add_up(ecb, config):
    for row in stress.run_scenarios(ecb, config["positions"], config["scenarios"]):
        assert row["total"] == pytest.approx(sum(row["by_position"].values()))


def test_borrower_loses_when_the_franc_jumps(ecb):
    scenario = [{"id": "snb", "de": "", "en": "", "start": "2015-01-14", "end": "2015-01-16"}]
    loan = stress.run_scenarios(ecb, [Position("CHF", -100_000, "", "")], scenario)[0]
    assert loan["total"] == pytest.approx(-18_582, abs=5)


def test_worst_window_is_really_the_worst(ecb, config):
    worst = stress.worst_window(ecb, config["positions"], 10)
    replay = [{"id": "x", "de": "", "en": "", "start": worst["start"], "end": worst["end"]}]
    assert stress.run_scenarios(ecb, config["positions"], replay)[0]["total"] == pytest.approx(worst["total"])
    named = [r for r in stress.run_scenarios(ecb, config["positions"], config["scenarios"]) if r["id"] == "fiscal"][0]
    assert worst["total"] <= named["total"]  # an 8-day crisis cannot beat the worst 10 days by much


def test_reverse_stress_hits_the_target(config):
    positions = config["positions"]
    bp = stress.reverse_stress(positions, 0.10)
    loss = -sum(revalue(positions, {m: bp / 100 for m in ("2Y", "5Y", "10Y", "30Y")}).values())
    assert loss == pytest.approx(0.10 * nav(positions), rel=1e-6)


def test_reverse_stress_without_interest_rate_risk():
    assert stress.reverse_stress([Position("USD", 1e6, "", "")], 0.10) is None


@pytest.mark.parametrize("usage, expected", [(0.5, "green"), (0.799, "green"), (0.8, "amber"), (1.0, "amber"), (1.001, "red")])
def test_limit_zones(usage, expected):
    row = limits.evaluate({"var": usage * 100}, [{"metric": "var", "limit": 100, "de": "", "en": ""}])[0]
    assert row["status"] == expected


def test_missing_metric_is_an_error():
    with pytest.raises(KeyError):
        limits.evaluate({}, [{"metric": "var", "limit": 100, "de": "", "en": ""}])


def test_zero_limit_is_an_error():
    with pytest.raises(ValueError):
        limits.evaluate({"var": 1}, [{"metric": "var", "limit": 0, "de": "", "en": ""}])
