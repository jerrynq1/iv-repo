# Module 4 P4.8–P4.9 Methodology

## P4.8 — Scenario Analysis & Exposure Simulation

### Scenario grid

Each EOD snapshot is recalculated across 75 deterministic combinations:

- Underlying price shocks: −5%, −2%, 0%, +2%, +5%; `S' = S × (1 + x)`.
- Implied-volatility shocks: −5, −2, 0, +2, +5 volatility points; `σ' = σ + points/100`. This is an absolute volatility-point change, not a percentage change in IV.
- Time advances: 0, 1, 5 calendar days. The valuation date advances by calendar days; each contract's `T' = (expiration − valuation_date)/365`. A contract at or past expiration is excluded and counted.

The option contract set and OI are held fixed. Rates and dividend yield are held at the exact-date Module 3 snapshot inputs (or the documented defaults when absent). No interpolation or forward fill is used. A shocked IV at or below zero is excluded, never clipped. BSM Greeks are recalculated at the shocked spot, IV and remaining time. Advanced Greeks are recalculated with central finite differences and domain-safe probes.

### Scenario exposures and units

- Unsigned GEX: `Gamma × OI × 100 × S'^2 × 0.01`, USD-equivalent for a 1% underlying move.
- Scenario-signed GEX: unsigned Call/Put GEX multiplied by the selected explicit Call/Put position-sign assumption.
- DEX spot-notional: `Delta × OI × 100 × S'`, USD spot-notional; Call and Put components retain model Delta signs.
- Scenario-signed DEX: Call/Put DEX components multiplied by the same explicitly selected hypothetical sign scenario.
- Delta/Gamma/Theta/Vega/Rho and Vanna/Charm/Vomma OI-weighted totals are emitted with their model units and conventions.

The default sign scenario is `CALLS_SHORT_PUTS_LONG`; it is a user-selected hypothetical, not observed dealer inventory. The public JSON contains 75 aggregate scenarios per EOD snapshot, not contract-level rows. Failed/expired contracts are counted by reason.

## P4.9 — Historical Exposure Research

### Features

For each EOD snapshot, the feature timestamp is that snapshot date. Features include unsigned GEX normalized by Spot², hypothetical signed GEX normalized by Spot², Call+Put DEX spot-notional normalized by Spot², first diagnosed Zero Gamma root distance from Spot, and largest-strike GEX share. Missing Zero Gamma roots remain null; complete-case research does not replace them with zero.

Targets are the next 1- and 5-snapshot close-to-close returns (trading-observation horizons, not calendar-day horizons). They are formed only from later exact-date EOD closes; there is no forward-fill. Five-snapshot returns overlap and are not independent observations.

### Validation protocol

- Chronological 60% train / 20% validation / 20% test split; no random shuffle.
- Feature standardization is fitted on training observations only.
- Ridge-stabilized ordinary least squares is fitted only on the training period.
- Validation and test are strictly later in time than training.
- Report MAE, RMSE, directional accuracy and correlation, alongside zero-return and train-mean baselines.
- Signed-GEX regime event summaries are descriptive conditional distributions, not causal effects.

### Limitations

The supplied data covers one historical period (2011) with 197 EOD snapshots. The complete-case predictor sample is smaller than the total snapshot count because missing roots remain missing. Five-snapshot targets overlap. No statistical significance or multiple-testing adjustment is claimed; no strategy profitability is inferred. All exposure features inherit the BSM/IV/carry assumptions and the hypothetical position-sign scenario. The supplied archive does not contain canonical raw Parquet, so source-Parquet reconciliation remains pending.
