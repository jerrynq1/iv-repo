# Module 4 v0.1.0-core — Release Notes

## Delivered

- P4.1: vectorized BSM theoretical pricing and Delta, Gamma, Theta, Vega, Rho; explicit units, ACT/365 time basis, calculation statuses, and strike/expiry summaries.
- P4.2: Call/Put OI and Volume aggregations, Put/Call and Volume/OI ratios, concentration, and contract-matched nonzero OI changes.
- P4.3: unsigned Call/Put GEX by strike and expiration, plus four hypothetical signed-position scenarios.
- Fixed contract multiplier: 100.
- 197 date shards and 201,100 contract-snapshot rows processed from Module 2 JSON exports joined to exact-date Module 3 underlying snapshots.
- Manifest records source hashes, model conventions, calculation statuses, and SHA-256 checksums for generated outputs.
- Added 9 Module 4 tests; all 39 project tests pass.

## Validation result

- 39/39 Python tests pass.
- Python compile checks pass.
- All existing JavaScript files pass `node --check`.
- All 592 generated JSON files parse.
- 595 generated data/report files match manifest size and SHA-256.
- GEX contract-to-strike/expiry/day totals reconcile for all 197 snapshots.
- OI/Volume side totals reconcile for all 197 snapshots.
- Greeks calculated counts reconcile to strike aggregates plus excluded rows for all 197 snapshots.

## Not included / remaining gates

- The archive did not contain the authoritative raw Parquet. The build reconciles to the Module 2 manifest's 201,100 rows, but final authoritative Parquet reconciliation remains required.
- Contract-level Parquet output is supported by `--write-parquet`, but was not generated in this restricted runtime because `pyarrow` is unavailable here. Install `requirements-module4.txt` in Colab and run with that flag.
- Dashboard, Zero Gamma, DEX, advanced Greeks, scenarios and historical research remain future P4.4–P4.10 work.
- Module 3's decimal IV convention and carry approximations remain documented assumptions, not independently vendor-verified facts.

## Rebuild

```bash
python -m pip install -r requirements-module4.txt
PYTHONPATH=src python scripts/build_module4_core.py
PYTHONPATH=src pytest -q
```

To persist contract-level research data as Parquet:

```bash
PYTHONPATH=src python scripts/build_module4_core.py --write-parquet
```
