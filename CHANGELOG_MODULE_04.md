# Module 4 changelog

## 0.1.0-core — P4.1 to P4.3 foundation

- Added vectorized BSM pricing and core Greeks with explicit units, ACT/365 time and calculation statuses.
- Added OI/Volume aggregation by strike and expiration, ratios with null zero-denominator handling, concentration and sparse contract-matched OI changes.
- Added unsigned GEX aggregation and four separate hypothetical signed-position scenarios.
- Fixed contract multiplier at 100 per project instruction.
- Added daily JSON shards, daily CSV summaries, source-manifest provenance and output SHA-256 checksums.
- Added methodology, data dictionary, guide, test suite and Colab notebook.
- Current build source is the versioned Module 2 JSON export joined to exact-date Module 3 underlying snapshots; canonical Parquet reconciliation remains a release gate.
