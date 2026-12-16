# QQQ Historical Options Lab — Module 3 v0.7.1

Calibration remediation applied. Original quote observations remain intact; calibration-only screening excludes review-flagged quotes, DTE below 7, relative spread above 25%, and IV outside 3%–200%.

## Calibration results
- Raw SVI expiry fits: 2698
- Raw SVI optimizer FIT_OK / FIT_FAILED / insufficient: 2382 / 136 / 180
- Raw SVI butterfly grid PASS / REVIEW: 1097 / 1421
- SSVI optimizer FIT_OK: 197/197
- SSVI calendar grid pass: 197/197
- SSVI sufficient butterfly conditions pass: 197/197

**Status: improved, review required.** Raw SVI still has failed/insufficient fits and butterfly-review slices. SSVI is a constrained global approximation and its IV residuals remain material. Numerical grid checks are not formal global proofs. Vendor IV and Delta conventions are not independently verified.
