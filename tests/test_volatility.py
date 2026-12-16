import numpy as np
import pandas as pd
from qqq_lab.volatility import (
    prepare_surface_candidates, svi_total_variance, svi_butterfly_g,
    ssvi_total_variance, fit_raw_svi
)


def _frame():
    return pd.DataFrame({
        "date": ["2011-01-03"] * 4,
        "expiration": ["2011-02-18"] * 4,
        "strike": [90, 95, 100, 105],
        "right": ["C", "C", "P", "P"],
        "bid": [2, 3, 3, 4], "ask": [2.2, 3.2, 3.2, 4.2],
        "iv": [.25, .23, .24, .27], "delta": [.75, .58, -.48, -.30],
        "volume": [0, 1, 0, 3], "open_interest": [0, 10, 5, 20],
    })


def test_candidate_screen_keeps_zero_volume_and_oi():
    c, summary = prepare_surface_candidates(_frame())
    assert len(c) == 4
    assert summary["candidate_rows"] == 4
    assert summary["zero_volume_candidates"] == 2
    assert summary["zero_oi_candidates"] == 1


def test_same_day_and_one_sided_quotes_excluded_from_model_candidates():
    f = _frame()
    f.loc[0, "expiration"] = "2011-01-03"
    f.loc[1, "ask"] = 0
    c, _ = prepare_surface_candidates(f)
    assert set(c["strike"]) == {100, 105}


def test_iv_scale_is_explicit():
    c, _ = prepare_surface_candidates(_frame(), iv_scale=0.01)
    assert np.isclose(c.iloc[0]["iv_decimal"], .0025)


def test_svi_formula_positive_for_valid_parameters():
    k = np.linspace(-1, 1, 20)
    w = svi_total_variance(k, .02, .1, -.3, 0, .2)
    assert np.all(w > 0)


def test_ssvi_total_variance_positive():
    k = np.linspace(-1, 1, 21)
    w = ssvi_total_variance(k, .06, -.3, .8, .5)
    assert np.all(w > 0)


def test_raw_svi_returns_insufficient_status_when_sparse():
    out = fit_raw_svi(np.array([-0.1, 0, .1]), np.array([.2, .21, .22]), .25)
    assert out["status"] == "INSUFFICIENT_POINTS"


def test_raw_svi_fits_synthetic_smile():
    k = np.linspace(-0.5, 0.5, 25)
    T = 0.25
    w = svi_total_variance(k, 0.02, 0.12, -0.25, 0.03, 0.18)
    iv = np.sqrt(w / T)
    fit = fit_raw_svi(k, iv, T)
    assert fit["status"] == "FIT_OK"
    assert fit["rmse_total_variance"] < 1e-4


def test_ssvi_global_fit_runs_on_synthetic_expiry_slices():
    from qqq_lab.volatility import fit_ssvi_global
    rho, eta, gamma = -0.25, 0.8, 0.5
    k = np.linspace(-0.6, 0.6, 21)
    slices = []
    for T, theta in [(0.10, 0.02), (0.20, 0.04), (0.35, 0.07), (0.60, 0.12)]:
        w = ssvi_total_variance(k, theta, rho, eta, gamma)
        slices.append({"k": k, "iv_decimal": np.sqrt(w / T), "T": T})
    fit = fit_ssvi_global(slices)
    assert fit["status"] == "FIT_OK"
    assert fit["usable_expiries"] == 4



def test_underlying_csv_validates_ohlc_and_marks_zero_carry(tmp_path):
    from qqq_lab.volatility import _load_spot_csv
    path = tmp_path / "qqq.csv"
    pd.DataFrame({
        "date": ["2011-01-03", "2011-01-04"],
        "open": [50, 51], "high": [52, 53], "low": [49, 50],
        "close": [51, 52], "volume": [100, 110], "ticker": ["QQQ", "QQQ"],
    }).to_csv(path, index=False)
    spot = _load_spot_csv(path)
    assert len(spot) == 2
    assert spot["carry_inputs_complete"].eq(False).all()
    assert spot["risk_free_rate"].eq(0).all()
    assert spot["dividend_yield"].eq(0).all()


def test_underlying_csv_rejects_duplicate_dates(tmp_path):
    from qqq_lab.volatility import _load_spot_csv
    path = tmp_path / "qqq.csv"
    pd.DataFrame({"date": ["2011-01-03", "2011-01-03"], "close": [50, 51]}).to_csv(path, index=False)
    import pytest
    with pytest.raises(ValueError, match="duplicate dates"):
        _load_spot_csv(path)


def test_underlying_csv_rejects_invalid_ohlc(tmp_path):
    from qqq_lab.volatility import _load_spot_csv
    path = tmp_path / "qqq.csv"
    pd.DataFrame({
        "date": ["2011-01-03"], "open": [50], "high": [49],
        "low": [48], "close": [50],
    }).to_csv(path, index=False)
    import pytest
    with pytest.raises(ValueError, match="invalid OHLC"):
        _load_spot_csv(path)
