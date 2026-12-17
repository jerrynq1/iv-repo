# Module 4 P4.1–P4.3 Build Report

- Module version: `0.1.0-core`
- Snapshot count: **197**
- Contract-snapshot rows: **201,100**
- Contract multiplier: **100 (fixed project convention)**
- P4.1 Greeks: **BUILT**; status counts: `{"EXPIRY_ON_OR_BEFORE_SNAPSHOT": 1478, "OK": 199622}`
- P4.2 OI/Volume: **BUILT**; source-to-aggregate reconciliation is test-gated.
- P4.3 GEX: **BUILT**; unsigned exposure and four signed scenarios are separate.
- Parquet export: `NOT_REQUESTED`

## Important limitations

The supplied archive contains daily Module 2 JSON exports but not the authoritative Parquet. These outputs are reproducible from the JSON exports, but should not be called the final authoritative dataset until rerun against the canonical Parquet. The Module 3 manifest describes IV as a decimal assumption; the vendor convention remains unverified. Signed GEX scenarios are hypothetical, not observed dealer positioning.
