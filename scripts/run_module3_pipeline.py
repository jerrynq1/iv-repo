#!/usr/bin/env python3
"""Canonical Module 3 rebuild/report pipeline.

Default mode rebuilds reports from existing daily JSON shards without recalibration.
Pass --recalibrate to rerun the Raw SVI and SSVI calibration stages first.
"""
from __future__ import annotations
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def run(script: str, *, force_recalibrate: bool = False) -> None:
    path = ROOT / "scripts" / script
    print(f"\\n=== {script} ===", flush=True)
    env = os.environ.copy()
    if force_recalibrate:
        env["QQQ_FORCE_RECALIBRATE"] = "1"
    subprocess.run([sys.executable, str(path)], cwd=ROOT, env=env, check=True)

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recalibrate", action="store_true",
                        help="Re-run Raw SVI + SSVI calibration; this rewrites daily JSON shards.")
    args = parser.parse_args()
    data = ROOT / "assets/data/volatility"
    if not (data / "days").is_dir() or not list((data / "days").glob("*.json")):
        raise SystemExit("Missing assets/data/volatility/days/*.json")
    if args.recalibrate:
        source_underlying = ROOT / "inputs/QQQ_underlying_daily.csv"
        if not source_underlying.exists():
            raise SystemExit(f"Missing canonical underlying input: {source_underlying}")
        # Reuse day shards already stamped with the exact engine/config; this
        # makes interrupted recalibrations safely resumable without changing results.
        run("build_calibration_v071.py")
        run("recalibrate_ssvi_v071.py")
        run("rebuild_v071_reports.py")
        run("finalize_v112_qa.py")
        run("build_analytics_index.py")
    else:
        # Report-only mode must not rewrite any daily JSON shard.
        run("rebuild_v071_reports.py")
        run("build_analytics_index.py")
    run("run_p2_validation.py")
    print("\nCanonical Module 3 pipeline completed. Run pytest and inspect reports before release.")

if __name__ == "__main__":
    main()
