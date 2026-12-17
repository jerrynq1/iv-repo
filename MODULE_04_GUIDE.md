# Module 4 — Greeks & Exposure (v1.0.0-rc1)

Module 4 extends the audited historical EOD options chain with BSM Greeks, OI/Volume analytics, GEX/DEX, Zero Gamma diagnostics, Vanna/Charm/Vomma, deterministic scenario simulation and leakage-aware historical research.

## Delivered stages

- P4.1–P4.3: BSM Greeks, OI/Volume, unsigned and hypothetical signed GEX.
- P4.4: Gamma regime and Zero Gamma/Gamma Flip with sign-scenario and root diagnostics.
- P4.5: DEX by strike/expiration and hypothetical signed DEX.
- P4.6: Vanna, Charm and Vomma by finite differences.
- P4.7: Static dashboard with Plotly profiles, table-style Exposure Heatmap, DEX/Greeks/Zero Gamma and historical comparison.
- P4.8: 75 deterministic price × IV-point × calendar-time scenarios per snapshot; dashboard controls compare base and shocked exposure.
- P4.9: Historical feature dataset, descriptive regime/event summaries, chronological 60/20/20 validation and simple baselines.
- P4.10: Automated QA, schema checks, documentation, release manifest and checksums.

## Build and validate

```bash
python -m pip install -r requirements-module4.txt
PYTHONPATH=src python scripts/build_module4_core.py
PYTHONPATH=src python scripts/build_module4_p447.py
PYTHONPATH=src python scripts/build_module4_p48_p49.py
PYTHONPATH=src python scripts/validate_module4_release.py
PYTHONPATH=src pytest -q
python -m compileall -q src scripts tests
for f in assets/js/*.js; do node --check "$f"; done
```

The P4.8–P4.9 build reads Module 2 daily JSON and exact-date Module 3 underlying JSON. It does not read or publish raw Parquet. The build exports JSON and flattened CSV. In Colab with `pyarrow` installed, run `python scripts/export_module4_parquet.py --output-dir /content/drive/MyDrive/QQQ_Module4_Private` to create private Parquet outputs outside the public repository.

## Fixed conventions and cautions

- Contract multiplier is fixed at **100**.
- BSM, ACT/365 and decimal IV assumptions are inherited from the core pipeline.
- Volatility shocks are absolute volatility points, not percentage IV changes.
- Time advances use calendar days; contracts at/past expiry are excluded.
- OI and Volume do not reveal participant direction or dealer inventory.
- Signed GEX/DEX and Zero Gamma are conditional on explicit hypothetical Call/Put sign assumptions.
- Scenario outputs are conditional model simulations, not forecasts.
- Historical results are descriptive and chronologically tested; the sample is limited to 197 EOD snapshots from 2011.

## Release status

This package is a **v1.0.0 release candidate**, not certified Research Ready. Canonical raw-Parquet reconciliation and live GitHub Pages/browser visual QA are external release gates. See `MODULE_04_QA_REPORT.md` and `docs/module_04/METHODOLOGY_P4_8_P4_9.md`.
