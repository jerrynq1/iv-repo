# QQQ Historical Options Lab — Module 3 Guide

## What Module 3 contains

- `notebooks/02_volatility_surface.ipynb`: Parquet-to-JSON export and canonical Module 3 v1.1.2 build workflow.
- `notebooks/03_module3_p2_validation.ipynb`: report-only P2 validation workflow.
- `src/qqq_lab/volatility.py`: data screening, Raw SVI/SSVI functions and JSON export.
- `src/qqq_lab/research_validation.py`: calibration diagnostics, sensitivity analysis, walk-forward scoring, SSVI parameter stability and multi-resolution butterfly grid checks.
- `src/qqq_lab/config.py`: canonical model defaults and release configuration.
- `scripts/run_module3_pipeline.py`: canonical report/recalibration runner.
- `volatility.html` and `assets/css|js/volatility.*`: static visualization page.

## Data inputs and carry policy

The raw Parquet remains unchanged and is not served to the browser. The notebook reads the audited Parquet and writes JSON shards into `assets/data/volatility/`.

An exact-date QQQ underlying CSV is required for forward moneyness and SVI/SSVI. It must contain `date,close`. Optional `risk_free_rate` and `dividend_yield` columns are continuously compounded annual decimals and are used per date when supplied. Missing columns or cells fall back to the explicit research defaults in `src/qqq_lab/config.py`: `r=0.0005`, `q=0.0094`. These are user-supplied constant 2011 approximations, not verified daily historical curves. The pipeline performs exact-date matching only and does not forward-fill.

- `IV_SCALE=1.0` assumes stored IV is decimal (0.25 = 25%). The vendor convention remains unverified.
- OI=0 and Volume=0 are retained; neither is used as a filter.
- Same-day/expired contracts are excluded from positive-DTE calibration slices but remain in the audited source.
- Source Delta convention is unverified; ATM, RR25 and BF25 outputs are labelled as proxies.
- Raw SVI requires at least seven unique screened strikes. SSVI requires at least three usable expiries.
- `FIT_OK` means the optimizer converged. It does not certify arbitrage-free behavior.
- Raw SVI butterfly grids, SSVI calendar grids and SSVI sufficient-condition checks are bounded diagnostics, not a proof over all strikes/maturities.

## Rebuild and validation

From the repository root:

```bash
PYTHONPATH=src python scripts/run_module3_pipeline.py
```

The default is report-only and does not rewrite daily JSON shards. After generating new daily JSON from the notebook, back up `assets/data/volatility/` and run:

```bash
PYTHONPATH=src python scripts/run_module3_pipeline.py --recalibrate
```

The recalibration runner requires `inputs/QQQ_underlying_daily.csv`. It runs the same Raw SVI IV-space engine for production and sensitivity, recalibrates SSVI, refreshes QA/manifest hashes, then generates P2 diagnostics.

Run QA:

```bash
PYTHONPATH=src pytest -q
python -m compileall -q src scripts tests
for f in assets/js/*.js; do node --check "$f"; done
```

## Website and deployment

The static pages in this source archive are at the repository root: `index.html`, `chain.html`, `volatility.html`. The website consumes:

- `assets/data/options_chain/manifest.json`, daily shards and contract-history buckets.
- `assets/data/volatility/manifest.json`, `days/*.json`, `analytics/history.json` and research reports.

GitHub Pages serves static assets only. Deploy the generated files to the same root/folder configured in repository Pages settings. Verify the live site after pushing; a local ZIP build does not itself deploy GitHub Pages.
