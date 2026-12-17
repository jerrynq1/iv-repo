# Module 4 — Exposure Dashboard Preview Build Report

## Scope implemented in this increment

- Static GitHub Pages workspace: `exposure.html`.
- GEX Profile by strike with unsigned Call/Put breakdown and expiration filter.
- OI Profile and daily Volume Profile by strike.
- Strike × expiration heatmap with selectable unsigned GEX (USD for a 1% QQQ move), OI, Volume, and mean BSM Gamma.
- Greeks-by-strike selector for Delta, Gamma, Theta/day, Vega/volatility point, and Rho/rate point.
- Snapshot date, expiration, Call/Put filters; responsive layout; methodology notes.
- Contract-backed `by_strike_expiration` cells added to the daily GEX, OI/Volume and Greeks JSON outputs. No strike/expiry cross-tab is inferred from separate marginal totals.
- Home page Module 4 card now links to the workspace.

## Build and validation performed

- Rebuilt all **197** available EOD snapshots from the bundled Module 2 daily JSON exports and exact-date Module 3 underlying snapshots.
- `PYTHONPATH=src pytest -q`: **39 passed**.
- `python -m compileall -q src scripts tests`: passed.
- `node --check assets/js/exposure.js`: passed.
- Cross-tab reconciliation: **197/197 dates passed** for GEX totals, OI totals and Volume totals against their respective daily summaries.
- Contract multiplier remains fixed at **100**.

## Important limitations / not included in this increment

- The archive does not contain the authoritative source Parquet. This rebuild uses versioned Module 2 JSON exports; a Colab run against canonical Parquet is still required before calling the output authoritative.
- The frontend is a static SVG/HTML preview and has not been tested on the published GitHub Pages deployment in this build environment.
- Zero Gamma/Gamma Flip, DEX, Vanna/Charm/Vomma, scenario simulator and historical exposure research are not implemented by this increment.
- The dashboard currently exposes unsigned GEX; signed GEX remains hypothetical and must not be read as dealer inventory.
- BSM/IV/carry assumptions and American-option limitations remain as documented in `MODULE_04_GUIDE.md` and `docs/module_04/METHODOLOGY_P4_1_P4_3.md`.

## Changed files

- `index.html`
- `exposure.html`
- `assets/css/exposure.css`
- `assets/js/exposure.js`
- `scripts/build_module4_core.py`
- `assets/data/exposure/**` (re-generated daily JSON, CSVs and manifest)
- `MODULE_04_DASHBOARD_PREVIEW_REPORT.md`
