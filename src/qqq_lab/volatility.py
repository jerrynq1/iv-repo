"""Volatility research utilities for QQQ Historical Options Lab Module 3.

The module deliberately distinguishes a strike/expiry exploratory view from a
forward-moneyness volatility surface. SVI/SSVI calibration is only enabled when
an underlying daily close series is supplied.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import hashlib
import json
import math

import numpy as np
import pandas as pd

from .config import (
    DEFAULT_DIVIDEND_YIELD_ANNUAL,
    DEFAULT_RISK_FREE_RATE_ANNUAL,
    RAW_SVI_MAX_NFEV,
)

REQUIRED_COLUMNS = {
    "date", "expiration", "strike", "right", "bid", "ask", "iv", "delta"
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _json_safe(value: Any) -> Any:
    if value is None or value is pd.NA:
        return None
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        x = float(value)
        return x if math.isfinite(x) else None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.strftime("%Y-%m-%d")
    if pd.isna(value):
        return None
    return value.item() if hasattr(value, "item") else value


def prepare_surface_candidates(
    audited: pd.DataFrame,
    *,
    iv_scale: float = 1.0,
    max_spread_pct_mid: float | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Create a non-destructive candidate frame; never edits or drops source rows silently.

    iv_scale=1 means vendor IV is assumed decimal (0.25 = 25%).
    iv_scale=0.01 converts percentage-point input (25 = 25%) to decimal.
    """
    missing = sorted(REQUIRED_COLUMNS - set(audited.columns))
    if missing:
        raise ValueError("Audited Parquet is missing required fields: " + ", ".join(missing))
    if not np.isfinite(iv_scale) or iv_scale <= 0:
        raise ValueError("iv_scale must be a finite positive number")

    df = audited.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["expiration"] = pd.to_datetime(df["expiration"], errors="coerce")
    numeric_cols = [c for c in ["strike", "bid", "ask", "iv", "delta", "volume", "open_interest", "mark", "bid_size", "ask_size"] if c in df]
    for c in numeric_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["right"] = df["right"].astype("string").str.upper()
    df["iv_decimal"] = df["iv"] * float(iv_scale)
    df["iv_pct"] = df["iv_decimal"] * 100.0
    df["dte_calendar"] = (df["expiration"] - df["date"]).dt.days
    df["T_years"] = df["dte_calendar"] / 365.0
    df["mid_price_calc"] = (df["bid"] + df["ask"]) / 2.0
    df["quoted_spread_calc"] = df["ask"] - df["bid"]
    df["spread_pct_mid_calc"] = df["quoted_spread_calc"] / df["mid_price_calc"].where(df["mid_price_calc"] > 0)

    two_sided = df["bid"].gt(0) & df["ask"].gt(0) & df["ask"].ge(df["bid"])
    base = (
        df["date"].notna() & df["expiration"].notna() & df["dte_calendar"].gt(0)
        & df["strike"].gt(0) & df["right"].isin(["C", "P"])
        & df["iv_decimal"].gt(0) & np.isfinite(df["iv_decimal"])
        & two_sided & df["mid_price_calc"].gt(0)
    )
    if "surface_candidate_preliminary" in df.columns:
        base &= df["surface_candidate_preliminary"].fillna(False).astype(bool)
    if max_spread_pct_mid is not None:
        base &= df["spread_pct_mid_calc"].le(float(max_spread_pct_mid))

    df["surface_candidate_module3"] = base
    df["iv_over_100pct_flag_assuming_decimal"] = df["iv_decimal"].gt(1.0)
    df["iv_over_300pct_flag_assuming_decimal"] = df["iv_decimal"].gt(3.0)
    df["mark_outside_quote_flag"] = False
    if "mark" in df.columns:
        df["mark_outside_quote_flag"] = two_sided & ((df["mark"] < df["bid"]) | (df["mark"] > df["ask"]))

    counts = {
        "input_rows": int(len(df)),
        "candidate_rows": int(base.sum()),
        "excluded_no_two_sided_quote": int((~two_sided).sum()),
        "excluded_expired_or_same_day": int((df["dte_calendar"].le(0) | df["dte_calendar"].isna()).sum()),
        "excluded_invalid_iv_or_strike": int((~(df["iv_decimal"].gt(0) & np.isfinite(df["iv_decimal"]) & df["strike"].gt(0))).sum()),
        "candidate_iv_over_100pct_assuming_decimal": int((base & df["iv_decimal"].gt(1)).sum()),
        "candidate_iv_over_300pct_assuming_decimal": int((base & df["iv_decimal"].gt(3)).sum()),
        "candidate_mark_outside_quote": int((base & df["mark_outside_quote_flag"]).sum()),
        "zero_volume_candidates": int((base & df.get("volume", pd.Series(0, index=df.index)).fillna(0).eq(0)).sum()),
        "zero_oi_candidates": int((base & df.get("open_interest", pd.Series(0, index=df.index)).fillna(0).eq(0)).sum()),
    }
    return df.loc[base].copy(), counts


def svi_total_variance(k: np.ndarray | float, a: float, b: float, rho: float, m: float, sigma: float):
    k = np.asarray(k, dtype=float)
    return a + b * (rho * (k - m) + np.sqrt((k - m) ** 2 + sigma ** 2))


def svi_total_variance_with_derivatives(
    k: np.ndarray | float, a: float, b: float, rho: float, m: float, sigma: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return raw-SVI total variance and its exact first/second k derivatives.

    The analytic derivatives avoid cancellation and repeated model evaluations
    in butterfly-grid checks.
    """
    k = np.asarray(k, dtype=float)
    x = k - float(m)
    root = np.hypot(x, float(sigma))
    w = float(a) + float(b) * (float(rho) * x + root)
    wp = float(b) * (float(rho) + x / root)
    wpp = float(b) * float(sigma) ** 2 / np.maximum(root ** 3, np.finfo(float).tiny)
    return w, wp, wpp


def svi_butterfly_g(k: np.ndarray, w: np.ndarray, wp: np.ndarray, wpp: np.ndarray) -> np.ndarray:
    """Gatheral-Jacquier g(k) diagnostic for butterfly arbitrage on a grid."""
    k = np.asarray(k, dtype=float)
    w = np.asarray(w, dtype=float)
    wp = np.asarray(wp, dtype=float)
    wpp = np.asarray(wpp, dtype=float)
    safe_w = np.maximum(w, 1e-12)
    return (1.0 - k * wp / (2.0 * safe_w)) ** 2 - (wp ** 2 / 4.0) * (1.0 / safe_w + 0.25) + 0.5 * wpp


def fit_raw_svi(
    k: np.ndarray,
    iv_decimal: np.ndarray,
    T: float,
    *,
    max_nfev: int = 10000,
    multi_start: bool = True,
) -> dict[str, Any]:
    """Robust raw-SVI fit with deterministic starts and explicit convergence diagnostics.

    Returns INSUFFICIENT_POINTS for sparse slices and never converts missing IV to zero.
    Butterfly checks are finite-grid diagnostics, not a global proof.
    """
    from scipy.optimize import least_squares

    k = np.asarray(k, dtype=float)
    iv = np.asarray(iv_decimal, dtype=float)
    mask = np.isfinite(k) & np.isfinite(iv) & (iv > 0)
    k, iv = k[mask], iv[mask]
    unique = np.unique(k)
    if not np.isfinite(T) or T <= 0 or len(unique) < 7:
        return {
            "status": "INSUFFICIENT_POINTS",
            "n_points": int(len(k)),
            "n_unique_k": int(len(unique)),
            "reason": "nonpositive_or_invalid_maturity" if not np.isfinite(T) or T <= 0 else "fewer_than_7_unique_moneyness_points",
        }

    w_obs = (iv ** 2) * float(T)
    w_min = max(float(np.nanmin(w_obs)), 1e-8)
    w_max = max(float(np.nanmax(w_obs)), w_min * 1.01)
    lower = np.array([1e-8, 1e-6, -0.999, -2.0, 1e-4], dtype=float)
    upper = np.array([max(10.0, w_max * 10), 10.0, 0.999, 2.0, 3.0], dtype=float)
    base_a = max(float(np.nanmin(w_obs)) * 0.5, 1e-5)
    starts = [
        [base_a, 0.15, -0.25, 0.0, 0.20],
        [base_a, 0.30, -0.50, float(np.median(k)), 0.35],
        [base_a, 0.08, 0.00, 0.0, 0.10],
        [base_a, 0.20, 0.35, 0.0, 0.25],
    ] if multi_start else [[base_a, 0.15, -0.25, 0.0, 0.20]]

    attempts = []
    for index, initial in enumerate(starts):
        x0 = np.clip(np.asarray(initial, dtype=float), lower + 1e-8, upper - 1e-8)
        try:
            def residual(p):
                return svi_total_variance(k, *p) - w_obs

            def jacobian(p):
                a0, b0, rho0, m0, sigma0 = p
                x = k - m0
                root = np.sqrt(x*x + sigma0*sigma0)
                safe_root = np.maximum(root, 1e-14)
                return np.column_stack((
                    np.ones_like(k),
                    rho0*x + root,
                    b0*x,
                    b0*(-rho0 - x/safe_root),
                    b0*sigma0/safe_root,
                ))

            result = least_squares(
                residual,
                x0=x0,
                jac=jacobian,
                bounds=(lower, upper),
                loss="soft_l1",
                f_scale=0.01,
                max_nfev=int(max_nfev),
                ftol=1e-10,
                xtol=1e-10,
                gtol=1e-8,
                x_scale="jac",
            )
            score = float(np.mean(np.square(result.fun)))
            attempts.append((score, index, result, None))
            if bool(result.success) and np.all(np.isfinite(result.x)):
                break
        except Exception as exc:
            attempts.append((float("inf"), index, None, f"{type(exc).__name__}: {exc}"))

    valid = [x for x in attempts if x[2] is not None and np.isfinite(x[0])]
    converged = [x for x in valid if bool(x[2].success) and np.all(np.isfinite(x[2].x))]
    if not valid:
        return {
            "status": "FIT_FAILED",
            "n_points": int(len(k)),
            "n_unique_k": int(len(unique)),
            "optimizer_success": False,
            "optimizer_attempts": len(attempts),
            "optimizer_errors": [x[3] for x in attempts if x[3]],
            "reason": "all_optimizer_starts_failed",
        }

    # Prefer a genuinely converged solution. A lower residual from a
    # max_nfev-terminated attempt must not hide a successful start.
    pool = converged or valid
    score, best_start, result, _ = min(pool, key=lambda x: x[0])
    a, b, rho, m, sigma = [float(x) for x in result.x]
    grid_lo = min(-1.5, float(k.min()) - 0.25)
    grid_hi = max(1.5, float(k.max()) + 0.25)
    grid = np.linspace(grid_lo, grid_hi, 1001)
    w, wp, wpp = svi_total_variance_with_derivatives(grid, a, b, rho, m, sigma)
    g = svi_butterfly_g(grid, w, wp, wpp)
    wing = b * (1.0 + abs(rho))
    rmse = float(np.sqrt(np.mean((svi_total_variance(k, *result.x) - w_obs) ** 2)))
    return {
        "status": "FIT_OK" if result.success else "FIT_FAILED",
        "n_points": int(len(k)),
        "n_unique_k": int(len(unique)),
        "a": a, "b": b, "rho": rho, "m": m, "sigma": sigma,
        "rmse_total_variance": rmse,
        "rmse_iv_pp": float(np.sqrt(np.mean((np.sqrt(np.maximum(svi_total_variance(k, *result.x), 1e-12) / T) * 100 - iv * 100) ** 2))),
        "cost": float(result.cost),
        "wing_slope_b_1plus_absrho": float(wing),
        "min_butterfly_g_grid": float(np.nanmin(g)),
        "butterfly_grid_nonnegative": bool(np.nanmin(g) >= -1e-6),
        "positive_total_variance_grid": bool(np.all(w > 0)),
        "wing_slope_below_2": bool(wing < 2.0),
        "arbitrage_grid_status": "PASS_GRID_DIAGNOSTIC" if np.nanmin(g) >= -1e-6 and wing < 2.0 and np.all(w > 0) else "REVIEW_GRID_DIAGNOSTIC",
        "optimizer_success": bool(result.success),
        "optimizer_message": str(result.message),
        "optimizer_nfev": int(result.nfev),
        "optimizer_optimality": float(result.optimality),
        "optimizer_attempts": len(attempts),
        "optimizer_configured_starts": len(starts),
        "optimizer_strategy": "deterministic_adaptive_multi_start_stop_on_first_converged_solution",
        "optimizer_max_nfev": int(max_nfev),
        "optimizer_successful_starts": len(converged),
        "optimizer_returned_starts": len(valid),
        "optimizer_best_start": int(best_start),
        "optimizer_score_mean_squared_total_variance_residual": score,
        "grid_domain": [float(grid_lo), float(grid_hi)],
        "grid_points": int(len(grid)),
    }


def fit_raw_svi_iv_space(
    k: np.ndarray,
    iv_decimal: np.ndarray,
    T: float,
    *,
    max_nfev: int = RAW_SVI_MAX_NFEV,
    multi_start: bool = True,
    grid_points: int = 81,
) -> dict[str, Any]:
    """Calibrate Raw SVI in IV percentage-point space with explicit penalties.

    This is the canonical v0.7.1+ production/sensitivity calibration engine.
    The fit status reports optimizer convergence; butterfly/wing checks remain
    independent diagnostics and are never folded into FIT_OK.
    """
    from scipy.optimize import least_squares

    k = np.asarray(k, dtype=float)
    iv = np.asarray(iv_decimal, dtype=float)
    if k.ndim != 1 or iv.ndim != 1 or k.size != iv.size:
        raise ValueError("k and iv_decimal must be one-dimensional arrays of equal length")
    mask = np.isfinite(k) & np.isfinite(iv) & (iv > 0)
    k, iv = k[mask], iv[mask]
    unique = np.unique(k)
    if not np.isfinite(T) or T <= 0 or len(unique) < 7:
        return {
            "status": "INSUFFICIENT_POINTS",
            "n_points": int(len(k)),
            "n_unique_k": int(len(unique)),
            "reason": "nonpositive_or_invalid_maturity" if not np.isfinite(T) or T <= 0 else "fewer_than_7_unique_moneyness_points",
        }

    w_obs = iv * iv * float(T)
    grid = np.linspace(min(-1.5, float(k.min()) - 0.25), max(1.5, float(k.max()) + 0.25), int(grid_points))
    lower = np.array([1e-8, 1e-6, -0.999, -2.0, 1e-4], dtype=float)
    upper = np.array([max(10.0, float(w_obs.max() * 10)), 10.0, 0.999, 2.0, 3.0], dtype=float)
    base_a = max(float(np.quantile(w_obs, 0.10)) * 0.5, 1e-5)
    starts = [
        np.array([base_a, 0.12, rho0, 0.0, sigma0], dtype=float)
        for rho0, sigma0 in [(-0.45, 0.15), (-0.25, 0.25), (0.0, 0.35), (0.25, 0.25)]
    ] if multi_start else [np.array([base_a, 0.12, -0.25, 0.0, 0.25], dtype=float)]

    def residual(params: np.ndarray) -> np.ndarray:
        a, b, rho, m, sigma = params
        model = svi_total_variance(k, a, b, rho, m, sigma)
        iv_fit = np.sqrt(np.maximum(model, 1e-12) / float(T))
        grid_w, grid_wp, grid_wpp = svi_total_variance_with_derivatives(grid, a, b, rho, m, sigma)
        butterfly = svi_butterfly_g(grid, grid_w, grid_wp, grid_wpp)
        wing = b * (1.0 + abs(rho))
        min_variance = a + b * sigma * math.sqrt(max(1.0 - rho * rho, 0.0))
        return np.r_[
            (iv_fit - iv) * 100.0,
            np.minimum(butterfly, 0.0) * 8.0,
            np.minimum(grid_w, 0.0) * 100.0,
            max(wing - 1.999, 0.0) * 20.0,
            max(-min_variance, 0.0) * 100.0,
        ]

    attempts: list[tuple[float, int, Any, str | None]] = []
    for index, initial in enumerate(starts):
        x0 = np.clip(initial, lower + 1e-8, upper - 1e-8)
        try:
            result = least_squares(
                residual,
                x0=x0,
                bounds=(lower, upper),
                loss="soft_l1",
                f_scale=0.5,
                max_nfev=int(max_nfev),
                ftol=1e-8,
                xtol=1e-8,
                gtol=1e-8,
                x_scale="jac",
            )
            score = float(np.mean(np.square(residual(result.x))))
            attempts.append((score, index, result, None))
            # Adaptive multi-start: keep the deterministic fallback seeds, but
            # stop once a finite, converged primary solution is obtained.
            if bool(result.success) and np.all(np.isfinite(result.x)):
                break
        except Exception as exc:
            attempts.append((float("inf"), index, None, f"{type(exc).__name__}: {exc}"))

    returned = [x for x in attempts if x[2] is not None and np.isfinite(x[0]) and np.all(np.isfinite(x[2].x))]
    converged = [x for x in returned if bool(x[2].success)]
    if not returned:
        return {
            "status": "FIT_FAILED", "n_points": int(len(k)), "n_unique_k": int(len(unique)),
            "optimizer_success": False, "optimizer_attempts": len(attempts),
            "optimizer_successful_starts": 0, "optimizer_returned_starts": 0,
            "optimizer_errors": [x[3] for x in attempts if x[3]],
            "reason": "all_optimizer_starts_failed",
        }

    # Successful convergence takes priority over a nominally lower residual
    # returned by an optimizer that stopped because it exhausted max_nfev.
    pool = converged or returned
    score, best_start, result, _ = min(pool, key=lambda x: x[0])
    a, b, rho, m, sigma = map(float, result.x)
    w_grid, wp, wpp = svi_total_variance_with_derivatives(grid, a, b, rho, m, sigma)
    g = svi_butterfly_g(grid, w_grid, wp, wpp)
    wing = b * (1.0 + abs(rho))
    min_variance = a + b * sigma * math.sqrt(max(1.0 - rho * rho, 0.0))
    fitted_w = svi_total_variance(k, a, b, rho, m, sigma)
    fitted_iv = np.sqrt(np.maximum(fitted_w, 1e-12) / float(T))
    residual_pp = (fitted_iv - iv) * 100.0
    g_min = float(np.nanmin(g))
    g_pass = bool(g_min >= -1e-5 and wing < 2.0 and min_variance >= -1e-8 and np.all(w_grid > 0))
    curve_k = np.linspace(min(-0.8, float(k.min()) - 0.12), max(0.8, float(k.max()) + 0.12), 121)
    curve_w = svi_total_variance(curve_k, a, b, rho, m, sigma)
    finite_params = bool(np.all(np.isfinite(result.x)))
    return {
        "status": "FIT_OK" if bool(result.success) and finite_params else "FIT_FAILED",
        "n_points": int(len(k)), "n_unique_k": int(len(unique)),
        "a": a, "b": b, "rho": rho, "m": m, "sigma": sigma,
        "rmse_total_variance": float(np.sqrt(np.mean((fitted_w - w_obs) ** 2))),
        "rmse_iv_pp": float(np.sqrt(np.mean(residual_pp ** 2))),
        "mae_iv_pp": float(np.mean(np.abs(residual_pp))),
        "cost": float(result.cost),
        "minimum_total_variance_analytic": float(min_variance),
        "wing_slope_b_1plus_absrho": float(wing),
        "min_butterfly_g_grid": g_min,
        "butterfly_grid_nonnegative": bool(g_min >= -1e-5),
        "positive_total_variance_grid": bool(np.all(w_grid > 0)),
        "wing_slope_below_2": bool(wing < 2.0),
        "arbitrage_grid_status": "PASS_GRID_DIAGNOSTIC" if g_pass else "REVIEW_GRID_DIAGNOSTIC",
        "optimizer_success": bool(result.success),
        "optimizer_message": str(result.message),
        "optimizer_nfev": int(result.nfev),
        "optimizer_optimality": float(result.optimality),
        "optimizer_attempts": len(attempts),
        "optimizer_successful_starts": len(converged),
        "optimizer_returned_starts": len(returned),
        "optimizer_best_start": int(best_start),
        "optimizer_score_mean_squared_penalized_residual": score,
        "optimizer_errors": [x[3] for x in attempts if x[3]],
        "grid_domain": [float(grid.min()), float(grid.max())],
        "grid_points": int(len(grid)),
        "curve": {"k": curve_k.tolist(), "iv_pct": (np.sqrt(np.maximum(curve_w, 0.0) / float(T)) * 100.0).tolist()},
        "observations": {
            "k": k.tolist(), "iv_pct": (iv * 100.0).tolist(),
            "fitted_iv_pct": (fitted_iv * 100.0).tolist(), "residual_pp": residual_pp.tolist(),
        },
        "parameters": {"a": a, "b": b, "rho": rho, "m": m, "sigma": sigma},
        "calibration_objective": "IV percentage-point residuals with soft-L1 loss and explicit butterfly/variance/wing penalties",
    }


def ssvi_total_variance(k: np.ndarray | float, theta: float, rho: float, eta: float, gamma: float):
    k = np.asarray(k, dtype=float)
    theta = float(theta)
    phi = eta / (theta ** gamma * (1.0 + theta) ** (1.0 - gamma))
    return 0.5 * theta * (1.0 + rho * phi * k + np.sqrt((phi * k + rho) ** 2 + 1.0 - rho ** 2))


def fit_ssvi_global(slices: list[dict[str, Any]]) -> dict[str, Any]:
    """Fit one SSVI rho/eta/gamma set across expiry slices with observable ATM points."""
    from scipy.optimize import least_squares

    usable = []
    for sl in slices:
        k = np.asarray(sl.get("k", []), dtype=float)
        iv = np.asarray(sl.get("iv_decimal", []), dtype=float)
        T = float(sl.get("T", 0))
        mask = np.isfinite(k) & np.isfinite(iv) & (iv > 0)
        k, iv = k[mask], iv[mask]
        if T <= 0 or len(np.unique(k)) < 7 or k.min() > 0 or k.max() < 0:
            continue
        w = iv ** 2 * T
        order = np.argsort(k)
        theta = float(np.interp(0.0, k[order], w[order]))
        if theta > 0:
            usable.append({"k": k, "w": w, "theta": theta, "T": T})
    if len(usable) < 3:
        return {"status": "INSUFFICIENT_EXPIRIES", "usable_expiries": len(usable)}

    def residual(p):
        rho, eta, gamma = p
        parts = []
        for sl in usable:
            model = ssvi_total_variance(sl["k"], sl["theta"], rho, eta, gamma)
            parts.append(model - sl["w"])
        return np.concatenate(parts)

    result = least_squares(residual, x0=[-0.25, 0.8, 0.5], bounds=([-0.999, 1e-6, 0.0], [0.999, 10.0, 1.0]), loss="soft_l1", f_scale=0.01, max_nfev=20000, x_scale="jac")
    rho, eta, gamma = [float(x) for x in result.x]
    expiry_diag = []
    all_calendar = True
    for sl in usable:
        theta, T = sl["theta"], sl["T"]
        phi = eta / (theta ** gamma * (1 + theta) ** (1 - gamma))
        cond1 = theta * phi * (1 + abs(rho)) < 4.0
        cond2 = theta * (phi ** 2) * (1 + abs(rho)) <= 4.0
        expiry_diag.append({"T": T, "theta": theta, "phi": phi, "ssvi_cond_theta_phi": bool(cond1), "ssvi_cond_theta_phi2": bool(cond2)})
    # Compare fitted total variance across maturities on a common k grid.
    ordered = sorted(usable, key=lambda s: s["T"])
    grid = np.linspace(-1.0, 1.0, 301)
    prev = None
    for sl in ordered:
        now = ssvi_total_variance(grid, sl["theta"], rho, eta, gamma)
        if prev is not None and np.any(now < prev - 1e-8):
            all_calendar = False
        prev = now
    return {
        "status": "FIT_OK" if result.success else "FIT_FAILED",
        "rho": rho, "eta": eta, "gamma": gamma,
        "usable_expiries": len(usable),
        "rmse_total_variance": float(np.sqrt(np.mean(residual(result.x) ** 2))),
        "ssvi_butterfly_sufficient_conditions_grid": bool(all(x["ssvi_cond_theta_phi"] and x["ssvi_cond_theta_phi2"] for x in expiry_diag)),
        "calendar_monotone_grid": bool(all_calendar),
        "expiry_diagnostics": expiry_diag,
        "note": "Numerical diagnostics on observed theta range; not a formal proof outside the calibrated domain.",
    }


def _load_spot_csv(path: str | Path | None) -> pd.DataFrame | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Spot CSV not found: {p}")
    spot = pd.read_csv(p)
    required = {"date", "close"}
    if not required.issubset(spot.columns):
        raise ValueError("Underlying CSV requires columns: date, close")
    supplied_rate = "risk_free_rate" in spot.columns
    supplied_dividend = "dividend_yield" in spot.columns
    spot["date"] = pd.to_datetime(spot["date"], errors="coerce")
    spot["close"] = pd.to_numeric(spot["close"], errors="coerce")
    if supplied_rate:
        rate_values = pd.to_numeric(spot["risk_free_rate"], errors="coerce").replace([np.inf, -np.inf], np.nan)
        spot["risk_free_rate_from_csv"] = rate_values.notna()
        spot["risk_free_rate"] = rate_values.fillna(DEFAULT_RISK_FREE_RATE_ANNUAL)
    else:
        spot["risk_free_rate_from_csv"] = False
        spot["risk_free_rate"] = DEFAULT_RISK_FREE_RATE_ANNUAL
    if supplied_dividend:
        dividend_values = pd.to_numeric(spot["dividend_yield"], errors="coerce").replace([np.inf, -np.inf], np.nan)
        spot["dividend_yield_from_csv"] = dividend_values.notna()
        spot["dividend_yield"] = dividend_values.fillna(DEFAULT_DIVIDEND_YIELD_ANNUAL)
    else:
        spot["dividend_yield_from_csv"] = False
        spot["dividend_yield"] = DEFAULT_DIVIDEND_YIELD_ANNUAL
    spot.attrs["risk_free_rate_column_supplied"] = supplied_rate
    spot.attrs["dividend_yield_column_supplied"] = supplied_dividend
    spot = spot.dropna(subset=["date", "close"]).drop_duplicates("date", keep="last")
    if (spot["close"] <= 0).any():
        raise ValueError("Underlying close prices must be positive")
    return spot


def run_volatility_pipeline(
    audited_parquet: str | Path,
    audit_summary_path: str | Path,
    output_dir: str | Path,
    *,
    iv_scale: float = 1.0,
    max_spread_pct_mid: float | None = None,
    underlying_csv: str | Path | None = None,
    days_in_year: float = 365.0,
    calibrate_models: bool = True,
) -> dict[str, Any]:
    """Load audited Parquet and produce daily JSON shards + fit reports.

    Set ``calibrate_models=False`` when a canonical downstream recalibration
    stage will immediately replace the provisional model fits. This avoids
    spending time fitting the same expiries twice during the main release build.
    """
    audited_parquet = Path(audited_parquet)
    audit_summary_path = Path(audit_summary_path)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    audited = pd.read_parquet(audited_parquet, engine="pyarrow")
    candidates, counts = prepare_surface_candidates(audited, iv_scale=iv_scale, max_spread_pct_mid=max_spread_pct_mid)
    if candidates.empty:
        raise ValueError("No Module 3 candidates after quote/date/IV screening")

    spot = _load_spot_csv(underlying_csv)
    spot_available = spot is not None
    if spot is not None:
        candidates = candidates.merge(spot, on="date", how="left", validate="many_to_one")
        candidates["forward"] = candidates["close"] * np.exp((candidates["risk_free_rate"] - candidates["dividend_yield"]) * candidates["T_years"])
        candidates["log_moneyness"] = np.log(candidates["strike"] / candidates["forward"])

    daily_dir = output / "days"
    if daily_dir.exists():
        import shutil
        shutil.rmtree(daily_dir)
    daily_dir.mkdir(parents=True, exist_ok=True)

    day_manifest = []
    svi_rows = []
    ssvi_rows = []
    for date_value, day in candidates.groupby("date", sort=True):
        date_key = date_value.strftime("%Y-%m-%d")
        expiries_payload = []
        ssvi_slices = []
        for expiry_value, grp in day.groupby("expiration", sort=True):
            expiry_key = expiry_value.strftime("%Y-%m-%d")
            dte = int((expiry_value - date_value).days)
            atm_mask = grp["delta"].abs().sub(0.5).abs().le(0.10)
            atm_rows = grp.loc[atm_mask]
            call_atm = atm_rows.loc[atm_rows["right"].eq("C"), "iv_pct"].median()
            put_atm = atm_rows.loc[atm_rows["right"].eq("P"), "iv_pct"].median()
            atm_proxy = atm_rows["iv_pct"].median() if len(atm_rows) else np.nan
            call_25 = grp.loc[grp["right"].eq("C") & grp["delta"].between(0.20, 0.30), "iv_pct"].median()
            put_25 = grp.loc[grp["right"].eq("P") & grp["delta"].between(-0.30, -0.20), "iv_pct"].median()
            rr25_proxy = put_25 - call_25 if pd.notna(put_25) and pd.notna(call_25) else np.nan
            bf25_proxy = ((put_25 + call_25) / 2.0 - atm_proxy) if pd.notna(put_25) and pd.notna(call_25) and pd.notna(atm_proxy) else np.nan
            expiry_payload = {
                "expiration": expiry_key, "dte": dte,
                "atm_iv_delta_proxy_pct": _json_safe(atm_proxy),
                "call_atm_iv_delta_proxy_pct": _json_safe(call_atm),
                "put_atm_iv_delta_proxy_pct": _json_safe(put_atm),
                "rr25_source_delta_proxy_pp": _json_safe(rr25_proxy),
                "bf25_source_delta_proxy_pp": _json_safe(bf25_proxy),
                "candidate_count": int(len(grp)),
                "smile": {},
                "svi": None,
            }
            for right in ["C", "P"]:
                rg = grp.loc[grp["right"].eq(right)].sort_values("strike")
                expiry_payload["smile"][right] = [
                    {"strike": _json_safe(r.strike), "iv_pct": _json_safe(r.iv_pct), "delta": _json_safe(r.delta),
                     "volume": _json_safe(getattr(r, "volume", None)), "open_interest": _json_safe(getattr(r, "open_interest", None)),
                     "spread_pct_mid": _json_safe(getattr(r, "spread_pct_mid_calc", None)),
                     "review_flag": bool(getattr(r, "has_any_review_flag", False))}
                    for r in rg.itertuples(index=False)
                ]

            if spot_available and calibrate_models:
                spot_grp = grp.dropna(subset=["forward", "log_moneyness"])
                if not spot_grp.empty:
                    # Median across Call/Put at each strike: avoid double-counting paired contracts.
                    smile = spot_grp.groupby("strike", as_index=False).agg(
                        iv_decimal=("iv_decimal", "median"), log_moneyness=("log_moneyness", "median")
                    ).sort_values("log_moneyness")
                    if len(smile) >= 7:
                        svi_fit = fit_raw_svi(smile["log_moneyness"].to_numpy(), smile["iv_decimal"].to_numpy(), dte / days_in_year)
                        expiry_payload["svi"] = svi_fit
                        svi_rows.append({"date": date_key, "expiration": expiry_key, "dte": dte, **svi_fit})
                        ssvi_slices.append({"k": smile["log_moneyness"].to_numpy(), "iv_decimal": smile["iv_decimal"].to_numpy(), "T": dte / days_in_year})
            elif spot_available and not calibrate_models:
                expiry_payload["svi"] = {"status": "NOT_RUN_PENDING_CANONICAL_CALIBRATION"}

            expiries_payload.append(expiry_payload)
        day_has_spot = bool("log_moneyness" in day.columns and day["log_moneyness"].notna().any())
        if not day_has_spot:
            ssvi_fit = {"status": "SKIPPED_NO_MATCHED_UNDERLYING"}
        elif not calibrate_models:
            ssvi_fit = {"status": "NOT_RUN_PENDING_CANONICAL_CALIBRATION"}
        else:
            ssvi_fit = fit_ssvi_global(ssvi_slices)
        ssvi_rows.append({"date": date_key, **ssvi_fit})
        underlying_meta = None
        if spot_available:
            matched = day.dropna(subset=["close"]).iloc[0] if day["close"].notna().any() else None
            if matched is not None:
                underlying_meta = {
                    "ticker": "QQQ",
                    "close": _json_safe(matched["close"]),
                    "risk_free_rate": _json_safe(matched["risk_free_rate"]),
                    "dividend_yield": _json_safe(matched["dividend_yield"]),
                    "risk_free_rate_source": "CSV_DAILY_INPUT" if bool(matched.get("risk_free_rate_from_csv", False)) else "USER_SUPPLIED_DEFAULT_APPROXIMATION",
                    "dividend_yield_source": "CSV_DAILY_INPUT" if bool(matched.get("dividend_yield_from_csv", False)) else "USER_SUPPLIED_DEFAULT_APPROXIMATION",
                    "carry_source": "CSV_DAILY_INPUT" if bool(matched.get("risk_free_rate_from_csv", False)) and bool(matched.get("dividend_yield_from_csv", False)) else "MIXED_CSV_AND_DEFAULT" if bool(matched.get("risk_free_rate_from_csv", False)) or bool(matched.get("dividend_yield_from_csv", False)) else "USER_SUPPLIED_DEFAULT_APPROXIMATION",
                }
        day_payload = {
            "date": date_key,
            "candidate_count": int(len(day)),
            "underlying": underlying_meta,
            "surface_axis": "log_forward_moneyness" if day_has_spot else "strike",
            "underlying_rows": int(day["close"].notna().sum()) if "close" in day.columns else 0,
            "expirations": expiries_payload,
            "surface_points": [
                {"strike": _json_safe(r.strike), "dte": int(r.dte_calendar), "iv_pct": _json_safe(r.iv_pct),
                 "right": str(r.right), "log_moneyness": _json_safe(getattr(r, "log_moneyness", np.nan)),
                 "spread_pct_mid": _json_safe(getattr(r, "spread_pct_mid_calc", None)),
                 "review_flag": bool(getattr(r, "has_any_review_flag", False)),
                 "delta": _json_safe(getattr(r, "delta", None))}
                for r in day.itertuples(index=False)
            ],
            "ssvi": ssvi_fit,
        }
        day_path = daily_dir / f"{date_key}.json"
        day_path.write_text(json.dumps(_json_safe(day_payload), ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        day_manifest.append({"date": date_key, "candidate_count": int(len(day)), "file": f"days/{date_key}.json", "size_bytes": day_path.stat().st_size, "sha256": _sha256(day_path)})

    audit = json.loads(audit_summary_path.read_text(encoding="utf-8"))
    iv_note = "decimal assumption (0.25 = 25%); vendor convention still requires independent confirmation" if iv_scale == 1.0 else f"vendor raw IV multiplied by {iv_scale}; verify vendor convention"
    manifest = {
        "module_version": "1.1.2", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": {"file": audited_parquet.name, "sha256": _sha256(audited_parquet), "audit_status": audit.get("overall_status", "UNKNOWN")},
        "dataset": {"input_rows": int(len(audited)), "candidate_rows": counts["candidate_rows"], "snapshot_count": len(day_manifest), "date_min": day_manifest[0]["date"], "date_max": day_manifest[-1]["date"]},
        "screening": counts,
        "method": {
            "iv_scale": iv_scale, "iv_unit_note": iv_note,
            "time_basis": f"calendar DTE / {days_in_year}",
            "quote_filter": "positive non-crossed two-sided bid/ask; no OI or volume floor",
            "max_spread_pct_mid": max_spread_pct_mid,
            "atm_proxy": "median IV where |abs(source Delta)-0.50| <= 0.10; not spot-derived ATM",
            "underlying_available": spot_available,
            "model_calibration_in_export_stage": bool(calibrate_models),
            "surface_axis": "log_forward_moneyness" if spot_available else "strike",
            "forward_formula": "F = spot * exp((risk_free_rate - dividend_yield) * T)" if spot_available else None,
            "risk_free_rate_default_annual_decimal": DEFAULT_RISK_FREE_RATE_ANNUAL,
            "dividend_yield_default_annual_decimal": DEFAULT_DIVIDEND_YIELD_ANNUAL,
            "risk_free_rate_column_supplied": bool(spot.attrs.get("risk_free_rate_column_supplied")) if spot_available else None,
            "dividend_yield_column_supplied": bool(spot.attrs.get("dividend_yield_column_supplied")) if spot_available else None,
            "rate_dividend_note": (
                "Per-date CSV risk_free_rate/dividend_yield columns are used when supplied; missing columns/values fall back to user-supplied constant research approximations r=0.0005 and q=0.0094. Rates are continuously compounded annual decimals, not verified historical daily curves."
                if spot_available else "Underlying/forward series not supplied; SVI/SSVI disabled."
            ),
        },
        "days": day_manifest,
    }
    (output / "manifest.json").write_text(json.dumps(_json_safe(manifest), ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    reports = output / "reports"
    reports.mkdir(exist_ok=True)
    pd.DataFrame(svi_rows).to_csv(reports / "svi_fit_diagnostics.csv", index=False)
    pd.DataFrame(ssvi_rows).to_csv(reports / "ssvi_fit_diagnostics.csv", index=False)
    (reports / "module3_summary.json").write_text(json.dumps(_json_safe(manifest), ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    summary_md = [
        "# Module 3 — Volatility Surface Research Summary", "",
        f"- Input rows: {len(audited):,}", f"- Module 3 candidates: {counts['candidate_rows']:,}",
        f"- Snapshots with candidate rows: {len(day_manifest):,}", f"- IV scaling: {iv_scale} ({iv_note})",
        f"- Underlying CSV supplied: {spot_available}",
        f"- Surface axis: {'log-forward-moneyness' if spot_available else 'strike (exploratory; not moneyness)'}", "",
        "## Screening", "",
    ] + [f"- {k}: {v:,}" for k, v in counts.items()] + [
        "", "## Interpretation limits", "",
        "- Two-sided quotes are a structural screen, not proof of quote freshness or executable liquidity.",
        "- Zero OI and zero volume are retained; neither is used as a filter.",
        "- Same-day and expired contracts are not included in positive-DTE surface candidates.",
        "- Delta-near-0.50 IV is an ATM proxy only; source Delta convention has not been independently validated.",
        "- IV is scaled according to the explicit notebook setting; vendor units are not independently confirmed.",
        "- SVI/SSVI fits vendor IV observations, not independently repriced option mid quotes.",
        "- Numerical arbitrage diagnostics on a finite grid are warnings/checks, not a formal global proof.",
    ]
    (reports / "module3_summary.md").write_text("\n".join(summary_md), encoding="utf-8")
    return manifest
