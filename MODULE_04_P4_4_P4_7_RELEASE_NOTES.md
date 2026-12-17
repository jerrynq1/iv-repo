# Module 4 v0.3.0-preview — P4.4–P4.7

## Delivered

- P4.4: Four explicit signed GEX scenarios, 80%–120% spot grid, Zero Gamma root brackets, bisection refinement, multiple-root/no-root/near-zero diagnostics and regime at Spot.
- P4.5: Contract Delta and spot-notional DEX, Call/Put aggregates, hypothetical signed DEX scenarios, Strike × Expiration public cross-tabs.
- P4.6: Vanna, Charm and Vomma via vectorized central finite differences; explicit units, calendar-time Charm convention and OI × 100 weighted cross-tabs.
- P4.7: Market overview, DEX chart, Zero Gamma chart and scenario selector, advanced Greeks chart, historical Zero Gamma vs Spot chart, DTE/expiration/side/metric filters and CSV exports.
- Exposure Heatmap remains the table-style Strike × Expiration view to avoid the previous Plotly heatmap rendering/overlap regression.
- Plotly remains the profile chart engine. Chart sections retain isolated layout containers and versioned CSS/JS URLs.

## Validation

- `pytest`: 43 passed.
- `scripts/validate_module4_p447.py`: 197 snapshots and 788 scenario diagnostics reconciled; all generated data checksums verified.
- `python -m compileall -q src scripts tests`: passed.
- `node --check assets/js/exposure.js`: passed.
- Contract multiplier: 100.

## Not yet release-certified

- No browser-driven visual test or live GitHub Pages deployment verification was possible in this build environment.
- Authoritative raw Parquet was not present in the repository archive; canonical Parquet reconciliation is pending.
- Zero Gamma search is limited to 80%–120% Spot and detects sign-change roots; tangential roots without sign changes are not guaranteed to be detected.
- Signed GEX/DEX and Zero Gamma depend on hypothetical sign assumptions; they are not observed dealer inventory or price forecasts.
