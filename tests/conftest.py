from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from riskreport.data import CURRENCIES, FACTORS, MATURITIES, load
from riskreport.portfolio import load_config

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def ecb():
    return load(ROOT / "data" / "ecb_market_data.csv")


@pytest.fixture(scope="session")
def config():
    return load_config(ROOT / "config" / "portfolio.json")


@pytest.fixture
def synthetic():
    """1,200 calm business days with known behaviour."""
    rng = np.random.default_rng(7)
    index = pd.bdate_range("2020-01-01", periods=1200, name="date")
    data = {m: 2 + np.cumsum(rng.normal(0, 0.03, len(index))) for m in MATURITIES}
    data.update({c: 1.1 * np.exp(np.cumsum(rng.normal(0, 0.004, len(index)))) for c in CURRENCIES})
    return pd.DataFrame(data, index=index)[list(FACTORS)]
