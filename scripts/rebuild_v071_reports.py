from pathlib import Path
import json,hashlib
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'assets/data/volatility'; DAYS=DATA/'days'
svi=[]; ssvi=[]; screened={'snapshots_with_screen':0,'raw_expiries':0,'fit_ok':0,'fit_failed':0,'insufficient':0,'butterfly_pass':0,'butterfly_review':0,'ssvi_ok':0,'ssvi_calendar_pass':0,'ssvi_butterfly_pass':0,'eligible_strikes_total':0}
for p in sorted(DAYS.glob('*.json')):
 d=json.loads(p.read_text()); ss=d.get('ssvi',{}); cal=d.get('calibration',{})
 if cal.get('calibration_screen'):
  screened['snapshots_with_screen']+=1
 if ss.get('status'):
  ssvi.append({'date':d['date'],'status':ss.get('status'),'usable_expiries':ss.get('usable_expiries'),'rmse_iv_pp':ss.get('rmse_iv_pp'),'rmse_total_variance':ss.get('rmse_total_variance'),'calendar_monotone_grid':ss.get('calendar_monotone_grid'),'ssvi_butterfly_sufficient_conditions_grid':ss.get('ssvi_butterfly_sufficient_conditions_grid')})
  screened['ssvi_ok']+=ss.get('status')=='FIT_OK'; screened['ssvi_calendar_pass']+=ss.get('calendar_monotone_grid') is True; screened['ssvi_butterfly_pass']+=ss.get('ssvi_butterfly_sufficient_conditions_grid') is True
 for e in d.get('expirations',[]):
  f=e.get('svi',{}); status=f.get('status')
  if status:
   row={'date':d['date'],'expiration':e.get('expiration'),'dte':e.get('dte'),'status':status,'n_points':f.get('n_points'),'rmse_total_variance':f.get('rmse_total_variance'),'rmse_iv_pp':f.get('rmse_iv_pp'),'mae_iv_pp':f.get('mae_iv_pp'),'min_butterfly_g_grid':f.get('min_butterfly_g_grid'),'arbitrage_grid_status':f.get('arbitrage_grid_status'),'reason':f.get('reason')}
   svi.append(row); screened['raw_expiries']+=1; screened['fit_ok']+=status=='FIT_OK'; screened['fit_failed']+=status=='FIT_FAILED'; screened['insufficient']+=status=='INSUFFICIENT_POINTS'; screened['butterfly_pass']+=f.get('arbitrage_grid_status')=='PASS_GRID_DIAGNOSTIC'; screened['butterfly_review']+=f.get('arbitrage_grid_status')=='REVIEW_GRID_DIAGNOSTIC'
  screened['eligible_strikes_total']+=int(f.get('n_points',0) or 0)
DATA.joinpath('reports').mkdir(exist_ok=True)
pd.DataFrame(svi).to_csv(DATA/'reports/svi_fit_diagnostics.csv',index=False); pd.DataFrame(ssvi).to_csv(DATA/'reports/ssvi_fit_diagnostics.csv',index=False)
summary={'raw_svi_expiry_fits':screened['raw_expiries'],'raw_svi_fit_ok':screened['fit_ok'],'raw_svi_fit_failed':screened['fit_failed'],'raw_svi_insufficient':screened['insufficient'],'raw_svi_butterfly_grid_pass':screened['butterfly_pass'],'raw_svi_butterfly_grid_review':screened['butterfly_review'],'ssvi_snapshots':len(ssvi),'ssvi_fit_ok':screened['ssvi_ok'],'ssvi_calendar_pass':screened['ssvi_calendar_pass'],'ssvi_butterfly_sufficient_pass':screened['ssvi_butterfly_pass'],'snapshots_with_calibration_screen':screened['snapshots_with_screen'],'total_fit_input_points':screened['eligible_strikes_total']}
(DATA/'reports/calibration_summary.json').write_text(json.dumps(summary,indent=2))
manifest=json.loads((DATA/'manifest.json').read_text()); manifest['calibration_summary']=summary
for x in manifest['days']:
 fp=DATA/x['file']; x['size_bytes']=fp.stat().st_size; x['sha256']=hashlib.sha256(fp.read_bytes()).hexdigest()
(DATA/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(summary,indent=2)); print('svi rows',len(svi),'ssvi rows',len(ssvi))
print('fit rmse quantiles',pd.DataFrame(svi).query("status=='FIT_OK'").rmse_iv_pp.quantile([0,.25,.5,.75,.9,.95,1]).to_dict())
