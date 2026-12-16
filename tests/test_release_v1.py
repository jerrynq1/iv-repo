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
 assert m["method"]["carry_status"]=="USER_SUPPLIED_APPROXIMATION"
def test_analytics_index_complete_and_ordered():
 h=json.loads((BASE/"analytics/history.json").read_text()); assert len(h["days"])==197
 ds=[x["date"] for x in h["days"]]; assert ds==sorted(ds) and len(ds)==len(set(ds))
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
