# Module 3 v1.1.1 — Performance, reproducibility and source audit

## Summary

This release hardens the v1.1.0 P2 implementation without changing the product scope. The central corrections are a single carry configuration across Parquet export and recalibration, one shared Raw SVI IV-space calibration engine for production and sensitivity, more precise research-validation metadata, and lower avoidable frontend work.

## Quantitative and pipeline changes

- Added `src/qqq_lab/config.py` as the canonical location for the user-supplied 2011 carry defaults: risk-free rate `0.0005` and dividend yield `0.0094` (annual continuously compounded decimals).
- The Parquet-to-JSON exporter and Raw SVI recalibration now use the same carry defaults. Optional `risk_free_rate` and `dividend_yield` CSV columns override the defaults per date; missing columns/cells fall back to the defaults. Daily JSON records the applied close/rate/dividend values plus per-field/per-row source provenance, and the manifest discloses that the values are not independently verified historical curves.
- The recalibration step now clears stale fit outputs for dates without an exact-date underlying match instead of leaving prior fit parameters in place.
- Production Raw SVI and sensitivity use `fit_raw_svi_iv_space`, the same IV percentage-point objective, constraints, deterministic starts and convergence policy, with a shared `max_nfev=2000` budget.
- Optimizer diagnostics distinguish configured starts, returned starts and converged starts. Converged solutions take priority over non-converged runs; adaptive starts stop at the first finite converged fit to bound runtime. Remaining non-converged cases are retained as `FIT_FAILED`.
- Raw SVI analytic derivatives are used for butterfly grid calculations to avoid finite-difference cancellation.
- Walk-forward records theta extrapolation only for expirations actually scored, and reports scored-expiry/extrapolation counts. Duplicate maturity knots are consolidated before interpolation.
- SSVI parameter stability is sorted chronologically and reports the previous valid-fit date and gap when snapshots are skipped.
- The release finalizer and manifest now identify v1.1.1 rather than leaving the release label at v1.0.2.

## Frontend and performance changes

- Options Chain daily and history caches are bounded LRU caches; day/history fetches are aborted when superseded and stale responses are ignored.
- Volatility snapshot loads now abort superseded fetches; expensive snapshot-level SSVI/history/calibration displays are not rebuilt for every expiry selection.
- Calibration support lookup uses a map, and percentile ranks use binary search over the sorted history sample.
- Dashboard JSON labels are rendered through safe DOM text nodes rather than interpolated into `innerHTML`.
- Missing-chart messages use `textContent` and cannot interpret JSON status strings as HTML.

## Notebook and documentation

- Updated the main Colab notebook from stale v0.4.0 packaging to the v1.1.1 workflow.
- The notebook now runs the canonical recalibration/P2 runner after the Parquet-to-JSON export and packages the current source and reports.
- Updated project/Module 3 documentation to describe root-level static website files, current pipeline commands, carry assumptions and known model limitations.

## QA

Latest audit rebuild on the repository JSON/underlying inputs: 197/197 snapshot hashes verified; Raw SVI 2,512 `FIT_OK`, 6 `FIT_FAILED`, 180 `INSUFFICIENT_POINTS`; SSVI 197/197 `FIT_OK`, 197/197 calendar-grid checks and 197/197 butterfly sufficient-condition checks passed. The P2 validation emitted 196 one-step transitions, six sensitivity configurations on the documented 10-snapshot sample, and 7,536 multi-resolution arbitrage-grid rows.

- Python unit tests cover the shared IV-space calibration engine, analytic Raw SVI derivatives, optimizer metadata, carry defaults/overrides, chronological stability and walk-forward extrapolation accounting.
- Run `PYTHONPATH=src pytest -q`, `python -m compileall -q src scripts tests`, and `node --check` for each JavaScript file.
- Full data rebuild QA must be run on the source daily JSON/Parquet pipeline before deploying. Browser visual smoke testing must be repeated in an unrestricted browser environment.

## Limitations retained

- IV vendor units and Source Delta conventions remain unverified.
- Carry values are user-supplied approximations, not date-varying historical curves unless actual CSV columns are supplied.
- The sample is historical 2011 data only.
- Walk-forward is a one-step persistence benchmark, not a trading strategy or validated predictive model.
- Finite-grid / sufficient-condition diagnostics are not proofs of global arbitrage freedom.
- Raw Parquet is external and is not included in the public website package.
