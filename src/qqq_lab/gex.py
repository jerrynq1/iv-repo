"""Gamma exposure calculations with explicit unsigned and signed scenarios."""
from __future__ import annotations
from collections import defaultdict

CONTRACT_MULTIPLIER = 100
SCENARIOS = {
    "ALL_LONG_OPTIONS": {"C": 1, "P": 1, "description": "Assume all listed options are held long."},
    "ALL_SHORT_OPTIONS": {"C": -1, "P": -1, "description": "Assume all listed options are held short."},
    "CALLS_SHORT_PUTS_LONG": {"C": -1, "P": 1, "description": "Assume calls short and puts long."},
    "CALLS_LONG_PUTS_SHORT": {"C": 1, "P": -1, "description": "Assume calls long and puts short."},
}


def calculate_gex_components(gamma, open_interest, spot, multiplier=CONTRACT_MULTIPLIER):
    """Return raw gamma notional and USD exposure for a 1% spot move."""
    gamma = float(gamma)
    oi = int(open_interest)
    spot = float(spot)
    if gamma < 0 or oi < 0 or spot <= 0:
        raise ValueError("gamma/OI must be non-negative and spot must be positive")
    raw = gamma * oi * int(multiplier) * spot * spot
    return {"gex_raw": raw, "gex_1pct_usd": raw * 0.01}


def build_gex_analytics(records, gamma_values, spot, multiplier=CONTRACT_MULTIPLIER):
    """Build contract, strike, expiry and scenario-signed GEX outputs."""
    by_strike = defaultdict(lambda: {"call_gex_1pct_usd": 0.0, "put_gex_1pct_usd": 0.0, "contract_count": 0})
    by_expiry = defaultdict(lambda: {"call_gex_1pct_usd": 0.0, "put_gex_1pct_usd": 0.0, "contract_count": 0})
    totals = {"call_gex_1pct_usd": 0.0, "put_gex_1pct_usd": 0.0, "contract_count": 0, "included_contract_count": 0}
    scenario_totals = {name: 0.0 for name in SCENARIOS}
    contracts = []
    for row, gamma in zip(records, gamma_values):
        if gamma is None or not isinstance(gamma, (int, float)) or gamma != gamma or row.get("open_interest") is None:
            continue
        if row.get("right") not in ("C", "P") or int(row["open_interest"]) < 0:
            continue
        parts = calculate_gex_components(gamma, row["open_interest"], spot, multiplier)
        side = "call" if row["right"] == "C" else "put"
        strike = float(row["strike"])
        expiry = str(row["expiration"])
        for bucket in (totals, by_strike[strike], by_expiry[expiry]):
            bucket[f"{side}_gex_1pct_usd"] += parts["gex_1pct_usd"]
            if bucket is not totals:
                bucket["contract_count"] += 1
        totals["included_contract_count"] += 1
        totals["contract_count"] += 1
        for name, signs in SCENARIOS.items():
            scenario_totals[name] += signs[row["right"]] * parts["gex_1pct_usd"]
        contracts.append({"contract_id": row.get("contract_id"), "expiration": expiry,
                          "strike": strike, "right": row["right"],
                          "open_interest": int(row["open_interest"]), "gamma_bsm": float(gamma),
                          "contract_multiplier": int(multiplier), "gex_raw": parts["gex_raw"],
                          "gex_1pct_usd": parts["gex_1pct_usd"]})
    totals["unsigned_total_gex_1pct_usd"] = totals["call_gex_1pct_usd"] + totals["put_gex_1pct_usd"]
    for bucket in list(by_strike.values()) + list(by_expiry.values()):
        bucket["unsigned_total_gex_1pct_usd"] = bucket["call_gex_1pct_usd"] + bucket["put_gex_1pct_usd"]
    return {
        "summary": totals,
        "by_strike": [{"strike": k, **v} for k, v in sorted(by_strike.items())],
        "by_expiration": [{"expiration": k, **v} for k, v in sorted(by_expiry.items())],
        "contracts": contracts,
        "signed_scenarios": {
            name: {"assumption": SCENARIOS[name]["description"], "signs": {"C": SCENARIOS[name]["C"], "P": SCENARIOS[name]["P"]},
                   "net_gex_1pct_usd": value}
            for name, value in scenario_totals.items()
        },
        "methodology": {"formula_raw": "Gamma_BSM * OI * 100 * Spot^2",
                        "formula_1pct": "Gamma_BSM * OI * 100 * Spot^2 * 0.01",
                        "contract_multiplier": int(multiplier),
                        "unsigned_call_put_breakdown": True,
                        "signed_values_are_hypothetical_scenarios": True},
    }
