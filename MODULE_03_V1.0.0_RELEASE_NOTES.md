# QQQ Historical Options Lab — Module 3 v1.0.0 Full Release

## Scope
This is the consolidated Module 3 release: historical snapshot explorer, IV smile, term structure, 3D observations, Raw SVI calibration visuals and residuals, SSVI fitted surface, calibration diagnostics, historical replay, skew/regime analytics, and two-snapshot comparison.

## v1.0 additions
- Unified release version and release QA report.
- Historical analytics click-through: clicking dates on ATM, skew, or regime charts loads that snapshot in the primary Module 3 research controls.
- Expanded two-date comparison metrics: ATM IV proxy, RR25, BF25, QQQ close, calendar gap, and full-sample regime percentile.
- CSV export of the historical analytics index.
- Improved empty-state and Plotly CDN error handling, responsive controls, focus-visible states, and explicit unit labels.
- SHA-256 verification of all snapshot shards recorded in release QA.

## Data integrity
The 197 snapshot shards and original option-chain dataset are preserved. The release QA JSON reports shard integrity, candidate row reconciliation, expiry and surface-point counts, and calibration status counts.

## Methodology / limitations
- Underlying close is matched by exact snapshot date; no forward fill.
- Carry uses user-supplied constant 2011 approximations r=0.0005 and q=0.0094; not a daily historical curve.
- Source IV scale assumes decimal input (0.25=25%); vendor documentation is not independently verified.
- ATM and 25-delta skew fields retain source-Delta proxy conventions; Delta convention is unverified.
- SVI/SSVI are fits to stored vendor IV observations. Finite-grid butterfly checks are diagnostics, not global proofs.
- Full-sample percentile is descriptive and not a predictive trading signal.
- No missing history values are interpolated or forward-filled.

## Deployment
For GitHub Pages, extract `QQQ_Module_03_v1.0.0_GitHubPages_Full_Update.zip` over the repository root and commit/push. Keep `assets/data/options_chain/` intact. No backend or build step is required. Open `volatility.html` and hard-refresh after deployment.
