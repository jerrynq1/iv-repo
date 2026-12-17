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


def test_underlying_csv_uses_canonical_carry_defaults_and_explicit_overrides(tmp_path):
    from qqq_lab.config import DEFAULT_RISK_FREE_RATE_ANNUAL, DEFAULT_DIVIDEND_YIELD_ANNUAL, RAW_SVI_MAX_NFEV
    assert RAW_SVI_MAX_NFEV == 2000
    from qqq_lab.volatility import _load_spot_csv

    default_path = tmp_path / 'underlying_default.csv'
    pd.DataFrame({'date': ['2011-01-03'], 'close': [56.0]}).to_csv(default_path, index=False)
    default_spot = _load_spot_csv(default_path)
    assert np.isclose(default_spot.loc[0, 'risk_free_rate'], DEFAULT_RISK_FREE_RATE_ANNUAL)
    assert np.isclose(default_spot.loc[0, 'dividend_yield'], DEFAULT_DIVIDEND_YIELD_ANNUAL)
    assert default_spot.attrs['risk_free_rate_column_supplied'] is False
    assert default_spot.attrs['dividend_yield_column_supplied'] is False
    assert bool(default_spot.loc[0, 'risk_free_rate_from_csv']) is False
    assert bool(default_spot.loc[0, 'dividend_yield_from_csv']) is False

    override_path = tmp_path / 'underlying_override.csv'
    pd.DataFrame({
        'date': ['2011-01-03', '2011-01-04'],
        'close': [56.0, 57.0],
        'risk_free_rate': [0.01, np.nan],
        'dividend_yield': [0.02, 0.03],
    }).to_csv(override_path, index=False)
    override_spot = _load_spot_csv(override_path)
    assert np.isclose(override_spot.loc[0, 'risk_free_rate'], 0.01)
    assert np.isclose(override_spot.loc[1, 'risk_free_rate'], DEFAULT_RISK_FREE_RATE_ANNUAL)
    assert np.isclose(override_spot.loc[1, 'dividend_yield'], 0.03)
    assert bool(override_spot.loc[0, 'risk_free_rate_from_csv']) is True
    assert bool(override_spot.loc[1, 'risk_free_rate_from_csv']) is False
    assert bool(override_spot.loc[1, 'dividend_yield_from_csv']) is True


def test_shared_iv_space_svi_engine_fits_synthetic_smile():
    from qqq_lab.volatility import fit_raw_svi_iv_space

    k = np.linspace(-0.5, 0.5, 25)
    maturity = 0.25
    total_variance = svi_total_variance(k, 0.02, 0.12, -0.25, 0.03, 0.18)
    iv = np.sqrt(total_variance / maturity)
    fit = fit_raw_svi_iv_space(k, iv, maturity)
    assert fit['status'] == 'FIT_OK'
    assert fit['rmse_iv_pp'] < 1e-3
    assert fit['optimizer_successful_starts'] >= 1
    assert fit['optimizer_returned_starts'] == fit['optimizer_attempts']
    assert len(fit['observations']['k']) == len(k)
