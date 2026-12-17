# Module 4 methodology — P4.1 to P4.3

## Fixed project conventions

- Contract multiplier: **100**, fixed by project instruction.
- Model: Black–Scholes–Merton with continuous dividend yield.
- Time: calendar days from snapshot date to expiration divided by 365 (ACT/365).
- IV: decimal input according to the Module 3 manifest (e.g. 0.25 = 25%); vendor convention remains independently unverified.
- Carry: exact-date values from the Module 3 underlying snapshot; where unavailable, use the configured approximations `r=0.0005`, `q=0.0094`, and preserve provenance.
- No missing IV, spot, rate or dividend input is silently replaced with zero.
- Contracts with `T <= 0` do not receive BSM Greeks.

## P4.1 — BSM Greeks

`greeks.py` calculates theoretical price, Delta, Gamma, Theta, Vega and Rho. Theta is the conventional annualized calendar-time-passage theta; daily theta is annual theta divided by 365. Vega is retained per 1.00 volatility and per 1 volatility point. Rho is retained per 1.00 rate and per one percentage point. Gamma is per one underlying-price unit. These are model outputs, not exchange-reported facts.

All source contracts are retained in outputs. Calculation status and source quality flags travel with each row. IV observations outside Module 3's calibration screen are not silently discarded from Module 4; they remain visible with a review flag if the BSM inputs are mathematically usable.

## P4.2 — OI and Volume

Call/Put OI and daily Volume are aggregated by strike and expiration. Put/Call ratios are null when the call denominator is zero. Volume/OI is null when total OI is zero. Zero remains a valid observed value and is distinct from missing.

OI change is calculated only when the same `contract_id` exists in the immediately previous available snapshot. If no match exists, the change is null; it is not assumed that the current OI was newly opened. OI changes and daily Volume do not identify opening/closing activity, buyer/seller initiation, or dealer positioning.

## P4.3 — GEX

Unsigned raw GEX per contract:

`Gamma_BSM * OI * 100 * Spot^2`

One-percent spot-move scaling:

`Gamma_BSM * OI * 100 * Spot^2 * 0.01`

The displayed unit is USD-equivalent exposure for a 1% underlying move under this convention. Call and Put values are unsigned side breakdowns; their sum is unsigned total GEX.

Signed scenarios are separate hypothetical assumptions: ALL_LONG_OPTIONS, ALL_SHORT_OPTIONS, CALLS_SHORT_PUTS_LONG, and CALLS_LONG_PUTS_SHORT. None is a measurement of dealer inventory. OI alone does not reveal position direction.

## Source limitation for this build

The supplied release ZIP contains the Module 2 daily JSON exports and Module 3 underlying snapshots but not the authoritative source Parquet. The first implementation build is therefore reproducible from the versioned JSON exports and records their manifest hashes. Do not call it the final authoritative Parquet research output until the same calculations are run and reconciled against the canonical Parquet in the normal Colab environment.
