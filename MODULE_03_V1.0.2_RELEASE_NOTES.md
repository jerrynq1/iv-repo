# Module 3 v1.0.2 — Surface Coverage & Expiry Calibration Report

## User-requested scope

- Preserve the existing 3D interaction controls (rotate, zoom, reset); no control behavior was intentionally changed.
- Retain the full SSVI fitted grid instead of null-masking cells outside each expiry's observed k-range.
- Preserve all finite, positive market IV observations in the 3D overlay. Observations inside the calibration screen are orange; review-flagged or out-of-screen observations are pink and are not used by the SSVI calibration.
- Expose per-expiry observed k-support so the user can distinguish observed-domain fit from model extrapolation.

## P1.1 — Term Structure

- Clarified the combined ATM proxy, Call +0.50 Delta proxy, and Put -0.50 Delta proxy labels.
- Added valid observation counts to point hover details.
- Kept gaps as gaps (`connectgaps=false`); no interpolation or forward-fill is introduced.
- Clarified that these are source-Delta proxies, not independently repriced forward ATM IV.

## P1.2 — 25D Risk Reversal / Butterfly

- Added explicit availability notes below the RR25 and BF25 metrics.
- When a value exists, the UI labels it as a source-Delta proxy with unverified Delta convention.
- When absent, the UI distinguishes a missing valid 25D interpolation bracket from a metric missing in the export.
- No synthetic 25D values are generated.

## P1.3 — Calibration Report

- Added an expiry-level table for expiration, DTE, calibration observation count, fit status, RMSE IV (pp), MAE IV (pp), butterfly grid diagnostic, and observed k-support.
- Added CSV export for the selected snapshot's calibration report.

## Recalibration and QA

- Rebuilt the 197 SSVI snapshot fits from screened Raw SVI observations.
- Raw SVI: 2,382 FIT_OK; 136 FIT_FAILED; 180 INSUFFICIENT_POINTS.
- SSVI: 197 optimizer FIT_OK; 197 calendar grid diagnostics PASS; 197 butterfly sufficient-condition diagnostics PASS.
- These SSVI checks are finite-grid / sufficient-condition diagnostics, not proof of global static-arbitrage freedom.
- 177,065 positive finite market IV observations retained in the exported smile arrays; the browser surface overlay keeps review/out-of-screen observations visible but visually distinct.
- Full SSVI grid cells outside each expiry's observed k-support are extrapolations. They are displayed to preserve the model shape, with the limitation disclosed in the UI.

## Validation

- Python tests: 15 passed.
- JavaScript syntax checks: passed for `volatility.js` and `v10-analytics.js`.
- Manifest SHA-256: 197/197 daily shards match.
- Raw SVI FIT_OK with DTE < 7: 0.
- Full SSVI grid dimensions and support metadata: valid across all 197 snapshots.

## Limitations

- Vendor IV scale convention remains unverified independently.
- Source Delta convention remains unverified; ATM/RR25/BF25 are source-Delta proxies.
- Carry remains a user-supplied constant approximation.
- Extreme/review observations are visible but excluded from calibration by the stated quality screen.
- Full-grid SSVI values outside observed k-support are extrapolations and should not be treated as market-observed values.
- Static site does not independently reprice market quotes.
