# Module 3 v0.4.0 — Volatility Surface

- Added audited-Parquet candidate screening without modifying source rows.
- Added IV Smile/Skew by strike, positive-DTE expiry summaries and delta-near-0.50 ATM proxy.
- Added Strike × DTE × IV 3D export for the no-underlying mode.
- Added optional QQQ spot/rate/dividend join for log-forward-moneyness.
- Added Raw SVI and global SSVI fit functions with numerical fit and arbitrage diagnostics.
- Added daily JSON shards, manifest, reports and GitHub Pages Module 3 page.
- Added six unit tests for candidate screening, zero OI/Volume retention, IV scaling and model formulas.
- No source Parquet rows are modified or deleted.
