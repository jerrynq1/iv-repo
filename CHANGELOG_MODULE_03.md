# Module 3 Changelog

## v0.7.0 — Raw SVI / SSVI calibration and visualization
- Recomputed forward and log-forward-moneyness from exact-date QQQ close using user-supplied 2011 carry approximations: r=0.0005 and q=0.0094, continuously compounded annual decimals.
- Calibrated Raw SVI independently for every expiry with at least seven unique strikes; stored parameters, fitted curve, market/fitted IV observations, residuals, RMSE/MAE and butterfly grid diagnostics.
- Calibrated snapshot-wide SSVI for each of the 197 snapshots; stored rho/eta/gamma, theta/phi expiry diagnostics, fitted 3D surface grid, calendar monotonicity and sufficient butterfly-condition diagnostics.
- Added dedicated Raw SVI fit, residual, SSVI 3D fitted surface and per-expiration RMSE charts.
- Removed stale "Waiting for Module 3 export" placeholders when Plotly charts render.
- Carry values are constant user-supplied 2011 approximations, not a date-varying historical curve. Source Delta and vendor IV unit conventions remain unverified.
- Optimizer convergence is not treated as proof of arbitrage-free surface; grid diagnostics remain explicitly labeled.

## v0.5.0 — Data QA, QQQ OHLC integration and UI fixes
- Added QQQ daily OHLC input from 2011 and exact date-keyed matching against option snapshots.
- Validated 239 OHLC rows and matched all 197 current snapshot dates; no duplicates, no OHLC inconsistencies.
- Added explicit carry provenance and Forward / log-forward-moneyness fields.
- Added explicit Call IV − Put IV 25Δ RR field and 25Δ BF proxy.
- Calibration remained staged in v0.5.0; enabled in v0.7.0.


## v0.8.0 — Historical surface regime replay
- Added a compact historical summary derived from all 197 daily snapshot JSON shards.
- Added date-range controls and time-series replay for cross-expiration ATM IV proxy, 25Δ RR/BF proxies, SSVI RMSE, Raw SVI median RMSE and QQQ close.
- Added range summary statistics and SSVI diagnostic pass counts.
- Clicking a historical observation jumps the main research view to that exact snapshot date.
- Summary is precomputed as a small static JSON file; the browser does not fetch all 82 MB of daily shards to draw history.
- Metrics preserve missing values; no interpolation or zero-filling. ATM/RR/BF remain source-Delta proxies and are not verified market ATM/25Δ measures.
