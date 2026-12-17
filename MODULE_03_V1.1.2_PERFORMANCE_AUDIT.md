# Module 3 v1.1.2 — Full source and performance audit

## Audit scope

Audited the uploaded v1.1.0 release archive against the v1.1.1 implementation and the resulting v1.1.2 working tree. Scope included Python source and scripts, optimizer flow, research-validation code, notebook reproducibility, JavaScript fetch/cache/render behavior, static data integrity, manifest consistency, and release packaging.

## Findings and corrections

| Area | Finding | Action |
|---|---|---|
| Carry consistency | Parquet export could default to `r=q=0`, while recalibration used nonzero approximations | Centralized defaults `r=0.0005`, `q=0.0094`; optional exact-date CSV columns override them; record provenance |
| Calibration duplication | Preliminary optimizer work could be repeated by the canonical recalibration stage | Notebook export can skip provisional model calibration; canonical downstream stage owns fitting |
| Raw SVI objective | Production and sensitivity paths were not guaranteed to use identical objectives | Shared deterministic IV-space fitting engine |
| Optimizer metadata | A returned solver result could be confused with a converged solution | Separate configured/returned/converged starts; select converged results first; retain failed fits as failed |
| Raw SVI derivatives | Finite-difference derivatives add numerical noise/work | Use analytic first and second derivatives for butterfly-grid calculations |
| SSVI diagnostics | Historical chart index could contain prior RMSE values after recalibration | Rebuild index from canonical daily JSON and add row-level consistency tests |
| SSVI error metric | Total-variance RMSE was absent from the final SSVI fit payload | Compute `sqrt(mean((w_model - iv_observed^2*T)^2))` and publish with explicit units |
| Manifest | Analytics index lacked its own integrity metadata | Store analytics index path, size, snapshot count and SHA-256 in manifest |
| SSVI runtime | Recalibration refit unchanged snapshots on every `--recalibrate` run | Added fingerprint-based resume on exact input arrays + optimizer/grid settings; only mismatched snapshots are refit |
| Chain Explorer | Day/history caches could grow without a bound; superseded requests could race | Bounded LRU caches, abort superseded fetches, ignore stale request IDs |
| Volatility UI | Snapshot-level reports/3D surface were refreshed for every expiry switch | Separate snapshot-level charts from expiry-specific charts |
| Dashboard rendering | JSON-derived labels used HTML string insertion | Render dashboard values as text nodes; analytics HTML fragments contain only fixed labels and formatted numeric values |
| Notebook/release | Notebook packaging and release metadata could point at older release IDs | Updated to the v1.1.2 release workflow and versioned outputs |

## Verified numerical output

### Raw SVI

- 2,698 expiry slices.
- 2,512 `FIT_OK`.
- 6 `FIT_FAILED`.
- 180 `INSUFFICIENT_POINTS`.
- The six optimizer failures were not relabeled as success. The insufficient cases remain excluded because they do not meet the calibration point threshold.
- Butterfly finite-grid diagnostic: 1,071 pass and 1,447 review. Optimizer convergence and butterfly diagnostics are kept separate.

### SSVI

- 197/197 snapshots optimizer `FIT_OK`.
- 197/197 calendar numerical-grid checks pass.
- 197/197 butterfly sufficient-condition checks pass.
- These are finite-grid/sufficient-condition diagnostics, not a global mathematical proof.
- `rmse_iv_pp` and `rmse_total_variance` are stored separately because their units differ.

### P2 validation

- 196 chronological one-step transitions.
- Six sensitivity configurations; the configured analysis sample is 10 of 197 snapshots (stride 20), not the entire sample.
- 7,536 multi-resolution arbitrage-grid rows.
- 185 scored expiries recorded with possible theta extrapolation; the flag is counted only on expiries with scoring observations.

## Integrity and test results

- 30/30 Python tests pass.
- Python compile checks pass for `src`, `scripts`, and `tests`.
- All 5 JavaScript files pass `node --check`.
- All 473 repository JSON files parse.
- Notebook passes nbformat validation; 9 code cells compile after IPython magic transformation.
- Volatility: 197/197 daily shard hashes match the manifest.
- Options Chain: 197/197 day shard hashes and 64/64 history bucket hashes match the manifest.
- Historical Analytics: 197 dates are ordered and unique; per-date Raw SVI/SSVI values match daily shards; analytics SHA-256 and size match the volatility manifest.
- SSVI resume check: 197/197 fingerprints matched and 0 optimizer refits were needed; 3.39 seconds stage time in the final warm-run check; a standalone measurement recorded 2.93 seconds stage time and 4.05 seconds total process time.

## Performance

The report-only pipeline completed in 29.28 seconds, peak RSS 359,568 KB, on the audit runtime. A standalone P2 run completed in 29.89 seconds; its sensitivity routine took about 25.29 seconds, making it the largest remaining compute stage. The report-only pipeline rebuilds reports, the analytics index and P2 validations without rerunning the nonlinear fit optimizers. These are environment-specific measurements, not absolute maximum-performance claims. The combined `--recalibrate` orchestration attempt exceeded the audit runtime execution budget while at the P2 stage. The preceding Raw SVI, SSVI, reporting, QA-finalization and analytics stages completed; P2 then completed successfully as a direct run (29.89 seconds). Therefore the individual stages and outputs are verified, but the combined cold-recalibration command is not certified end-to-end in this restricted runtime; confirm it in the normal Colab/Linux environment.

The main unavoidable compute cost is nonlinear Raw SVI/SSVI optimization. The shared Raw SVI engine uses a deterministic adaptive multi-start and a bounded `max_nfev=2000`; unresolved cases remain failed. The browser's 3D Plotly charts remain the heaviest interactions, but redundant redraws on expiry changes were removed without dropping observations. The SSVI stage now records a model-engine ID and SHA-256 over actual per-snapshot fit inputs and optimizer settings, preventing repeated unchanged fits. Update the SSVI engine ID when the model method or fit settings change.

## Not independently verified

- The raw Parquet data was not present in the uploaded ZIP; fresh exporter execution from the authoritative Parquet was not possible.
- The combined `run_module3_pipeline.py --recalibrate` command exceeded the audit execution budget at the P2 stage. The preceding stages completed and P2 passed when run directly; confirm the combined command in the normal Colab/Linux environment.
- Browser visual and interaction testing was blocked by the restricted audit runtime.
- GitHub Pages was not deployed from this environment.
- IV vendor scaling, Source Delta convention, and carry approximations remain documented uncertainties.
- The historical 2011 sample is limited; the one-step walk-forward benchmark does not establish trading or forecasting performance.
