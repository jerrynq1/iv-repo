# Module 3 v1.0.1 — Quantitative Integrity & Calibration QA

## Scope

This release addresses P0.1–P0.4. The existing 3D chart controls (rotate, zoom, reset) and the rest of the page layout are intentionally preserved.

## P0.1 — IV observation and chart safety

- Audited all 177,065 displayed Smile observations across 197 daily shards.
- No zero, null, negative, or non-finite `iv_pct` values were found in the current exported Smile arrays.
- The browser now independently filters plotted Smile and surface observations to finite, strictly positive IV values, preventing missing/invalid values from being coerced into chart coordinates.
- Raw SVI observation and residual traces are built from aligned, finite, positive observation rows.
- This means the screenshot's near-zero points are not proven to be zero-IV source records; they may be small positive IV observations. The chart-level guard is still added as defensive validation.

## P0.2 — Raw SVI recalibration

- Rebuilt all 2,698 expiry fits using the v0.7.1 quality screen.
- Screen: DTE >= 7, IV 3%–200%, spread/mid <= 25%, and exclude existing review-flagged rows.
- Original market observations remain preserved; screening applies only to calibration inputs.
- Results: 2,382 FIT_OK, 136 FIT_FAILED, 180 INSUFFICIENT_POINTS.
- 1,097 fits pass the finite-grid butterfly diagnostic; 1,421 remain REVIEW.
- No FIT_OK Raw SVI fit remains for DTE < 7.

## P0.3 — SSVI surface support and diagnostics

- Rebuilt the SSVI snapshot fits on the screened expiry slices.
- Results: 197 optimizer FIT_OK snapshots; 192 calendar grid PASS and 5 REVIEW; 140 butterfly sufficient-condition PASS and 57 REVIEW.
- Surface cells outside the observed calibration log-forward-moneyness range for each expiry are now masked as null. This reduces the visual risk of presenting unsupported extrapolation as observed-domain fit.
- The 3D chart remains interactive; rotate, zoom, and reset controls were not intentionally changed.
- Calendar checks and butterfly sufficient conditions remain diagnostics, not a global proof of static-arbitrage freedom.

## P0.4 — Reporting consistency

- Rebuilt `manifest.json`, per-day SHA-256 values, SVI/SSVI diagnostics CSVs, calibration summary, and v1.0.1 release QA JSON from the rebuilt daily shards.
- UI labels now distinguish optimizer status from calendar/butterfly diagnostic outcomes and show `NOT CHECKED` when a diagnostic is absent.
- RMSE shown for SSVI is explicitly IV RMSE in percentage points where available.

## Validation

- Python tests: 13 passed (`PYTHONPATH=src python -m pytest -q`).
- JavaScript syntax: `node --check assets/js/volatility.js` passed.
- Manifest shard checksums: 197/197 match.
- Smile IV audit: 0 invalid IV values among 177,065 observations.
- Raw SVI fits with DTE < 7: 0.

## Known limitations

- Vendor IV scale convention is still unverified independently.
- Source Delta convention remains unverified; ATM/RR25/BF25 remain source-Delta proxies.
- Carry remains a user-supplied constant approximation, not a date-varying historical curve.
- Finite-grid Raw SVI checks and SSVI sufficient-condition/calendar diagnostics do not prove global arbitrage freedom.
- Static website does not independently reprice market quotes.
