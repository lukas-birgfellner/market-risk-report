import numpy as np
import pytest
from scipy.stats import chi2

from riskreport import backtest


def test_kupiec_accepts_the_expected_number():
    assert backtest.kupiec(10, 1000, 0.99) == pytest.approx(1.0)


def test_kupiec_against_published_non_rejection_region():
    """Kupiec (1995), 99 % VaR at 5 % significance: fewer than 7 in 255 days, 4 to 17 in 1,000 days."""
    assert backtest.kupiec(6, 255, 0.99) > 0.05 > backtest.kupiec(7, 255, 0.99)
    assert backtest.kupiec(4, 1000, 0.99) < 0.05 < backtest.kupiec(5, 1000, 0.99)
    assert backtest.kupiec(16, 1000, 0.99) > 0.05 > backtest.kupiec(17, 1000, 0.99)


def test_kupiec_without_exceptions():
    assert backtest.kupiec(0, 500, 0.99) == pytest.approx(chi2.sf(-2 * 500 * np.log(0.99), 1))


def test_independence_detects_clusters():
    clustered = np.zeros(1000, dtype=int)
    clustered[100:110] = 1
    spread = np.zeros(1000, dtype=int)
    spread[::100] = 1
    assert backtest.christoffersen(clustered) < 0.001
    assert backtest.christoffersen(spread) > 0.05


def test_independence_with_no_exceptions():
    assert backtest.christoffersen(np.zeros(300)) == 1.0


@pytest.mark.parametrize("count, zone", [(0, "green"), (4, "green"), (5, "yellow"), (9, "yellow"), (10, "red")])
def test_basel_zones(count, zone):
    assert backtest.traffic_light(count) == zone


def test_loss_equal_to_var_is_not_an_exception():
    result = backtest.evaluate(np.array([-100.0, -100.01, 50.0]), np.array([100.0, 100.0, 100.0]))
    assert result.exceptions == 1


def test_length_mismatch_is_an_error():
    with pytest.raises(ValueError):
        backtest.evaluate(np.zeros(3), np.zeros(2))


def test_size_of_the_tests_under_a_correct_model():
    """A correct model should fail each test in roughly 5 % of all cases, not in 30 %."""
    rng = np.random.default_rng(42)
    coverage = independence = 0
    for _ in range(400):
        hits = rng.random(2500) < 0.01
        coverage += backtest.kupiec(int(hits.sum()), 2500, 0.99) < 0.05
        independence += backtest.christoffersen(hits) < 0.05
    assert 0.01 <= coverage / 400 <= 0.10
    assert independence / 400 <= 0.10


def test_size_and_power_of_the_shortfall_test():
    """A correct forecast is rejected in about 5 % of all cases, a forecast 10 % too low almost always."""
    rng = np.random.default_rng(8)
    var, es = np.full(5000, 1.959964), np.full(5000, 2.337803)  # 97.5 % figures of the standard normal
    correct = low = 0
    for _ in range(200):
        pnl = rng.normal(size=5000)
        correct += backtest.shortfall_test(pnl, var, es, draws=500)[2] < 0.05
        low += backtest.shortfall_test(pnl, var, 0.9 * es, draws=500)[2] < 0.05
    assert 0.01 <= correct / 200 <= 0.10
    assert low / 200 > 0.95


def test_shortfall_ratio_on_a_hand_made_example():
    pnl = np.array([-3.0, -1.0, -5.0, 2.0])
    days, ratio, _ = backtest.shortfall_test(pnl, np.full(4, 2.0), np.full(4, 4.0))
    assert days == 2 and ratio == pytest.approx((3 / 4 + 5 / 4) / 2)


def test_shortfall_test_without_exceptions():
    days, ratio, p = backtest.shortfall_test(np.zeros(100), np.ones(100), np.ones(100))
    assert days == 0 and np.isnan(ratio) and np.isnan(p)
