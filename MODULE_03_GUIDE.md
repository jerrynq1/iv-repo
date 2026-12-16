# QQQ Historical Options Lab — Module 3 Guide

## What is included

- `notebooks/02_volatility_surface.ipynb`: Google Colab pipeline for the audited Parquet.
- `src/qqq_lab/volatility.py`: reusable preprocessing, SVI/SSVI fitting and export functions.
- `tests/test_volatility.py`: unit tests for screening and model functions.
- `volatility.html` and `assets/css|js/volatility.*`: static website workspace.
- Updated `index.html` and `assets/css/style.css`: adds the Module 3 entry point.

## Install into the existing project

1. Keep a backup of the current `QQQ_Options_Labs` folder/repository.
2. Open the standalone `02_volatility_surface.ipynb` in Colab (or the copy inside the ZIP).
3. Run from top to bottom. The first setup cell asks for this Module 3 patch ZIP if it is not found in Drive, then merges the new files into `QQQ_Options_Labs` automatically. It replaces only `index.html` and `assets/css/style.css` and adds Module 3 files; it does **not** delete `assets/data/options_chain/`, `assets/data/audit_summary.json`, `chain.html` or other Module 2 files.
4. If prompted, upload `QQQ_Historical_Options_Lab_Data_Audit_v0.2.zip` (it must contain `audited_rows.parquet` and `audit_summary.json`).
6. The notebook creates `assets/data/volatility/manifest.json`, one JSON shard per snapshot date, and reports under `reports/module3/`.
7. Download the generated website update ZIP and merge it into the local repository. Commit/push all Module 3 web files to GitHub.

## Data conventions and limitations

- Source rows are not overwritten. The model candidate frame is a separate filtered copy.
- Candidate rows require a positive, non-crossed, two-sided Bid/Ask, valid positive strike, valid positive IV and positive calendar DTE. Existing `surface_candidate_preliminary` is also respected when present.
- OI = 0 and Volume = 0 are retained. No minimum OI/Volume filter is applied.
- No default spread threshold is applied (`MAX_SPREAD_PCT_MID=None`); test a spread cap only as a separate sensitivity run.
- `IV_SCALE=1.0` assumes stored IV is decimal (0.25 = 25%). The vendor convention has not been independently confirmed; change to `0.01` only if vendor documentation says raw IV is percentage points.
- Without date-matched QQQ underlying prices, the 3D chart is Strike × DTE × IV and the ATM reading is only the median IV of observations with `|abs(Delta)-0.50| <= 0.10`. It is not a true spot/forward ATM measure.
- To enable forward moneyness and SVI/SSVI, provide `inputs/QQQ_underlying_daily.csv` with `date,close`; optional `risk_free_rate,dividend_yield` are continuously compounded annual decimals. If omitted, the notebook uses zero rates/yield and records that assumption.
- SVI/SSVI are fits to stored vendor IV observations, not independently repriced bid/ask prices. They require at least seven unique strikes per SVI slice and at least three usable expiries for SSVI.
- The raw-SVI butterfly `g(k)` and wing-slope tests are finite-grid diagnostics. They are not a proof of global static-arbitrage freedom. SSVI sufficient-condition checks are reported over the observed maturity range; read the diagnostics rather than treating `FIT_OK` as automatic approval.
- 1,478 records are same-day expiration records according to the audit; they are retained in audit artifacts but excluded from positive-DTE surface candidates.
- The audited dataset reported 11,126 IV values below 5% and 4,383 above 100% under the decimal assumption. Extreme values are flagged and retained; no arbitrary IV cap is applied by default.

## Website paths

The static page expects:

- `volatility.html`
- `assets/css/volatility.css`
- `assets/js/volatility.js`
- `assets/data/volatility/manifest.json`
- `assets/data/volatility/days/YYYY-MM-DD.json`

The notebook builds these JSON files from the audited Parquet and packages a full Module 3 update ZIP containing the page, source, notebook and daily JSON shards. Extract that ZIP over the local repository folder before committing. GitHub Pages does not execute Python or read Parquet.

## Validation performed on this package

- Python syntax compilation: pass.
- Notebook JSON schema validation and code-cell compilation: pass.
- Unit tests: 6 passed.
- Full Parquet pipeline: not executed in this build environment because PyArrow is unavailable here. Run the notebook in Colab to execute it against your actual audited Parquet and validate the resulting row/shard counts.
