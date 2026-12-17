# Module 4 Changelog

## v1.0.0-rc1 — 2026-12-17

- Added P4.8 deterministic scenario grid: 75 combinations per EOD snapshot across price, IV volatility-point and calendar-time shocks.
- Recalculates BSM Greeks, GEX, DEX and advanced Greeks; records excluded contracts and reasons.
- Added interactive Scenario Simulator to the static Exposure dashboard with explicit sign scenario, metric comparison and CSV export.
- Added P4.9 historical exposure features, descriptive signed-GEX regime event summaries and chronological 60/20/20 train/validation/test evaluation with train-only scaling and simple baselines.
- Added P4.10 release validation script, QA report, data dictionary, methodology, release manifest and checksums.
- Contract multiplier remains fixed at 100.
- Release gates still pending: canonical raw-Parquet reconciliation and live browser/GitHub Pages visual QA.
