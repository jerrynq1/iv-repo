# Module 4 Data Dictionary — v1.0.0-rc1

All public JSON is derived from the supplied Module 2 daily chain JSON and exact-date Module 3 underlying JSON. Raw Parquet is not included. Contract multiplier is fixed at 100.

## Scenario daily shard: `assets/data/exposure/scenarios/days/YYYY-MM-DD.json`

| Field | Meaning |
|---|---|
| `snapshot_date` | Original EOD chain date |
| `spot_close` | Exact-date underlying close |
| `contract_multiplier` | Always 100 |
| `scenario_count` | 75 combinations per snapshot |
| `scenarios[].price_shock_pct` | Absolute percentage change to spot |
| `scenarios[].iv_shock_points` | Absolute volatility-point shock, e.g. +2 means +0.02 decimal IV |
| `scenarios[].time_shock_calendar_days` | Calendar days advanced from snapshot date |
| `scenarios[].valuation_date` | Snapshot date plus time shock |
| `scenarios[].positioning_scenario` | Explicit hypothetical Call/Put sign assumption |
| `scenarios[].contract_count` | Contracts valid for the shocked valuation |
| `scenarios[].skipped_counts` | Counts by invalid input, expired contract, nonpositive shocked IV, or BSM failure |
| `scenarios[].metrics.unsigned_gex_1pct_usd` | Unsigned GEX for a 1% QQQ move, USD-equivalent |
| `scenarios[].metrics.scenario_signed_gex_1pct_usd` | Hypothetical signed GEX, USD-equivalent for 1% move |
| `scenarios[].metrics.call_dex_spot_notional_usd` | Call Delta × OI × 100 × shocked Spot |
| `scenarios[].metrics.put_dex_spot_notional_usd` | Put Delta × OI × 100 × shocked Spot |
| `scenarios[].metrics.scenario_signed_dex_spot_notional_usd` | Hypothetical signed DEX, USD spot-notional |
| `scenarios[].metrics.*` | OI-weighted model Greeks and advanced sensitivities; units in methodology |

## Scenario summary and flat results

`scenario_summary.json` contains per-shock cross-snapshot descriptive means/medians. `scenario_results.csv` contains one row per snapshot-scenario combination (14,775 rows).

## Historical research: `historical_research.json`

Contains feature definitions, sample counts, chronological split dates, train/validation/test metrics, simple baselines, leakage assertions, event-study regime counts and limitations. Flattened row-level research inputs are also in `historical_exposure_features.csv`. `research_features.json` contains one feature row per EOD snapshot and exact later-snapshot forward returns.

## Missing and zero

Null/missing values are never coerced to zero. No-root Zero Gamma remains null. A scenario with no eligible contracts has a non-OK status and an empty metrics object.

## Private Parquet exports

`scenario_results.csv` and `historical_exposure_features.csv` are the portable build outputs. Run `scripts/export_module4_parquet.py` with `pyarrow` in Colab to create private Parquet copies outside the public repository.
