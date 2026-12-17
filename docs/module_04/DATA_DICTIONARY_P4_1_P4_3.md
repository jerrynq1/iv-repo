# Module 4 data dictionary — P4.1 to P4.3

## Greeks daily JSON

| Field | Meaning | Unit / convention |
|---|---|---|
| `snapshot_date` | EOD chain snapshot | ISO date |
| `underlying.close` | Exact-date QQQ close from Module 3 | USD/share |
| `model` | Pricing model | BSM with continuous dividend yield |
| `model_inputs.risk_free_rate_annual` | Annual continuously compounded rate | Decimal/year |
| `model_inputs.dividend_yield_annual` | Annual continuous dividend yield | Decimal/year |
| `model_inputs.iv_convention` | Input IV unit | Decimal |
| `model_inputs.time_basis` | Time convention | Calendar DTE / 365 |
| `summary.contract_count` | Contracts in source snapshot | Contracts |
| `summary.calculated_count` | Contracts with valid BSM inputs and T > 0 | Contracts |
| `summary.excluded_count` | Contracts without calculated Greeks | Contracts |
| `by_strike`, `by_expiration` | Mean/median Greeks for calculated contracts | Raw per-contract Greek units; not OI-weighted exposure |

Contract-level Parquet columns include contract identity, expiry, strike, right, IV, theoretical price, Delta, Gamma, Theta/year, Theta/day, Vega/raw, Vega/vol-point, Rho/raw, Rho/rate-point, d1/d2, calculation status and quality flags.

## OI/Volume daily JSON

| Field | Meaning | Unit / convention |
|---|---|---|
| `call_oi`, `put_oi`, `total_oi` | Open interest counts | Contracts |
| `call_volume`, `put_volume`, `total_volume` | Daily traded volume | Contracts |
| `put_call_oi_ratio` | Put OI / Call OI | Null if Call OI = 0 |
| `put_call_volume_ratio` | Put Volume / Call Volume | Null if Call Volume = 0 |
| `volume_oi_ratio` | Total Volume / Total OI | Null if Total OI = 0 |
| `top_10_strike_oi_concentration` | Top ten strikes' share of total OI | Fraction |
| `oi_changes` | Only nonzero changes where contract_id matched prior available snapshot | Contracts; absent prior matches summarized separately |

## GEX daily JSON

| Field | Meaning | Unit / convention |
|---|---|---|
| `call_gex_1pct_usd` | Unsigned call-side gamma exposure | USD-equivalent per 1% spot move |
| `put_gex_1pct_usd` | Unsigned put-side gamma exposure | USD-equivalent per 1% spot move |
| `unsigned_total_gex_1pct_usd` | Sum of unsigned Call and Put values | USD-equivalent per 1% spot move |
| `signed_scenarios.*.net_gex_1pct_usd` | Scenario-signed net GEX | Same units; hypothetical only |
| `methodology.contract_multiplier` | Fixed multiplier | 100 |

GEX raw formula: `Gamma_BSM × OI × 100 × Spot²`. One-percent convention: raw formula × `0.01`.
