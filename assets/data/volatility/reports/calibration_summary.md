# Module 3 Calibration Summary

## Carry assumptions
- 3M T-bill: 0.0500% (annualized decimal)
- QQQ dividend yield: 0.9400%
- Source: researcher-supplied approximate 2011 values; held constant across 2011 snapshots.

## Raw SVI
- FIT_OK expiries: 2612
- FIT_FAILED expiries: 86
- Insufficient expiries: 0

## SSVI
- FIT_OK snapshots: 197
- FIT_FAILED snapshots: 0
- Insufficient snapshots: 0

## Caveats
- 2011 carry values are user-supplied approximations applied uniformly to all snapshots.
- Vendor IV decimal convention is assumed, not independently verified.
- Source Delta convention remains unverified; Delta-based RR/BF are proxies.
- Butterfly and calendar checks are numerical diagnostics over finite grids, not global proofs.
- Fits use stored vendor IV observations, not independently repriced option mids.
