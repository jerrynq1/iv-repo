"""P2 research validation for QQQ Module 3.

All outputs are descriptive diagnostics. Walk-forward is a one-snapshot-ahead
carry-forward surface-shape benchmark; it is not a trading strategy or proof
of forecasting skill.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from .config import RAW_SVI_MAX_NFEV
from .volatility import fit_raw_svi_iv_space, svi_total_variance, svi_butterfly_g, svi_total_variance_with_derivatives, ssvi_total_variance


SENSITIVITY_CONFIGS = [
    {"name": "baseline", "min_dte": 7, "iv_min": 0.03, "iv_max": 2.00, "max_spread_pct_mid": 0.25},
    {"name": "spread_tight_15pct", "min_dte": 7, "iv_min": 0.03, "iv_max": 2.00, "max_spread_pct_mid": 0.15},
    {"name": "spread_loose_50pct", "min_dte": 7, "iv_min": 0.03, "iv_max": 2.00, "max_spread_pct_mid": 0.50},
    {"name": "iv_cap_150pct", "min_dte": 7, "iv_min": 0.03, "iv_max": 1.50, "max_spread_pct_mid": 0.25},
    {"name": "min_dte_14", "min_dte": 14, "iv_min": 0.03, "iv_max": 2.00, "max_spread_pct_mid": 0.25},
    {"name": "iv_floor_5pct", "min_dte": 7, "iv_min": 0.05, "iv_max": 2.00, "max_spread_pct_mid": 0.25},
]


def _read_days(days_dir: Path) -> list[dict[str, Any]]:
    days = []
    seen_dates: set[str] = set()
    for path in sorted(days_dir.glob("*.json")):
        with path.open(encoding="utf-8") as f:
            day = json.load(f)
        date_value = day.get("date")
        if not isinstance(date_value, str) or not date_value:
            raise ValueError(f"Daily shard has no ISO date field: {path}")
        if date_value in seen_dates:
            raise ValueError(f"Duplicate snapshot date in daily JSON shards: {date_value}")
        if not isinstance(day.get("expirations", []), list):
            raise ValueError(f"Invalid expirations array in daily JSON shard: {path}")
        seen_dates.add(date_value)
        day["_source_path"] = str(path)
        days.append(day)
    return days


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _slice_points(expiry: dict[str, Any], config: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, int]:
    by_strike: dict[float, list[tuple[float, float]]] = {}
    raw_count = 0
    dte = int(expiry.get("dte", 0))
    if dte < int(config["min_dte"]):
        return np.array([]), np.array([]), sum(len(expiry.get("smile", {}).get(s, [])) for s in ("C", "P"))
    for side in ("C", "P"):
        for point in expiry.get("smile", {}).get(side, []):
            raw_count += 1
            iv_pct = point.get("iv_pct")
            spread = point.get("spread_pct_mid")
            try:
                iv = float(iv_pct) / 100.0
                spread = float(spread)
                strike = float(point["strike"])
                k = float(point.get("log_moneyness", point.get("log_forward_moneyness")))
            except (TypeError, ValueError, KeyError):
                continue
            if bool(point.get("review_flag", False)):
                continue
            if not (math.isfinite(iv) and config["iv_min"] <= iv <= config["iv_max"]):
                continue
            if not (math.isfinite(spread) and spread <= config["max_spread_pct_mid"]):
                continue
            if not (math.isfinite(k) and strike > 0):
                continue
            by_strike.setdefault(strike, []).append((k, iv))
    ordered = sorted(by_strike.items())
    k_values = np.asarray([np.median([v[0] for v in vals]) for _, vals in ordered], dtype=float)
    iv_values = np.asarray([np.median([v[1] for v in vals]) for _, vals in ordered], dtype=float)
    return k_values, iv_values, raw_count


def diagnose_calibration(days: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows = []
    counts: dict[str, int] = {}
    for day in days:
        for expiry in day.get("expirations", []):
            fit = expiry.get("svi") or {}
            status = str(fit.get("status", "MISSING_STATUS"))
            if fit.get("reason") or fit.get("failure_reason"):
                reason = fit.get("reason") or fit.get("failure_reason")
            elif status == "INSUFFICIENT_POINTS":
                reason = "fewer_than_7_quality_screened_strikes"
            elif status == "FIT_FAILED":
                message = str(fit.get("optimizer_message", "")).lower()
                if "maximum number of function evaluations" in message or "max_nfev" in message:
                    reason = "optimizer_max_function_evaluations"
                elif fit.get("optimizer_success") is False:
                    reason = "optimizer_nonconverged"
                else:
                    reason = "optimizer_reported_failure_reason_unavailable"
            else:
                reason = "not_reported"
            counts[status] = counts.get(status, 0) + 1
            rows.append({
                "date": day.get("date"), "expiration": expiry.get("expiration"),
                "dte": expiry.get("dte"), "status": status, "reason": reason,
                "n_points": fit.get("n_points"), "rmse_iv_pp": fit.get("rmse_iv_pp"),
                "rmse_total_variance": fit.get("rmse_total_variance"),
                "optimizer_success": fit.get("optimizer_success"),
                "optimizer_message": fit.get("optimizer_message"),
                "optimizer_nfev": fit.get("optimizer_nfev"),
            })
    reason_counts: dict[str, int] = {}
    for row in rows:
        key = str(row["reason"])
        reason_counts[key] = reason_counts.get(key, 0) + 1
    summary = {
        "expiry_slices": len(rows),
        "status_counts": counts,
        "reason_counts": reason_counts,
        "fit_failed": counts.get("FIT_FAILED", 0),
        "insufficient_points": counts.get("INSUFFICIENT_POINTS", 0),
        "missing_status": counts.get("MISSING_STATUS", 0),
        "interpretation": "Counts describe the supplied daily JSON shards; insufficient data is not treated as an optimizer failure.",
    }
    return rows, summary


def run_sensitivity(days: list[dict[str, Any]], *, snapshot_stride: int = 20) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run a deterministic chronological sensitivity sample to keep calibration cost bounded.

    Every ``snapshot_stride``-th chronological snapshot is included. The
    default stride of 20 is a bounded sample, not a full-sample recalibration.
    """
    detail_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []
    grouped_rows: dict[str, list[dict[str, Any]]] = {cfg["name"]: [] for cfg in SENSITIVITY_CONFIGS}
    sampled_days = sorted(days, key=lambda d: d.get("date", ""))[::max(1, int(snapshot_stride))]
    for config in SENSITIVITY_CONFIGS:
        for day in sampled_days:
            for expiry in day.get("expirations", []):
                k, iv, raw_count = _slice_points(expiry, config)
                if len(np.unique(k)) >= 7:
                    # Use the exact same IV-space objective and multi-start policy as production.
                    fit = fit_raw_svi_iv_space(k, iv, int(expiry.get("dte", 0)) / 365.0, max_nfev=RAW_SVI_MAX_NFEV, multi_start=True)
                else:
                    fit = {"status": "INSUFFICIENT_POINTS", "n_points": int(len(k)), "reason": "fewer_than_7_unique_eligible_strikes"}
                detail = {
                    "config": config["name"], "date": day.get("date"),
                    "expiration": expiry.get("expiration"), "dte": expiry.get("dte"),
                    "raw_quote_points": raw_count, "eligible_unique_strikes": int(len(k)),
                    "status": fit.get("status"), "rmse_iv_pp": fit.get("rmse_iv_pp"),
                    "rmse_total_variance": fit.get("rmse_total_variance"),
                    "a": fit.get("a"), "b": fit.get("b"), "rho": fit.get("rho"),
                    "m": fit.get("m"), "sigma": fit.get("sigma"),
                    "optimizer_success": fit.get("optimizer_success"),
                    "optimizer_attempts": fit.get("optimizer_attempts"),
                    "arbitrage_grid_status": fit.get("arbitrage_grid_status"),
                    "min_dte": config["min_dte"], "iv_min_decimal": config["iv_min"],
                    "iv_max_decimal": config["iv_max"], "max_spread_pct_mid": config["max_spread_pct_mid"],
                }
                detail_rows.append(detail)
                grouped_rows[config["name"]].append(detail)
        group = grouped_rows[config["name"]]
        fitted = [r for r in group if r["status"] == "FIT_OK" and r["rmse_iv_pp"] is not None]
        summary_rows.append({
            "config": config["name"], "sampled_snapshots": len(sampled_days), "snapshot_stride": max(1, int(snapshot_stride)), "expiry_slices": len(group),
            "fit_ok": sum(r["status"] == "FIT_OK" for r in group),
            "fit_failed": sum(r["status"] == "FIT_FAILED" for r in group),
            "insufficient_points": sum(r["status"] == "INSUFFICIENT_POINTS" for r in group),
            "median_rmse_iv_pp": float(np.median([r["rmse_iv_pp"] for r in fitted])) if fitted else None,
            "p90_rmse_iv_pp": float(np.percentile([r["rmse_iv_pp"] for r in fitted], 90)) if fitted else None,
            "median_eligible_strikes": float(np.median([r["eligible_unique_strikes"] for r in group])) if group else None,
            "arbitrage_grid_pass": sum(r["arbitrage_grid_status"] == "PASS_GRID_DIAGNOSTIC" for r in fitted),
            "arbitrage_grid_review": sum(r["arbitrage_grid_status"] == "REVIEW_GRID_DIAGNOSTIC" for r in fitted),
            **{k: config[k] for k in ("min_dte", "iv_min", "iv_max", "max_spread_pct_mid")},
        })
    return detail_rows, summary_rows


def ssvi_parameter_stability(days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Track SSVI parameter changes in chronological order.

    Invalid snapshots remain visible but do not replace the previous valid
    parameter set. The date/gap fields make that comparison explicit.
    """
    from datetime import date

    rows = []
    previous = None
    for day in sorted(days, key=lambda item: item.get("date", "")):
        ssvi = day.get("ssvi") or {}
        current = None
        if ssvi.get("status") == "FIT_OK":
            try:
                candidate = {key: float(ssvi[key]) for key in ("rho", "eta", "gamma")}
                if all(math.isfinite(value) for value in candidate.values()):
                    current = candidate
            except (KeyError, TypeError, ValueError):
                current = None

        date_value = day.get("date")
        gap = None
        if previous and date_value and previous["date"]:
            try:
                gap = (date.fromisoformat(str(date_value)) - date.fromisoformat(str(previous["date"]))).days
            except ValueError:
                gap = None

        row = {
            "date": date_value,
            "status": ssvi.get("status"),
            "usable_expiries": ssvi.get("usable_expiries"),
            "rmse_iv_pp": ssvi.get("rmse_iv_pp"),
            "calendar_monotone_grid": ssvi.get("calendar_monotone_grid"),
            "ssvi_butterfly_sufficient_conditions_grid": ssvi.get("ssvi_butterfly_sufficient_conditions_grid"),
            "rho": None, "eta": None, "gamma": None,
            "delta_rho": None, "delta_eta": None, "delta_gamma": None,
            "previous_valid_date": previous["date"] if previous else None,
            "days_since_previous_valid": gap,
        }
        if current:
            row.update(current)
            if previous:
                for key in current:
                    row["delta_" + key] = current[key] - previous["params"][key]
            previous = {"date": date_value, "params": current}
        rows.append(row)
    return rows


def walk_forward_one_step(days: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Score each snapshot with only the preceding snapshot's SSVI model."""
    rows = []
    ordered = sorted(days, key=lambda item: item.get("date", ""))
    for previous, target in zip(ordered[:-1], ordered[1:]):
        model = previous.get("ssvi") or {}
        if model.get("status") != "FIT_OK":
            continue
        try:
            rho, eta, gamma = (float(model[key]) for key in ("rho", "eta", "gamma"))
        except (KeyError, TypeError, ValueError):
            continue
        if not all(math.isfinite(value) for value in (rho, eta, gamma)):
            continue

        # Average duplicate maturity knots rather than feeding duplicate x-values
        # to interpolation. Invalid/nonpositive theta knots are ignored.
        knots: dict[float, list[float]] = {}
        for item in model.get("expiry_diagnostics") or []:
            try:
                maturity, theta_value = float(item["T"]), float(item["theta"])
            except (KeyError, TypeError, ValueError):
                continue
            if math.isfinite(maturity) and math.isfinite(theta_value) and maturity > 0 and theta_value > 0:
                knots.setdefault(maturity, []).append(theta_value)
        if len(knots) < 2:
            continue
        ts = np.asarray(sorted(knots), dtype=float)
        theta = np.asarray([float(np.median(knots[maturity])) for maturity in ts], dtype=float)

        error_chunks = []
        n_observations = 0
        scored_expiries = 0
        extrapolated_expiries = 0
        for expiry in target.get("expirations", []):
            fit = expiry.get("svi") or {}
            obs = fit.get("observations") or {}
            try:
                kvals = np.asarray(obs.get("k", []), dtype=float)
                ivvals = np.asarray(obs.get("iv_pct", []), dtype=float)
            except (TypeError, ValueError):
                continue
            if kvals.ndim != 1 or ivvals.ndim != 1 or kvals.size != ivvals.size:
                continue
            try:
                maturity = float(expiry.get("dte", 0)) / 365.0
            except (TypeError, ValueError):
                continue
            mask = np.isfinite(kvals) & np.isfinite(ivvals) & (ivvals > 0)
            kvals, ivvals = kvals[mask], ivvals[mask]
            if not math.isfinite(maturity) or maturity <= 0 or not len(kvals):
                continue

            theta_extrapolated = bool(maturity < ts[0] or maturity > ts[-1])
            extrapolated_expiries += int(theta_extrapolated)
            scored_expiries += 1
            theta_t = float(np.interp(maturity, ts, theta))
            pred_w = ssvi_total_variance(kvals, theta_t, rho, eta, gamma)
            pred_iv = np.sqrt(np.maximum(pred_w, 1e-12) / maturity) * 100.0
            error_chunks.append(pred_iv - ivvals)
            n_observations += int(len(ivvals))

        if error_chunks:
            errors = np.concatenate(error_chunks)
            abs_errors = np.abs(errors)
            rows.append({
                "train_date": previous.get("date"),
                "test_date": target.get("date"),
                "test_expiry_observations": n_observations,
                "scored_expiry_count": scored_expiries,
                "theta_extrapolated_expiry_count": extrapolated_expiries,
                "rmse_iv_pp": float(np.sqrt(np.mean(errors ** 2))),
                "mae_iv_pp": float(np.mean(abs_errors)),
                "median_abs_error_iv_pp": float(np.median(abs_errors)),
                "theta_extrapolation_possible": bool(extrapolated_expiries),
                "model_source": "previous_snapshot_ssvi_parameters_and_theta_term_structure",
                "note": "One-step-ahead carry-forward benchmark; target-day observations are used only for scoring, never fitting.",
            })
    summary = {
        "evaluated_transitions": len(rows),
        "total_scored_observations": int(sum(row["test_expiry_observations"] for row in rows)),
        "median_rmse_iv_pp": float(np.median([row["rmse_iv_pp"] for row in rows])) if rows else None,
        "median_mae_iv_pp": float(np.median([row["mae_iv_pp"] for row in rows])) if rows else None,
        "transitions_with_theta_extrapolation": sum(bool(row["theta_extrapolation_possible"]) for row in rows),
        "scored_expiries_with_theta_extrapolation": int(sum(row["theta_extrapolated_expiry_count"] for row in rows)),
        "scored_expiries_total": int(sum(row["scored_expiry_count"] for row in rows)),
        "design": "Chronological next-snapshot evaluation. Each test surface uses only the immediately preceding snapshot's fitted SSVI parameters and theta term structure.",
        "limitations": "This is a simple persistence benchmark on a single 2011 historical sample, not a validated trading strategy or evidence of durable forecasting skill.",
    }
    return rows, summary

def expanded_arbitrage_grid(days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for day in days:
        for expiry in day.get("expirations", []):
            fit = expiry.get("svi") or {}
            params = fit.get("parameters") or {k: fit.get(k) for k in ("a", "b", "rho", "m", "sigma")}
            if fit.get("status") != "FIT_OK" or not all(params.get(k) is not None for k in ("a", "b", "rho", "m", "sigma")):
                continue
            obs = fit.get("observations") or {}
            kvals = np.asarray(obs.get("k", []), dtype=float)
            kvals = kvals[np.isfinite(kvals)]
            if not len(kvals):
                continue
            a, b, rho, m, sigma = (float(params[k]) for k in ("a", "b", "rho", "m", "sigma"))
            if not all(math.isfinite(value) for value in (a, b, rho, m, sigma)) or sigma <= 0 or b < 0:
                continue
            lo, hi = min(-1.5, float(kvals.min()) - .25), max(1.5, float(kvals.max()) + .25)
            for n_grid in (501, 1001, 2001):
                grid = np.linspace(lo, hi, n_grid)
                w, wp, wpp = svi_total_variance_with_derivatives(grid, a, b, rho, m, sigma)
                g = svi_butterfly_g(grid, w, wp, wpp)
                rows.append({
                    "date": day.get("date"), "expiration": expiry.get("expiration"),
                    "dte": expiry.get("dte"), "grid_points": n_grid,
                    "domain_min_k": lo, "domain_max_k": hi,
                    "observed_min_k": float(kvals.min()), "observed_max_k": float(kvals.max()),
                    "min_butterfly_g": float(np.nanmin(g)),
                    "positive_total_variance": bool(np.all(w > 0)),
                    "wing_slope_b_1plus_absrho": float(b*(1+abs(rho))),
                    "wing_slope_below_2": bool(b*(1+abs(rho)) < 2),
                    "grid_status": "PASS_GRID_DIAGNOSTIC" if np.nanmin(g) >= -1e-6 and np.all(w > 0) and b*(1+abs(rho)) < 2 else "REVIEW_GRID_DIAGNOSTIC",
                    "interpretation": "Finite-grid diagnostic over an expanded k-domain; not a proof of global absence of arbitrage.",
                })
    return rows


def run_p2_validation(data_dir: str | Path, output_dir: str | Path) -> dict[str, Any]:
    data_dir, output_dir = Path(data_dir), Path(output_dir)
    days = _read_days(data_dir / "days")
    if not days:
        raise ValueError(f"No daily JSON snapshots found in {data_dir / 'days'}")
    report_dir = output_dir
    report_dir.mkdir(parents=True, exist_ok=True)

    failure_rows, failure_summary = diagnose_calibration(days)
    sensitivity_rows, sensitivity_summary = run_sensitivity(days)
    stability_rows = ssvi_parameter_stability(days)
    walk_rows, walk_summary = walk_forward_one_step(days)
    arbitrage_rows = expanded_arbitrage_grid(days)

    _write_csv(report_dir / "p2_calibration_failure_diagnostics.csv", failure_rows)
    _write_csv(report_dir / "p2_sensitivity_detail.csv", sensitivity_rows)
    _write_csv(report_dir / "p2_sensitivity_summary.csv", sensitivity_summary)
    _write_csv(report_dir / "p2_ssvi_parameter_stability.csv", stability_rows)
    _write_csv(report_dir / "p2_walk_forward_one_step.csv", walk_rows)
    _write_csv(report_dir / "p2_expanded_arbitrage_grid.csv", arbitrage_rows)

    stability_stats = {}
    for parameter in ("rho", "eta", "gamma"):
        values = [float(r[parameter]) for r in stability_rows if r.get(parameter) is not None]
        deltas = [abs(float(r["delta_" + parameter])) for r in stability_rows if r.get("delta_" + parameter) is not None]
        stability_stats[parameter] = {
            "min": min(values) if values else None,
            "max": max(values) if values else None,
            "median_abs_daily_change": float(np.median(deltas)) if deltas else None,
            "max_abs_daily_change": max(deltas) if deltas else None,
        }

    summary = {
        "schema_version": "1.0",
        "source": "existing Module 3 daily JSON shards",
        "snapshot_count": len(days),
        "calibration_failure_diagnostics": failure_summary,
        "sensitivity": {
            "configurations": sensitivity_summary,
            "detail_rows": len(sensitivity_rows),
            "important_scope_note": "Deterministic sensitivity sample: every twentieth chronological snapshot (stride=20), not a full-sample recalibration. Sensitivity reuses stored smile observations and applies explicit IV, spread and DTE thresholds. Points already marked review_flag are conservatively excluded in every configuration because the archive does not retain enough reason codes to safely unflag them.",
        },
        "ssvi_parameter_stability": {
            "snapshots": len(stability_rows),
            "fit_ok": sum(r["status"] == "FIT_OK" for r in stability_rows),
            "calendar_grid_pass": sum(r.get("calendar_monotone_grid") is True for r in stability_rows),
            "calendar_grid_review": sum(r.get("calendar_monotone_grid") is False for r in stability_rows),
            "butterfly_sufficient_condition_pass": sum(r.get("ssvi_butterfly_sufficient_conditions_grid") is True for r in stability_rows),
            "butterfly_sufficient_condition_review": sum(r.get("ssvi_butterfly_sufficient_conditions_grid") is False for r in stability_rows),
            "parameter_statistics": stability_stats,
            "note": "Daily parameter movement is descriptive; abrupt changes can reflect data composition as well as model instability.",
        },
        "walk_forward": walk_summary,
        "expanded_arbitrage_grid": {
            "diagnostic_rows": len(arbitrage_rows),
            "grid_resolutions": [501, 1001, 2001],
            "pass_rows": sum(r["grid_status"] == "PASS_GRID_DIAGNOSTIC" for r in arbitrage_rows),
            "review_rows": sum(r["grid_status"] == "REVIEW_GRID_DIAGNOSTIC" for r in arbitrage_rows),
            "note": "Finite-grid checks do not prove global arbitrage freedom.",
        },
        "limitations": [
            "The raw Parquet source is not included in this repository ZIP; the P2 report pipeline operates on the versioned daily JSON outputs.",
            "The walk-forward benchmark is one-step carry-forward, not a trading strategy.",
            "The dataset covers one historical year (2011); results should not be generalized to current markets.",
        ],
    }
    (report_dir / "p2_validation_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return summary
