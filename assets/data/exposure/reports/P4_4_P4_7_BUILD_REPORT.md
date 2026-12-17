# Module 4 P4.4–P4.7 Build Report

- P4.4 Zero Gamma: grid-based signed-scenario GEX recalculation, sign-change roots, bisection brackets, multiple/no-root/near-zero statuses.
- P4.5 DEX: contract Delta and spot-notional DEX; unsigned side totals plus separately labeled hypothetical signed scenarios.
- P4.6 Vanna/Charm/Vomma: finite-difference model sensitivities; Charm is calendar-time passage (`-dDelta/dT`); exposures weighted by OI × 100.
- P4.7 Dashboard: DEX, Gamma Regime/Zero Gamma, advanced Greek, and historical comparison sections.
- Multiplier: **100 fixed**.
- Source: Module 2 JSON plus exact-date Module 3 underlying JSON.
- Limitation: authoritative Parquet is not included; no claim of canonical Parquet reconciliation.
- Zero Gamma default: `CALLS_SHORT_PUTS_LONG`; supported range 80%–120% of spot; 21 grid points.
