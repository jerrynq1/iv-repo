# Module 3 v1.1.0 — P2 Research Validation

## Scope

This release adds the final P2 research-validation layer on top of the existing Module 3 v1.0.2 implementation. It does not replace the existing website, Module 1, Module 2, or the raw Parquet source.

## Implemented

- Deterministic multi-start Raw SVI fitting in the reusable Python research library, with optimizer attempt counts, convergence message, optimality, and explicit sparse-slice reasons.
- Multi-start metadata in the production Raw SVI builder and the constrained SSVI recalibration script.
- Calibration failure diagnostics that keep `FIT_FAILED` separate from `INSUFFICIENT_POINTS`.
- Sensitivity analysis for spread threshold, IV floor/cap, and minimum DTE.
- Chronological one-snapshot-ahead SSVI carry-forward benchmark, scored only against next-snapshot observations.
- Daily SSVI parameter stability report.
- Raw SVI butterfly diagnostics at 501, 1001, and 2001 grid points over expanded log-forward-moneyness support.
- Canonical pipeline runner (`scripts/run_module3_pipeline.py`) with safe report-only default and explicit `--recalibrate` mode.
- Dedicated P2 notebook (`notebooks/03_module3_p2_validation.ipynb`), pinned P2 dependency file, automated tests, and release documentation.

## Results on the uploaded repository ZIP

The reports were generated after a full recalibration of the 197 daily JSON snapshots in a staging copy of the uploaded repository:

| Diagnostic | Result |
|---|---:|
| Daily snapshots | 197 |
| Raw SVI expiry slices | 2,698 |
| Raw SVI `FIT_OK` | 2,479 |
| Raw SVI `FIT_FAILED` | 39 |
| Raw SVI `INSUFFICIENT_POINTS` | 180 |
| SSVI `FIT_OK` snapshots | 197 |
| Walk-forward transitions | 196 |
| Walk-forward scored observations | 84,706 |
| Walk-forward median RMSE | 5.064 IV percentage points |
| Walk-forward median MAE | 2.901 IV percentage points |
| SSVI rho range | -0.574 to 0.000 |
| SSVI eta range | 0.317 to 1.997 |
| SSVI gamma range | 0.250 to 0.810 |
| Sensitivity configurations | 6 |
| Sensitivity sample | 10 of 197 snapshots (every 20th snapshot) |
| Expanded butterfly grid diagnostics | 7,437 |
| Expanded-grid PASS diagnostics | 2,975 |
| Expanded-grid REVIEW diagnostics | 4,462 |

## Sensitivity sample results

The sensitivity experiment uses the same 10 deterministic chronological snapshots for each configuration. Already review-flagged quotes remain excluded in every configuration because the source JSON does not preserve sufficiently granular reason codes to safely reclassify them.

| Configuration | FIT_OK | FIT_FAILED | Insufficient | Median RMSE (IV pp) |
|---|---:|---:|---:|---:|
| Baseline: DTE≥7, IV 3–200%, spread≤25% | 124 | 2 | 10 | 1.188 |
| Spread≤15% | 122 | 3 | 11 | 1.163 |
| Spread≤50% | 125 | 1 | 10 | 1.045 |
| IV cap 150% | 125 | 1 | 10 | 1.183 |
| DTE≥14 | 118 | 1 | 17 | 1.155 |
| IV floor 5% | 125 | 1 | 10 | 1.183 |

The multi-start production recalibration reduced Raw SVI optimizer failures from 136 to 39. The remaining 39 failures report maximum function evaluations exceeded; the 180 insufficient slices have fewer than seven quality-screened unique strikes. These remain visible and are not relabelled as successful fits.

These values are descriptive sample results, not evidence that a looser spread filter is preferable. The sample is intentionally bounded to keep reproducible recalibration practical; it is not a full-sample sensitivity recalibration.

## QA

- Python tests: 22/22 passed.
- Python AST syntax: 13 files passed; JavaScript syntax: 5 files passed.
- Strict JSON parse: 471 files passed; 2 notebooks passed schema validation.
- SHA-256 integrity: 197/197 volatility shards, 197/197 Options Chain daily shards, and 64/64 contract-history buckets verified.
- P2 summary JSON uses strict JSON serialization (`allow_nan=False`).
- Full recalibration/report/P2 pipeline completed successfully on a staging copy; the uploaded original ZIP was preserved.
- Machine-readable QA: `assets/data/volatility/reports/module3_v1.1.0_release_qa.json`.

## Important limitations / remaining release gate

- The raw Parquet file is not part of the uploaded ZIP and remains external/private. The calibration rebuild operates on the existing 197 daily market-observation JSON shards; raw-Parquet-to-observation-shard preprocessing remains outside this runner.
- The full `--recalibrate` path was run on a staging copy of the uploaded repository. It rewrote the staged 197 daily JSON shards; the uploaded original ZIP was preserved.
- Walk-forward is a one-step carry-forward benchmark, not a trading strategy. Its median RMSE/MAE should be treated as a baseline that still requires comparison with alternative forecasting baselines and out-of-sample periods beyond 2011.
- Finite-grid calendar/butterfly checks are diagnostics, not a global proof of no arbitrage.
- IV and source Delta vendor conventions remain unverified; carry inputs remain user-supplied approximations.
- This ZIP has not been pushed to GitHub and GitHub Pages has not been deployed by this release process.

## Run

Report-only (safe default):

```bash
PYTHONPATH=src python scripts/run_module3_pipeline.py
```

Full recalibration (rewrites daily JSON; back up first):

```bash
PYTHONPATH=src python scripts/run_module3_pipeline.py --recalibrate
```

Tests:

```bash
PYTHONPATH=src pytest -q
```
