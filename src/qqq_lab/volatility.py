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


def svi_butterfly_g(k: np.ndarray, w: np.ndarray, wp: np.ndarray, wpp: np.ndarray) -> np.ndarray:
    """Gatheral-Jacquier g(k) diagnostic for butterfly arbitrage on a grid."""
    k = np.asarray(k, dtype=float)
    w = np.asarray(w, dtype=float)
    wp = np.asarray(wp, dtype=float)
    wpp = np.asarray(wpp, dtype=float)
    safe_w = np.maximum(w, 1e-12)
    return (1.0 - k * wp / (2.0 * safe_w)) ** 2 - (wp ** 2 / 4.0) * (1.0 / safe_w + 0.25) + 0.5 * wpp


def fit_raw_svi(k: np.ndarray, iv_decimal: np.ndarray, T: float) -> dict[str, Any]:
    """Robust raw-SVI fit to vendor IV total variance; grid checks are diagnostics, not proof."""
    from scipy.optimize import least_squares

    k = np.asarray(k, dtype=float)
    iv = np.asarray(iv_decimal, dtype=float)
    mask = np.isfinite(k) & np.isfinite(iv) & (iv > 0)
    k, iv = k[mask], iv[mask]
    if T <= 0 or len(np.unique(k)) < 7:
        return {"status": "INSUFFICIENT_POINTS", "n_points": int(len(k))}
    w_obs = (iv ** 2) * float(T)
    lower = [1e-8, 1e-6, -0.999, -2.0, 1e-4]
    upper = [max(10.0, float(np.nanmax(w_obs) * 10)), 10.0, 0.999, 2.0, 3.0]
    x0 = [max(float(np.nanmin(w_obs)) * 0.5, 1e-5), 0.15, -0.25, 0.0, 0.20]
    result = least_squares(
        lambda p: svi_total_variance(k, *p) - w_obs,
        x0=np.clip(x0, np.array(lower) + 1e-8, np.array(upper) - 1e-8),
        bounds=(lower, upper), loss="soft_l1", f_scale=0.01, max_nfev=10000,
    )
    a, b, rho, m, sigma = [float(x) for x in result.x]
    grid = np.linspace(min(-1.5, float(k.min()) - 0.25), max(1.5, float(k.max()) + 0.25), 501)
    w = svi_total_variance(grid, a, b, rho, m, sigma)
    h = 1e-4
    wp = (svi_total_variance(grid + h, a, b, rho, m, sigma) - svi_total_variance(grid - h, a, b, rho, m, sigma)) / (2*h)
    wpp = (svi_total_variance(grid + h, a, b, rho, m, sigma) - 2*w + svi_total_variance(grid - h, a, b, rho, m, sigma)) / h**2
    g = svi_butterfly_g(grid, w, wp, wpp)
    wing = b * (1.0 + abs(rho))
    rmse = float(np.sqrt(np.mean((svi_total_variance(k, *result.x) - w_obs) ** 2)))
    return {
        "status": "FIT_OK" if result.success else "FIT_FAILED",
        "n_points": int(len(k)), "a": a, "b": b, "rho": rho, "m": m, "sigma": sigma,
        "rmse_total_variance": rmse, "cost": float(result.cost),
        "wing_slope_b_1plus_absrho": float(wing),
        "min_butterfly_g_grid": float(np.nanmin(g)),
        "positive_total_variance_grid": bool(np.all(w > 0)),
        "butterfly_grid_nonnegative": bool(np.nanmin(g) >= -1e-6),
        "wing_slope_below_2": bool(wing < 2.0),
        "arbitrage_grid_status": "PASS_GRID_DIAGNOSTIC" if np.nanmin(g) >= -1e-6 and wing < 2.0 and np.all(w > 0) else "REVIEW_GRID_DIAGNOSTIC",
        "optimizer_success": bool(result.success),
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

    result = least_squares(residual, x0=[-0.25, 0.8, 0.5], bounds=([-0.999, 1e-6, 0.0], [0.999, 10.0, 1.0]), loss="soft_l1", f_scale=0.01, max_nfev=20000)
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
    """Load and validate date-keyed QQQ OHLC/close and optional carry inputs."""
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Spot CSV not found: {p}")
    spot = pd.read_csv(p)
    required = {"date", "close"}
    if not required.issubset(spot.columns):
        raise ValueError("Underlying CSV requires columns: date, close")
    spot["date"] = pd.to_datetime(spot["date"], errors="coerce").dt.normalize()
    numeric = [c for c in ["open", "high", "low", "close", "volume", "risk_free_rate", "dividend_yield"] if c in spot]
    for c in numeric:
        spot[c] = pd.to_numeric(spot[c], errors="coerce")
    if spot["date"].isna().any():
        raise ValueError("Underlying CSV contains invalid or blank dates")
    if spot["date"].duplicated().any():
        examples = spot.loc[spot["date"].duplicated(keep=False), "date"].dt.strftime("%Y-%m-%d").unique()[:5]
        raise ValueError("Underlying CSV contains duplicate dates: " + ", ".join(examples))
    if spot["close"].isna().any() or (spot["close"] <= 0).any():
        raise ValueError("Underlying close prices must be present and positive")
    ohlc = {"open", "high", "low", "close"}
    if ohlc.issubset(spot.columns):
        bad = (
            (spot["high"] < spot[["open", "low", "close"]].max(axis=1))
            | (spot["low"] > spot[["open", "high", "close"]].min(axis=1))
            | (spot[["open", "high", "low", "close"]] <= 0).any(axis=1)
        )
        if bad.any():
            raise ValueError(f"Underlying CSV contains {int(bad.sum())} invalid OHLC rows")
    has_rate = "risk_free_rate" in spot.columns and spot["risk_free_rate"].notna().all()
    has_dividend = "dividend_yield" in spot.columns and spot["dividend_yield"].notna().all()
    if "risk_free_rate" not in spot:
        spot["risk_free_rate"] = 0.0
    if "dividend_yield" not in spot:
        spot["dividend_yield"] = 0.0
    spot["risk_free_rate"] = pd.to_numeric(spot["risk_free_rate"], errors="coerce")
    spot["dividend_yield"] = pd.to_numeric(spot["dividend_yield"], errors="coerce")
    carry_complete = bool(has_rate and has_dividend)
    if not carry_complete:
        # Do not mix partial carry observations with silent zero defaults.
        spot["risk_free_rate"] = 0.0
        spot["dividend_yield"] = 0.0
    spot["carry_inputs_complete"] = carry_complete
    spot["carry_assumption"] = "OBSERVED_RATE_AND_DIVIDEND" if carry_complete else "ZERO_CARRY_ASSUMPTION"
    return spot.sort_values("date").reset_index(drop=True)


def enrich_volatility_export_with_underlying(
    output_dir: str | Path,
    underlying_csv: str | Path,
    *,
    days_in_year: float = 365.0,
) -> dict[str, Any]:
    """Join QQQ daily OHLC into an existing Module 3 export and rebuild forward-moneyness fits.

    If rate/dividend inputs are absent, zero carry is explicit and all resulting
    forward/SVI/SSVI outputs remain assumption-based diagnostics, not verified forwards.
    """
    output = Path(output_dir)
    manifest_path = output / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Module 3 manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    spot = _load_spot_csv(underlying_csv)
    if spot is None:
        raise ValueError("Underlying CSV is required")
    spot_by_date = {r.date.strftime("%Y-%m-%d"): r for r in spot.itertuples(index=False)}
    svi_rows, ssvi_rows = [], []
    matched_dates, unmatched_dates, matched_rows = [], [], 0
    zero_carry = not bool(spot["carry_inputs_complete"].all())

    for entry in manifest["days"]:
        date_key = entry["date"]
        path = output / entry["file"]
        payload = json.loads(path.read_text(encoding="utf-8"))
        row = spot_by_date.get(date_key)
        if row is None:
            unmatched_dates.append(date_key)
            payload["surface_axis"] = "strike"
            payload["underlying"] = None
            payload["forward_assumption"] = "NO_MATCHED_UNDERLYING"
            payload["ssvi"] = {"status": "SKIPPED_NO_MATCHED_UNDERLYING"}
            for point in payload.get("surface_points", []):
                point["log_moneyness"] = None
                point["forward"] = None
            for expiry in payload.get("expirations", []):
                expiry["svi"] = {"status": "SKIPPED_NO_MATCHED_UNDERLYING"}
            path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
            entry.update({"size_bytes": path.stat().st_size, "sha256": _sha256(path)})
            continue

        matched_dates.append(date_key)
        close = float(row.close)
        payload["underlying_rows"] = 1
        payload["underlying"] = {
            "ticker": str(getattr(row, "ticker", "QQQ")),
            "date": date_key,
            "open": _json_safe(getattr(row, "open", None)),
            "high": _json_safe(getattr(row, "high", None)),
            "low": _json_safe(getattr(row, "low", None)),
            "close": close,
            "volume": _json_safe(getattr(row, "volume", None)),
        }
        payload["forward_assumption"] = "ZERO_CARRY_ASSUMPTION" if zero_carry else "OBSERVED_RATE_AND_DIVIDEND"
        for point in payload.get("surface_points", []):
            T = float(point["dte"]) / float(days_in_year)
            # Each snapshot's daily rate/yield is joined from the same date.
            r = float(getattr(row, "risk_free_rate", 0.0))
            q = float(getattr(row, "dividend_yield", 0.0))
            forward = close * math.exp((r - q) * T)
            point["forward"] = forward
            point["log_moneyness"] = math.log(float(point["strike"]) / forward) if float(point["strike"]) > 0 else None
        payload["surface_axis"] = "log_forward_moneyness"
        matched_rows += int(payload.get("candidate_count", 0))
        # Add moneyness to smile rows and explicit, convention-labelled RR/BF diagnostics.
        for expiry in payload.get("expirations", []):
            T_exp = float(expiry["dte"]) / float(days_in_year)
            r_exp = float(getattr(row, "risk_free_rate", 0.0))
            q_exp = float(getattr(row, "dividend_yield", 0.0))
            f_exp = close * math.exp((r_exp - q_exp) * T_exp)
            for side in ("C", "P"):
                for quote in expiry.get("smile", {}).get(side, []):
                    quote["forward"] = f_exp
                    quote["log_moneyness"] = math.log(float(quote["strike"]) / f_exp)
            calls = [x["iv_pct"] for x in expiry.get("smile", {}).get("C", []) if x.get("delta") is not None and 0.20 <= float(x["delta"]) <= 0.30]
            puts = [x["iv_pct"] for x in expiry.get("smile", {}).get("P", []) if x.get("delta") is not None and -0.30 <= float(x["delta"]) <= -0.20]
            if calls and puts:
                call25, put25 = float(np.median(calls)), float(np.median(puts))
                expiry["rr25_call_minus_put_source_delta_proxy_pp"] = call25 - put25
                expiry["rr25_put_minus_call_source_delta_proxy_pp"] = put25 - call25
                atm = expiry.get("atm_iv_delta_proxy_pct")
                expiry["bf25_source_delta_proxy_pp"] = (call25 + put25) / 2.0 - float(atm) if atm is not None else None
            else:
                expiry["rr25_call_minus_put_source_delta_proxy_pp"] = None
                expiry["rr25_put_minus_call_source_delta_proxy_pp"] = None
            expiry["delta_convention_status"] = "SOURCE_DELTA_UNVERIFIED"

        for expiry in payload.get("expirations", []):
            expiry["svi"] = {
                "status": "PENDING_V0_7_CALIBRATION",
                "n_points": len({float(p["strike"]) for p in payload.get("surface_points", []) if p.get("dte") == expiry["dte"]}),
                "input_axis": "log_forward_moneyness",
            }
            svi_rows.append({"date": date_key, "expiration": expiry["expiration"], "dte": expiry["dte"], **expiry["svi"]})
        ssvi_fit = {
            "status": "PENDING_V0_8_CALIBRATION",
            "usable_expiries": 0,
            "interpretation_status": "NOT_RUN",
        }
        payload["ssvi"] = ssvi_fit
        ssvi_rows.append({"date": date_key, **ssvi_fit})
        path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        entry.update({"size_bytes": path.stat().st_size, "sha256": _sha256(path)})

    underlying_copy = output / "qqq_underlying_daily.csv"
    spot.to_csv(underlying_copy, index=False)
    carry_status = "ZERO_CARRY_ASSUMPTION" if zero_carry else "OBSERVED_RATE_AND_DIVIDEND"
    manifest["module_version"] = "0.5.0"
    manifest["method"].update({
        "underlying_available": bool(matched_dates),
        "underlying_ticker": "QQQ",
        "underlying_match_count": len(matched_dates),
        "underlying_unmatched_snapshot_dates": unmatched_dates,
        "underlying_coverage_pct": 100.0 * len(matched_dates) / max(1, len(manifest["days"])),
        "underlying_ohlc_validated": True,
        "carry_status": carry_status,
        "rate_dividend_note": (
            "Observed continuously compounded annual decimals from CSV."
            if not zero_carry else
            "CSV did not provide complete risk_free_rate and dividend_yield; zero carry (r=0, q=0) used. Forward is a spot proxy, not independently verified."
        ),
        "forward_formula": "F = S * exp((r - q) * T)",
        "surface_axis": "log_forward_moneyness" if matched_dates else "strike",
        "calibration_enabled": False,
        "delta_convention_status": "SOURCE_DELTA_UNVERIFIED",
    })
    manifest["dataset"]["underlying_matched_snapshot_count"] = len(matched_dates)
    manifest["dataset"]["underlying_matched_candidate_rows"] = matched_rows
    manifest["dataset"]["underlying_date_min"] = spot["date"].min().strftime("%Y-%m-%d")
    manifest["dataset"]["underlying_date_max"] = spot["date"].max().strftime("%Y-%m-%d")
    manifest["underlying_source"] = {
        "file": underlying_copy.name,
        "rows": int(len(spot)),
        "sha256": _sha256(underlying_copy),
        "date_min": spot["date"].min().strftime("%Y-%m-%d"),
        "date_max": spot["date"].max().strftime("%Y-%m-%d"),
        "columns": list(spot.columns),
    }
    (output / "reports").mkdir(exist_ok=True)
    pd.DataFrame(svi_rows).to_csv(output / "reports" / "svi_fit_diagnostics.csv", index=False)
    pd.DataFrame(ssvi_rows).to_csv(output / "reports" / "ssvi_fit_diagnostics.csv", index=False)
    qa = {
        "status": "PASS" if not unmatched_dates else "REVIEW",
        "ticker": "QQQ",
        "rows": int(len(spot)),
        "duplicate_dates": 0,
        "ohlc_validation": "PASS",
        "snapshot_dates": len(manifest["days"]),
        "matched_snapshot_dates": len(matched_dates),
        "unmatched_snapshot_dates": unmatched_dates,
        "coverage_pct": 100.0 * len(matched_dates) / max(1, len(manifest["days"])),
        "carry_status": carry_status,
        "notes": [
            "Underlying dates are matched exactly by calendar date.",
            "No forward fill or interpolation is performed.",
            "If carry inputs are absent, F=S is used under an explicit zero-carry assumption.",
            "SVI/SSVI outputs are exploratory until rate/dividend inputs and vendor conventions are independently validated.",
        ],
    }
    (output / "reports" / "underlying_data_qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    (output / "reports" / "module3_summary.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    summary = output / "reports" / "module3_summary.md"
    previous = summary.read_text(encoding="utf-8") if summary.exists() else "# Module 3 Summary"
    summary.write_text(previous + "\\n\\n## QQQ Underlying Integration v0.5.0\\n\\n" +
        f"- Matched snapshot dates: {len(matched_dates)}/{len(manifest['days'])}\\n" +
        f"- Coverage: {qa['coverage_pct']:.2f}%\\n- Carry: {carry_status}\\n" +
        "- Forward formula: F = S exp((r-q)T); no date interpolation.\\n" +
        "- SVI/SSVI are exploratory until carry and vendor conventions are verified.\\n", encoding="utf-8")
    return {"manifest": manifest, "qa": qa, "svi_fit_rows": len(svi_rows), "ssvi_fit_rows": len(ssvi_rows)}


def run_volatility_pipeline(
    audited_parquet: str | Path,
    audit_summary_path: str | Path,
    output_dir: str | Path,
    *,
    iv_scale: float = 1.0,
    max_spread_pct_mid: float | None = None,
    underlying_csv: str | Path | None = None,
    days_in_year: float = 365.0,
    enable_calibration: bool = False,
) -> dict[str, Any]:
    """Load audited Parquet and produce daily JSON shards + fit reports."""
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
                "rr25_put_minus_call_source_delta_proxy_pp": _json_safe(rr25_proxy),
                "rr25_call_minus_put_source_delta_proxy_pp": _json_safe(-rr25_proxy) if pd.notna(rr25_proxy) else None,
                "bf25_source_delta_proxy_pp": _json_safe(bf25_proxy),
                "delta_convention_status": "SOURCE_DELTA_UNVERIFIED",
                "candidate_count": int(len(grp)),
                "smile": {},
                "svi": None,
            }
            for right in ["C", "P"]:
                rg = grp.loc[grp["right"].eq(right)].sort_values("strike")
                expiry_payload["smile"][right] = [
                    {"strike": _json_safe(r.strike), "iv_pct": _json_safe(r.iv_pct), "delta": _json_safe(r.delta),
                     "log_moneyness": _json_safe(getattr(r, "log_moneyness", np.nan)),
                     "forward": _json_safe(getattr(r, "forward", np.nan)),
                     "volume": _json_safe(getattr(r, "volume", None)), "open_interest": _json_safe(getattr(r, "open_interest", None)),
                     "spread_pct_mid": _json_safe(getattr(r, "spread_pct_mid_calc", None)),
                     "review_flag": bool(getattr(r, "has_any_review_flag", False))}
                    for r in rg.itertuples(index=False)
                ]

            if spot_available and enable_calibration:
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
            elif spot_available:
                expiry_payload["svi"] = {"status": "PENDING_V0_7_CALIBRATION"}
                svi_rows.append({"date": date_key, "expiration": expiry_key, "dte": dte, **expiry_payload["svi"]})

            expiries_payload.append(expiry_payload)
        day_has_spot = bool("log_moneyness" in day.columns and day["log_moneyness"].notna().any())
        ssvi_fit = (
            fit_ssvi_global(ssvi_slices) if day_has_spot and enable_calibration
            else {"status": "PENDING_V0_8_CALIBRATION"} if day_has_spot
            else {"status": "SKIPPED_NO_MATCHED_UNDERLYING"}
        )
        ssvi_rows.append({"date": date_key, **ssvi_fit})
        day_payload = {
            "date": date_key,
            "candidate_count": int(len(day)),
            "surface_axis": "log_forward_moneyness" if day_has_spot else "strike",
            "underlying_rows": int(day["close"].notna().sum()) if "close" in day.columns else 0,
            "underlying": ({
                "ticker": "QQQ", "date": date_key,
                "open": _json_safe(day["open"].dropna().iloc[0]) if "open" in day and day["open"].notna().any() else None,
                "high": _json_safe(day["high"].dropna().iloc[0]) if "high" in day and day["high"].notna().any() else None,
                "low": _json_safe(day["low"].dropna().iloc[0]) if "low" in day and day["low"].notna().any() else None,
                "close": _json_safe(day["close"].dropna().iloc[0]) if "close" in day and day["close"].notna().any() else None,
                "volume": _json_safe(day["volume"].dropna().iloc[0]) if "volume" in day and day["volume"].notna().any() else None,
            } if "close" in day and day["close"].notna().any() else None),
            "forward_assumption": "ZERO_CARRY_ASSUMPTION" if spot_available and not bool(spot["carry_inputs_complete"].all()) else ("OBSERVED_RATE_AND_DIVIDEND" if spot_available else "NO_MATCHED_UNDERLYING"),
            "expirations": expiries_payload,
            "surface_points": [
                {"strike": _json_safe(r.strike), "dte": int(r.dte_calendar), "iv_pct": _json_safe(r.iv_pct),
                 "right": str(r.right), "forward": _json_safe(getattr(r, "forward", np.nan)),
                 "log_moneyness": _json_safe(getattr(r, "log_moneyness", np.nan))}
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
        "module_version": "0.5.0", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": {"file": audited_parquet.name, "sha256": _sha256(audited_parquet), "audit_status": audit.get("overall_status", "UNKNOWN")},
        "dataset": {"input_rows": int(len(audited)), "candidate_rows": counts["candidate_rows"], "snapshot_count": len(day_manifest), "date_min": day_manifest[0]["date"], "date_max": day_manifest[-1]["date"]},
        "screening": counts,
        "method": {"iv_scale": iv_scale, "iv_unit_note": iv_note, "time_basis": f"calendar DTE / {days_in_year}", "quote_filter": "positive non-crossed two-sided bid/ask; no OI or volume floor", "max_spread_pct_mid": max_spread_pct_mid, "atm_proxy": "median IV where |abs(source Delta)-0.50| <= 0.10; not spot-derived ATM", "underlying_available": bool(spot_available and candidates["close"].notna().any()), "surface_axis": "log_forward_moneyness" if spot_available else "strike", "forward_formula": "F = spot * exp((risk_free_rate - dividend_yield) * T)" if spot_available else None, "carry_status": ("ZERO_CARRY_ASSUMPTION" if spot_available and not bool(spot["carry_inputs_complete"].all()) else "OBSERVED_RATE_AND_DIVIDEND") if spot_available else "NO_UNDERLYING", "underlying_ohlc_validated": bool(spot_available), "rate_dividend_note": ("CSV does not provide complete risk_free_rate and dividend_yield; r=0 and q=0 are assumed. Forward is a spot proxy, not independently verified." if spot_available and not bool(spot["carry_inputs_complete"].all()) else "CSV rates/yields are continuously compounded annual decimals." ) if spot_available else "Underlying/forward series not supplied; SVI/SSVI disabled.", "calibration_enabled": bool(enable_calibration), "delta_convention_status": "SOURCE_DELTA_UNVERIFIED"},
        "days": day_manifest,
    }
    if spot is not None:
        matched_dates = sorted(set(candidates.loc[candidates["close"].notna(), "date"].dt.strftime("%Y-%m-%d")))
        all_dates = [x["date"] for x in day_manifest]
        manifest["method"]["underlying_match_count"] = len(matched_dates)
        manifest["method"]["underlying_coverage_pct"] = 100.0 * len(matched_dates) / max(1, len(all_dates))
        manifest["method"]["underlying_unmatched_snapshot_dates"] = sorted(set(all_dates) - set(matched_dates))
        manifest["dataset"]["underlying_matched_snapshot_count"] = len(matched_dates)
        manifest["dataset"]["underlying_matched_candidate_rows"] = int(candidates["close"].notna().sum())
        underlying_path = Path(underlying_csv)
        manifest["underlying_source"] = {
            "file": underlying_path.name,
            "rows": int(len(spot)),
            "sha256": _sha256(underlying_path),
            "date_min": spot["date"].min().strftime("%Y-%m-%d"),
            "date_max": spot["date"].max().strftime("%Y-%m-%d"),
            "columns": list(spot.columns),
        }
    (output / "manifest.json").write_text(json.dumps(_json_safe(manifest), ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    reports = output / "reports"
    reports.mkdir(exist_ok=True)
    if spot is not None:
        matched = int(manifest["method"].get("underlying_match_count", 0))
        total_snapshots = int(manifest["dataset"]["snapshot_count"])
        qa_report = {
            "status": "PASS" if matched == total_snapshots else "REVIEW",
            "ticker": "QQQ",
            "rows": int(len(spot)),
            "duplicate_dates": 0,
            "ohlc_validation": "PASS",
            "snapshot_dates": total_snapshots,
            "matched_snapshot_dates": matched,
            "unmatched_snapshot_dates": manifest["method"].get("underlying_unmatched_snapshot_dates", []),
            "coverage_pct": manifest["method"].get("underlying_coverage_pct", 0.0),
            "carry_status": manifest["method"].get("carry_status"),
            "iv_observation_review": {
                "candidate_rows": counts["candidate_rows"],
                "iv_over_100pct_assuming_decimal": counts["candidate_iv_over_100pct_assuming_decimal"],
                "iv_over_300pct_assuming_decimal": counts["candidate_iv_over_300pct_assuming_decimal"],
                "removed_automatically": 0,
            },
            "notes": [
                "Underlying dates are matched exactly by calendar date.",
                "No forward fill or interpolation is performed.",
                "If carry inputs are absent or incomplete, r=0 and q=0 are used explicitly.",
                "Delta convention and vendor IV scale still require independent verification.",
            ],
        }
        (reports / "underlying_data_qa.json").write_text(json.dumps(qa_report, ensure_ascii=False, indent=2), encoding="utf-8")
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
