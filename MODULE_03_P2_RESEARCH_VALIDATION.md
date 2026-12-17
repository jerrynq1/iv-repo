# Module 3 P2 — Research Validation and Reproducibility

## What this adds

The P2 layer turns the final research-validation tasks into reproducible outputs under `assets/data/volatility/reports/`.

| Output | Purpose |
|---|---|
| `p2_calibration_failure_diagnostics.csv` | Per-expiry status and reason; separates optimizer failures from sparse slices. |
| `p2_sensitivity_detail.csv` | Per-expiry results for each sensitivity configuration. |
| `p2_sensitivity_summary.csv` | Aggregated status counts and error metrics by configuration. |
| `p2_ssvi_parameter_stability.csv` | Daily rho/eta/gamma values and one-step parameter changes. |
| `p2_walk_forward_one_step.csv` | One-snapshot-ahead carry-forward predictions and scoring. |
| `p2_expanded_arbitrage_grid.csv` | Raw SVI butterfly diagnostics at multiple grid resolutions. |
| `p2_validation_summary.json` | Machine-readable summary, experiment design, and limitations. |

## Methodology

### Calibration failure diagnostics

`FIT_FAILED` means the optimizer did not report a successful fit. In the current stored shards, all 39 remaining failures report maximum function evaluations exceeded. `INSUFFICIENT_POINTS` means the expiry did not meet the minimum unique-moneyness sample requirement; the 180 current cases have fewer than seven quality-screened unique strikes. These are separate categories and must not be merged.

### Sensitivity analysis

Six configurations vary:
- Maximum relative bid/ask spread: 15%, 25% baseline, 50%.
- IV lower bound: 3% baseline and 5%.
- IV upper bound: 150% and 200% baseline.
- Minimum DTE: 7 baseline and 14.

To keep the experiment bounded, the same deterministic every-20th-snapshot sample is used for all configurations. This release's 197 snapshots yield 10 sampled dates. Existing `review_flag=true` quotes remain excluded for all configurations because the daily JSON does not encode sufficiently granular review reasons. The results are therefore sensitivity to the stated thresholds conditional on the conservative review screen, not a reclassification of review observations.

### Walk-forward benchmark

For each target snapshot, the model takes only the immediately preceding snapshot's SSVI rho/eta/gamma and theta term structure. It interpolates theta to the target expiry and predicts target IV across the target snapshot's stored calibration observations. Target observations are used only to calculate errors, not to fit parameters.

Metrics are RMSE and MAE in IV percentage points. This is a one-step persistence/carry-forward benchmark, not a trading strategy and not proof of forecasting skill.

### SSVI stability

Daily rho, eta, gamma and first differences are exported. These movements are descriptive and can reflect changes in quote composition, expiry coverage, or optimizer behavior as well as true model instability.

### Arbitrage diagnostics

Raw SVI butterfly `g(k)` is evaluated at 501, 1001, and 2001 points over a domain extending beyond the observed k support. Calendar and butterfly results remain numerical diagnostics. A finite grid cannot prove global absence of arbitrage.

## Canonical pipeline

`scripts/run_module3_pipeline.py` is the canonical orchestration entry point.

- Default report-only mode rebuilds reports and P2 diagnostics from existing daily JSON without rewriting daily JSON shards.
- `--recalibrate` first reruns Raw SVI and SSVI calibration, then rebuilds all reports and QA. It rewrites daily JSON and must only be used after creating a backup or committing the current data.

The raw Parquet source remains outside the repository and was not modified. The canonical P2 pipeline recalibrates the versioned daily JSON market-observation shards and their reports; the original raw-Parquet-to-observation-shard data-preparation step remains external to this release runner.

## Reproduction

```bash
pip install -r requirements-module3-p2.txt
PYTHONPATH=src python scripts/run_module3_pipeline.py
PYTHONPATH=src pytest -q
```

For a full calibration rebuild:

```bash
PYTHONPATH=src python scripts/run_module3_pipeline.py --recalibrate
```

## Known limitations

- The P2 sensitivity experiment is a 10-snapshot deterministic sample, not a full 197-snapshot recalibration.
- The walk-forward evaluation covers the 2011 dataset only.
- The raw Parquet input is not bundled; report-only mode consumes the existing daily JSON artifacts.
- IV vendor units and source Delta convention remain unverified.
- Carry uses the documented user-supplied constant approximations.
