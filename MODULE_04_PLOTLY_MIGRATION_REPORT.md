# Module 4 — Plotly.js Dashboard Migration Report

## Scope

Replaced the custom SVG bars and HTML-table heatmap in `exposure.html` / `assets/js/exposure.js` with Plotly.js 2.35.2. Added native modebar interactions and filtered CSV exports. Python calculation logic and fixed multiplier convention were not changed in this frontend migration.

## User-facing functionality

- Native Plotly modebar on hover: download PNG, zoom, pan, zoom in/out, autoscale and reset axes.
- Scroll-wheel zoom and responsive charts.
- Interactive grouped-bar GEX, OI, Volume and Greeks profiles.
- Interactive Strike × Expiration heatmap with colorbar and hover details.
- Heatmap metric options include GEX, OI, Volume, mean Gamma, Delta, Theta/day, Vega/vol point and Rho/rate point.
- CSV export for each chart using active date, expiry, side and metric filters. Heatmap CSV uses long format and retains a missing-value flag.

## Changed files

- `exposure.html`
- `assets/js/exposure.js`
- `assets/css/exposure.css`
- `MODULE_04_GUIDE.md`
- `MODULE_04_PLOTLY_MIGRATION_REPORT.md`
- `MODULE_04_PLOTLY_CHANGED_FILES.md`

## Validation

- `PYTHONPATH=src pytest -q`: 39 passed.
- `python -m compileall -q src scripts tests`: passed.
- `node --check assets/js/exposure.js`: passed.
- Mocked frontend smoke test: five Plotly chart render calls confirmed.
- GitHub Pages deployment and real-browser visual QA remain unverified.

## Limitations

- Plotly.js is loaded from the pinned CDN URL `https://cdn.plot.ly/plotly-2.35.2.min.js`; CDN access is required.
- Greek heatmap cells are combined Call + Put means because the public aggregate schema does not contain side-separated Greek averages.
- Current data build uses Module 2 JSON plus exact-date Module 3 underlying snapshots; canonical Parquet reconciliation remains outstanding.
- Contract multiplier remains fixed at **100**.
- Signed GEX is not inferred from OI; signed values remain hypothetical scenarios.
