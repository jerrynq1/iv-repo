# Module 4 P4.4–P4.7 Methodology

## P4.4 — Gamma regime and Zero Gamma

For each EOD snapshot, the chain is held fixed: contract set, OI, IV, expiration time-to-expiry, rate and dividend assumptions do not change across the hypothetical spot grid. BSM Gamma is recalculated at each hypothetical spot from 80% to 120% of the snapshot close. The grid contains 21 evenly spaced points. Signed GEX is computed using the selected explicit option-side sign scenario and the project-fixed multiplier 100:

`sum(Gamma(S*) * OI * 100 * S*^2 * 0.01 * side_sign)`.

Roots are detected only where adjacent grid values change sign; each bracket is refined with bisection. Exact grid zeros are retained. The result reports one root, multiple roots, no root in the supported interval, or a near-zero-flat state. The method does not claim to detect tangential roots without a sign change; users must inspect the grid and diagnostics. No root is fabricated outside the supported range. Root levels are conditional model outputs, not observed market levels, dealer inventory, support/resistance, or forecasts.

Four sign scenarios are generated: all options long, all options short, calls short/puts long, and calls long/puts short. OI alone does not identify the actual sign of any position.

## P4.5 — Delta Exposure

Per-contract Delta exposure is `Delta * OI * 100`. Spot-notional DEX is `Delta * OI * 100 * Spot`. Delta retains its model sign (puts are generally negative); this is not a dealer long/short sign. Call and Put aggregates are displayed separately. Additional net signed scenario totals multiply the option-side Delta exposure by an explicit hypothetical sign scenario. The multiplier remains fixed at 100.

Public JSON stores aggregates by Strike, Expiration, and Strike × Expiration; it does not duplicate contract-level rows. This keeps GitHub Pages data size bounded while retaining the filters required by the dashboard.

## P4.6 — Advanced Greeks

- Vanna: central finite difference of Delta with respect to decimal IV, `dDelta/dsigma`.
- Charm: calendar-time passage convention, `-dDelta/dT`, where T is years to expiry. Per-calendar-day output divides by 365.
- Vomma/Volga: central finite difference of raw Vega (per 1.00 volatility) with respect to decimal IV.

The IV probe step is `max(1e-4, IV * 1e-3)`, capped so the lower IV probe remains positive. The time probe is `min(1/365, 0.25*T)`, keeping both probes inside positive time-to-expiry. Exposure aggregation is Greek × OI × 100. These are BSM model sensitivities and OI-weighted measures, not observed dealer exposures.

## P4.7 — Dashboard

The static page consumes the generated JSON shards. It includes Market Overview, GEX and OI/Volume profiles from P4.1–P4.3, the Strike × Expiration heatmap, Zero Gamma/Gamma Flip with sign-scenario selector and root diagnostics, DEX Profile, Vanna/Charm/Vomma profile, DTE and expiration filters, and a historical Zero Gamma-vs-Spot comparison. CSV exports use the currently selected date/filter for applicable profiles.

Historical comparison uses exact EOD snapshot rows only. Missing roots remain null; no forward fill or interpolation is used.

## Data provenance and limitations

The supplied repository archive does not include the authoritative raw Parquet. P4.4–P4.7 outputs are generated from Module 2 daily JSON exports joined to exact-date Module 3 underlying snapshots. Canonical Parquet reconciliation remains a release gate. The BSM model, IV decimal convention, carry inputs, ACT/365 date-only time convention, and multiplier 100 are retained and disclosed. American early exercise, discrete dividends, and vendor IV conventions are not independently modeled or verified.
