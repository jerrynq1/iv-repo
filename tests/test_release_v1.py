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
