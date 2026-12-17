"""Build quality-screened Raw SVI fits using the shared IV-space engine.

Original market observations remain in each daily shard. The quality screen is
applied only to calibration inputs. This stage uses the same canonical carry
configuration as the Parquet-to-JSON exporter; SSVI is finalized in the next
pipeline step by recalibrate_ssvi_v071.py.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qqq_lab.config import (  # noqa: E402
    DEFAULT_DIVIDEND_YIELD_ANNUAL,
    DEFAULT_RISK_FREE_RATE_ANNUAL,
    DAYS_IN_YEAR,
    RAW_SVI_MAX_NFEV,
)
from qqq_lab.volatility import (  # noqa: E402
    _load_spot_csv,
    fit_raw_svi_iv_space,
)

DATA = ROOT / "assets/data/volatility"
DAYS = DATA / "days"
CSV = ROOT / "inputs/QQQ_underlying_daily.csv"
MIN_DTE = 7
IV_MIN = 0.03
IV_MAX = 2.0
MAX_SPREAD = 0.25
FORCE_RECALIBRATE = os.environ.get("QQQ_FORCE_RECALIBRATE", "0") == "1"
CALIBRATION_ENGINE_ID = "raw_svi_iv_space_v1.1.1_nfev2000"


def _write_day(path: Path, day: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(day, separators=(",", ":"), ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )


def _fit_svi(k: np.ndarray, iv: np.ndarray, maturity: float) -> dict[str, Any]:
    return fit_raw_svi_iv_space(
        k, iv, maturity, max_nfev=RAW_SVI_MAX_NFEV, multi_start=True, grid_points=81
    )


def _screen_points(
    expiry: dict[str, Any],
    *,
    forward: float,
    maturity_days: int,
    counters: dict[str, int],
) -> tuple[np.ndarray, np.ndarray]:
    by_strike: dict[float, list[tuple[float, float]]] = {}
    for side in ("C", "P"):
        for point in expiry.get("smile", {}).get(side, []):
            counters["raw_points"] += 1
            try:
                strike = float(point["strike"])
            except (KeyError, TypeError, ValueError):
                counters["excluded_invalid_strike"] += 1
                continue
            if not math.isfinite(strike) or strike <= 0:
                counters["excluded_invalid_strike"] += 1
                continue

            log_moneyness = math.log(strike / forward)
            point["forward"] = forward
            point["log_moneyness"] = log_moneyness

            if bool(point.get("review_flag", False)):
                counters["excluded_review_flag"] += 1
                continue
            try:
                iv_pct = float(point["iv_pct"])
            except (TypeError, ValueError, KeyError):
                counters["excluded_iv_bounds"] += 1
                continue
            if not math.isfinite(iv_pct) or not (IV_MIN * 100 <= iv_pct <= IV_MAX * 100):
                counters["excluded_iv_bounds"] += 1
                continue
            try:
                spread = float(point.get("spread_pct_mid"))
            except (TypeError, ValueError):
                spread = math.inf
            if not math.isfinite(spread) or spread > MAX_SPREAD:
                counters["excluded_spread"] += 1
                continue
            if maturity_days < MIN_DTE:
                counters["excluded_dte_lt_7"] += 1
                continue
            by_strike.setdefault(strike, []).append((log_moneyness, iv_pct / 100.0))

    ordered = sorted(by_strike.items())
    k_values = np.asarray(
        [float(np.median([item[0] for item in values])) for _, values in ordered],
        dtype=float,
    )
    iv_values = np.asarray(
        [float(np.median([item[1] for item in values])) for _, values in ordered],
        dtype=float,
    )
    counters["eligible_points"] += len(ordered)
    return k_values, iv_values


def _load_spot_map() -> tuple[dict[str, dict[str, Any]], dict[str, bool]]:
    if not CSV.exists():
        raise FileNotFoundError(f"Missing canonical underlying input: {CSV}")
    spot = _load_spot_csv(CSV)
    spot["date"] = pd.to_datetime(spot["date"]).dt.strftime("%Y-%m-%d")
    spot_map: dict[str, dict[str, Any]] = {}
    for row in spot.itertuples(index=False):
        spot_map[str(row.date)] = {
            "close": float(row.close),
            "risk_free_rate": float(row.risk_free_rate),
            "dividend_yield": float(row.dividend_yield),
            "risk_free_rate_from_csv": bool(row.risk_free_rate_from_csv),
            "dividend_yield_from_csv": bool(row.dividend_yield_from_csv),
        }
    source_flags = {
        "risk_free_rate_column_supplied": bool(spot.attrs.get("risk_free_rate_column_supplied")),
        "dividend_yield_column_supplied": bool(spot.attrs.get("dividend_yield_column_supplied")),
    }
    return spot_map, source_flags


def main() -> None:
    if not DAYS.is_dir():
        raise SystemExit(f"Missing daily JSON directory: {DAYS}")
    spot_map, source_flags = _load_spot_map()
    manifest_path = DATA / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    all_svi: list[dict[str, Any]] = []
    all_ssvi: list[dict[str, Any]] = []
    filter_totals = {
        "raw_points": 0,
        "eligible_points": 0,
        "excluded_review_flag": 0,
        "excluded_iv_bounds": 0,
        "excluded_spread": 0,
        "excluded_dte_lt_7": 0,
        "excluded_invalid_strike": 0,
    }

    day_paths = sorted(DAYS.glob("*.json"))
    for day_index, path in enumerate(day_paths, start=1):
        day = json.loads(path.read_text(encoding="utf-8"))
        if day_index == 1 or day_index % 10 == 0 or day_index == len(day_paths):
            print(f"[Raw SVI] {day_index}/{len(day_paths)} snapshots: {path.name}", flush=True)
        date_value = str(day["date"])
        underlying = spot_map.get(date_value)
        expiries = day.get("expirations", [])

        if underlying is None:
            day["underlying"] = None
            day["surface_axis"] = "strike"
            day["calibration"] = {"status": "SKIPPED_NO_UNDERLYING"}
            day["ssvi"] = {"status": "SKIPPED_NO_UNDERLYING", "usable_expiries": 0}
            for expiry in expiries:
                expiry["svi"] = {
                    "status": "SKIPPED_NO_UNDERLYING",
                    "reason": "no_exact_date_underlying_close",
                }
                all_svi.append({
                    "date": date_value, "expiration": expiry.get("expiration"),
                    "dte": expiry.get("dte"), "status": "SKIPPED_NO_UNDERLYING",
                })
            all_ssvi.append({"date": date_value, "status": "SKIPPED_NO_UNDERLYING"})
            _write_day(path, day)
            continue

        close = underlying["close"]
        rate = underlying["risk_free_rate"]
        dividend = underlying["dividend_yield"]
        calibration_screen = {
            "min_dte": MIN_DTE,
            "iv_decimal_min": IV_MIN,
            "iv_decimal_max": IV_MAX,
            "max_spread_pct_mid": MAX_SPREAD,
            "exclude_review_flag": True,
        }
        previous_calibration = day.get("calibration", {})
        try:
            previous_rate = float(previous_calibration.get("risk_free_rate"))
            previous_dividend = float(previous_calibration.get("dividend_yield"))
        except (TypeError, ValueError):
            previous_rate = previous_dividend = math.nan
        already_screened = (
            previous_calibration.get("calibration_screen") == calibration_screen
            and math.isclose(previous_rate, rate, rel_tol=0, abs_tol=1e-12)
            and math.isclose(previous_dividend, dividend, rel_tol=0, abs_tol=1e-12)
            and previous_calibration.get("calibration_engine_id") == CALIBRATION_ENGINE_ID
        )
        if already_screened and not FORCE_RECALIBRATE:
            for expiry in expiries:
                fit = expiry.get("svi", {})
                all_svi.append({
                    "date": date_value, "expiration": expiry.get("expiration"),
                    "dte": expiry.get("dte"), "status": fit.get("status"),
                    "n_points": fit.get("n_points", 0),
                    "rmse_iv_pp": fit.get("rmse_iv_pp"),
                    "mae_iv_pp": fit.get("mae_iv_pp"),
                    "min_butterfly_g_grid": fit.get("min_butterfly_g_grid"),
                    "arbitrage_grid_status": fit.get("arbitrage_grid_status"),
                    "reason": fit.get("reason"),
                })
            all_ssvi.append({"date": date_value, **{
                key: (day.get("ssvi") or {}).get(key)
                for key in ("status", "usable_expiries", "rmse_iv_pp", "calendar_monotone_grid", "ssvi_butterfly_sufficient_conditions_grid")
            }})
            for expiry in expiries:
                for side in ("C", "P"):
                    for point in expiry.get("smile", {}).get(side, []):
                        filter_totals["raw_points"] += 1
                        iv_value = point.get("iv_pct")
                        spread_value = point.get("spread_pct_mid")
                        if point.get("review_flag", False):
                            filter_totals["excluded_review_flag"] += 1
                        elif iv_value is None or not isinstance(iv_value, (int, float)) or not math.isfinite(iv_value) or not (IV_MIN * 100 <= iv_value <= IV_MAX * 100):
                            filter_totals["excluded_iv_bounds"] += 1
                        elif spread_value is None or not isinstance(spread_value, (int, float)) or not math.isfinite(spread_value) or spread_value > MAX_SPREAD:
                            filter_totals["excluded_spread"] += 1
                        elif int(expiry.get("dte", 0)) < MIN_DTE:
                            filter_totals["excluded_dte_lt_7"] += 1
                fit = expiry.get("svi", {})
                filter_totals["eligible_points"] += int(fit.get("n_points", 0) or 0)
            continue

        for expiry in expiries:
            dte = int(expiry.get("dte", 0))
            maturity = dte / DAYS_IN_YEAR
            forward = close * math.exp((rate - dividend) * maturity)
            k_values, iv_values = _screen_points(
                expiry,
                forward=forward,
                maturity_days=dte,
                counters=filter_totals,
            )
            if len(k_values) >= 7 and maturity > 0:
                svi_fit = _fit_svi(k_values, iv_values, maturity)
            else:
                svi_fit = {
                    "status": "INSUFFICIENT_POINTS",
                    "n_points": int(len(k_values)),
                    "reason": "fewer_than_7_quality_screened_strikes" if len(k_values) < 7 else "nonpositive_maturity",
                }
            expiry["svi"] = svi_fit
            all_svi.append({
                "date": date_value, "expiration": expiry.get("expiration"),
                "dte": dte, "status": svi_fit.get("status"),
                "n_points": svi_fit.get("n_points", 0),
                "rmse_iv_pp": svi_fit.get("rmse_iv_pp"),
                "mae_iv_pp": svi_fit.get("mae_iv_pp"),
                "min_butterfly_g_grid": svi_fit.get("min_butterfly_g_grid"),
                "arbitrage_grid_status": svi_fit.get("arbitrage_grid_status"),
                "reason": svi_fit.get("reason"),
            })

        # SSVI is deliberately not fitted here: recalibrate_ssvi_v071.py is
        # the single canonical SSVI optimizer stage in the release pipeline.
        ssvi_fit = {"status": "PENDING_CANONICAL_SSVI_RECALIBRATION"}
        day["ssvi"] = ssvi_fit
        day["surface_axis"] = "log_forward_moneyness"
        day["underlying"] = {
            "ticker": "QQQ", "close": close,
            "risk_free_rate": rate, "dividend_yield": dividend,
            "risk_free_rate_source": "CSV_DAILY_INPUT" if underlying["risk_free_rate_from_csv"] else "USER_SUPPLIED_DEFAULT_APPROXIMATION",
            "dividend_yield_source": "CSV_DAILY_INPUT" if underlying["dividend_yield_from_csv"] else "USER_SUPPLIED_DEFAULT_APPROXIMATION",
            "carry_source": "CSV_DAILY_INPUT" if underlying["risk_free_rate_from_csv"] and underlying["dividend_yield_from_csv"] else "MIXED_CSV_AND_DEFAULT" if underlying["risk_free_rate_from_csv"] or underlying["dividend_yield_from_csv"] else "USER_SUPPLIED_DEFAULT_APPROXIMATION",
        }
        day["calibration"] = {
            "status": "CALIBRATED",
            "calibration_engine_id": CALIBRATION_ENGINE_ID,
            "underlying_close": close,
            "forward_model": "F=S*exp((r-q)T)",
            "risk_free_rate": rate,
            "dividend_yield": dividend,
            "carry_basis": "Per-rate daily CSV provenance recorded separately; missing values use explicit user-supplied defaults",
            "risk_free_rate_source": day["underlying"]["risk_free_rate_source"],
            "dividend_yield_source": day["underlying"]["dividend_yield_source"],
            "time_basis": "ACT/365 calendar DTE",
            "calibration_screen": calibration_screen,
        }
        for point in day.get("surface_points", []):
            try:
                strike = float(point["strike"])
                point_dte = float(point["dte"])
            except (KeyError, TypeError, ValueError):
                continue
            if not math.isfinite(strike) or strike <= 0 or not math.isfinite(point_dte) or point_dte <= 0:
                continue
            point_forward = close * math.exp((rate - dividend) * point_dte / DAYS_IN_YEAR)
            point["forward"] = point_forward
            point["log_moneyness"] = math.log(strike / point_forward)

        all_ssvi.append({
            "date": date_value, "status": ssvi_fit.get("status"),
            "usable_expiries": ssvi_fit.get("usable_expiries"),
            "rmse_iv_pp": ssvi_fit.get("rmse_iv_pp"),
            "calendar_monotone_grid": ssvi_fit.get("calendar_monotone_grid"),
            "ssvi_butterfly_sufficient_conditions_grid": ssvi_fit.get("ssvi_butterfly_sufficient_conditions_grid"),
        })
        _write_day(path, day)

    screening = {
        "min_dte_calendar_days": MIN_DTE,
        "iv_decimal_min": IV_MIN,
        "iv_decimal_max": IV_MAX,
        "max_spread_pct_mid": MAX_SPREAD,
        "exclude_existing_review_flag": True,
    }
    method = manifest.setdefault("method", {})
    method.update({
        "calibration_engine": "Shared quality-screened Raw SVI IV-space engine; SSVI recalibrated with constrained global fit",
        "calibration_engine_id": CALIBRATION_ENGINE_ID,
        "raw_svi_max_nfev": RAW_SVI_MAX_NFEV,
        "calibration_screen": screening,
        "calibration_note": "Original market observations are preserved. The screen applies only to calibration subsets; exclusions are counted in reports.",
        "risk_free_rate_default_annual_decimal": DEFAULT_RISK_FREE_RATE_ANNUAL,
        "dividend_yield_default_annual_decimal": DEFAULT_DIVIDEND_YIELD_ANNUAL,
        "risk_free_rate_column_supplied": source_flags["risk_free_rate_column_supplied"],
        "dividend_yield_column_supplied": source_flags["dividend_yield_column_supplied"],
        "rate_dividend_note": (
            "Per-date CSV carry columns are used when present. Missing columns or values fall back to the explicit user-supplied constant approximations r=0.0005 and q=0.0094; these are not verified daily historical curves."
        ),
        "carry_status": "CSV_DAILY_INPUT_OR_USER_SUPPLIED_DEFAULT_APPROXIMATION",
        "carry_basis": "Per-date CSV inputs where present, otherwise user-supplied constant 2011 research approximations",
    })
    manifest["module_version"] = "1.1.2"
    manifest["calibration_summary"] = {
        "raw_svi_expiry_fits": len(all_svi),
        "raw_svi_fit_ok": sum(row["status"] == "FIT_OK" for row in all_svi),
        "raw_svi_fit_failed": sum(row["status"] == "FIT_FAILED" for row in all_svi),
        "raw_svi_insufficient": sum(row["status"] == "INSUFFICIENT_POINTS" for row in all_svi),
        "raw_svi_skipped_no_underlying": sum(row["status"] == "SKIPPED_NO_UNDERLYING" for row in all_svi),
        "raw_svi_butterfly_grid_pass": sum(row.get("arbitrage_grid_status") == "PASS_GRID_DIAGNOSTIC" for row in all_svi),
        "raw_svi_butterfly_grid_review": sum(row.get("arbitrage_grid_status") == "REVIEW_GRID_DIAGNOSTIC" for row in all_svi),
        "ssvi_snapshots": len(all_ssvi),
        "ssvi_fit_ok": sum(row.get("status") == "FIT_OK" for row in all_ssvi),
        "ssvi_fit_failed": sum(row.get("status") == "FIT_FAILED" for row in all_ssvi),
        "ssvi_skipped_no_underlying": sum(row.get("status") == "SKIPPED_NO_UNDERLYING" for row in all_ssvi),
        "ssvi_calendar_pass": sum(row.get("calendar_monotone_grid") is True for row in all_ssvi),
        "ssvi_butterfly_sufficient_pass": sum(row.get("ssvi_butterfly_sufficient_conditions_grid") is True for row in all_ssvi),
        "screening": filter_totals,
    }
    for entry in manifest.get("days", []):
        shard = DATA / entry["file"]
        if shard.exists():
            entry["size_bytes"] = shard.stat().st_size
            entry["sha256"] = hashlib.sha256(shard.read_bytes()).hexdigest()

    reports = DATA / "reports"
    reports.mkdir(exist_ok=True)
    pd.DataFrame(all_svi).to_csv(reports / "svi_fit_diagnostics.csv", index=False)
    pd.DataFrame(all_ssvi).to_csv(reports / "ssvi_fit_diagnostics.csv", index=False)
    (reports / "calibration_summary.json").write_text(
        json.dumps(manifest["calibration_summary"], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    manifest["generated_at_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )
    print(json.dumps(manifest["calibration_summary"], indent=2))


if __name__ == "__main__":
    main()
