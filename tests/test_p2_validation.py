import json
import numpy as np

from qqq_lab.volatility import fit_raw_svi, svi_total_variance, ssvi_total_variance
from qqq_lab.research_validation import (
    diagnose_calibration, ssvi_parameter_stability, walk_forward_one_step,
)


def test_raw_svi_multistart_is_deterministic_and_reports_attempts():
    k = np.linspace(-0.5, 0.5, 25)
    T = 0.25
    w = svi_total_variance(k, 0.02, 0.12, -0.25, 0.03, 0.18)
    iv = np.sqrt(w / T)
    first = fit_raw_svi(k, iv, T, multi_start=True)
    second = fit_raw_svi(k, iv, T, multi_start=True)
    assert first["status"] == "FIT_OK"
    assert first["optimizer_attempts"] == 4
    assert first["optimizer_successful_starts"] >= 1
    assert np.isclose(first["rmse_total_variance"], second["rmse_total_variance"], rtol=1e-8, atol=1e-10)


def test_raw_svi_preserves_insufficient_points_reason():
    out = fit_raw_svi(np.array([-0.1, 0, 0.1]), np.array([.2, .21, .22]), .25)
    assert out["status"] == "INSUFFICIENT_POINTS"
    assert out["reason"] == "fewer_than_7_unique_moneyness_points"


def test_failure_diagnostics_separate_insufficient_from_optimizer_failure():
    days = [{"date": "2011-01-03", "expirations": [
        {"expiration": "2011-01-10", "dte": 7, "svi": {"status": "INSUFFICIENT_POINTS", "n_points": 3}},
        {"expiration": "2011-01-20", "dte": 17, "svi": {"status": "FIT_FAILED", "optimizer_success": False, "optimizer_message": "The maximum number of function evaluations is exceeded."}},
    ]}]
    rows, summary = diagnose_calibration(days)
    assert summary["fit_failed"] == 1
    assert summary["insufficient_points"] == 1
    assert rows[0]["reason"] == "fewer_than_7_quality_screened_strikes"
    assert rows[1]["reason"] == "optimizer_max_function_evaluations"


def test_ssvi_stability_records_parameter_changes():
    days = [
        {"date": "2011-01-03", "ssvi": {"status": "FIT_OK", "rho": -.2, "eta": .8, "gamma": .5}},
        {"date": "2011-01-04", "ssvi": {"status": "FIT_OK", "rho": -.1, "eta": .9, "gamma": .6}},
    ]
    rows = ssvi_parameter_stability(days)
    assert rows[1]["delta_rho"] == .1
    assert np.isclose(rows[1]["delta_eta"], .1)


def test_walk_forward_uses_previous_parameters_and_scores_next_snapshot():
    previous = {"date": "2011-01-03", "ssvi": {
        "status": "FIT_OK", "rho": -.25, "eta": .8, "gamma": .5,
        "expiry_diagnostics": [
            {"T": .1, "theta": .02}, {"T": .3, "theta": .06}, {"T": .6, "theta": .12}
        ],
    }}
    k = np.linspace(-.4, .4, 9)
    theta = .04
    T = .2
    iv = np.sqrt(ssvi_total_variance(k, theta, -.25, .8, .5) / T) * 100
    # The evaluator uses only the preceding snapshot's SSVI params/theta to predict.
    target = {"date": "2011-01-04", "expirations": [{
        "dte": 73, "svi": {"observations": {"k": k.tolist(), "iv_pct": iv.tolist()}}
    }]}
    rows, summary = walk_forward_one_step([previous, target])
    assert len(rows) == 1
    assert rows[0]["test_expiry_observations"] == 9
    assert summary["evaluated_transitions"] == 1
