"""Open-interest and daily-volume descriptive analytics."""
from __future__ import annotations
from collections import defaultdict


def _ratio(numerator, denominator):
    return float(numerator / denominator) if denominator not in (0, None) else None


def build_oi_volume_analytics(records, previous_oi=None):
    """Aggregate OI/Volume while preserving zero, missing and unknown changes.

    ``previous_oi`` maps contract_id to prior snapshot OI. A contract absent
    from the immediately preceding snapshot gets a null change, not a false
    assumption that its entire current OI is newly opened.
    """
    previous_oi = previous_oi or {}
    strikes = defaultdict(lambda: {"call_oi": 0, "put_oi": 0, "call_volume": 0, "put_volume": 0, "contract_count": 0})
    expiries = defaultdict(lambda: {"call_oi": 0, "put_oi": 0, "call_volume": 0, "put_volume": 0, "contract_count": 0})
    totals = {"call_oi": 0, "put_oi": 0, "call_volume": 0, "put_volume": 0, "contract_count": len(records)}
    oi_changes = []
    current_oi = {}
    matched_count = changed_count = unchanged_count = no_prior_match_count = 0
    for row in records:
        right = row.get("right")
        side = "call" if right == "C" else "put" if right == "P" else None
        if side is None:
            continue
        oi = row.get("open_interest")
        vol = row.get("volume")
        oi = int(oi) if oi is not None else None
        vol = int(vol) if vol is not None else None
        key_s = float(row["strike"])
        key_e = str(row["expiration"])
        for bucket in (totals, strikes[key_s], expiries[key_e]):
            bucket["contract_count"] += 0 if bucket is totals else 1
            if oi is not None:
                bucket[f"{side}_oi"] += oi
            if vol is not None:
                bucket[f"{side}_volume"] += vol
        cid = row.get("contract_id")
        if cid and oi is not None:
            current_oi[cid] = oi
            if cid in previous_oi:
                prev = int(previous_oi[cid])
                change = oi - prev
                matched_count += 1
                if change != 0:
                    changed_count += 1
                    oi_changes.append({"contract_id": cid, "expiration": key_e, "strike": key_s,
                                       "right": right, "open_interest": oi,
                                       "previous_open_interest": prev, "open_interest_change": change})
                else:
                    unchanged_count += 1
            else:
                no_prior_match_count += 1

    def finalize(bucket):
        bucket["total_oi"] = bucket["call_oi"] + bucket["put_oi"]
        bucket["total_volume"] = bucket["call_volume"] + bucket["put_volume"]
        bucket["put_call_oi_ratio"] = _ratio(bucket["put_oi"], bucket["call_oi"])
        bucket["put_call_volume_ratio"] = _ratio(bucket["put_volume"], bucket["call_volume"])
        bucket["volume_oi_ratio"] = _ratio(bucket["total_volume"], bucket["total_oi"])
        return bucket

    finalize(totals)
    by_strike = [{"strike": k, **finalize(v)} for k, v in sorted(strikes.items())]
    by_expiration = [{"expiration": k, **finalize(v)} for k, v in sorted(expiries.items())]
    top_oi = sorted(by_strike, key=lambda x: x["total_oi"], reverse=True)[:10]
    top_volume = sorted(by_strike, key=lambda x: x["total_volume"], reverse=True)[:10]
    totals["top_10_strike_oi_concentration"] = _ratio(sum(x["total_oi"] for x in top_oi), totals["total_oi"])
    totals["top_10_strike_volume_concentration"] = _ratio(sum(x["total_volume"] for x in top_volume), totals["total_volume"])
    totals["missing_oi_rows"] = sum(1 for x in records if x.get("open_interest") is None)
    totals["missing_volume_rows"] = sum(1 for x in records if x.get("volume") is None)
    totals["matched_previous_contract_count"] = matched_count
    totals["changed_contract_count"] = changed_count
    totals["unchanged_contract_count"] = unchanged_count
    totals["no_prior_match_contract_count"] = no_prior_match_count
    return {"summary": totals, "by_strike": by_strike, "by_expiration": by_expiration,
            "oi_changes": oi_changes, "current_oi_by_contract": current_oi}
