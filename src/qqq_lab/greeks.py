"""Vectorized Black-Scholes-Merton pricing and Greeks for vanilla options.

Conventions:
- Rates, dividend yields and volatility are annual decimals.
- T is calendar time-to-expiry in years (ACT/365 in Module 4).
- Theta is calendar-time passage (the conventional annualized theta),
  with theta_per_day = theta_per_year / 365.
- Vega is reported both per 1.00 volatility and per 1 volatility point.
- Rho is reported both per 1.00 rate and per 1 percentage point.
"""
from __future__ import annotations

import numpy as np
from scipy.special import ndtr

DAYS_IN_YEAR = 365.0


def _arr(value):
    return np.asarray(value)


def bsm_price_and_greeks(spot, strike, time_years, rate, dividend_yield, iv, right):
    """Return vectorized BSM prices/Greeks and row-level calculation statuses.

    Inputs broadcast using NumPy rules. ``right`` accepts C/Call and P/Put.
    Invalid or expired rows remain NaN; no missing input is imputed.
    """
    s, k, t, r, q, sigma, cp = np.broadcast_arrays(
        _arr(spot).astype(float), _arr(strike).astype(float),
        _arr(time_years).astype(float), _arr(rate).astype(float),
        _arr(dividend_yield).astype(float), _arr(iv).astype(float),
        _arr(right).astype(str),
    )
    shape = s.shape
    out = {name: np.full(shape, np.nan, dtype=float) for name in (
        "theoretical_price", "delta", "gamma", "theta_per_year", "theta_per_day",
        "vega_per_1_00_vol", "vega_per_1_vol_point", "rho_per_1_00_rate",
        "rho_per_1_rate_point", "d1", "d2",
    )}
    status = np.full(shape, "OK", dtype=object)
    finite = np.isfinite(s) & np.isfinite(k) & np.isfinite(t) & np.isfinite(r) & np.isfinite(q) & np.isfinite(sigma)
    status[~finite] = "MISSING_OR_NONFINITE_INPUT"
    m = finite & (s <= 0); status[m] = "INVALID_SPOT"
    m = finite & (s > 0) & (k <= 0); status[m] = "INVALID_STRIKE"
    m = finite & (s > 0) & (k > 0) & (sigma <= 0); status[m] = "INVALID_IV"
    m = finite & (s > 0) & (k > 0) & (sigma > 0) & (t <= 0); status[m] = "EXPIRY_ON_OR_BEFORE_SNAPSHOT"
    m = ~np.isin(cp, ["C", "P", "CALL", "PUT"]); status[m] = "INVALID_OPTION_RIGHT"
    valid = status == "OK"
    if not np.any(valid):
        out["calculation_status"] = status
        return out

    sv, kv, tv, rv, qv, vv = s[valid], k[valid], t[valid], r[valid], q[valid], sigma[valid]
    is_call = np.isin(cp[valid], ["C", "CALL"])
    sqrt_t = np.sqrt(tv)
    d1 = (np.log(sv / kv) + (rv - qv + 0.5 * vv * vv) * tv) / (vv * sqrt_t)
    d2 = d1 - vv * sqrt_t
    disc_q = np.exp(-qv * tv)
    disc_r = np.exp(-rv * tv)
    pdf = np.exp(-0.5 * d1 * d1) / np.sqrt(2.0 * np.pi)
    n_d1 = ndtr(d1)
    n_md1 = ndtr(-d1)
    n_d2 = ndtr(d2)
    n_md2 = ndtr(-d2)

    price = np.where(is_call, sv * disc_q * n_d1 - kv * disc_r * n_d2,
                     kv * disc_r * n_md2 - sv * disc_q * n_md1)
    delta = np.where(is_call, disc_q * n_d1, disc_q * (n_d1 - 1.0))
    gamma = disc_q * pdf / (sv * vv * sqrt_t)
    theta_common = -(sv * disc_q * pdf * vv) / (2.0 * sqrt_t)
    theta_call = theta_common - rv * kv * disc_r * n_d2 + qv * sv * disc_q * n_d1
    theta_put = theta_common + rv * kv * disc_r * n_md2 - qv * sv * disc_q * n_md1
    theta = np.where(is_call, theta_call, theta_put)
    vega = sv * disc_q * pdf * sqrt_t
    rho = np.where(is_call, kv * tv * disc_r * n_d2, -kv * tv * disc_r * n_md2)

    values = {
        "theoretical_price": price, "delta": delta, "gamma": gamma,
        "theta_per_year": theta, "theta_per_day": theta / DAYS_IN_YEAR,
        "vega_per_1_00_vol": vega, "vega_per_1_vol_point": vega / 100.0,
        "rho_per_1_00_rate": rho, "rho_per_1_rate_point": rho / 100.0,
        "d1": d1, "d2": d2,
    }
    for name, values_array in values.items():
        out[name][valid] = values_array
    out["calculation_status"] = status
    return out


def calculate_bsm_greeks(*args, **kwargs):
    """Alias retained as a discoverable public calculation entry point."""
    return bsm_price_and_greeks(*args, **kwargs)
