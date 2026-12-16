# Module 3 — Volatility Surface Research Summary

- Input rows: 201,100
- Module 3 candidates: 177,065
- Snapshots with candidate rows: 197
- IV scaling: 1.0 (decimal assumption (0.25 = 25%); vendor convention still requires independent confirmation)
- Underlying CSV supplied: False
- Surface axis: strike (exploratory; not moneyness)

## Screening

- input_rows: 201,100
- candidate_rows: 177,065
- excluded_no_two_sided_quote: 23,283
- excluded_expired_or_same_day: 1,478
- excluded_invalid_iv_or_strike: 0
- candidate_iv_over_100pct_assuming_decimal: 1,703
- candidate_iv_over_300pct_assuming_decimal: 142
- candidate_mark_outside_quote: 12
- zero_volume_candidates: 117,299
- zero_oi_candidates: 42,177

## Interpretation limits

- Two-sided quotes are a structural screen, not proof of quote freshness or executable liquidity.
- Zero OI and zero volume are retained; neither is used as a filter.
- Same-day and expired contracts are not included in positive-DTE surface candidates.
- Delta-near-0.50 IV is an ATM proxy only; source Delta convention has not been independently validated.
- IV is scaled according to the explicit notebook setting; vendor units are not independently confirmed.
- SVI/SSVI fits vendor IV observations, not independently repriced option mid quotes.
- Numerical arbitrage diagnostics on a finite grid are warnings/checks, not a formal global proof.

## QQQ Underlying Integration v0.5.0

- Matched snapshot dates: 197/197
- Coverage: 100.00%
- Carry: ZERO_CARRY_ASSUMPTION
- Forward formula: F = S exp((r-q)T); no date interpolation.
- SVI/SSVI are exploratory until carry and vendor conventions are verified.
\n\n## QQQ Underlying Integration v0.5.0\n\n- Matched snapshot dates: 197/197\n- Coverage: 100.00%\n- Carry: ZERO_CARRY_ASSUMPTION\n- Forward formula: F = S exp((r-q)T); no date interpolation.\n- SVI/SSVI are exploratory until carry and vendor conventions are verified.\n\n\n## QQQ Underlying Integration v0.5.0\n\n- Matched snapshot dates: 197/197\n- Coverage: 100.00%\n- Carry: ZERO_CARRY_ASSUMPTION\n- Forward formula: F = S exp((r-q)T); no date interpolation.\n- SVI/SSVI are exploratory until carry and vendor conventions are verified.\n