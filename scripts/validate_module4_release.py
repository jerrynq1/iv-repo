#!/usr/bin/env python3
"""P4.10 release-gate validator for public Module 4 artifacts."""
from __future__ import annotations
import json,hashlib,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'assets/data/exposure'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 errors=[];checks=[]
 def check(name,ok,detail=''):
  checks.append({'name':name,'status':'PASS' if ok else 'FAIL','detail':detail})
  if not ok:errors.append(name)
 m=json.loads((OUT/'manifest.json').read_text());sm=json.loads((OUT/'scenarios/manifest.json').read_text());hr=json.loads((OUT/'historical_research.json').read_text());rf=json.loads((OUT/'research_features.json').read_text())
 check('fixed_multiplier',m.get('contract_multiplier')==100 and sm.get('contract_multiplier')==100,'Multiplier must equal 100.')
 check('snapshot_count',sm.get('snapshot_count')==197 and hr.get('snapshot_count')==197,'Expected 197 exact EOD snapshots.')
 check('scenario_grid',sm.get('scenario_count_per_snapshot')==75,'5 price × 5 IV-point × 3 calendar-day shocks.')
 days=sm.get('days',[]);check('scenario_manifest_days',len(days)==197)
 scenario_rows=0;bad=[]
 for item in days:
  p=OUT/'scenarios'/item['file']
  if not p.exists() or sha(p)!=item['sha256']:
   bad.append(item['date']);continue
  d=json.loads(p.read_text());scenario_rows+=len(d.get('scenarios',[]))
  if len(d.get('scenarios',[]))!=75 or d.get('contract_multiplier')!=100:bad.append(item['date'])
  for s in d.get('scenarios',[]):
   for v in s.get('metrics',{}).values():
    if v is not None and not math.isfinite(float(v)):bad.append(item['date']);break
 check('scenario_shards_and_checksums',not bad,f'{scenario_rows} rows; bad dates: {bad[:5]}')
 # Reconcile zero-shock/zero-time scenario against existing core GEX and DEX aggregates.
 reconciliation_bad=[]
 for item in days:
  day=item['date'];sc=json.loads((OUT/'scenarios'/item['file']).read_text());base=next((x for x in sc['scenarios'] if x['price_shock_pct']==0 and x['iv_shock_points']==0 and x['time_shock_calendar_days']==0),None)
  g=json.loads((OUT/'gex/days'/f'{day}.json').read_text());d=json.loads((OUT/'dex/days'/f'{day}.json').read_text())
  if base is None:reconciliation_bad.append(day);continue
  rec_checks=[(base['metrics']['unsigned_gex_1pct_usd'],g['summary']['unsigned_total_gex_1pct_usd']),
          (base['metrics']['call_dex_spot_notional_usd'],d['summary']['call_dex_spot_notional_usd']),
          (base['metrics']['put_dex_spot_notional_usd'],d['summary']['put_dex_spot_notional_usd'])]
  if any(not math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-5) for x,y in rec_checks):reconciliation_bad.append(day)
 check('base_scenario_core_reconciliation',not reconciliation_bad,f'Zero-shock GEX and Call/Put DEX reconcile on {len(days)-len(reconciliation_bad)}/197 dates; mismatches: {reconciliation_bad[:5]}')
 check('historical_features',len(rf.get('features',[]))==197)
 for h,x in hr.get('horizons',{}).items():
  if x.get('status')=='OK':
   lc=x.get('leakage_checks',{})
   check(f'leakage_horizon_{h}',lc.get('chronological_order') is True and lc.get('future_data_in_features') is False and lc.get('random_shuffle') is False)
   check(f'split_order_horizon_{h}',x['train_dates'][1]<x['test_dates'][0])
  else:check(f'research_horizon_{h}',False,x.get('status'))
 check('scenario_output_paths',all((OUT/'scenarios/days'/f'{x["date"]}.json').exists() for x in days))
 check('public_no_parquet',not any(OUT.rglob('*.parquet')),'Raw/contract-level Parquet must not be public.')
 # Ensure local static assets referenced by exposure.html resolve.
 html=(ROOT/'exposure.html').read_text();import re
 refs=re.findall(r'(?:src|href)="(assets/[^"?]+)',html);missing=[r for r in refs if not (ROOT/r).exists()]
 check('frontend_local_assets',not missing,str(missing))
 hash_bad=[]
 for entry in m.get('outputs',[]):
  fp=OUT/entry['path']
  if not fp.exists() or sha(fp)!=entry.get('sha256'):hash_bad.append(entry['path'])
 check('exposure_manifest_output_hashes',not hash_bad,f'{len(m.get("outputs",[]))} outputs; mismatches: {hash_bad[:5]}')
 check('scenario_summary_present',(OUT/'scenario_summary.json').exists() and (OUT/'scenario_results.csv').exists())
 report={'validator':'validate_module4_release.py','check_count':len(checks),'pass_count':sum(x['status']=='PASS' for x in checks),'fail_count':len(errors),'checks':checks,'release_status':'PASS_WITH_EXTERNAL_GATES' if not errors else 'FAIL','external_gates':['canonical raw-Parquet reconciliation','live browser/GitHub Pages visual QA']}
 (OUT/'reports').mkdir(exist_ok=True);(OUT/'reports/P4_10_VALIDATION.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps(report,indent=2));return 1 if errors else 0
if __name__=='__main__':sys.exit(main())
