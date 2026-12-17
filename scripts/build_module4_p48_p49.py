#!/usr/bin/env python3
"""Build P4.8 scenario grid and P4.9 leakage-aware research from EOD JSON."""
from __future__ import annotations
import argparse,json,hashlib,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from qqq_lab.scenarios import run_standard_scenarios
from qqq_lab.historical_research import chronological_research

def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,x):
 p.parent.mkdir(parents=True,exist_ok=True);t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(x,separators=(',',':'),allow_nan=False),encoding='utf-8');t.replace(p)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=ROOT);ap.add_argument('--positioning-scenario',default='CALLS_SHORT_PUTS_LONG');ap.add_argument('--start-index',type=int,default=1);ap.add_argument('--end-index',type=int,default=0);a=ap.parse_args();root=a.root.resolve();out=root/'assets/data/exposure'
 cm=read(root/'assets/data/options_chain/manifest.json');vm=read(root/'assets/data/volatility/manifest.json');vmap={x['date']:x for x in vm['days']};gmap={p.stem:p for p in (out/'gex/days').glob('*.json')};dmap={p.stem:p for p in (out/'dex/days').glob('*.json')};zmap={p.stem:p for p in (out/'zero_gamma/days').glob('*.json')}
 days=cm['days'];end=a.end_index or len(days);features=[];built=[]
 for ix,item in enumerate(days[a.start_index-1:end],a.start_index):
  day=item['date'];chain=read(root/'assets/data/options_chain'/item['file']);vol=read(root/'assets/data/volatility'/vmap[day]['file']);u=vol['underlying'];spot=float(u['close']);rate=float(u.get('risk_free_rate',.0005));q=float(u.get('dividend_yield',.0094))
  rows=chain['records'];path=out/'scenarios/days'/f'{day}.json'
  if path.exists(): obj=read(path)
  else:
   scenarios=run_standard_scenarios(rows,snapshot_date=day,spot=spot,rate=rate,dividend=q,positioning_scenario=a.positioning_scenario)
   obj={'snapshot_date':day,'spot_close':spot,'contract_multiplier':100,'positioning_scenario':a.positioning_scenario,'source':'Module 2 EOD JSON + exact-date Module 3 underlying JSON','scenario_count':len(scenarios),'scenarios':scenarios,
        'warning':'Conditional BSM simulations under fixed OI/contract set and explicit sign assumptions; not forecasts or observed dealer inventory.'}
   write(path,obj)
  built.append(path)
  g=read(gmap[day]);d=read(dmap[day]);z=read(zmap[day]);zg=z.get('scenarios',{}).get(a.positioning_scenario,z)
  roots=zg.get('roots') or [];rootspot=roots[0].get('spot') if roots else None
  by=g.get('by_strike',[]);total=float(g['summary'].get('unsigned_total_gex_1pct_usd') or 0);top=max((float(x.get('unsigned_total_gex_1pct_usd') or 0) for x in by),default=0)
  dexsum=float(d.get('summary',{}).get('call_dex_spot_notional_usd') or 0)+float(d.get('summary',{}).get('put_dex_spot_notional_usd') or 0)
  signed=float(g.get('signed_scenarios',{}).get(a.positioning_scenario,{}).get('net_gex_1pct_usd') or 0)
  features.append({'snapshot_date':day,'spot_close':spot,'unsigned_gex_1pct_usd':total,'unsigned_gex_to_spot2':total/(spot*spot),'scenario_signed_gex_1pct_usd':signed,'scenario_signed_gex_to_spot2':signed/(spot*spot),
    'dex_spot_notional_usd':dexsum,'dex_spot_to_spot2':dexsum/(spot*spot),'zero_gamma':rootspot,'zero_gamma_distance_pct':((rootspot/spot)-1)*100 if rootspot else None,
    'top_strike_gex_share':top/total if total>0 else None,'zero_gamma_status':zg.get('status')})
  if ix%20==0:print(f'[{ix}/{len(days)}] built {day}: {obj['scenario_count']} scenarios')
 # Exact-date forward returns; no forward-fill, no calendar interpolation.
 closes=[x['spot_close'] for x in features]
 for i,r in enumerate(features):
  for h in (1,5):r[f'forward_return_{h}_snapshot']=(closes[i+h]/closes[i]-1) if i+h<len(closes) and closes[i]>0 else None
 research=chronological_research(features)
 # Descriptive regime/event summary from hypothetical signed GEX sign.
 signed=np.asarray([r['scenario_signed_gex_1pct_usd'] for r in features],float)
 regimes={}
 for name,mask in [('positive_signed_gex',signed>0),('negative_signed_gex',signed<0),('near_zero_signed_gex',signed==0)]:
  selected=[features[i] for i in range(len(features)) if mask[i]]; vals=[r['forward_return_1_snapshot'] for r in selected if r['forward_return_1_snapshot'] is not None]
  regimes[name]={'snapshot_count':len(selected),'next_snapshot_return_count':len(vals),'mean_forward_return_1d':float(np.mean(vals)) if vals else None,'median_forward_return_1d':float(np.median(vals)) if vals else None}
 research['event_study_signed_gex_regime']=regimes;research['positioning_scenario']=a.positioning_scenario
 research['features']=features;research['feature_definition']={'unsigned_gex_to_spot2':'unsigned GEX USD for 1% move / Spot^2','scenario_signed_gex_to_spot2':'hypothetical signed GEX / Spot^2','dex_spot_to_spot2':'sum Call+Put delta spot-notional / Spot^2','zero_gamma_distance_pct':'first diagnosed root / Spot - 1; null if no root','top_strike_gex_share':'largest strike unsigned GEX / total unsigned GEX'}
 write(out/'scenarios/manifest.json',{'schema_version':'1.0','snapshot_count':len(built),'scenario_count_per_snapshot':75,'price_shocks_pct':[-5,-2,0,2,5],'iv_shocks_vol_points':[-5,-2,0,2,5],'time_shocks_calendar_days':[0,1,5],'positioning_scenario':a.positioning_scenario,'contract_multiplier':100,'days':[{'date':p.stem,'file':f'days/{p.name}','sha256':sha(p),'size_bytes':p.stat().st_size} for p in built]})
 write(out/'historical_research.json',research)
 write(out/'research_features.json',{'schema_version':'1.0','snapshot_count':len(features),'features':features,'contract_multiplier':100,'source':'EOD JSON; exact-date underlying; no forward fill'})
 # Optional Parquet outputs only when pyarrow is installed; JSON remains canonical public artifact.
 try:
  import pandas as pd
  pd.DataFrame(features).to_parquet(out/'research_features.parquet',index=False)
  flat=[{'snapshot_date':d['snapshot_date'],**{k:v for k,v in s.items() if k not in ('metrics','skipped_counts','units')},**s.get('metrics',{})} for d in (read(p) for p in built) for s in d['scenarios']]
  pd.DataFrame(flat).to_parquet(out/'scenario_results.parquet',index=False)
  parquet='written'
 except ImportError:parquet='not_written_pyarrow_missing'
 # Update global manifest atomically, including all existing output hashes.
 manifest=read(out/'manifest.json');manifest['module_version']='1.0.0-rc1';manifest['contract_multiplier']=100
 manifest.setdefault('stages',{}).update({'P4.8':'BUILT_FROM_EOD_JSON_SCENARIOS','P4.9':'CHRONOLOGICAL_RESEARCH_BUILT','P4.10':'QA_RELEASE_CANDIDATE_PENDING_EXTERNAL_GATES'})
 manifest['scenario_data']={'manifest':'scenarios/manifest.json','snapshot_count':len(built),'scenario_count_per_snapshot':75,'positioning_scenario':a.positioning_scenario,'parquet_status':parquet}
 manifest['historical_research']={'file':'historical_research.json','feature_file':'research_features.json','snapshot_count':len(features),'chronological_split':'60/20/20'}
 # Keep original outputs and append scenario shards; checksums are deterministic.
 outputs=[x for x in manifest.get('outputs',[]) if not x['path'].startswith('scenarios/days/')]
 outputs += [{'path':f'scenarios/days/{p.name}','size_bytes':p.stat().st_size,'sha256':sha(p)} for p in built]
 for name in ('scenarios/manifest.json','historical_research.json','research_features.json'):
  p=out/name;outputs.append({'path':name,'size_bytes':p.stat().st_size,'sha256':sha(p)})
 manifest['outputs']=outputs;manifest['output_file_count']=len(outputs);manifest['research_parquet_status']=parquet
 write(out/'manifest.json',manifest)
 report=f'''# Module 4 P4.8–P4.10 Build Report\n\n- Snapshot count: {len(features)}\n- Scenarios per snapshot: 75 (5 price × 5 IV-point × 3 calendar-time shocks)\n- Position sign assumption: {a.positioning_scenario}\n- Contract multiplier: 100 (fixed)\n- Scenario outputs: `scenarios/days/*.json`; manifest `scenarios/manifest.json`.\n- Historical research: `historical_research.json`, `research_features.json`.\n- Chronological train/validation/test: 60/20/20; no random shuffle; train-only standardization.\n- Optional Parquet: {parquet}.\n- Source: Module 2 daily JSON plus exact-date Module 3 underlying JSON.\n- Canonical raw Parquet reconciliation: NOT PERFORMED (source absent from supplied repository).\n- Browser/GitHub Pages visual test: NOT CERTIFIED by this build.\n- Research outputs are descriptive/conditional, not causal, forecasts, or investment advice.\n'''
 (out/'reports').mkdir(exist_ok=True);(out/'reports/P4_8_P4_10_BUILD_REPORT.md').write_text(report,encoding='utf-8')
 print(report)
if __name__=='__main__':main()
