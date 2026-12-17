# Module 3 v1.1.1 — Source and performance audit

## Scope

Reviewed the current repository source and compared the resulting changes against the uploaded v1.1.0 release archive. The audit covers Python calibration/pipeline code, research validation, frontend JavaScript, notebook reproducibility, generated JSON/manifests, packaging hygiene and test coverage.

## Findings addressed

| Finding | Risk | Correction |
|---|---|---|
| Parquet export used zero carry defaults when the CSV lacked rate/dividend columns, while the later recalibration script hard-coded nonzero approximations | Moneyness and manifest methodology could disagree after a fresh notebook run | Centralized the user-supplied defaults (`r=0.0005`, `q=0.0094`) and reused them in both stages; per-date CSV overrides and per-field/per-row provenance supported |
| Daily shards without a matched underlying could retain stale calibration values on recalibration | Misleading stale fits | Explicitly mark Raw SVI and SSVI as `SKIPPED_NO_UNDERLYING` and clear old model outputs |
| Production and sensitivity previously used different Raw SVI objective implementations | Sensitivity was not a strict like-for-like perturbation of production | Production and sensitivity now call the same IV-space engine |
| Optimizer success metadata could count solver returns rather than successful convergence; a failed start could be selected over a converged one | Misleading status and fit quality | Separate configured/returned/converged counts; prefer converged solutions; raise the shared bounded Raw SVI cap to 2,000 evaluations and retain unresolved non-convergence as FAIL |
| Butterfly checks used numerical finite differences in some code paths | Potential derivative noise and unnecessary work | Use exact Raw SVI first/second derivatives |
| Walk-forward extrapolation flag included expiries that were not scored | Inflated extrapolation accounting | Count extrapolation only on expiries with valid scoring observations |
| SSVI stability depended on incoming file order and did not expose gaps | Ambiguous daily parameter changes | Sort chronologically and expose previous valid-fit date/day gap |
| Rapid date changes could render stale fetches; caches were unbounded | UI race conditions and avoidable memory growth | Abort superseded requests, ignore stale results and bound caches |
| Snapshot-level 3D/chart reports were redrawn on every expiry selection | Unnecessary Plotly work | Separate snapshot-level charts from selected-expiry charts |
| Dashboard inserted JSON-derived labels into HTML strings | DOM injection surface | Render values with safe DOM text nodes |
| Notebook still used v0.4.0 ZIP names and omitted P2 build stage | Rebuilds could produce stale/incomplete releases | Updated notebook to v1.1.1 and canonical P2 runner |
| Finalizer wrote old release identifiers | Manifest/release QA provenance mismatch | Finalizer now emits v1.1.1 identifiers |

## Verified release results

- Raw SVI: 2,512 `FIT_OK`, 6 `FIT_FAILED`, 180 `INSUFFICIENT_POINTS` across 2,698 expiry slices. The 6 failures are genuine optimizer non-convergence at the shared 2,000-evaluation limit; they remain failed.
- SSVI: 197/197 `FIT_OK`; calendar finite-grid diagnostic 197/197 and butterfly sufficient-condition diagnostic 197/197. These are not global proofs.
- P2 validation: 196 chronological one-step transitions; six sensitivity configurations using the declared 10-of-197 snapshot sample; 7,536 multi-resolution arbitrage-grid rows.
- The repository JSON/underlying recalibration was run and finalized. The raw Parquet source was not included, so fresh Parquet export could not be exercised end-to-end.

## Remaining performance considerations

- The main cost is still nonlinear SVI/SSVI optimization. The deterministic adaptive multi-start strategy uses a shared 2,000-evaluation cap, stops after the first converged start and is not a global-optimum guarantee.
- Sensitivity intentionally samples every 20th chronological snapshot (10 of 197) to remain bounded. It is not a full-sample six-configuration recalibration.
- Plotly 3D rendering remains the heaviest browser interaction. This audit removes avoidable repeated redraws but does not replace Plotly or discard observed points.
- A browser visual/interaction smoke test could not be completed in the restricted audit runtime. JavaScript syntax was checked; visual behavior must be checked after deployment in a normal browser.
- Runtime and memory measurements are machine/environment-dependent. No claim of absolute maximum performance is made.

## Reproducible QA commands

```bash
PYTHONPATH=src pytest -q
python -m compileall -q src scripts tests
for f in assets/js/*.js; do node --check "$f"; done
PYTHONPATH=src python scripts/run_module3_pipeline.py
```

The final command is report-only and does not rewrite daily shards. For a full recalibration, first back up `assets/data/volatility/`, then run:

```bash
PYTHONPATH=src python scripts/run_module3_pipeline.py --recalibrate
```

That command requires `inputs/QQQ_underlying_daily.csv` and rewrites daily volatility shards.
