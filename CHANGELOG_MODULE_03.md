# Module 3 v0.4.0 — Volatility Surface

- Added audited-Parquet candidate screening without modifying source rows.
- Added IV Smile/Skew by strike, positive-DTE expiry summaries and delta-near-0.50 ATM proxy.
- Added Strike × DTE × IV 3D export for the no-underlying mode.
- Added optional QQQ spot/rate/dividend join for log-forward-moneyness.
- Added Raw SVI and global SSVI fit functions with numerical fit and arbitrage diagnostics.
- Added daily JSON shards, manifest, reports and GitHub Pages Module 3 page.
- Added six unit tests for candidate screening, zero OI/Volume retention, IV scaling and model formulas.
- No source Parquet rows are modified or deleted.

## v1.0.1 — Quantitative Integrity & Calibration QA

- Added finite-positive IV guards to Smile, Raw SVI, residual, and surface chart rendering.
- Rebuilt 2,698 Raw SVI expiry fits with DTE/IV/spread/review-flag screening.
- Rebuilt 197 snapshot-wide SSVI fits and retained explicit calendar/butterfly REVIEW states.
- Masked SSVI surface cells outside observed calibration support for each expiry.
- Regenerated manifest checksums, calibration reports, and v1.0.1 release QA.
- Preserved existing 3D interaction controls.


## v1.0.2 — Surface coverage and expiry QA

- Restored full SSVI fitted grid with observed-support metadata; extrapolated regions are disclosed.
- Kept all positive finite market IV observations visible, separating calibration-screen points from review/out-of-screen points.
- Clarified Term Structure ATM proxy labels and hover counts.
- Added RR25/BF25 availability reasons and expiry-level calibration report with CSV export.


## v1.1.0 — P2 Research Validation

- Added deterministic multi-start Raw SVI fitting with optimizer diagnostics and explicit insufficient-data reasons.
- Added multi-start metadata to the Raw SVI and constrained SSVI calibration scripts.
- Added per-expiry `FIT_FAILED` / `INSUFFICIENT_POINTS` diagnostics.
- Added spread / IV-bound / minimum-DTE sensitivity experiments with a deterministic 10-snapshot sample.
- Added one-snapshot-ahead chronological SSVI carry-forward evaluation, scored on next-snapshot observations only.
- Added daily SSVI parameter stability and multi-resolution Raw SVI butterfly diagnostics.
- Added a canonical Module 3 pipeline runner with safe report-only default and explicit recalibration mode.
- Added a dedicated P2 notebook, pinned P2 dependencies, tests, methodology, and release notes.
- Preserved all existing daily market observations and did not modify the raw Parquet source.
