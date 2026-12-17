#!/usr/bin/env python3
"""Build Module 4 P4.4-P4.6 outputs from audited Module 2/3 daily JSON shards."""
from __future__ import annotations
import argparse, json, hashlib
from pathlib import Path
from datetime import date
import sys
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from qqq_lab.advanced_exposure import calculate_dex, calculate_advanced_greeks, calculate_zero_gamma_scenarios
from qqq_lab.gex import CONTRACT_MULTIPLIER, SCENARIOS

def read(p): return json.loads(p.read_text(encoding='utf-8'))
def write(p,x):
 p.parent.mkdir(parents=True,exist_ok=True); t=p.with_suffix(p.suffix+'.tmp'); t.write_text(json.dumps(x,separators=(',',':'),allow_nan=False),encoding='utf-8'); t.replace(p)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--root',type=Path,default=ROOT); ap.add_argument('--grid-points',type=int,default=21); ap.add_argument('--scenario',default='CALLS_SHORT_PUTS_LONG'); ap.add_argument('--start-index',type=int,default=1); ap.add_argument('--end-index',type=int,default=0); a=ap.parse_args(); root=a.root.resolve(); out=root/'assets/data/exposure'; chainm=read(root/'assets/data/options_chain/manifest.json'); volm=read(root/'assets/data/volatility/manifest.json'); volmap={x['date']:x for x in volm['days']}; report=[]
 old_hist=read(out/'historical_comparison.json') if (out/'historical_comparison.json').exists() else {'days':[]}
 report_map={x['snapshot_date']:x for x in old_hist.get('days',[])}
 end=a.end_index or len(chainm['days']); selected=chainm['days'][a.start_index-1:end]
 for i,day in enumerate(selected,a.start_index):
  snap=day['date']; chain=read(root/'assets/data/options_chain'/day['file']); gr=read(out/'greeks/days'/f'{snap}.json'); v=read(root/'assets/data/volatility'/volmap[snap]['file']); u=v['underlying']; spot=float(u['close']); rate=float(u.get('risk_free_rate',.0005)); q=float(u.get('dividend_yield',.0094)); snapd=date.fromisoformat(snap)
  gmap={x.get('contract_id'):x for x in gr.get('contracts',[]) if x.get('contract_id')}
  # Contract-level greeks are not duplicated in public daily greeks JSON; reconstruct join from source chain and BSM aggregate builder's calculation inputs.
  from qqq_lab.greeks import bsm_price_and_greeks
  rows=[]; valid_for_model=[]
  for r in chain['records']:
   try:
    exp=date.fromisoformat(r['expiration']); dte=(exp-snapd).days; iv=r.get('iv'); t=dte/365.0
    oi=r.get('open_interest')
    if oi is None or r.get('right') not in ('C','P'): continue
    row={'contract_id':r.get('contract_id'),'expiration':r['expiration'],'strike':float(r['strike']),'right':r['right'],'open_interest':int(oi),'iv_decimal':float(iv) if iv is not None else None,'time_years':t}
    if row['iv_decimal'] is None or row['iv_decimal']<=0 or t<=0: continue
    gg=bsm_price_and_greeks(spot,row['strike'],t,rate,q,row['iv_decimal'],row['right'])
    if str(gg['calculation_status'])!='OK': continue
    row['delta']=float(gg['delta']); rows.append(row); valid_for_model.append(row)
   except (ValueError,TypeError,KeyError): continue
  dex=calculate_dex(rows,spot,CONTRACT_MULTIPLIER)
  adv=calculate_advanced_greeks(rows,spot,rate,q,CONTRACT_MULTIPLIER)
  zg_all=calculate_zero_gamma_scenarios(valid_for_model,spot,rate,q,grid_points=a.grid_points)
  zg=zg_all[a.scenario]
  common={'snapshot_date':snap,'spot_close':spot,'contract_multiplier':100}
  dex_cells={}
  for c in dex['contracts']:
   key=(float(c['strike']),c['expiration']); b=dex_cells.setdefault(key,{'strike':key[0],'expiration':key[1],'call_dex_contracts':0.0,'put_dex_contracts':0.0,'call_dex_spot_notional_usd':0.0,'put_dex_spot_notional_usd':0.0,'contract_count':0}); side='call' if c['right']=='C' else 'put'; b[side+'_dex_contracts']+=c['dex_contracts']; b[side+'_dex_spot_notional_usd']+=c['dex_spot_notional_usd']; b['contract_count']+=1
  dex_public={k:v for k,v in dex.items() if k!='contracts'}; dex_public['by_strike_expiration']=sorted(dex_cells.values(),key=lambda z:(z['expiration'],z['strike']))
  write(out/'dex/days'/f'{snap}.json',{**common,**dex_public,'interpretation_warning':'DEX is Delta-weighted OI exposure. Signed DEX values are hypothetical position-sign scenarios, not observed dealer inventory.'})
  adv_cells={}
  for c in adv['contracts']:
   key=(float(c['strike']),c['expiration']); b=adv_cells.setdefault(key,{'strike':key[0],'expiration':key[1],'contract_count':0,'open_interest':0,'vanna_oi_weighted':0.0,'charm_day_oi_weighted':0.0,'vomma_oi_weighted':0.0}); b['contract_count']+=1; b['open_interest']+=int(c['open_interest']); b['vanna_oi_weighted']+=c['vanna_oi_weighted']; b['charm_day_oi_weighted']+=c['charm_day_oi_weighted']; b['vomma_oi_weighted']+=c['vomma_oi_weighted']
  adv_public={k:v for k,v in adv.items() if k!='contracts'}; adv_public['by_strike_expiration']=sorted(adv_cells.values(),key=lambda z:(z['expiration'],z['strike']))
  write(out/'advanced/days'/f'{snap}.json',{**common,**adv_public,'interpretation_warning':'Vanna, Charm and Vomma are BSM finite-difference model sensitivities, weighted by OI × 100; not observed dealer positions.'})
  write(out/'zero_gamma/days'/f'{snap}.json',{**common,**zg,'scenarios':zg_all})
  report_map[snap]={'snapshot_date':snap,'spot_close':spot,'dex_contracts':dex['summary']['contract_count'],'advanced_contracts':adv['summary']['contract_count'],'zero_gamma_status':zg['status'],'zero_gamma_roots':len(zg.get('roots',[])),'zero_gamma_first_root':(zg.get('roots') or [{}])[0].get('spot'),'zero_gamma_first_root_by_scenario':{k:(v.get('roots') or [{}])[0].get('spot') for k,v in zg_all.items()},'zero_gamma_status_by_scenario':{k:v.get('status') for k,v in zg_all.items()}}
  print(f'[{i}/{len(chainm["days"])}] {snap}: DEX {len(dex["contracts"]):,}; advanced {len(adv["contracts"]):,}; ZG {zg["status"]}')
 # historical compact index supports date comparison without loading every daily shard at once
 report=sorted(report_map.values(),key=lambda x:x['snapshot_date'])
 hist={'snapshot_count':len(report),'days':report,'scenario':a.scenario,'contract_multiplier':100,'source':'Module 2 daily JSON + exact-date Module 3 underlying JSON','authoritative_parquet_available_in_archive':False}
 write(out/'historical_comparison.json',hist)
 manifest=read(out/'manifest.json'); manifest.setdefault('stages',{}).update({'P4.4':'BUILT_FROM_JSON_EXPORTS','P4.5':'BUILT_FROM_JSON_EXPORTS','P4.6':'BUILT_FROM_JSON_EXPORTS','P4.7':'DASHBOARD_INTEGRATED'})
 manifest['module_version']='0.3.0-preview'; manifest['contract_multiplier']=100; manifest['p4_4_7_source']='Module 2 daily JSON + exact-date Module 3 underlying JSON; canonical Parquet reconciliation pending'
 for name in ('dex','advanced','zero_gamma'):
  files=[]
  for p in sorted((out/name/'days').glob('*.json')): files.append({'date':p.stem,'file':f'{name}/days/{p.name}','sha256':sha(p),'size_bytes':p.stat().st_size})
  manifest.setdefault('datasets',{})[name]={'snapshot_count':len(files),'days':files}
 manifest['historical_comparison']={'file':'historical_comparison.json','sha256':sha(out/'historical_comparison.json')}
 write(out/'manifest.json',manifest)
 (out/'reports').mkdir(exist_ok=True)
 (out/'reports/P4_4_P4_7_BUILD_REPORT.md').write_text('# Module 4 P4.4–P4.7 Build Report\n\n- P4.4 Zero Gamma: grid-based signed-scenario GEX recalculation, sign-change roots, bisection brackets, multiple/no-root/near-zero statuses.\n- P4.5 DEX: contract Delta and spot-notional DEX; unsigned side totals plus separately labeled hypothetical signed scenarios.\n- P4.6 Vanna/Charm/Vomma: finite-difference model sensitivities; Charm is calendar-time passage (`-dDelta/dT`); exposures weighted by OI × 100.\n- P4.7 Dashboard: DEX, Gamma Regime/Zero Gamma, advanced Greek, and historical comparison sections.\n- Multiplier: **100 fixed**.\n- Source: Module 2 JSON plus exact-date Module 3 underlying JSON.\n- Limitation: authoritative Parquet is not included; no claim of canonical Parquet reconciliation.\n- Zero Gamma default: `'+a.scenario+'`; supported range 80%–120% of spot; '+str(a.grid_points)+' grid points.\n',encoding='utf-8')
if __name__=='__main__': main()
