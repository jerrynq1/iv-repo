# Module 3 v1.1.2 — Full source audit and analytics consistency fix

## Overview

This patch release follows the v1.1.1 source/performance audit. It does not change the Raw SVI calibration objective or the calibrated parameter values. It fixes the stale Historical Analytics index, adds a correctly defined SSVI RMSE in total-variance units, records the index checksum in the manifest, and strengthens regression tests.

## Changes

- Rebuilt `assets/data/volatility/analytics/history.json` directly from the canonical 197 daily volatility shards. Historical Raw SVI median RMSE and SSVI total-variance RMSE now agree with the current daily model output instead of retaining stale pre-recalibration values.
- Added `ssvi.rmse_total_variance = sqrt(mean((w_model - iv_observed^2 * T)^2))`. This is a total-variance-space RMSE and must not be compared numerically with Raw SVI RMSE in IV percentage points.
- Added schema/module version, date bounds, and explicit ATM/RR25/BF25/error methodology metadata to the analytics index while preserving the fields consumed by the current analytics UI.
- Added an `analytics_index` entry to the volatility manifest, including relative file path, byte size, snapshot count and SHA-256 checksum.
- Added regression checks comparing every historical analytics row with its canonical daily shard and verifying the analytics file checksum against the manifest.
- Added fingerprinted SSVI resume: a snapshot fit is reused only when its exact calibrated input arrays and optimizer/grid settings match; changed input/configuration triggers a refit.
- Kept Module 2 data untouched. All 197 daily Options Chain shards and 64 contract-history buckets still match their manifest checksums.

## Validation snapshot

- Python tests: 30/30 PASS.
- Python compile checks: `src`, `scripts`, and `tests` PASS.
- JavaScript syntax: all 5 repository JavaScript files PASS `node --check`.
- JSON: 473 files parse successfully.
- Notebook: schema validates and all 9 code cells compile after IPython magic transformation.
- Volatility daily shards: 197/197 SHA-256 PASS.
- Options Chain daily shards: 197/197 SHA-256 PASS.
- Options Chain history buckets: 64/64 SHA-256 PASS.
- Analytics history index: 197/197 daily rows and manifest SHA-256 PASS.

## Research output retained

- Raw SVI: 2,512 `FIT_OK`, 6 `FIT_FAILED`, 180 `INSUFFICIENT_POINTS` across 2,698 expiry slices.
- SSVI: 197/197 optimizer `FIT_OK`; 197/197 calendar finite-grid diagnostics pass; 197/197 butterfly sufficient-condition diagnostics pass.
- P2 validation: 196 chronological one-step transitions; 6 sensitivity configurations run on the documented 10-of-197 sample; 7,536 multi-resolution arbitrage-grid rows.
- Raw SVI butterfly grid: 1,071 pass and 1,447 review; this is a separate finite-grid diagnostic and is not equivalent to optimizer status.

## Runtime measurement

The report-only canonical pipeline (rebuild calibration reports, regenerate analytics index, run P2 validation; no calibration) completed in 29.28 seconds with peak process RSS of 359,568 KB on the audit runtime. An unchanged SSVI resume pass verified all 197 fingerprints and skipped all 197 optimizer fits in 2.93 seconds (4.05 seconds total process time, peak RSS 127,784 KB). A cold full nonlinear recalibration remains more expensive; these are machine-specific measurements, not universal guarantees.

## Limitations

- The raw Parquet source was not included in the uploaded repository ZIP; a fresh Parquet-to-JSON end-to-end rebuild could not be executed in this audit.
- The combined `run_module3_pipeline.py --recalibrate` command exceeded the audit execution budget at the P2 stage. All preceding stages completed, and P2 passed when run directly; confirm the combined cold pipeline in the normal Colab/Linux environment before treating it as fully end-to-end validated.
- A browser visual/interaction smoke test was blocked by the audit environment. JavaScript syntax and generated data were checked; deploy and inspect the pages in a normal browser before relying on the UI.
- GitHub Pages was not pushed or deployed from this environment.
- IV vendor convention and Source Delta convention remain unverified. Carry values are research approximations, not independently verified historical curves.
- Walk-forward is a one-step persistence benchmark, not a validated trading strategy or proof of forecasting skill.
- Finite-grid and sufficient-condition diagnostics are not global proofs of arbitrage freedom.
