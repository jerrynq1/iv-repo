# P4.8 Scenario Report

- 197 EOD snapshots.
- 75 deterministic scenario combinations per snapshot (14,775 snapshot-scenario results).
- Price shocks: −5%, −2%, 0%, +2%, +5%.
- IV shocks: −5, −2, 0, +2, +5 absolute volatility points.
- Time advances: 0, 1, 5 calendar days.
- Position sign assumption used for signed outputs: `CALLS_SHORT_PUTS_LONG`; dashboard can re-express signed values from the stored Call/Put components under the other named assumptions.
- Contract multiplier: 100.
- Scenario contract set and OI are held fixed; expired contracts and invalid IV/BSM rows are excluded and counted.
- All outputs are conditional BSM simulations, not forecasts or observed dealer positioning.
- The JSON summary reports mean/median across historical snapshots; those snapshots are not independent observations.
- Raw Parquet reconciliation and browser/deployment QA remain external release gates.
