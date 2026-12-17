import math
import numpy as np

from qqq_lab.greeks import bsm_price_and_greeks
from qqq_lab.oi_volume import build_oi_volume_analytics
from qqq_lab.gex import CONTRACT_MULTIPLIER, calculate_gex_components, build_gex_analytics


def test_bsm_call_put_delta_and_gamma():
    out = bsm_price_and_greeks(100, [100, 100], 1, 0.05, 0.02, 0.20, ["C", "P"])
    assert out["calculation_status"].tolist() == ["OK", "OK"]
    assert 0 < out["delta"][0] < 1
    assert -1 < out["delta"][1] < 0
    assert out["gamma"][0] > 0 and out["gamma"][1] > 0
    assert math.isclose(out["gamma"][0], out["gamma"][1], rel_tol=1e-12)


def test_bsm_put_call_parity():
    out = bsm_price_and_greeks(100, [100, 100], 0.5, 0.03, 0.01, 0.25, ["C", "P"])
    lhs = out["theoretical_price"][0] - out["theoretical_price"][1]
    rhs = 100 * math.exp(-0.01 * 0.5) - 100 * math.exp(-0.03 * 0.5)
    assert math.isclose(lhs, rhs, rel_tol=1e-12, abs_tol=1e-12)


def _scalar(x):
    return float(np.asarray(x).item())


def test_greeks_finite_difference_delta_gamma_vega_rho():
    s, k, t, r, q, vol = 101.0, 100.0, 0.4, 0.025, 0.012, 0.31
    h = 1e-3
    base = bsm_price_and_greeks(s, k, t, r, q, vol, "C")
    up = bsm_price_and_greeks(s + h, k, t, r, q, vol, "C")
    dn = bsm_price_and_greeks(s - h, k, t, r, q, vol, "C")
    fd_delta = (_scalar(up["theoretical_price"]) - _scalar(dn["theoretical_price"])) / (2*h)
    fd_gamma = (_scalar(up["theoretical_price"]) - 2*_scalar(base["theoretical_price"]) + _scalar(dn["theoretical_price"])) / h**2
    assert math.isclose(_scalar(base["delta"]), fd_delta, rel_tol=1e-6)
    assert math.isclose(_scalar(base["gamma"]), fd_gamma, rel_tol=2e-4)
    vup = bsm_price_and_greeks(s, k, t, r, q, vol + h, "C")
    vdn = bsm_price_and_greeks(s, k, t, r, q, vol - h, "C")
    fd_vega = (_scalar(vup["theoretical_price"]) - _scalar(vdn["theoretical_price"])) / (2*h)
    assert math.isclose(_scalar(base["vega_per_1_00_vol"]), fd_vega, rel_tol=1e-6)
    rup = bsm_price_and_greeks(s, k, t, r + h, q, vol, "C")
    rdn = bsm_price_and_greeks(s, k, t, r - h, q, vol, "C")
    fd_rho = (_scalar(rup["theoretical_price"]) - _scalar(rdn["theoretical_price"])) / (2*h)
    assert math.isclose(_scalar(base["rho_per_1_00_rate"]), fd_rho, rel_tol=1e-6)


def test_theta_calendar_time_passage_finite_difference():
    s, k, t, r, q, vol = 100, 100, 0.5, 0.02, 0.01, 0.3
    h = 1e-5
    now = bsm_price_and_greeks(s, k, t, r, q, vol, "C")
    later = bsm_price_and_greeks(s, k, t - h, r, q, vol, "C")
    fd_theta_annual = (_scalar(later["theoretical_price"]) - _scalar(now["theoretical_price"])) / h
    assert math.isclose(_scalar(now["theta_per_year"]), fd_theta_annual, rel_tol=2e-4)
    assert math.isclose(_scalar(now["theta_per_day"]), _scalar(now["theta_per_year"]) / 365, rel_tol=1e-12)


def test_invalid_and_expired_inputs_are_not_imputed():
    out = bsm_price_and_greeks([100, 100, 100], [100]*3, [1, 0, 1], [0.01]*3, [0.0]*3, [0.2, 0.2, 0.0], ["C"]*3)
    assert out["calculation_status"].tolist() == ["OK", "EXPIRY_ON_OR_BEFORE_SNAPSHOT", "INVALID_IV"]
    assert np.isnan(out["delta"][1:]).all()


def test_oi_volume_aggregations_and_null_ratios():
    rows = [
        {"contract_id":"a", "right":"C", "strike":100, "expiration":"2027-01-15", "open_interest":10, "volume":4},
        {"contract_id":"b", "right":"P", "strike":100, "expiration":"2027-01-15", "open_interest":20, "volume":0},
        {"contract_id":"c", "right":"C", "strike":105, "expiration":"2027-02-19", "open_interest":0, "volume":6},
    ]
    out = build_oi_volume_analytics(rows, {"a":8,"b":25})
    assert out["summary"]["total_oi"] == 30
    assert out["summary"]["total_volume"] == 10
    assert out["summary"]["put_call_oi_ratio"] == 2
    assert out["summary"]["put_call_volume_ratio"] == 0
    changes = {x["contract_id"]:x for x in out["oi_changes"]}
    assert changes["a"]["open_interest_change"] == 2
    assert changes["b"]["open_interest_change"] == -5
    assert "c" not in changes
    assert out["summary"]["no_prior_match_contract_count"] == 1


def test_oi_zero_denominator_is_null_not_zero():
    rows = [{"contract_id":"p", "right":"P", "strike":100, "expiration":"2027-01-15", "open_interest":3, "volume":2}]
    out = build_oi_volume_analytics(rows)
    assert out["summary"]["put_call_oi_ratio"] is None
    assert out["summary"]["put_call_volume_ratio"] is None


def test_gex_multiplier_100_and_one_percent_scaling():
    out = calculate_gex_components(0.02, 50, 100)
    assert CONTRACT_MULTIPLIER == 100
    assert out["gex_raw"] == 0.02 * 50 * 100 * 10000
    assert out["gex_1pct_usd"] == out["gex_raw"] * 0.01


def test_gex_unsigned_and_signed_scenarios_are_separate():
    rows = [
        {"contract_id":"c", "right":"C", "strike":100, "expiration":"2027-01-15", "open_interest":10},
        {"contract_id":"p", "right":"P", "strike":100, "expiration":"2027-01-15", "open_interest":20},
    ]
    out = build_gex_analytics(rows, [0.01, 0.02], 100)
    call = 0.01 * 10 * 100 * 10000 * 0.01
    put = 0.02 * 20 * 100 * 10000 * 0.01
    assert math.isclose(out["summary"]["unsigned_total_gex_1pct_usd"], call + put)
    assert math.isclose(out["signed_scenarios"]["CALLS_SHORT_PUTS_LONG"]["net_gex_1pct_usd"], -call + put)
    assert math.isclose(out["signed_scenarios"]["CALLS_LONG_PUTS_SHORT"]["net_gex_1pct_usd"], call - put)
    assert out["methodology"]["contract_multiplier"] == 100
