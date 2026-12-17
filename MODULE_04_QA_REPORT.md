# Module 4 v1.0.0-rc1 — QA Report

**Build date:** 2026-12-17  
**Baseline:** supplied `QQQ_Historical_Options_Lab_Module_04_v0.3.0_Full.zip` repository snapshot  
**Contract multiplier:** fixed at 100  
**Status:** PASS WITH EXTERNAL RELEASE GATES — not certified Research Ready.

## Implemented scope

- P4.1–P4.7 retained from the supplied v0.3.0 snapshot.
- P4.8: deterministic scenario engine and dashboard simulator; 75 combinations per EOD snapshot (5 price × 5 IV-point × 3 calendar-day shocks).
- P4.9: 197-snapshot feature dataset, descriptive signed-GEX regime event summary and chronological 60/20/20 model evaluation for 1- and 5-snapshot forward returns.
- P4.10: release validator, methodology, guide, data dictionary, changelog, manifest and checksums.

## Automated validation

| Check | Result |
|---|---:|
| Full Python test suite | **51 passed** |
| Python compileall | PASS |
| JavaScript `node --check` for all assets/js/*.js | PASS |
| Exposure HTML IDs vs direct JS references | 37 IDs; no duplicate IDs; no missing direct references |
| P4.10 release validator | **16/16 passed** |
| Scenario snapshots | 197 |
| Scenario rows | 14,775 (75 per snapshot) |
| Scenario shard checksums | 197/197 valid |
| Zero-shock scenario vs core GEX and Call/Put DEX | 197/197 snapshots reconciled within 1e-8 relative tolerance |
| Exposure output manifest hashes | 802/802 valid at validation time |
| Public raw/contract-level Parquet check | No Parquet files in public exposure data |
| Contract multiplier | 100 throughout |

The zero-shock/zero-IV-shock/zero-time-advance scenario reproduces core GEX and Call/Put DEX aggregates for all 197 snapshots. This is an internal cross-pipeline reconciliation, not an independent validation against the raw vendor Parquet.

## Historical research results and cautions

- 1-snapshot horizon: 196 eligible rows; chronological test n=40; test MAE 0.01215; directional accuracy 52.5%.
- 5-snapshot horizon: 192 eligible rows; chronological test n=39; test MAE 0.02406; directional accuracy 76.9%.
- The 5-snapshot forward returns overlap. The dataset is a single 2011 historical period with 197 EOD snapshots. These metrics are exploratory and are not evidence of a robust predictive edge, causality, strategy profitability or investment suitability.
- Complete-case predictor rows are fewer than all snapshots because missing Zero Gamma roots remain null and are not imputed to zero.
- Train-only standardization, chronological split, zero-return baseline and train-mean baseline are recorded in `assets/data/exposure/historical_research.json`.

## Deliverables

- `assets/data/exposure/scenarios/days/*.json` — 197 daily shards × 75 scenarios.
- `assets/data/exposure/scenarios/manifest.json` and `scenario_summary.json`.
- `assets/data/exposure/scenario_results.csv` — flattened aggregate scenario rows.
- `assets/data/exposure/research_features.json` and `historical_exposure_features.csv`.
- `scripts/export_module4_parquet.py` — creates private Parquet copies in Colab when `pyarrow` is available.
- `assets/data/exposure/historical_research.json` — chronological evaluation and event study.
- `scripts/build_module4_p48_p49.py`, `scripts/validate_module4_release.py`.
- `MODULE_04_GUIDE.md`, `MODULE_04_DATA_DICTIONARY.md`, `docs/module_04/METHODOLOGY_P4_8_P4_9.md`.

## External release gates still open

1. **Canonical raw-Parquet reconciliation:** the supplied repository ZIP does not contain the authoritative raw options Parquet. OI, Volume, IV, Greeks and exposure outputs therefore remain based on Module 2 daily JSON joined to exact-date Module 3 underlying JSON. Do not call this independently source-reconciled.
2. **Parquet research outputs:** `pyarrow` is required by the project requirements but was unavailable in this offline build environment. Flat CSV and JSON outputs were generated; the private `scenario_results.parquet` and `historical_exposure_features.parquet` should be generated in the user's Colab environment with the pinned dependency before the research-ready release.
3. **Browser / GitHub Pages visual QA:** no Chromium executable was available in this environment. JavaScript syntax, HTML ID references and local asset paths passed, but no screenshot-based test or live deployed URL verification was performed. The final visual layout and CDN availability remain unverified.
4. **Independent market convention review:** BSM assumptions, decimal IV, ACT/365 date-only time, constant carry approximations, American early-exercise limitations and vendor conventions retain the limitations documented in methodology.

## Release decision

**v1.0.0-rc1 is a complete implementation candidate for P4.8–P4.10, but not a Research Ready v1.0 release.** Promote only after the three external data/build/deployment gates above are completed and recorded against the same source commit and manifest.
