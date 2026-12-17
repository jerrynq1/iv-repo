"""Rebuild the compact Historical Analytics index from canonical daily JSON shards."""
from __future__ import annotations

import json
import math
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "assets/data/volatility"
DAYS = DATA / "days"


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _closest(rows: list[dict[str, Any]], target_dte: int = 30) -> dict[str, Any] | None:
    if not rows:
        return None
    return min(rows, key=lambda row: (abs(int(row.get("dte", 0)) - target_dte), int(row.get("dte", 0))))


def build_index(day_paths: list[Path]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for path in sorted(day_paths):
        day = json.loads(path.read_text(encoding="utf-8"))
        expiries = day.get("expirations", [])
        atm_rows = [e for e in expiries if _finite(e.get("atm_iv_delta_proxy_pct")) is not None]
        atm = _closest(atm_rows)

        rr_rows = []
        bf_rows = []
        for expiry in expiries:
            rr = _finite(expiry.get("rr25_call_minus_put_source_delta_proxy_pp"))
            if rr is None:
                # The original export field is put-minus-call; the analytics page
                # has historically displayed RR25 as call-minus-put.
                source_rr = _finite(expiry.get("rr25_source_delta_proxy_pp"))
                rr = -source_rr if source_rr is not None else None
            bf = _finite(expiry.get("bf25_source_delta_proxy_pp"))
            if rr is not None:
                rr_rows.append((expiry, rr))
            if bf is not None:
                bf_rows.append((expiry, bf))

        rr_pick = _closest([x[0] for x in rr_rows])
        bf_pick = _closest([x[0] for x in bf_rows])
        rr_value = next((value for expiry, value in rr_rows if expiry is rr_pick), None)
        bf_value = next((value for expiry, value in bf_rows if expiry is bf_pick), None)

        valid_svi = [
            _finite((e.get("svi") or {}).get("rmse_iv_pp"))
            for e in expiries
            if (e.get("svi") or {}).get("status") == "FIT_OK"
        ]
        valid_svi = sorted(value for value in valid_svi if value is not None)
        ssvi = day.get("ssvi") or {}
        if len(valid_svi) % 2:
            raw_svi_median = valid_svi[len(valid_svi) // 2]
        elif valid_svi:
            mid = len(valid_svi) // 2
            raw_svi_median = (valid_svi[mid - 1] + valid_svi[mid]) / 2.0
        else:
            raw_svi_median = None
        underlying = day.get("underlying") or {}

        term_structure = [
            {"expiration": e.get("expiration"), "dte": e.get("dte"), "atm_iv_pct": _finite(e.get("atm_iv_delta_proxy_pct"))}
            for e in sorted(expiries, key=lambda item: int(item.get("dte", 0)))
            if _finite(e.get("atm_iv_delta_proxy_pct")) is not None
        ]
        rows.append({
            "date": day.get("date"),
            "close": _finite(underlying.get("close", (day.get("calibration") or {}).get("underlying_close"))),
            "candidate_count": day.get("candidate_count", 0),
            "atm_iv_pct": _finite(atm.get("atm_iv_delta_proxy_pct")) if atm else None,
            "atm_dte": atm.get("dte") if atm else None,
            "rr25_pp": rr_value,
            "rr25_dte": rr_pick.get("dte") if rr_pick else None,
            "bf25_pp": bf_value,
            "bf25_dte": bf_pick.get("dte") if bf_pick else None,
            "ssvi_rmse_total_variance": _finite(ssvi.get("rmse_total_variance")),
            "ssvi_status": ssvi.get("status"),
            "ssvi_butterfly": ssvi.get("ssvi_butterfly_sufficient_conditions_grid"),
            "ssvi_calendar": ssvi.get("calendar_monotone_grid"),
            "raw_svi_median_rmse_iv_pp": float(raw_svi_median) if raw_svi_median is not None else None,
            "raw_svi_fit_count": len(valid_svi),
            "term_structure": term_structure,
        })

    dates = [row["date"] for row in rows]
    if len(dates) != len(set(dates)):
        raise ValueError("Duplicate dates in daily volatility shards")
    return {
        "schema_version": "1.1.2",
        "dataset": "QQQ historical options snapshots",
        "date_min": rows[0]["date"] if rows else None,
        "date_max": rows[-1]["date"] if rows else None,
        "module_version": "1.1.2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "snapshot_count": len(rows),
        "method": {
            "atm_iv": "Source-Delta-near-0.50 ATM proxy from the expiration closest to 30 calendar DTE; not a spot-derived forward ATM.",
            "skew": "Nearest-to-30-DTE source-Delta RR25/BF25 when available; missing values remain null.",
            "regime": "Full-sample empirical percentile of ATM IV proxy; descriptive only.",
            "rr25_bf25": "Source-Delta RR25/BF25 from the expiration closest to 30 DTE with an available metric; no unsupported interpolation.",
            "rr25_sign": "Call IV minus Put IV; Source Delta convention remains unverified.",
            "percentile": "Full-sample empirical percentile; descriptive, not predictive.",
            "raw_svi_error": "Median expiry RMSE in IV percentage points, using FIT_OK expiries only.",
            "ssvi_error": "RMSE in total variance; not directly comparable to Raw SVI IV percentage-point RMSE.",
        },
        "days": rows,
    }


def main() -> None:
    paths = sorted(DAYS.glob("*.json"))
    if not paths:
        raise SystemExit(f"No daily volatility JSON shards found under {DAYS}")
    index = build_index(paths)
    out = DATA / "analytics" / "history.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    manifest_path = DATA / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["analytics_index"] = {
            "file": str(out.relative_to(DATA)),
            "size_bytes": out.stat().st_size,
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
            "snapshot_count": index["snapshot_count"],
        }
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"module_version": index["module_version"], "snapshot_count": index["snapshot_count"], "path": str(out.relative_to(ROOT)), "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
