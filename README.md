# QQQ Historical Options Lab

A static historical research website for QQQ end-of-day options data. Python/Colab builds and audits the datasets; GitHub Pages serves the generated HTML, JavaScript, CSS and JSON artifacts. The browser does not read Parquet and GitHub Pages does not execute Python.

## Project modules

- **Module 1 — Data Audit:** audits the source Parquet and produces traceable quality flags and reports. The audited raw dataset remains the source of truth.
- **Module 2 — Options Chain Explorer:** read-only historical EOD chain search, filters, pagination and contract history. It is not live options flow; OI does not identify dealer/customer net positioning.
- **Module 3 — Volatility Surface:** historical IV Smile/Skew, Term Structure proxies, 3D observations, Raw SVI, SSVI, arbitrage diagnostics, historical analytics and P2 research validation.
- **Module 4 — Greeks & Exposure (v1.0.0-rc1):** BSM Greeks, OI/Volume, GEX/DEX, Zero Gamma, advanced Greeks, scenario simulation and chronological historical research. See `MODULE_04_GUIDE.md`; canonical raw-Parquet reconciliation and live browser/GitHub Pages QA remain release gates.

## Architecture and data

The authoritative options-chain source is Parquet kept outside the public website/repository. Notebooks/scripts process it with Python and export date-partitioned JSON shards. The browser reads `assets/data/options_chain/` and `assets/data/volatility/`. Never publish the raw Parquet or vendor data unless redistribution terms permit it.

The repository currently has `index.html`, `chain.html` and `volatility.html` at its root. Configure GitHub Pages to publish from the matching branch/root folder used by the repository; do not assume a `docs/` subdirectory unless the repository settings explicitly use it.

## Module 3 v1.1.2

Release details: `MODULE_03_V1.1.2_RELEASE_NOTES.md` and `MODULE_03_V1.1.2_PERFORMANCE_AUDIT.md`.

The P2 pipeline is reproducible through:

```bash
PYTHONPATH=src python scripts/run_module3_pipeline.py
```

This report-only command reads the existing daily JSON and does not rewrite daily shards. To rebuild Raw SVI/SSVI and regenerate dependent reports/shards, first back up the data and run:

```bash
PYTHONPATH=src python scripts/run_module3_pipeline.py --recalibrate
```

The recalibration command requires `inputs/QQQ_underlying_daily.csv` with exact-date `date,close` values. Optional `risk_free_rate` and `dividend_yield` columns are accepted as continuously compounded annual decimals. When columns or values are missing, the explicit research defaults are r=0.0005 and q=0.0094; they are approximations, not historical daily curves. No forward-fill is performed.

## Validation

```bash
PYTHONPATH=src pytest -q
python -m compileall -q src scripts tests
for f in assets/js/*.js; do node --check "$f"; done
```

Read all calibration and research diagnostics with their limitations. `FIT_OK` is optimizer convergence, not an arbitrage-free guarantee. Finite-grid and sufficient-condition checks are diagnostics, not universal proofs. The walk-forward results are a one-step persistence benchmark on a limited historical sample, not a validated trading strategy or evidence of robust forecasting skill.


## Module 4 — P4.1 to P4.3

Install the Module 4 dependencies and build the core outputs:

```bash
python -m pip install -r requirements-module4.txt
PYTHONPATH=src python scripts/build_module4_core.py
```

Add `--write-parquet` to persist contract-level Greeks, GEX components and OI changes as Parquet (requires `pyarrow`). The contract multiplier is fixed at 100. The current build joins versioned Module 2 JSON shards to exact-date Module 3 underlying snapshots; see the Module 4 guide for the remaining canonical-Parquet reconciliation gate and methodology caveats.


## Module 4 v1.0.0-rc1

Module 4 stages P4.1–P4.10 are implemented in the supplied repository snapshot. See `MODULE_04_GUIDE.md`, `MODULE_04_DATA_DICTIONARY.md`, `MODULE_04_QA_REPORT.md`, `MODULE_04_RELEASE_MANIFEST.json` and `docs/module_04/` for methods, schema, QA and provenance.

P4.8 scenarios use 75 deterministic combinations per EOD snapshot (five QQQ price shocks, five absolute IV volatility-point shocks, and three calendar-time advances). P4.9 uses exact-date EOD snapshots and chronological 60/20/20 train/validation/test splits; five-snapshot forward returns overlap. Scenario and historical outputs are conditional/descriptive research, not forecasts or causal evidence.

The supplied archive does not contain canonical raw Parquet. All Module 4 public outputs in this release candidate are built from Module 2 daily JSON and exact-date Module 3 underlying JSON. Do not describe this build as raw-Parquet reconciled or deployed/visually verified until those external gates have passed.
