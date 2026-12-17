# GitHub Pages — QQQ Historical Options Lab

This folder contains the static research overview and Module 2 Options Chain Explorer.

## Publish

1. Run the `notebooks/01_options_chain_explorer.ipynb` notebook in Google Colab using the v0.2 audited output ZIP and the project ZIP.
2. The notebook creates a Pages deployment ZIP containing the static `docs/` site plus `assets/data/options_chain/` JSON shards.
3. Extract that ZIP into the repository's `docs/` directory (replace the existing static files, keep the project source in the repository root).
4. In GitHub repository Settings → Pages, publish from branch `main`, folder `/docs`.

The browser never reads Parquet. Python reads `audited_rows.parquet` and generates date-partitioned JSON files and contract-history buckets. The full Parquet remains outside the public Pages folder.

## Data bundle layout

```text
assets/data/options_chain/
├── manifest.json
├── days/YYYY-MM-DD.json
└── contract-history/bucket-NN.json
```

The manifest carries per-file sizes and SHA-256 digests. The frontend loads one daily shard at a time and one history bucket when an exact Contract ID is requested.

## Important

The exported JSON contains a selected representation of the market data. Before committing or publishing it to a public GitHub Pages site, check that the data vendor's terms allow redistribution. The repository may be private while the published Pages site is still publicly accessible.


### Module 3 v1.0.2

See `MODULE_03_V1.0.2_RELEASE_NOTES.md` for the full SSVI surface coverage policy, Term Structure definitions, 25D availability notes, and expiry-level calibration report.


### Module 3 v1.1.0 — P2 Research Validation

The P2 research-validation layer adds calibration failure diagnostics, bounded sensitivity analysis, chronological one-step walk-forward scoring, SSVI parameter stability, and expanded Raw SVI butterfly grid checks.

- Methodology: `MODULE_03_P2_RESEARCH_VALIDATION.md`
- Release notes: `MODULE_03_V1.1.0_P2_RELEASE_NOTES.md`
- P2 notebook: `notebooks/03_module3_p2_validation.ipynb`
- Canonical report/rebuild runner: `scripts/run_module3_pipeline.py`
- Machine-readable results: `assets/data/volatility/reports/p2_validation_summary.json`

The default pipeline mode rebuilds reports from the existing daily JSON. Add `--recalibrate` only after backing up the daily JSON directory; that mode reruns Raw SVI/SSVI and rewrites daily shards. The P2 walk-forward output is a research benchmark, not a trading strategy or a claim of predictive skill.
