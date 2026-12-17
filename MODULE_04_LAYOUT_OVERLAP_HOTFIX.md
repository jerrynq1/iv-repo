# Module 04 Layout Overlap Hotfix

## Changes
- Reverted Exposure Heatmap to a scrollable Strike x Expiration HTML table, keeping Plotly.js for GEX, OI, Volume and Greeks profiles.
- Isolated each section in normal document flow; added explicit block sizing, `clear`, `flow-root`, and stacking isolation to prevent chart surfaces from painting over adjacent sections.
- Added cache-busting query versions to the Module 04 CSS and JS references so GitHub Pages/browser caches cannot mix the previous heatmap renderer with the new Plotly chart code.
- Rebuilt expiration-filtered profiles from `by_strike_expiration` instead of filtering aggregate `by_strike` rows that do not carry expiration.
- Reworked signed heatmap color handling for Delta, Theta and Rho; negative values are retained and shown on the negative side of the palette.
- Reset export state on every render and disable CSV export when the current selection has no rows.
- Added Plotly resize handling for responsive chart hosts.

## Validation
- `node --check assets/js/exposure.js`: PASS.
- `PYTHONPATH=src python -m pytest -q tests`: 17 passed.
- Exposure data regression scan: 197 snapshots, 16,983 finite aggregation/metric checks passed.
- Browser visual test: NOT RUN. Chromium launch is blocked by the execution environment, so a live screenshot is still required after deployment.
- Raw Parquet reconciliation: NOT RUN; raw Parquet was not included in the supplied repository archive.

## Install
Copy the three files in this patch to the repository root, preserving paths, and commit/deploy them together:
- `exposure.html`
- `assets/css/exposure.css`
- `assets/js/exposure.js`

Do not replace the whole repository with this patch. Contract multiplier remains fixed at 100.
