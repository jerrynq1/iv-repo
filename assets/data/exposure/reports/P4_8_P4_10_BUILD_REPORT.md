# Module 4 P4.8–P4.10 Build Report

- Snapshot count: 197
- Scenarios per snapshot: 75 (5 price × 5 IV-point × 3 calendar-time shocks)
- Position sign assumption: CALLS_SHORT_PUTS_LONG
- Contract multiplier: 100 (fixed)
- Scenario outputs: `scenarios/days/*.json`; manifest `scenarios/manifest.json`.
- Historical research: `historical_research.json`, `research_features.json`.
- Chronological train/validation/test: 60/20/20; no random shuffle; train-only standardization.
- Optional Parquet: not_written_pyarrow_missing.
- Source: Module 2 daily JSON plus exact-date Module 3 underlying JSON.
- Canonical raw Parquet reconciliation: NOT PERFORMED (source absent from supplied repository).
- Browser/GitHub Pages visual test: NOT CERTIFIED by this build.
- Research outputs are descriptive/conditional, not causal, forecasts, or investment advice.
