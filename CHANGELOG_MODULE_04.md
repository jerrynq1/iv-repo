# Module 4 changelog

## 0.1.0-core — P4.1 to P4.3 foundation

- Added vectorized BSM pricing and core Greeks with explicit units, ACT/365 time and calculation statuses.
- Added OI/Volume aggregation by strike and expiration, ratios with null zero-denominator handling, concentration and sparse contract-matched OI changes.
- Added unsigned GEX aggregation and four separate hypothetical signed-position scenarios.
- Fixed contract multiplier at 100 per project instruction.
- Added daily JSON shards, daily CSV summaries, source-manifest provenance and output SHA-256 checksums.
- Added methodology, data dictionary, guide, test suite and Colab notebook.
- Current build source is the versioned Module 2 JSON export joined to exact-date Module 3 underlying snapshots; canonical Parquet reconciliation remains a release gate.

## 2026-12-17 — v0.3.0-preview (P4.4–P4.7)

- Added Zero Gamma/Gamma Flip under four explicit hypothetical sign scenarios, with 80%–120% spot grid, bisection root brackets, multiple/no-root/near-zero statuses and regime diagnostics.
- Added DEX contract and spot-notional definitions, Call/Put profiles and scenario-signed totals.
- Added Vanna, Charm and Vomma using vectorized finite differences with explicit units and calendar-time Charm convention.
- Expanded the static dashboard with DEX, Gamma Regime, advanced Greeks, historical Zero Gamma-vs-Spot, DTE filtering and corresponding CSV exports.
- Added daily Strike × Expiration aggregate JSON datasets and checksums; public contract-level duplication is omitted.
- Contract multiplier remains fixed at 100.
- Canonical Parquet reconciliation and browser/GitHub Pages visual verification remain outstanding.
