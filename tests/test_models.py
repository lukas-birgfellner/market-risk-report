import numpy as np
import pytest
from scipy.stats import norm

from riskreport import models


def test_var_is_exceeded_exactly_five_times_in_500_days():
    pnl = np.random.default_rng(1).normal(size=500)
    var = models.value_at_risk(pnl, 0.99)
    assert (pnl < -var).sum() == 5


def test_var_on_a_hand_made_example():
    pnl = np.arange(-10, 90)  # 100 values, the worst is -10
    assert models.value_at_risk(pnl, 0.99) == 9  # one value is worse
    assert models.value_at_risk(pnl, 0.95) == 5  # five values are worse


def test_expected_shortfall_on_a_hand_made_example():
    pnl = np.arange(-10, 90)
    assert models.expected_shortfall(pnl, 0.95) == pytest.approx((10 + 9 + 8 + 7 + 6) / 5)
    # 2.5 % of 100 scenarios are 2.5 scenarios: the third one counts half
    assert models.expected_shortfall(pnl, 0.975) == pytest.approx((10 + 9 + 0.5 * 8) / 2.5)


def test_expected_shortfall_is_never_below_var():
    for seed in range(20):
        pnl = np.random.default_rng(seed).standard_t(4, size=500)
        assert models.expected_shortfall(pnl, 0.99) >= models.value_at_risk(pnl, 0.99)


def test_large_normal_sample_matches_theory():
    pnl = np.random.default_rng(3).normal(0, 1000, size=400_000)
    assert models.value_at_risk(pnl, 0.99) == pytest.approx(1000 * norm.ppf(0.99), rel=0.01)
    assert models.expected_shortfall(pnl, 0.975) == pytest.approx(1000 * norm.pdf(norm.ppf(0.975)) / 0.025, rel=0.01)


def test_ewma_follows_the_recursion():
    pnl = np.concatenate([np.full(60, 100.0), [300.0]])
    vol = models.ewma_volatility(pnl)
    assert vol[60] == pytest.approx(100)
    assert vol[61] == pytest.approx(np.sqrt(0.94 * 100**2 + 0.06 * 300**2))


def test_filtered_simulation_reacts_to_volatility():
    rng = np.random.default_rng(5)
    calm, stressed = rng.normal(0, 1, 700), rng.normal(0, 4, 40)
    pnl = np.concatenate([calm, stressed])
    slow = models.current_var(pnl, "historical")
    fast = models.current_var(pnl, "filtered")
    assert fast > slow


@pytest.mark.parametrize("model", models.MODELS)
def test_forecast_never_uses_the_day_it_is_tested_on(model):
    """Changing the future must not change a past forecast."""
    pnl = np.random.default_rng(11).normal(size=900)
    before = models.rolling_var(pnl, model)
    changed = pnl.copy()
    changed[800:] *= 50
    after = models.rolling_var(changed, model)
    cut = 800 - models.WINDOW
    assert np.array_equal(before[: cut + 1], after[: cut + 1])  # includes the forecast for day 800 itself
    assert not np.allclose(before[cut + 1 :], after[cut + 1 :])


@pytest.mark.parametrize("model", models.MODELS)
def test_rolling_and_current_var_agree(model):
    pnl = np.random.default_rng(12).standard_t(5, size=900)
    assert models.rolling_var(pnl, model)[-1] == pytest.approx(models.current_var(pnl[:-1], model))


def test_rolling_expected_shortfall_matches_the_single_day_formula():
    pnl = np.random.default_rng(13).standard_t(5, size=900)
    scenarios, _ = models.filtered_scenarios(pnl[:-1])
    assert models.rolling_es(pnl, 0.975)[-1] == pytest.approx(models.expected_shortfall(scenarios, 0.975))


def test_unknown_model_and_short_history_are_errors():
    with pytest.raises(ValueError):
        models.current_var(np.zeros(600), "magic")
    with pytest.raises(ValueError):
        models.rolling_var(np.zeros(500), "historical")
