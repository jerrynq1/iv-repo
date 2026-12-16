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
- To enable forward moneyness and SVI/SSVI, provide `inputs/QQQ_underlying_daily.csv` with `date,close`; optional `risk_free_rate,dividend_yield` are continuously compounded annual decimals. If omitted, the notebook uses r=0 and q=0 and records `ZERO_CARRY_ASSUMPTION`; the resulting F=S is a spot proxy, not a verified forward. No forward-fill/interpolation is performed.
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

## v0.5.0 changes

- Integrates the supplied `inputs/QQQ_underlying_daily.csv` OHLC file and exact-date matches all 197 existing option snapshots.
- Validates duplicate dates, positive prices and OHLC consistency; no date interpolation or forward fill.
- Adds QQQ OHLC, spot/forward, log-forward-moneyness and underlying coverage metadata to the static JSON export.
- Exposes conventional 25Δ RR as Call IV − Put IV while retaining the prior Put − Call field for compatibility. Both remain source-Delta proxies until Delta convention is independently verified.
- Adds 25Δ BF and underlying QA report; RR/BF remain blank where both sides are not observed.
- Fixes stale initial export messaging and adds visible carry/coverage status to the website.
- Calibration is intentionally staged: v0.5.0 prepares and validates inputs; Raw SVI is v0.7.0 and SSVI is v0.8.0. This avoids running unreviewed fits during the data-QA release.

## Validation performed on this package

- Python syntax compilation: pass.
- Notebook JSON schema validation and code-cell compilation: pass.
- Unit tests: 6 passed.
- Existing Module 3 export: 197/197 exact underlying snapshot matches; 239 QQQ OHLC rows; zero duplicate dates; OHLC validation passed. - Python unit tests include underlying CSV validation. - Full audited-Parquet regeneration still requires running the included notebook in Colab with the original audit ZIP.


### Current QQQ CSV / snapshot QA results

- QQQ OHLC CSV: 239 rows, 2011-01-24 to 2011-12-30.
- Exact snapshot matching: 197/197 (100%); no missing snapshot dates.
- Existing option candidates: 177,065. IV >100% under decimal assumption: 1,703; IV >300%: 142. These rows are retained, not auto-deleted.
- Risk-free rate/dividend yield are absent from the uploaded CSV; all Forward values therefore use the explicit zero-carry assumption.

## v0.7.0 calibration visualization
The static GitHub Pages export now includes Raw SVI fitted curves/residuals and a snapshot-wide SSVI fitted surface. The 2011 carry inputs are user-supplied constant approximations (r=0.0005, q=0.0094), continuously compounded on ACT/365. Do not interpret optimizer convergence as proof of arbitrage-free calibration; inspect the separate butterfly and calendar grid diagnostics.


## v0.8.0 — Historical Surface Replay
The static page now loads `assets/data/volatility/reports/historical_surface_summary.json`, a compact time-series summary derived from all daily snapshot shards. Select a date range and metric to review historical proxy ATM IV, RR25, BF25, SSVI/Raw SVI fit error and QQQ close. Clicking a chart point loads that date into the primary Module 3 research controls. The history view does not refit models or download every daily shard. Missing values are retained as gaps. ATM/RR/BF labels explicitly remain source-Delta proxies.
