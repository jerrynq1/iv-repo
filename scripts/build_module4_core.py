#!/usr/bin/env python3
"""Build Module 4 P4.1-P4.3 from the repository's audited daily JSON exports.

The authoritative raw Parquet is not distributed in this repository archive.
This builder therefore marks its current source as the Module 2 JSON export and
records the source manifest hash/provenance. In the normal research environment,
rerun/extend the source adapter to ingest the canonical Parquet before declaring
these outputs the final authoritative research release.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from qqq_lab.config import DEFAULT_DIVIDEND_YIELD_ANNUAL, DEFAULT_RISK_FREE_RATE_ANNUAL, DAYS_IN_YEAR
from qqq_lab.greeks import bsm_price_and_greeks
from qqq_lab.oi_volume import build_oi_volume_analytics
from qqq_lab.gex import CONTRACT_MULTIPLIER, SCENARIOS, build_gex_analytics


def read_json(path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def json_number(value):
    if value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def csv_write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def aggregate_greeks(rows, key_name):
    groups = {}
    fields = ["delta", "gamma", "theta_per_day", "vega_per_1_vol_point", "rho_per_1_rate_point"]
    for row in rows:
        key = row[key_name]
        bucket = groups.setdefault(key, {field: [] for field in fields})
        if row["calculation_status"] == "OK":
            for field in fields:
                value = row.get(field)
                if value is not None:
                    bucket[field].append(float(value))
    result = []
    for key in sorted(groups):
        bucket = groups[key]
        item = {key_name: key, "calculated_contract_count": len(bucket["delta"])}
        for field in fields:
            values = bucket[field]
            item[f"mean_{field}"] = json_number(np.mean(values)) if values else None
            item[f"median_{field}"] = json_number(np.median(values)) if values else None
        result.append(item)
    return result


def aggregate_strike_expiration(records, greeks_rows, gex_contracts):
    """Contract-backed strike x expiry cells; never infer a cross-tab from marginals."""
    cells = {}
    greek_by_id = {x.get("contract_id"): x for x in greeks_rows if x.get("contract_id")}
    gex_by_id = {x.get("contract_id"): x for x in gex_contracts if x.get("contract_id")}
    for row in records:
        if row.get("right") not in ("C", "P"):
            continue
        key = (float(row["strike"]), str(row["expiration"]))
        cell = cells.setdefault(key, {"strike": key[0], "expiration": key[1],
            "call_oi": 0, "put_oi": 0, "call_volume": 0, "put_volume": 0,
            "call_gex_1pct_usd": 0.0, "put_gex_1pct_usd": 0.0,
            "gamma_sum": 0.0, "delta_sum": 0.0, "theta_sum": 0.0, "vega_sum": 0.0, "rho_sum": 0.0, "greek_count": 0, "gamma_count": 0, "contract_count": 0})
        side = "call" if row["right"] == "C" else "put"
        if row.get("open_interest") is not None:
            cell[f"{side}_oi"] += int(row["open_interest"])
        if row.get("volume") is not None:
            cell[f"{side}_volume"] += int(row["volume"])
        cell["contract_count"] += 1
        gr = greek_by_id.get(row.get("contract_id"), {})
        if gr.get("calculation_status") == "OK":
            for src, dst in (("gamma", "gamma_sum"), ("delta", "delta_sum"),
                             ("theta_per_day", "theta_sum"),
                             ("vega_per_1_vol_point", "vega_sum"),
                             ("rho_per_1_rate_point", "rho_sum")):
                if gr.get(src) is not None:
                    cell[dst] += float(gr[src])
            if gr.get("gamma") is not None: cell["gamma_count"] += 1
            cell["greek_count"] += 1
        gx = gex_by_id.get(row.get("contract_id"), {})
        if gx:
            cell[f"{side}_gex_1pct_usd"] += float(gx.get("gex_1pct_usd") or 0.0)
    out = []
    for cell in cells.values():
        cell["total_oi"] = cell["call_oi"] + cell["put_oi"]
        cell["total_volume"] = cell["call_volume"] + cell["put_volume"]
        cell["unsigned_total_gex_1pct_usd"] = cell["call_gex_1pct_usd"] + cell["put_gex_1pct_usd"]
        cell["mean_gamma"] = cell["gamma_sum"] / cell["gamma_count"] if cell["gamma_count"] else None
        for src, dst in (("delta_sum", "mean_delta"), ("theta_sum", "mean_theta_per_day"),
                         ("vega_sum", "mean_vega_per_1_vol_point"), ("rho_sum", "mean_rho_per_1_rate_point")):
            cell[dst] = cell[src] / cell["greek_count"] if cell["greek_count"] else None
            del cell[src]
        del cell["gamma_sum"]
        out.append(cell)
    return sorted(out, key=lambda x: (x["expiration"], x["strike"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root")
    parser.add_argument("--output", type=Path, default=None, help="Output directory (default: assets/data/exposure)")
    parser.add_argument("--write-parquet", action="store_true", help="Also write contract-level Parquet; requires pandas + pyarrow")
    args = parser.parse_args()
    root = args.root.resolve()
    output = (args.output or root / "assets/data/exposure").resolve()
    chain_manifest_path = root / "assets/data/options_chain/manifest.json"
    vol_manifest_path = root / "assets/data/volatility/manifest.json"
    if not chain_manifest_path.exists() or not vol_manifest_path.exists():
        raise FileNotFoundError("Expected Module 2 options_chain and Module 3 volatility manifests under assets/data.")
    chain_manifest = read_json(chain_manifest_path)
    vol_manifest = read_json(vol_manifest_path)
    vol_by_date = {x["date"]: x for x in vol_manifest.get("days", [])}
    iv_note = vol_manifest.get("method", {}).get("iv_unit_note", "IV unit convention unavailable")
    if "decimal" not in iv_note.lower():
        raise ValueError("Module 3 manifest does not explicitly document decimal IV; refusing silent IV-unit inference.")

    previous_oi = {}
    greeks_daily, oi_daily, gex_daily = [], [], []
    contract_rows = []
    gex_contract_rows = []
    oi_change_rows = []
    status_counts = {}
    total_records = 0
    dates = chain_manifest.get("days", [])
    for day_index, day_item in enumerate(dates, start=1):
        snapshot = day_item["date"]
        vol_item = vol_by_date.get(snapshot)
        if not vol_item:
            raise ValueError(f"No exact-date Module 3 underlying snapshot for {snapshot}.")
        chain = read_json(root / "assets/data/options_chain" / day_item["file"])
        vol_day = read_json(root / "assets/data/volatility" / vol_item["file"])
        underlying = vol_day.get("underlying") or {}
        spot = underlying.get("close")
        if spot is None or not math.isfinite(float(spot)) or float(spot) <= 0:
            raise ValueError(f"Missing/invalid exact-date QQQ close for {snapshot}.")
        rate = underlying.get("risk_free_rate", DEFAULT_RISK_FREE_RATE_ANNUAL)
        dividend = underlying.get("dividend_yield", DEFAULT_DIVIDEND_YIELD_ANNUAL)
        rate_source = underlying.get("risk_free_rate_source", "CONFIG_DEFAULT_APPROXIMATION")
        dividend_source = underlying.get("dividend_yield_source", "CONFIG_DEFAULT_APPROXIMATION")
        records = chain["records"]
        n = len(records)
        if not n:
            continue
        expirations = [date.fromisoformat(r["expiration"]) for r in records]
        snapshot_date = date.fromisoformat(snapshot)
        dte = np.asarray([(e - snapshot_date).days for e in expirations], dtype=float)
        dte_source = np.asarray([float(r.get("dte_calendar", (e - snapshot_date).days)) for r, e in zip(records, expirations)])
        dte_mismatch = dte != dte_source
        t = np.maximum(dte, 0.0) / DAYS_IN_YEAR
        strikes = np.asarray([float(r["strike"]) for r in records])
        iv = np.asarray([np.nan if r.get("iv") is None else float(r["iv"]) for r in records])
        rights = np.asarray([r.get("right", "") for r in records])
        result = bsm_price_and_greeks(float(spot), strikes, t, float(rate), float(dividend), iv, rights)
        for s in result["calculation_status"]:
            status_counts[str(s)] = status_counts.get(str(s), 0) + 1
        greeks_rows = []
        gamma_values = []
        for i, row in enumerate(records):
            status = str(result["calculation_status"][i])
            g = {k: json_number(v[i]) for k, v in result.items() if k != "calculation_status"}
            flags = list(row.get("review_flags") or [])
            if dte_mismatch[i]:
                flags.append("DTE_SOURCE_MISMATCH_RECOMPUTED_FROM_DATES")
            if iv[i] < 0.03 or iv[i] > 2.0:
                flags.append("IV_OUTSIDE_MODULE3_CALIBRATION_SCREEN_BUT_PRESERVED")
            if row.get("has_any_review_flag"):
                flags.append("SOURCE_ROW_HAS_REVIEW_FLAG")
            greeks_row = {
                "contract_id": row.get("contract_id"), "expiration": row["expiration"],
                "dte_calendar": int(dte[i]), "strike": float(row["strike"]),
                "right": row["right"], "iv_decimal": json_number(iv[i]), **g,
                "calculation_status": status, "row_quality_class": row.get("row_quality_class"),
            }
            if flags:
                greeks_row["quality_flags"] = sorted(set(flags))
            greeks_rows.append(greeks_row)
            gamma_values.append(g["gamma"])
        greeks_payload = {
            "snapshot_date": snapshot, "underlying": {"ticker": "QQQ", "close": float(spot)},
            "model": "Black-Scholes-Merton with continuous dividend yield",
            "model_inputs": {"risk_free_rate_annual": float(rate), "risk_free_rate_source": rate_source,
                             "dividend_yield_annual": float(dividend), "dividend_yield_source": dividend_source,
                             "iv_convention": "decimal", "iv_source_note": iv_note,
                             "time_basis": "calendar DTE / 365 (ACT/365)",
                             "contract_multiplier": CONTRACT_MULTIPLIER},
            "summary": {"contract_count": n, "calculated_count": sum(x["calculation_status"] == "OK" for x in greeks_rows),
                        "excluded_count": sum(x["calculation_status"] != "OK" for x in greeks_rows),
                        "status_counts": {k: sum(x["calculation_status"] == k for x in greeks_rows) for k in sorted(set(x["calculation_status"] for x in greeks_rows))}},
            "by_strike": aggregate_greeks(greeks_rows, "strike"),
            "by_expiration": aggregate_greeks(greeks_rows, "expiration"),
            "contract_level_storage": "Parquet export when --write-parquet is enabled; not duplicated in public JSON shards",
        }
        oi = build_oi_volume_analytics(records, previous_oi)
        current_oi = oi.pop("current_oi_by_contract")
        oi_change_rows.extend({"snapshot_date": snapshot, **x} for x in oi["oi_changes"])
        oi_payload = {"snapshot_date": snapshot, "summary": oi["summary"],
                      "by_strike": oi["by_strike"], "by_expiration": oi["by_expiration"],
                      "oi_changes": oi["oi_changes"],
                      "methodology": {"oi_change": "current OI minus immediately previous available snapshot OI for the same contract_id; absent prior contracts have null change",
                                      "interpretation_warning": "OI change and daily Volume do not identify opening/closing activity, buyer/seller initiation, or dealer positioning."}}
        previous_oi = current_oi
        gex = build_gex_analytics(records, gamma_values, float(spot), CONTRACT_MULTIPLIER)
        gex_contract_rows.extend({"snapshot_date": snapshot, "spot_close": float(spot), **x} for x in gex["contracts"])
        cross = aggregate_strike_expiration(records, greeks_rows, gex["contracts"])
        greeks_payload["by_strike_expiration"] = cross
        oi_payload["by_strike_expiration"] = cross
        gex_payload = {"snapshot_date": snapshot, "spot_close": float(spot),
                       "summary": gex["summary"], "by_strike": gex["by_strike"],
                       "by_expiration": gex["by_expiration"], "by_strike_expiration": cross, "signed_scenarios": gex["signed_scenarios"],
                       "methodology": gex["methodology"],
                       "interpretation_warning": "Unsigned GEX is an OI-weighted model measure. Signed totals are hypothetical position scenarios, not observed dealer inventory."}

        write_json(output / "greeks" / "days" / f"{snapshot}.json", greeks_payload)
        write_json(output / "oi_volume" / "days" / f"{snapshot}.json", oi_payload)
        write_json(output / "gex" / "days" / f"{snapshot}.json", gex_payload)
        greeks_daily.append({"snapshot_date": snapshot, **greeks_payload["summary"], "spot_close": float(spot)})
        oi_daily.append({"snapshot_date": snapshot, **oi_payload["summary"]})
        gex_daily.append({"snapshot_date": snapshot, **gex["summary"],
                          **{f"scenario_{k}_net_gex_1pct_usd": v["net_gex_1pct_usd"] for k, v in gex["signed_scenarios"].items()}})
        contract_rows.extend({**x, "snapshot_date": snapshot, "spot_close": float(spot),
                              "risk_free_rate_annual": float(rate), "dividend_yield_annual": float(dividend),
                              "contract_multiplier": CONTRACT_MULTIPLIER} for x in greeks_rows)
        total_records += n
        print(f"[{day_index}/{len(dates)}] {snapshot}: {n:,} contracts | Greeks OK {greeks_payload['summary']['calculated_count']:,}")

    expected_rows = int(chain_manifest.get("dataset", {}).get("row_count", total_records))
    if total_records != expected_rows:
        raise ValueError(f"Source row reconciliation failed: built {total_records}, manifest expects {expected_rows}.")
    if len(greeks_daily) != int(chain_manifest.get("dataset", {}).get("snapshot_count", len(greeks_daily))):
        raise ValueError("Snapshot count does not reconcile to the Module 2 manifest.")

    csv_write(output / "greeks" / "greeks_daily.csv", greeks_daily)
    csv_write(output / "oi_volume" / "oi_volume_daily.csv", oi_daily)
    csv_write(output / "gex" / "gex_daily.csv", gex_daily)

    parquet_status = "NOT_REQUESTED"
    if args.write_parquet:
        try:
            import pandas as pd
            pd.DataFrame(contract_rows).to_parquet(output / "greeks" / "greeks_contracts.parquet", index=False)
            pd.DataFrame(gex_contract_rows).to_parquet(output / "gex" / "gex_contracts.parquet", index=False)
            pd.DataFrame(oi_change_rows).to_parquet(output / "oi_volume" / "oi_changes.parquet", index=False)
            parquet_status = "WRITTEN"
        except ImportError as exc:
            parquet_status = f"SKIPPED_MISSING_DEPENDENCY: {exc}"
        except Exception as exc:
            parquet_status = f"FAILED: {type(exc).__name__}: {exc}"

    manifest = {
        "module": "04 — Greeks & Exposure", "module_version": "0.1.0-core",
        "stages": {"P4.1": "BUILT", "P4.2": "BUILT", "P4.3": "BUILT"},
        "generated_source": "Module 2 daily JSON exports joined to exact-date Module 3 underlying snapshots",
        "authoritative_parquet_available_in_archive": False,
        "source_chain_manifest_sha256": sha256(chain_manifest_path),
        "source_volatility_manifest_sha256": sha256(vol_manifest_path),
        "snapshot_count": len(greeks_daily), "contract_snapshot_rows": total_records,
        "contract_multiplier": CONTRACT_MULTIPLIER,
        "time_convention": "ACT/365 calendar days from snapshot date to expiration date; T<=0 excluded from BSM Greeks",
        "iv_convention": "decimal per Module 3 manifest; vendor convention still independently unverified; no IV imputation",
        "carry_defaults": {"risk_free_rate_annual": DEFAULT_RISK_FREE_RATE_ANNUAL, "dividend_yield_annual": DEFAULT_DIVIDEND_YIELD_ANNUAL},
        "calculation_status_counts": status_counts,
        "parquet_export_status": parquet_status,
        "signed_gex_scenarios": {k: {"call_sign": v["C"], "put_sign": v["P"], "description": v["description"]} for k, v in SCENARIOS.items()},
        "important_limitations": [
            "This archive did not contain the authoritative source Parquet; outputs are built from the versioned Module 2 JSON export.",
            "Module 3 IV convention is documented as a decimal assumption but is not independently vendor-verified.",
            "Carry values are the exact-date Module 3 values, which may be constant research approximations rather than historical curves.",
            "Contract multiplier is fixed at 100 by project instruction.",
            "Signed GEX outputs are hypothetical positioning scenarios; OI alone does not identify dealer direction."
        ]
    }
    write_json(output / "manifest.json", manifest)
    report = f"""# Module 4 P4.1–P4.3 Build Report\n\n- Module version: `{manifest['module_version']}`\n- Snapshot count: **{manifest['snapshot_count']}**\n- Contract-snapshot rows: **{total_records:,}**\n- Contract multiplier: **100 (fixed project convention)**\n- P4.1 Greeks: **BUILT**; status counts: `{json.dumps(status_counts, sort_keys=True)}`\n- P4.2 OI/Volume: **BUILT**; source-to-aggregate reconciliation is test-gated.\n- P4.3 GEX: **BUILT**; unsigned exposure and four signed scenarios are separate.\n- Parquet export: `{parquet_status}`\n\n## Important limitations\n\nThe supplied archive contains daily Module 2 JSON exports but not the authoritative Parquet. These outputs are reproducible from the JSON exports, but should not be called the final authoritative dataset until rerun against the canonical Parquet. The Module 3 manifest describes IV as a decimal assumption; the vendor convention remains unverified. Signed GEX scenarios are hypothetical, not observed dealer positioning.\n"""
    report_path = output / "reports" / "P4_1_P4_3_BUILD_REPORT.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    output_files = []
    for path in sorted(output.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            output_files.append({"path": path.relative_to(output).as_posix(),
                                 "size_bytes": path.stat().st_size, "sha256": sha256(path)})
    manifest["output_file_count"] = len(output_files)
    manifest["outputs"] = output_files
    write_json(output / "manifest.json", manifest)
    print(json.dumps(manifest, indent=2))

if __name__ == "__main__":
    main()
