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


## Module 3 v0.5.0 — QQQ underlying integration

The package includes `inputs/QQQ_underlying_daily.csv`. The current file covers 2011-01-24 through 2011-12-30 and exactly matches all 197 option snapshot dates in the supplied Module 3 export. It contains OHLCV, but no risk-free rate or dividend yield. Therefore the current forward uses an explicitly labelled zero-carry assumption (F=S); do not interpret it as a verified market forward. Raw SVI and SSVI calibration remain staged for v0.7.0 and v0.8.0.


## Module 3 v0.8.0 — Historical Surface Replay
The static Volatility Surface page includes a historical regime view built from a compact summary of all 197 snapshot shards. It supports date-range filtering and time series for cross-expiration ATM IV proxy, RR25/BF25 proxies, Raw SVI and SSVI fit error, and QQQ close. Historical chart points load the corresponding snapshot in the main research view. See `RELEASE_NOTES_v0.8.0.md` and `MODULE_03_GUIDE.md` for limitations and methodology.
