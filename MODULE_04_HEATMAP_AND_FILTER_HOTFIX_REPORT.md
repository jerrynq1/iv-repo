# Module 4 — Heatmap & Filter Hotfix

Date: 2026-12-17
Base: `QQQ_Module_04_Plotly_Layout_Hotfix_Full.zip`

## Decision
Restore the earlier HTML-table Heatmap renderer while retaining Plotly.js for GEX, OI, Volume and Greeks profile charts. This is a deliberate hybrid: the previous compact heatmap was more legible for this sparse Strike × Expiration matrix than the current Plotly Heatmap, whose broad numeric color range made most cells appear as large dark blocks.

## Fixes
1. **Expiration filter:** `by_strike` data is already aggregated across expirations and has no `expiration` property. The old code incorrectly filtered these rows by expiration, yielding empty bases for the reaggregation. Profiles now use the full strike universe and aggregate selected cross-tab rows for a specific expiry.
2. **Heatmap readability / signed metrics:** reverted the heatmap visualization to the prior table renderer. It retains missing cells as distinct `·` cells, colors positive and negative values separately, and uses a square-root opacity scale to reduce domination by extreme GEX outliers. It preserves metric/side/expiration filters and CSV export.
3. **Stale CSV export:** export state is reset at the start of every render. Export arrays now exclude invalid/null rows; the export button is disabled when the current filter has no valid rows.

## Validation
- `node --check assets/js/exposure.js`: PASS.
- `PYTHONPATH=src python -m pytest -q` against the Core package: 39 passed.
- Cross-tab reconciliation across 197 GEX daily snapshots: 100,550 Strike × Expiration rows checked; Call/Put GEX, OI and Volume aggregated back to `by_strike`; 0 discrepancies.
- Heatmap data coverage inspected across 197 snapshots. Mean Delta spans negative and positive values; Mean Theta spans negative and positive values; unsigned GEX spans zero to large positive outliers. The table renderer represents signed values and missing combinations separately.

## Limitations / not claimed
- No real browser visual regression test was run in this environment.
- No live GitHub Pages deployment test was run.
- The Core archive has no raw authoritative Parquet input available for independent source-level reconciliation.
- This hotfix does not implement P4.4 Zero Gamma, P4.5 DEX, P4.6 Vanna/Charm/Vomma, P4.8 scenarios or P4.9 historical research.
- Contract multiplier remains 100.
