import numpy as np
import pandas as pd
import pytest

from riskreport.portfolio import Position, dv01, load_config, nav, pnl_by_position, revalue, unit_returns


def bond(maturity, value=1_000_000):
    return Position(maturity, value, "", "")


def test_bond_loses_when_yields_rise():
    # 10 years, +100 bp: exp(-0.10) - 1 = -9.516 %
    assert revalue([bond("10Y")], {"10Y": 1.0})["10Y"] == pytest.approx(-95_162.58, abs=0.01)


def test_convexity_gain_is_larger_than_loss():
    up = revalue([bond("30Y")], {"30Y": 1.0})["30Y"]
    down = revalue([bond("30Y")], {"30Y": -1.0})["30Y"]
    assert down > -up > 0


def test_currency_quote_direction(synthetic):
    """Quotes are foreign units per euro: fewer dollars per euro means a stronger dollar and a gain."""
    data = synthetic.copy()
    data.iloc[-2, data.columns.get_loc("USD")] = 1.25
    data.iloc[-1, data.columns.get_loc("USD")] = 1.00
    pnl = pnl_by_position(data, [Position("USD", 1_000_000, "", "")])
    assert pnl["USD"].iloc[-1] == pytest.approx(250_000)


def test_liability_has_opposite_sign(synthetic):
    asset = pnl_by_position(synthetic, [Position("CHF", 5e6, "", "")])["CHF"]
    debt = pnl_by_position(synthetic, [Position("CHF", -5e6, "", "")])["CHF"]
    assert np.allclose(asset, -debt)


def test_dv01_matches_duration():
    assert dv01([bond("10Y", 20e6)]) == pytest.approx(20e6 * 10 * 0.0001, rel=1e-3)
    assert dv01([Position("USD", 1e6, "", "")]) == 0


def test_multi_day_returns_equal_compounded_daily_returns(synthetic):
    daily, weekly = unit_returns(synthetic, 1), unit_returns(synthetic, 5)
    compounded = (1 + daily.iloc[-5:]).prod() - 1
    assert np.allclose(compounded, weekly.iloc[-1])


def test_unknown_factor_is_rejected():
    with pytest.raises(ValueError, match="Unknown risk factor"):
        Position("BTC", 1.0, "", "")


def test_config_is_a_100_million_portfolio(config):
    assert nav(config["positions"]) == 100_000_000


def test_duplicate_positions_are_rejected(tmp_path):
    path = tmp_path / "p.json"
    path.write_text('{"positions":[{"id":"USD","value":1,"de":"","en":""},{"id":"USD","value":2,"de":"","en":""}]}')
    with pytest.raises(ValueError, match="only once"):
        load_config(path)


def test_known_event_in_ecb_data(ecb):
    """On 15 January 2015 the Swiss National Bank gave up its minimum exchange rate."""
    returns = unit_returns(ecb)["CHF"]
    assert returns.idxmax() == pd.Timestamp("2015-01-15")
    assert returns.max() == pytest.approx(0.168, abs=0.002)
