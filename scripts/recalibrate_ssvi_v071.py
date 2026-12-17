#!/usr/bin/env python3
"""Fit SSVI per snapshot with deterministic, fingerprinted incremental resume.

The fit is reused only when the exact model inputs and optimizer/configuration
fingerprint match. Update SSVI_ENGINE_ID whenever the model method changes.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "assets/data/volatility"
DAYS = DATA / "days"
SSVI_ENGINE_ID = "ssvi_huber_pava_v1_nfev4000_grid301"
MAX_NFEV = 4000
GRID_POINTS_CALENDAR = 301
GRID_POINTS_SURFACE_K = 61
STARTS = ((-0.3, 0.5, -1.5), (0.0, 0.5, -1.5), (0.3, 0.7, -2.5))


def ssvi(k: np.ndarray, theta: float, rho: float, eta: float, gamma: float) -> np.ndarray:
    phi = eta / (theta**gamma * (1 + theta)**(1 - gamma))
    return 0.5 * theta * (1 + rho * phi * k + np.sqrt((phi * k + rho) ** 2 + 1 - rho * rho))


def pava(y: np.ndarray) -> np.ndarray:
    """Equal-weight pool-adjacent-violators increasing regression."""
    blocks: list[list[float]] = []
    for i, value in enumerate(y):
        blocks.append([float(i), float(i), float(value), 1.0])
        while len(blocks) > 1 and blocks[-2][2] > blocks[-1][2]:
            right = blocks.pop()
            left = blocks.pop()
            count = left[3] + right[3]
            blocks.append([
                left[0], right[1],
                (left[2] * left[3] + right[2] * right[3]) / count,
                count,
            ])
    out = np.empty(len(y), dtype=float)
    for start, end, value, _count in blocks:
        out[int(start):int(end) + 1] = value
    return out


def build_slices(day: dict[str, Any]) -> list[dict[str, Any]]:
    """Construct the exact per-expiry input slices used by the global SSVI fit."""
    slices: list[dict[str, Any]] = []
    for expiry in day.get("expirations", []):
        observations = (expiry.get("svi") or {}).get("observations", {})
        maturity = int(expiry.get("dte", 0)) / 365.0
        k = np.asarray(observations.get("k", []), dtype=float)
        iv = np.asarray(observations.get("iv_pct", []), dtype=float) / 100.0
        if maturity <= 0 or k.ndim != 1 or iv.ndim != 1 or len(k) != len(iv):
            continue
        mask = np.isfinite(k) & np.isfinite(iv) & (iv > 0)
        k, iv = k[mask], iv[mask]
        if len(np.unique(k)) < 7 or np.min(k) > 0 or np.max(k) < 0:
            continue
        order = np.argsort(k)
        k, iv = k[order], iv[order]
        theta = float(np.interp(0, k, iv**2 * maturity))
        if math.isfinite(theta) and theta > 0:
            slices.append({"k": k, "iv": iv, "T": maturity, "theta": theta})
    return sorted(slices, key=lambda item: item["T"])


def input_fingerprint(slices: list[dict[str, Any]]) -> str:
    """Hash model inputs and all settings that can change the SSVI result."""
    payload = {
        "engine": SSVI_ENGINE_ID,
        "max_nfev": MAX_NFEV,
        "ftol": 1e-9,
        "xtol": 1e-9,
        "gtol": 1e-9,
        "loss": "smooth_huber_f075",
        "pava": "equal_weight_increasing",
        "starts": STARTS,
        "calendar_grid_points": GRID_POINTS_CALENDAR,
        "surface_k_grid_points": GRID_POINTS_SURFACE_K,
        "slices": [
            {"T": float(item["T"]), "theta": float(item["theta"]),
             "k": item["k"].tolist(), "iv": item["iv"].tolist()}
            for item in slices
        ],
    }
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def fit(slices: list[dict[str, Any]]) -> dict[str, Any]:
    if len(slices) < 3:
        return {"status": "INSUFFICIENT_EXPIRIES", "usable_expiries": len(slices)}

    slices = sorted(slices, key=lambda item: item["T"])
    raw_theta = np.asarray([item["theta"] for item in slices], dtype=float)
    adjusted_theta = pava(raw_theta)
    for item, theta in zip(slices, adjusted_theta):
        item["theta_adj"] = float(theta)

    def eta_max(rho: float, gamma: float) -> float:
        limits = []
        for item in slices:
            theta = item["theta_adj"]
            abs_rho = 1 + abs(rho)
            limits.append(4 * theta ** (gamma - 1) * (1 + theta) ** (1 - gamma) / abs_rho)
            limits.append(2 * theta ** (gamma - 0.5) * (1 + theta) ** (1 - gamma) / math.sqrt(abs_rho))
        return min(limits) * 0.999

    def unpack(params: np.ndarray) -> tuple[float, float, float]:
        rho, gamma, unconstrained_eta = params
        upper = eta_max(float(rho), float(gamma))
        sigmoid = 1 / (1 + math.exp(-float(np.clip(unconstrained_eta, -30, 30))))
        return float(rho), float(upper * sigmoid), float(gamma)

    def residuals(params: np.ndarray) -> np.ndarray:
        rho, eta, gamma = unpack(params)
        out: list[float] = []
        for item in slices:
            model_w = ssvi(item["k"], item["theta_adj"], rho, eta, gamma)
            fitted_iv = np.sqrt(np.maximum(model_w, 1e-12) / item["T"])
            residual_pp = (fitted_iv - item["iv"]) * 100
            # Smooth robust loss is retained in residual space.
            f = 0.75
            robust = np.sign(residual_pp) * np.sqrt(
                2 * f * f * (np.sqrt(1 + (residual_pp / f) ** 2) - 1)
            )
            out.extend(robust.tolist())
        return np.asarray(out, dtype=float)

    attempts = []
    start_errors = []
    for start_index, start in enumerate(STARTS):
        try:
            result = least_squares(
                residuals, start,
                bounds=([-.95, .01, -12], [.95, .99, 12]),
                max_nfev=MAX_NFEV, ftol=1e-9, xtol=1e-9, gtol=1e-9,
                x_scale="jac",
            )
            score = float(np.mean(residuals(result.x) ** 2))
            attempts.append((score, start_index, result))
        except Exception as exc:  # keep a diagnostic if an individual start fails
            start_errors.append(f"{type(exc).__name__}: {exc}")

    converged = [item for item in attempts if bool(item[2].success) and np.all(np.isfinite(item[2].x))]
    if not attempts:
        return {
            "status": "FIT_FAILED", "usable_expiries": len(slices),
            "optimizer_attempts": len(STARTS), "optimizer_successful_starts": 0,
            "optimizer_returned_starts": 0, "optimizer_errors": start_errors,
        }

    # Prefer converged solutions; otherwise keep the best failed attempt visibly failed.
    pool = converged or attempts
    _, best_start, result = min(pool, key=lambda item: item[0])
    rho, eta, gamma = unpack(result.x)
    diagnostics = []
    grid = np.linspace(-1, 1, GRID_POINTS_CALENDAR)
    previous = None
    calendar_ok = True
    for item in slices:
        theta = item["theta_adj"]
        maturity = item["T"]
        phi = eta / (theta**gamma * (1 + theta) ** (1 - gamma))
        c1 = theta * phi * (1 + abs(rho))
        c2 = theta * phi**2 * (1 + abs(rho))
        surface_w = ssvi(grid, theta, rho, eta, gamma)
        if previous is not None and np.any(surface_w < previous - 1e-8):
            calendar_ok = False
        previous = surface_w
        diagnostics.append({
            "T": maturity, "theta_raw": item["theta"], "theta": theta,
            "theta_isotonic_adjustment": theta - item["theta"], "phi": phi,
            "ssvi_cond_theta_phi": bool(c1 < 4),
            "ssvi_cond_theta_phi2": bool(c2 <= 4),
            "condition_1_value": c1, "condition_2_value": c2,
            "iv_atm_pct": math.sqrt(theta / maturity) * 100,
        })

    surface_k = np.linspace(-0.8, 0.8, GRID_POINTS_SURFACE_K)
    maturities = [item["T"] for item in slices]
    surface_iv = [
        (np.sqrt(np.maximum(ssvi(surface_k, item["theta_adj"], rho, eta, gamma), 0) / item["T"]) * 100).tolist()
        for item in slices
    ]

    raw_iv_residuals: list[float] = []
    raw_total_variance_residuals: list[float] = []
    for item in slices:
        model_w = ssvi(item["k"], item["theta_adj"], rho, eta, gamma)
        raw_iv_residuals.extend(
            (np.sqrt(np.maximum(model_w, 1e-12) / item["T"]) * 100 - item["iv"] * 100).tolist()
        )
        observed_w = np.square(item["iv"]) * item["T"]
        raw_total_variance_residuals.extend((model_w - observed_w).tolist())

    return {
        "status": "FIT_OK" if result.success else "FIT_FAILED",
        "rho": rho, "eta": eta, "gamma": gamma,
        "usable_expiries": len(slices),
        "optimizer_success": bool(result.success),
        "optimizer_message": str(result.message),
        "optimizer_nfev": int(result.nfev),
        "optimizer_optimality": float(result.optimality),
        "optimizer_attempts": len(STARTS),
        "optimizer_successful_starts": len(converged),
        "optimizer_returned_starts": len(attempts),
        "optimizer_errors": start_errors,
        "optimizer_best_start": int(best_start),
        "rmse_iv_pp": float(np.sqrt(np.mean(np.square(raw_iv_residuals)))),
        "rmse_total_variance": float(np.sqrt(np.mean(np.square(raw_total_variance_residuals)))),
        "ssvi_butterfly_sufficient_conditions_grid": bool(all(
            item["ssvi_cond_theta_phi"] and item["ssvi_cond_theta_phi2"] for item in diagnostics
        )),
        "calendar_monotone_grid": bool(calendar_ok),
        "expiry_diagnostics": diagnostics,
        "surface": {
            "k": surface_k.tolist(), "T": maturities,
            "dte": [value * 365 for value in maturities],
            "iv_pct_by_T": surface_iv,
        },
        "theta_term_structure_method": "Equal-weight isotonic regression on observed ATM total variance to enforce non-decreasing theta(T).",
        "note": "Eta is parameterized below the SSVI sufficient-condition upper bound for every fitted expiry. Calendar monotonicity is checked on a numerical k-grid; not a formal global proof.",
        "calibration_engine_id": SSVI_ENGINE_ID,
        "max_nfev": MAX_NFEV,
        "calendar_grid_points": GRID_POINTS_CALENDAR,
    }


def reusable_fit(current: dict[str, Any], fingerprint: str) -> bool:
    if current.get("calibration_engine_id") != SSVI_ENGINE_ID:
        return False
    if current.get("input_sha256") != fingerprint:
        return False
    status = current.get("status")
    if status == "FIT_OK":
        return (
            current.get("rmse_iv_pp") is not None
            and current.get("rmse_total_variance") is not None
            and isinstance(current.get("surface", {}).get("iv_pct_by_T"), list)
        )
    return status in {"FIT_FAILED", "INSUFFICIENT_EXPIRIES"}


def main() -> None:
    started = time.perf_counter()
    rows: list[dict[str, Any]] = []
    cache_hits = 0
    refits = 0
    paths = sorted(DAYS.glob("*.json"))
    if not paths:
        raise SystemExit(f"No daily volatility shards under {DAYS}")

    for index, path in enumerate(paths, start=1):
        day = json.loads(path.read_text(encoding="utf-8"))
        if index == 1 or index % 10 == 0 or index == len(paths):
            print(f"[SSVI] {index}/{len(paths)} snapshots: {path.name}", flush=True)

        if (day.get("calibration") or {}).get("status") == "SKIPPED_NO_UNDERLYING":
            result = {"status": "SKIPPED_NO_UNDERLYING", "usable_expiries": 0}
            fingerprint = None
        else:
            slices = build_slices(day)
            fingerprint = input_fingerprint(slices)
            current = day.get("ssvi") or {}
            if reusable_fit(current, fingerprint):
                result = current
                cache_hits += 1
            else:
                result = fit(slices)
                result["calibration_engine_id"] = SSVI_ENGINE_ID
                result["input_sha256"] = fingerprint
                result["max_nfev"] = MAX_NFEV
                result["calendar_grid_points"] = GRID_POINTS_CALENDAR
                refits += 1
            day["ssvi"] = result
            path.write_text(
                json.dumps(day, separators=(",", ":"), ensure_ascii=False, allow_nan=False),
                encoding="utf-8",
            )

        rows.append({
            "date": day["date"], "status": result.get("status"),
            "usable_expiries": result.get("usable_expiries"),
            "rmse_iv_pp": result.get("rmse_iv_pp"),
            "rmse_total_variance": result.get("rmse_total_variance"),
            "calendar_monotone_grid": result.get("calendar_monotone_grid"),
            "ssvi_butterfly_sufficient_conditions_grid": result.get("ssvi_butterfly_sufficient_conditions_grid"),
            "cache_reused": bool(fingerprint is not None and reusable_fit(result, fingerprint)),
        })

    frame = pd.DataFrame(rows)
    (DATA / "reports").mkdir(parents=True, exist_ok=True)
    frame.to_csv(DATA / "reports/ssvi_fit_diagnostics.csv", index=False)
    print(json.dumps({
        "snapshot_count": len(rows), "cache_hits": cache_hits, "refits": refits,
        "status_counts": frame["status"].value_counts(dropna=False).to_dict(),
        "calendar_grid_pass": int((frame["calendar_monotone_grid"] == True).sum()),  # noqa: E712
        "butterfly_sufficient_condition_pass": int((frame["ssvi_butterfly_sufficient_conditions_grid"] == True).sum()),  # noqa: E712
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "engine_id": SSVI_ENGINE_ID,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
