"""Finalize Module 3 v1.0.1 P0 QA metadata and SSVI support-domain masking."""
from pathlib import Path
import json, hashlib, math, collections
import numpy as np, pandas as pd
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'assets/data/volatility'; DAYS=DATA/'days'
MIN_DTE=7; IV_MIN=3.0; IV_MAX=200.0; MAX_SPREAD=.25
svi_rows=[]; ssvi_rows=[]; counts=collections.Counter(); screening=collections.Counter(); snapshots=[]
for path in sorted(DAYS.glob('*.json')):
    day=json.loads(path.read_text()); date=day['date']; counts['snapshots']+=1
    supports=[]
    for exp in day.get('expirations',[]):
        dte=int(exp.get('dte',0)); bystrike={}
        for side in ('C','P'):
            for p in exp.get('smile',{}).get(side,[]):
                screening['raw_points']+=1
                iv=p.get('iv_pct'); spread=p.get('spread_pct_mid',999)
                if p.get('review_flag',False): screening['excluded_review_flag']+=1; continue
                if iv is None or not isinstance(iv,(int,float)) or not math.isfinite(iv) or not (IV_MIN<=iv<=IV_MAX): screening['excluded_iv_bounds']+=1; continue
                if spread is None or not isinstance(spread,(int,float)) or not math.isfinite(spread) or spread>MAX_SPREAD: screening['excluded_spread']+=1; continue
                if dte<MIN_DTE: screening['excluded_dte_lt_7']+=1; continue
                screening['eligible_quote_rows']+=1
                k=p.get('log_moneyness')
                if k is None or not isinstance(k,(int,float)) or not math.isfinite(k): continue
                bystrike.setdefault(float(p['strike']),[]).append(float(k))
        ks=[float(np.median(v)) for v in bystrike.values()]
        screening['eligible_points']+=len(ks)
        if len(ks)>=7 and min(ks)<=0<=max(ks): supports.append({'dte':dte,'k_min':min(ks),'k_max':max(ks),'n_strikes':len(ks)})
        fit=exp.get('svi',{}); st=fit.get('status')
        if st: 
            counts['raw_svi_expiry_fits']+=1; counts['raw_svi_'+st.lower()]+=1
            if fit.get('arbitrage_grid_status')=='PASS_GRID_DIAGNOSTIC': counts['raw_svi_butterfly_grid_pass']+=1
            elif fit.get('arbitrage_grid_status')=='REVIEW_GRID_DIAGNOSTIC': counts['raw_svi_butterfly_grid_review']+=1
            svi_rows.append({'date':date,'expiration':exp.get('expiration'),'dte':dte,'status':st,'n_points':fit.get('n_points'),'rmse_iv_pp':fit.get('rmse_iv_pp'),'mae_iv_pp':fit.get('mae_iv_pp'),'rmse_total_variance':fit.get('rmse_total_variance'),'min_butterfly_g_grid':fit.get('min_butterfly_g_grid'),'arbitrage_grid_status':fit.get('arbitrage_grid_status'),'reason':fit.get('reason')})
    # Mask SSVI surface outside observed calibration support for each displayed expiry.
    ss=day.get('ssvi',{}); surf=ss.get('surface') or {}; z=surf.get('iv_pct_by_T') or []; dtes=surf.get('dte') or []; kg=surf.get('k') or []
    row_support=[]
    for i,d in enumerate(dtes):
        candidates=sorted(supports,key=lambda x:abs(x['dte']-float(d)))
        support=candidates[0] if candidates and abs(candidates[0]['dte']-float(d))<0.51 else None
        row_support.append(support)
        if i<len(z) and support:
            z[i]=[v if support['k_min']-1e-12<=float(k)<=support['k_max']+1e-12 else None for k,v in zip(kg,z[i])]
        elif i<len(z):
            z[i]=[None for _ in kg]
    surf['iv_pct_by_T']=z; surf['support_by_expiry']=[({'dte':x['dte'],'k_min':x['k_min'],'k_max':x['k_max'],'n_strikes':x['n_strikes'],'status':'OBSERVED_SUPPORT'} if x else {'dte':float(dtes[i]),'status':'NO_OBSERVED_SUPPORT'}) for i,x in enumerate(row_support)]
    ss['surface']=surf
    ss['optimizer_success']=ss.get('status')=='FIT_OK'
    ss['calendar_grid_status']='PASS_GRID_DIAGNOSTIC' if ss.get('calendar_monotone_grid') is True else ('REVIEW_GRID_DIAGNOSTIC' if ss.get('calendar_monotone_grid') is False else 'NOT_CHECKED')
    ss['butterfly_sufficient_condition_status']='PASS_SUFFICIENT_CONDITIONS' if ss.get('ssvi_butterfly_sufficient_conditions_grid') is True else ('REVIEW_SUFFICIENT_CONDITIONS' if ss.get('ssvi_butterfly_sufficient_conditions_grid') is False else 'NOT_CHECKED')
    if ss.get('status'):
        counts['ssvi_snapshots']+=1; counts['ssvi_'+ss['status'].lower()]+=1
        if ss.get('calendar_monotone_grid') is True: counts['ssvi_calendar_pass']+=1
        elif ss.get('calendar_monotone_grid') is False: counts['ssvi_calendar_review']+=1
        if ss.get('ssvi_butterfly_sufficient_conditions_grid') is True: counts['ssvi_butterfly_sufficient_pass']+=1
        elif ss.get('ssvi_butterfly_sufficient_conditions_grid') is False: counts['ssvi_butterfly_sufficient_review']+=1
        ssvi_rows.append({'date':date,'status':ss.get('status'),'usable_expiries':ss.get('usable_expiries'),'rmse_iv_pp':ss.get('rmse_iv_pp'),'calendar_grid_status':ss.get('calendar_grid_status'),'butterfly_sufficient_condition_status':ss.get('butterfly_sufficient_condition_status'),'calendar_monotone_grid':ss.get('calendar_monotone_grid'),'ssvi_butterfly_sufficient_conditions_grid':ss.get('ssvi_butterfly_sufficient_conditions_grid')})
    day['p0_qa']={'version':'1.0.1','iv_plot_policy':'finite positive IV only','calibration_screen':{'min_dte':MIN_DTE,'iv_pct_min':IV_MIN,'iv_pct_max':IV_MAX,'max_spread_pct_mid':MAX_SPREAD,'exclude_review_flag':True},'ssvi_surface_domain':'masked_outside_observed_calibration_support_per_expiry'}
    path.write_text(json.dumps(day,separators=(',',':'),allow_nan=False))
    snapshots.append({'date':date,'file':'days/'+path.name,'size_bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'candidate_count':day.get('candidate_count',0)})
summary={
 'module_version':'1.0.1','raw_svi_expiry_fits':counts['raw_svi_expiry_fits'],'raw_svi_fit_ok':counts['raw_svi_fit_ok'],'raw_svi_fit_failed':counts['raw_svi_fit_failed'],'raw_svi_insufficient':counts['raw_svi_insufficient_points'],'raw_svi_butterfly_grid_pass':counts['raw_svi_butterfly_grid_pass'],'raw_svi_butterfly_grid_review':counts['raw_svi_butterfly_grid_review'],
 'ssvi_snapshots':counts['ssvi_snapshots'],'ssvi_fit_ok':counts['ssvi_fit_ok'],'ssvi_calendar_pass':counts['ssvi_calendar_pass'],'ssvi_calendar_review':counts['ssvi_calendar_review'],'ssvi_butterfly_sufficient_pass':counts['ssvi_butterfly_sufficient_pass'],'ssvi_butterfly_sufficient_review':counts['ssvi_butterfly_sufficient_review'],
 'screening':{'raw_points':screening['raw_points'],'eligible_points':screening['eligible_points'],'eligible_quote_rows':screening['eligible_quote_rows'],'excluded_review_flag':screening['excluded_review_flag'],'excluded_iv_bounds':screening['excluded_iv_bounds'],'excluded_spread':screening['excluded_spread'],'excluded_dte_lt_7':screening['excluded_dte_lt_7']},
 'interpretation':'Optimizer FIT_OK is not an arbitrage-free result. SSVI calendar and butterfly fields are finite-grid / sufficient-condition diagnostics, not a global proof.'}
(DATA/'reports').mkdir(exist_ok=True)
(DATA/'reports/calibration_summary.json').write_text(json.dumps(summary,indent=2))
pd.DataFrame(svi_rows).to_csv(DATA/'reports/svi_fit_diagnostics.csv',index=False)
pd.DataFrame(ssvi_rows).to_csv(DATA/'reports/ssvi_fit_diagnostics.csv',index=False)
manifest=json.loads((DATA/'manifest.json').read_text()); manifest['module_version']='1.0.1'; manifest['calibration_summary']=summary; manifest['generated_at_utc']=pd.Timestamp.now(tz='UTC').isoformat()
manifest['method']['calibration_engine']='Quality-screened Raw SVI per expiry and IV-space SSVI per snapshot; v1.0.1 QA surface domain masking'
manifest['method']['calibration_screen']={'min_dte_calendar_days':MIN_DTE,'iv_pct_min':IV_MIN,'iv_pct_max':IV_MAX,'max_spread_pct_mid':MAX_SPREAD,'exclude_existing_review_flag':True}
manifest['method']['ssvi_surface_domain']='Each expiry row is masked outside its observed calibration log-forward-moneyness range; masked cells are null.'
manifest['days']=snapshots
(DATA/'manifest.json').write_text(json.dumps(manifest,indent=2))
qa={'release':'1.0.1','manifest_snapshot_count':len(snapshots),'verified_shard_count':len(snapshots),'candidate_rows_manifest':manifest['dataset']['candidate_rows'],'candidate_rows_sum_shards':sum(x['candidate_count'] for x in snapshots),'expiration_records':len(svi_rows),'raw_svi_status_counts':{'FIT_OK':counts['raw_svi_fit_ok'],'FIT_FAILED':counts['raw_svi_fit_failed'],'INSUFFICIENT_POINTS':counts['raw_svi_insufficient']},'ssvi_status_counts':{'FIT_OK':counts['ssvi_fit_ok']},'ssvi_calendar_grid_pass_count':counts['ssvi_calendar_pass'],'ssvi_calendar_grid_review_count':counts['ssvi_calendar_review'],'ssvi_butterfly_sufficient_condition_pass_count':counts['ssvi_butterfly_sufficient_pass'],'ssvi_butterfly_sufficient_condition_review_count':counts['ssvi_butterfly_sufficient_review'],'screening':summary['screening'],'limitations':['IV vendor convention remains unverified.','Source Delta convention remains unverified.','Carry uses user-supplied constant approximations, not a historical daily curve.','Raw SVI butterfly checks are finite-grid diagnostics, not proof.','SSVI sufficient conditions and calendar checks are diagnostics; not a global proof.','Surface is masked outside observed calibration support for each expiry.','Static site does not independently reprice market quotes.']}
(DATA/'reports/module3_v1.0.1_release_qa.json').write_text(json.dumps(qa,indent=2))
(DATA/'reports/calibration_summary.md').write_text('# Module 3 v1.0.1 Calibration Summary\n\n```json\n'+json.dumps(summary,indent=2)+'\n```\n')
print(json.dumps({'summary':summary,'release_qa':qa},indent=2))
