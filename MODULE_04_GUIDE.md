# Module 4 — Greeks & Exposure (Core v0.1.0)

This core build implements P4.1–P4.3 and includes a preliminary static dashboard preview for GEX, OI/Volume and strike × expiration heatmap. It does not yet include the Zero Gamma engine, DEX, advanced Greeks, scenario simulator or historical research. See `MODULE_04_DASHBOARD_PREVIEW_REPORT.md` for this increment’s validation and limitations.

## Included

- **P4.1 — BSM Greeks:** theoretical price, Delta, Gamma, Theta, Vega and Rho. Contract-level outputs can be written to Parquet; public JSON shards contain daily summaries and strike/expiration aggregates.
- **P4.2 — OI & Volume:** Call/Put OI and Volume by strike and expiration, Put/Call ratios, Volume/OI, concentration, and nonzero OI changes where the same contract exists in the previous available snapshot.
- **P4.3 — GEX:** unsigned Call/Put GEX by strike and expiration, plus four clearly labeled hypothetical signed-position scenarios.

## Fixed conventions

- Contract multiplier is **100**.
- BSM uses continuous dividend yield.
- Time to expiry is calendar DTE / 365 (ACT/365). Contracts with T <= 0 do not receive BSM Greeks.
- IV is consumed as decimal per the Module 3 manifest. Vendor IV convention is not independently verified.
- Theta is conventional calendar-time-passage theta, annualized and per calendar day.
- Vega is available per 1.00 volatility and per 1 volatility point.
- Rho is available per 1.00 rate and per one percentage point.
- Missing values are not silently converted to zero.

See `docs/module_04/METHODOLOGY_P4_1_P4_3.md` for formulas and caveats.

## Build

From the repository root:

```bash
python -m pip install -r requirements-module4.txt
PYTHONPATH=src python scripts/build_module4_core.py
```

To also create contract-level Parquet outputs (requires `pyarrow`):

```bash
PYTHONPATH=src python scripts/build_module4_core.py --write-parquet
```

Outputs are written to `assets/data/exposure/`:

- `greeks/days/YYYY-MM-DD.json` — daily Greeks summaries and aggregates by strike/expiration.
- `oi_volume/days/YYYY-MM-DD.json` — OI/Volume aggregates and sparse nonzero OI changes.
- `gex/days/YYYY-MM-DD.json` — unsigned GEX aggregates and signed scenario totals.
- `manifest.json` — source manifest hashes, assumptions, status counts and output SHA-256 checksums.
- `reports/P4_1_P4_3_BUILD_REPORT.md` — build summary.

The JSON exports are intended for the static frontend. Open `exposure.html` for the Module 4 dashboard preview. Contract-level rows are not duplicated into large public JSON shards; enable Parquet export in the research environment when contract-level persistence is required.

## Current source limitation

The supplied v1.1.2 archive contains 197 daily Options Chain JSON shards and 197 exact-date Module 3 underlying snapshots, but not the authoritative source Parquet. The current build reconciles 201,100 contract-snapshot rows and 197 dates against the Module 2 manifest and records both source-manifest hashes. Before declaring a final research release, run the calculation from the canonical Parquet in the normal Colab environment and reconcile results against this JSON-export build.

## Validation

```bash
PYTHONPATH=src pytest -q
python -m compileall -q src scripts tests
```

The test suite covers analytical/finite-difference Greek checks, put-call parity, theta convention, invalid/expired inputs, OI/Volume aggregation, null denominator handling, OI change semantics, GEX scaling and signed-scenario separation.

## Interpretation warnings

- OI and daily Volume do not identify buyer/seller initiation, opening/closing activity, or dealer inventory.
- Unsigned GEX is a model-based OI-weighted measure. Signed GEX is only a hypothetical position assumption.
- The displayed GEX convention is `Gamma_BSM × OI × 100 × Spot² × 0.01`, reported as USD-equivalent exposure for a 1% spot move.
- These calculations are not forecasts or guaranteed support/resistance levels.
