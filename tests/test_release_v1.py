import json, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"assets/data/volatility"
def test_manifest_shards_and_hashes():
 m=json.loads((BASE/"manifest.json").read_text()); assert len(m["days"])==197
 for e in m["days"]:
  b=(BASE/e["file"]).read_bytes(); assert hashlib.sha256(b).hexdigest()==e["sha256"]
  d=json.loads(b); assert d["date"]==e["date"] and d["candidate_count"]==e["candidate_count"]
def test_exact_date_underlying_coverage():
 m=json.loads((BASE/"manifest.json").read_text()); assert m["method"]["underlying_coverage_pct"]==100.0
 assert m["method"]["carry_status"]=="CSV_DAILY_INPUT_OR_USER_SUPPLIED_DEFAULT_APPROXIMATION"
 assert m["method"]["risk_free_rate_default_annual_decimal"]==0.0005
 assert m["method"]["dividend_yield_default_annual_decimal"]==0.0094
 assert m["method"]["raw_svi_max_nfev"]==2000
 assert m["method"]["calibration_engine_id"]=="raw_svi_iv_space_v1.1.1_nfev2000"
 day=json.loads((BASE/"days/2011-03-23.json").read_text())
 assert day["underlying"]["carry_source"]=="USER_SUPPLIED_DEFAULT_APPROXIMATION"
 assert day["underlying"]["risk_free_rate_source"]=="USER_SUPPLIED_DEFAULT_APPROXIMATION"
def test_analytics_index_complete_and_ordered():
 h=json.loads((BASE/"analytics/history.json").read_text()); assert len(h["days"])==197
 assert h["schema_version"] == "1.1.2"
 m=json.loads((BASE/"manifest.json").read_text())
 import hashlib
 analytics_path=BASE/m["analytics_index"]["file"]
 assert hashlib.sha256(analytics_path.read_bytes()).hexdigest()==m["analytics_index"]["sha256"]
 assert analytics_path.stat().st_size==m["analytics_index"]["size_bytes"]
 assert h["date_min"] == h["days"][0]["date"]
 assert h["date_max"] == h["days"][-1]["date"]
 ds=[x["date"] for x in h["days"]]; assert ds==sorted(ds) and len(ds)==len(set(ds))
 # Historical chart metrics must be regenerated from the same canonical daily shards.
 for row in h["days"]:
  day=json.loads((BASE/"days"/(row["date"]+".json")).read_text())
  ssvi=day.get("ssvi", {})
  assert row["ssvi_rmse_total_variance"] == ssvi.get("rmse_total_variance")
  fitted=[e["svi"]["rmse_iv_pp"] for e in day.get("expirations", [])
          if e.get("svi", {}).get("status")=="FIT_OK" and e.get("svi", {}).get("rmse_iv_pp") is not None]
  if fitted:
   assert abs(row["raw_svi_median_rmse_iv_pp"] - __import__("statistics").median(fitted)) < 1e-12

def test_ssvi_total_variance_error_is_available_for_every_successful_fit():
 for path in (BASE/"days").glob("*.json"):
  day=json.loads(path.read_text())
  ssvi=day.get("ssvi", {})
  if ssvi.get("status")=="FIT_OK":
   value=ssvi.get("rmse_total_variance")
   assert isinstance(value, (int, float)) and value >= 0
def test_release_ui_and_exports():
 html=(ROOT/"volatility.html").read_text(); js=(ROOT/"assets/js/v10-analytics.js").read_text()
 for token in ["v10-analytics.js","v10-export-csv","surface-analytics"]: assert token in html
 for token in ["plotly_click","exportCsv","RR25 CHANGE","BF25 CHANGE"]: assert token in js
def test_module2_chain_data_preserved():
 assert (ROOT/"assets/data/options_chain").exists()
 assert len(list((ROOT/"assets/data/options_chain").rglob("*")))>0


def test_v102_full_ssvi_surface_and_support_metadata():
    d=json.loads((BASE/"days/2011-12-30.json").read_text())
    surf=d["ssvi"]["surface"]
    assert len(surf["iv_pct_by_T"])==len(surf["dte"])
    assert all(len(row)==len(surf["k"]) for row in surf["iv_pct_by_T"])
    assert len(surf["support_by_expiry"])==len(surf["dte"])
    assert all(v is not None and v>0 for row in surf["iv_pct_by_T"] for v in row)

def test_v102_calibration_report_ui_present():
    html=(ROOT/"volatility.html").read_text(); js=(ROOT/"assets/js/volatility.js").read_text()
    for token in ["calibration-report-body","calibration-export-csv","P1.3"]: assert token in html
    for token in ["renderCalibrationReport","metric-rr25-status","Valid observations in"]: assert token in js

def test_v102_surface_keeps_review_observations_visible():
    js=(ROOT/"assets/js/volatility.js").read_text()
    assert "Market observations · review / outside screen" in js
    assert "review.map(p=>p.iv_pct)" in js
    assert "Market observations · calibration screen" in js

def test_v102_surface_observations_keep_quality_metadata():
    d=json.loads((BASE/"days/2011-06-29.json").read_text())
    assert d["surface_points"]
    assert all("review_flag" in p and "spread_pct_mid" in p for p in d["surface_points"])
    extreme=max(d["surface_points"],key=lambda p:p["iv_pct"] if p.get("iv_pct") is not None else -1)
    assert extreme["iv_pct"]>200 and extreme["review_flag"] is True


def test_ssvi_incremental_cache_has_config_and_input_fingerprints():
 for path in (BASE/"days").glob("*.json"):
  day=json.loads(path.read_text())
  ssvi=day.get("ssvi", {})
  if ssvi.get("status")=="FIT_OK":
   assert ssvi.get("calibration_engine_id")=="ssvi_huber_pava_v1_nfev4000_grid301"
   assert len(ssvi.get("input_sha256", ""))==64
   assert ssvi.get("max_nfev")==4000
   assert ssvi.get("calendar_grid_points")==301


def test_ssvi_resume_reuses_only_matching_fingerprint():
    import sys
    sys.path.insert(0, str(ROOT/"scripts"))
    import recalibrate_ssvi_v071 as ssvi_module
    day=json.loads((BASE/"days/2011-03-23.json").read_text())
    slices=ssvi_module.build_slices(day)
    fingerprint=ssvi_module.input_fingerprint(slices)
    current=day["ssvi"]
    assert ssvi_module.reusable_fit(current, fingerprint)
    assert not ssvi_module.reusable_fit(current, "0"*64)
