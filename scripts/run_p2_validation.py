#!/usr/bin/env python3
"""Run Module 3 P2 research validation on existing daily JSON shards."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from qqq_lab.research_validation import run_p2_validation

ROOT = Path(__file__).resolve().parents[1]

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "assets/data/volatility",
                        help="Directory containing days/*.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "assets/data/volatility/reports")
    args = parser.parse_args()
    summary = run_p2_validation(args.data_dir, args.output_dir)
    print(json.dumps({
        "snapshot_count": summary["snapshot_count"],
        "fit_failed": summary["calibration_failure_diagnostics"]["fit_failed"],
        "insufficient_points": summary["calibration_failure_diagnostics"]["insufficient_points"],
        "walk_forward_transitions": summary["walk_forward"]["evaluated_transitions"],
        "sensitivity_configs": len(summary["sensitivity"]["configurations"]),
        "arbitrage_grid_rows": summary["expanded_arbitrage_grid"]["diagnostic_rows"],
        "walk_forward_scored_expiries_with_theta_extrapolation": summary["walk_forward"]["scored_expiries_with_theta_extrapolation"],
    }, indent=2))

if __name__ == "__main__":
    main()
