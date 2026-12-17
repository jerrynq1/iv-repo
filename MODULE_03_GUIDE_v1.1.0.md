# Module 3 v1.0.2 — User Guide Addendum

## 3D SSVI surface interpretation

The surface now displays the full fitted SSVI grid. The observed `k_min` / `k_max` for each expiry are available in `surface.support_by_expiry` and the calibration report. Outside those bounds, the SSVI shape is extrapolated. Extrapolated model values are displayed to preserve the fitted shape but must not be interpreted as observed market prices or validated quotes.

Market observations are split visually:
- Orange: inside the stated calibration screen (DTE >= 7, IV 3%–200%, spread/mid <= 25%, and no existing review flag).
- Pink: review-flagged or outside the calibration screen. These observations remain visible for audit and are not included in the SSVI calibration.

The 3D rotate, zoom, and reset controls remain unchanged.

## Term Structure

The selected snapshot displays combined ATM proxy, Call +0.50 Delta proxy, and Put -0.50 Delta proxy. The underlying rule is the median valid IV with `||source Delta| - 0.50| <= 0.10`. Hover a point to inspect the count of valid observations. Missing maturities are not connected or interpolated.

## 25D Risk Reversal / Butterfly

Metrics are source-Delta proxies because the vendor's Delta convention has not been independently verified. If the page displays N/A, read the status beneath the metric: either no valid interpolation bracket exists for both wings or the export does not contain a computable metric. The application does not manufacture missing values.

## Expiry calibration report

The report updates with the selected snapshot and lists N, optimizer status, RMSE/MAE in IV percentage points, Raw SVI butterfly grid diagnostic, and observed log-forward-moneyness support. Use Export Calibration CSV to save the current snapshot report.


## v1.1.0 P2 Research Validation

See `MODULE_03_P2_RESEARCH_VALIDATION.md` for the sensitivity design, chronological walk-forward benchmark, SSVI stability analysis, expanded arbitrage grid diagnostics, canonical pipeline commands, and limitations. Use `scripts/run_module3_pipeline.py` for report-only rebuilds. Use `--recalibrate` only after backing up the existing daily JSON shards.
