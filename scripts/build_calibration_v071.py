"""v0.7.1 calibration remediation: quality-screened, IV-space, arbitrage-penalized fits.
Original market observations are preserved; only calibration subsets are screened.
"""
from pathlib import Path
import json, math, hashlib, sys, os
import numpy as np, pandas as pd
from scipy.optimize import least_squares
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from qqq_lab.volatility import svi_total_variance, ssvi_total_variance, svi_butterfly_g
DATA=ROOT/'assets/data/volatility'; DAYS=DATA/'days'; CSV=ROOT/'inputs/QQQ_underlying_daily.csv'
RATE=.0005; DIV=.0094; YEAR=365.; MIN_DTE=7; IV_MIN=.03; IV_MAX=2.0; MAX_SPREAD=.25
FORCE_RECALIBRATE = os.environ.get('QQQ_FORCE_RECALIBRATE', '0') == '1'

def _g(k,p):
 a,b,rho,m,sigma=p; x=k-m; R=np.sqrt(x*x+sigma*sigma); w=svi_total_variance(k,*p)
 wp=b*(rho+x/R); wpp=b*sigma*sigma/(R**3)
 return svi_butterfly_g(k,w,wp,wpp),w

def fit_svi(k,iv,T):
 k=np.asarray(k,float); iv=np.asarray(iv,float); mask=np.isfinite(k)&np.isfinite(iv)&(iv>0); k,iv=k[mask],iv[mask]
 if T<=0 or len(np.unique(k))<7:return {'status':'INSUFFICIENT_POINTS','n_points':len(k)}
 wobs=iv*iv*T; grid=np.linspace(min(-1.5,k.min()-.25),max(1.5,k.max()+.25),81)
 lo=np.array([1e-8,1e-6,-.999,-2.,1e-4]); hi=np.array([max(10.,float(wobs.max()*10)),10.,.999,2.,3.])
 starts=[]
 base_a=max(float(np.quantile(wobs,.1))*.5,1e-5)
 # Deterministic multi-starts span plausible skew directions and smile widths.
 for rho0,sig0 in [(-.45,.15),(-.25,.25),(0.0,.35),(.25,.25)]:
  starts.append(np.array([base_a,.12,rho0,0.,sig0]))
 best=None; successful=[]
 def fun(p):
  model=svi_total_variance(k,*p); ivfit=np.sqrt(np.maximum(model,1e-12)/T)
  g,wg=_g(grid,p); neg=np.minimum(g,0)
  # Fit in IV percentage points; penalize negative variance and butterfly violations.
  wing=p[1]*(1+abs(p[2])); minvar=p[0]+p[1]*p[4]*math.sqrt(max(1-p[2]**2,0))
  return np.r_[(ivfit-iv)*100, neg*8, np.minimum(wg,0)*100, max(wing-1.999,0)*20, max(-minvar,0)*100]
 for start_index,x0 in enumerate(starts):
  try:
   res=least_squares(fun,np.clip(x0,lo+1e-8,hi-1e-8),bounds=(lo,hi),loss='soft_l1',f_scale=.5,max_nfev=300,ftol=1e-10,xtol=1e-10,gtol=1e-10)
  except Exception: continue
  score=float(np.mean(fun(res.x)**2))
  successful.append((score,start_index,res))
  if best is None or score<best[0]:best=(score,start_index,res)
 if best is None:return {'status':'FIT_FAILED','n_points':len(k),'failure_reason':'all_optimizer_starts_raised','optimizer_attempts':len(starts),'optimizer_successful_starts':0}
 _,best_start,res=best; p=res.x; g,wg=_g(grid,p); model=svi_total_variance(k,*p); fitiv=np.sqrt(np.maximum(model,1e-12)/T); resid=(fitiv-iv)*100
 wing=p[1]*(1+abs(p[2])); minvar=p[0]+p[1]*p[4]*math.sqrt(max(1-p[2]**2,0))
 success=bool(res.success and np.all(np.isfinite(p)))
 gpass=bool(np.min(g)>=-1e-5 and wing<2 and minvar>=-1e-8 and np.all(wg>0))
 # Distinguish numerical convergence from a fit usable for a no-arbitrage surface.
 out={'status':'FIT_OK' if success else 'FIT_FAILED','n_points':len(k),'a':float(p[0]),'b':float(p[1]),'rho':float(p[2]),'m':float(p[3]),'sigma':float(p[4]),'rmse_iv_pp':float(np.sqrt(np.mean(resid**2))),'mae_iv_pp':float(np.mean(abs(resid))),'rmse_total_variance':float(np.sqrt(np.mean((model-wobs)**2))),'min_butterfly_g_grid':float(np.min(g)),'wing_slope':float(wing),'minimum_total_variance_analytic':float(minvar),'butterfly_grid_nonnegative':bool(np.min(g)>=-1e-5),'positive_total_variance_grid':bool(np.all(wg>0)),'wing_slope_below_2':bool(wing<2),'arbitrage_grid_status':'PASS_GRID_DIAGNOSTIC' if gpass else 'REVIEW_GRID_DIAGNOSTIC','optimizer_success':success,'optimizer_message':str(res.message),'optimizer_nfev':int(res.nfev),'optimizer_optimality':float(res.optimality),'optimizer_attempts':len(starts),'optimizer_successful_starts':len(successful),'optimizer_best_start':int(best_start)}
 lo_curve=min(-.8,float(k.min())-.12); hi_curve=max(.8,float(k.max())+.12); kg=np.linspace(lo_curve,hi_curve,121); wg=svi_total_variance(kg,*p)
 out['curve']={'k':kg.tolist(),'iv_pct':(np.sqrt(np.maximum(wg,0)/T)*100).tolist()}
 out['observations']={'k':k.tolist(),'iv_pct':(iv*100).tolist(),'fitted_iv_pct':(fitiv*100).tolist(),'residual_pp':resid.tolist()}
 out['parameters']={'a':float(p[0]),'b':float(p[1]),'rho':float(p[2]),'m':float(p[3]),'sigma':float(p[4])}
 return out

def fit_ssvi(slices):
 usable=[]
 for sl in slices:
  k=np.asarray(sl['k'],float); iv=np.asarray(sl['iv'],float); T=float(sl['T']); m=np.isfinite(k)&np.isfinite(iv)&(iv>0); k,iv=k[m],iv[m]
  if T<=0 or len(np.unique(k))<7 or k.min()>0 or k.max()<0:continue
  order=np.argsort(k); theta=float(np.interp(0,k[order],(iv[order]**2)*T))
  if theta>0:usable.append({'k':k,'iv':iv,'T':T,'theta':theta})
 if len(usable)<3:return {'status':'INSUFFICIENT_EXPIRIES','usable_expiries':len(usable)}
 def residual(p,penalty=True):
  rho,eta,gamma=p; out=[]
  for x in usable:
   model=ssvi_total_variance(x['k'],x['theta'],rho,eta,gamma); ivfit=np.sqrt(np.maximum(model,1e-12)/x['T'])
   out.extend(((ivfit-x['iv'])*100).tolist())
   phi=eta/(x['theta']**gamma*(1+x['theta'])**(1-gamma)); c1=x['theta']*phi*(1+abs(rho)); c2=x['theta']*phi*phi*(1+abs(rho))
   if penalty: out.extend([max(c1-3.999,0)*20,max(c2-3.999,0)*20])
  return np.asarray(out)
 starts=[[-.25,.05,.5]]; best=None
 for x0 in starts:
  try:r=least_squares(residual,x0,bounds=([-.95,1e-6,.01],[.95,10,.99]),loss='soft_l1',f_scale=.5,max_nfev=300,ftol=1e-10,xtol=1e-10,gtol=1e-10)
  except Exception:continue
  sc=float(np.mean(residual(r.x)**2))
  if best is None or sc<best[0]:best=(sc,r)
 if best is None:return {'status':'FIT_FAILED','usable_expiries':len(usable)}
 _,res=best; rho,eta,gamma=map(float,res.x); diags=[]; allcal=True
 ordered=sorted(usable,key=lambda x:x['T']); grid=np.linspace(-1,1,301); prev=None
 for x in ordered:
  theta,T=x['theta'],x['T']; phi=eta/(theta**gamma*(1+theta)**(1-gamma)); c1=theta*phi*(1+abs(rho)); c2=theta*phi**2*(1+abs(rho)); now=ssvi_total_variance(grid,theta,rho,eta,gamma)
  if prev is not None and np.any(now<prev-1e-8):allcal=False
  prev=now; diags.append({'T':T,'theta':theta,'phi':phi,'ssvi_cond_theta_phi':bool(c1<4),'ssvi_cond_theta_phi2':bool(c2<=4),'condition_1_value':float(c1),'condition_2_value':float(c2),'iv_atm_pct':math.sqrt(theta/T)*100})
 cond=all(x['ssvi_cond_theta_phi'] and x['ssvi_cond_theta_phi2'] for x in diags)
 tvals=[x['T'] for x in ordered]; kg=np.linspace(-.8,.8,61); z=[]
 for T in tvals:
  theta=float(np.interp(T,tvals,[x['theta'] for x in ordered])); z.append((np.sqrt(np.maximum(ssvi_total_variance(kg,theta,rho,eta,gamma),0)/T)*100).tolist())
 return {'status':'FIT_OK' if res.success else 'FIT_FAILED','rho':rho,'eta':eta,'gamma':gamma,'usable_expiries':len(usable),'rmse_iv_pp':float(np.sqrt(np.mean(np.concatenate([((np.sqrt(np.maximum(ssvi_total_variance(x['k'],x['theta'],rho,eta,gamma),1e-12)/x['T'])*100-x['iv']*100)**2) for x in usable])))),'ssvi_butterfly_sufficient_conditions_grid':bool(cond),'calendar_monotone_grid':bool(allcal),'expiry_diagnostics':diags,'surface':{'k':kg.tolist(),'T':tvals,'dte':[x*YEAR for x in tvals],'iv_pct_by_T':z},'note':'IV-space fit with sufficient-condition penalties; numerical grid diagnostics are not a formal global proof.'}

spot=pd.read_csv(CSV); spot['date']=pd.to_datetime(spot['date']).dt.strftime('%Y-%m-%d'); spotmap={r['date']:float(r['close']) for _,r in spot.iterrows()}
manifest=json.loads((DATA/'manifest.json').read_text()); all_svi=[]; all_ssvi=[]; filter_totals={'raw_points':0,'eligible_points':0,'excluded_review_flag':0,'excluded_iv_bounds':0,'excluded_spread':0,'excluded_dte_lt_7':0}
for path in sorted(DAYS.glob('*.json')):
 day=json.loads(path.read_text()); date=day['date'];
 S=spotmap.get(date)
 if S is None: day['calibration']={'status':'SKIPPED_NO_UNDERLYING'}; path.write_text(json.dumps(day,separators=(',',':'),allow_nan=False)); continue
 # Resume-safe: retain snapshots already rebuilt by this exact v0.7.1 screen.
 # Recount raw/exclusion totals from preserved market observations, then reuse their fits.
 already_screened = day.get('calibration', {}).get('calibration_screen') == {'min_dte': MIN_DTE, 'iv_decimal_min': IV_MIN, 'iv_decimal_max': IV_MAX, 'max_spread_pct_mid': MAX_SPREAD, 'exclude_review_flag': True}
 if already_screened and not FORCE_RECALIBRATE:
  for exp in day.get('expirations', []):
   eligible_by_strike = set()
   for side in ['C', 'P']:
    for point in exp.get('smile', {}).get(side, []):
     filter_totals['raw_points'] += 1
     iv0 = point.get('iv_pct'); spread0 = point.get('spread_pct_mid', 999)
     if point.get('review_flag', False): filter_totals['excluded_review_flag'] += 1
     elif iv0 is None or not math.isfinite(float(iv0)) or not (IV_MIN*100 <= float(iv0) <= IV_MAX*100): filter_totals['excluded_iv_bounds'] += 1
     elif not math.isfinite(float(spread0)) or float(spread0) > MAX_SPREAD: filter_totals['excluded_spread'] += 1
     elif int(exp.get('dte', 0)) < MIN_DTE: filter_totals['excluded_dte_lt_7'] += 1
     else: eligible_by_strike.add(float(point['strike']))
   filter_totals['eligible_points'] += len(eligible_by_strike)
   fit0 = exp.get('svi', {})
   all_svi.append({'date':date,'expiration':exp['expiration'],'dte':exp['dte'],'status':fit0.get('status'),'n_points':fit0.get('n_points',0),'rmse_iv_pp':fit0.get('rmse_iv_pp'),'mae_iv_pp':fit0.get('mae_iv_pp'),'min_butterfly_g_grid':fit0.get('min_butterfly_g_grid'),'arbitrage_grid_status':fit0.get('arbitrage_grid_status'),'reason':fit0.get('reason')})
  ss0 = day.get('ssvi', {})
  all_ssvi.append({'date':date,'status':ss0.get('status'),'usable_expiries':ss0.get('usable_expiries'),'rmse_iv_pp':ss0.get('rmse_iv_pp'),'calendar_monotone_grid':ss0.get('calendar_monotone_grid'),'ssvi_butterfly_sufficient_conditions_grid':ss0.get('ssvi_butterfly_sufficient_conditions_grid')})
  continue
 sslices=[]
 for exp in day.get('expirations',[]):
  expiry=exp['expiration']; dte=int(exp['dte']); T=dte/YEAR; F=S*math.exp((RATE-DIV)*T); bystrike={}; arr=[]
  for side in ['C','P']:
   for p in exp.get('smile',{}).get(side,[]):
    p['forward']=F; p['log_moneyness']=math.log(float(p['strike'])/F)
    filter_totals['raw_points']+=1; iv=float(p['iv_pct'])/100; spread=float(p.get('spread_pct_mid',999)); review=bool(p.get('review_flag',False))
    if review:filter_totals['excluded_review_flag']+=1; continue
    if not (IV_MIN<=iv<=IV_MAX):filter_totals['excluded_iv_bounds']+=1; continue
    if not math.isfinite(spread) or spread>MAX_SPREAD:filter_totals['excluded_spread']+=1; continue
    if dte<MIN_DTE:filter_totals['excluded_dte_lt_7']+=1; continue
    bystrike.setdefault(float(p['strike']),[]).append((math.log(float(p['strike'])/F),iv))
  # Aggregate calls/puts at identical strike without duplicating strike observations.
  for K,vals in sorted(bystrike.items()): arr.append((float(np.median([v[0] for v in vals])),float(np.median([v[1] for v in vals]))))
  kval=np.array([x[0] for x in arr]); ivval=np.array([x[1] for x in arr]); filter_totals['eligible_points']+=len(arr)
  fit=fit_svi(kval,ivval,T) if len(arr)>=7 else {'status':'INSUFFICIENT_POINTS','n_points':len(arr),'reason':'fewer_than_7_quality_screened_strikes'}
  exp['svi']=fit
  all_svi.append({'date':date,'expiration':expiry,'dte':dte,'status':fit.get('status'),'n_points':fit.get('n_points',0),'rmse_iv_pp':fit.get('rmse_iv_pp'),'mae_iv_pp':fit.get('mae_iv_pp'),'min_butterfly_g_grid':fit.get('min_butterfly_g_grid'),'arbitrage_grid_status':fit.get('arbitrage_grid_status'),'reason':fit.get('reason')})
  if len(arr)>=7:sslices.append({'k':kval,'iv':ivval,'T':T})
 ssvi=fit_ssvi(sslices); day['ssvi']=ssvi; day['calibration']={'status':'CALIBRATED','underlying_close':S,'forward_model':'F=S*exp((r-q)T)','risk_free_rate':RATE,'dividend_yield':DIV,'carry_basis':'USER_SUPPLIED_APPROXIMATION','time_basis':'ACT/365 calendar DTE','calibration_screen':{'min_dte':MIN_DTE,'iv_decimal_min':IV_MIN,'iv_decimal_max':IV_MAX,'max_spread_pct_mid':MAX_SPREAD,'exclude_review_flag':True}}
 day['surface_axis']='log_forward_moneyness'
 for p in day.get('surface_points',[]):
  K=float(p['strike']); t=float(p['dte'])/YEAR; ff=S*math.exp((RATE-DIV)*t); p['forward']=ff; p['log_moneyness']=math.log(K/ff)
 path.write_text(json.dumps(day,separators=(',',':'),allow_nan=False)); all_ssvi.append({'date':date,'status':ssvi.get('status'),'usable_expiries':ssvi.get('usable_expiries'),'rmse_iv_pp':ssvi.get('rmse_iv_pp'),'calendar_monotone_grid':ssvi.get('calendar_monotone_grid'),'ssvi_butterfly_sufficient_conditions_grid':ssvi.get('ssvi_butterfly_sufficient_conditions_grid')})
# Update manifest, checksums and QA summaries.
manifest['module_version']='0.7.1'; manifest['generated_at_utc']=pd.Timestamp.now(tz='UTC').isoformat(); manifest['method'].update({'calibration_engine':'Quality-screened Raw SVI per expiry; IV-space penalized SSVI per snapshot','calibration_screen':{'min_dte_calendar_days':MIN_DTE,'iv_decimal_min':IV_MIN,'iv_decimal_max':IV_MAX,'max_spread_pct_mid':MAX_SPREAD,'exclude_existing_review_flag':True},'calibration_note':'Original market observations are preserved. Screen applies only to calibration subsets; exclusions are counted in reports.'})
manifest['calibration_summary']={'raw_svi_expiry_fits':len(all_svi),'raw_svi_fit_ok':sum(x['status']=='FIT_OK' for x in all_svi),'raw_svi_fit_failed':sum(x['status']=='FIT_FAILED' for x in all_svi),'raw_svi_insufficient':sum(x['status']=='INSUFFICIENT_POINTS' for x in all_svi),'raw_svi_butterfly_grid_pass':sum(x.get('arbitrage_grid_status')=='PASS_GRID_DIAGNOSTIC' for x in all_svi),'raw_svi_butterfly_grid_review':sum(x.get('arbitrage_grid_status')=='REVIEW_GRID_DIAGNOSTIC' for x in all_svi),'ssvi_snapshots':len(all_ssvi),'ssvi_fit_ok':sum(x['status']=='FIT_OK' for x in all_ssvi),'ssvi_calendar_pass':sum(x.get('calendar_monotone_grid') is True for x in all_ssvi),'ssvi_butterfly_sufficient_pass':sum(x.get('ssvi_butterfly_sufficient_conditions_grid') is True for x in all_ssvi),'screening':filter_totals}
for d in manifest['days']:
 p=DATA/d['file']; d['size_bytes']=p.stat().st_size; d['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
(DATA/'reports').mkdir(exist_ok=True); pd.DataFrame(all_svi).to_csv(DATA/'reports'/'svi_fit_diagnostics.csv',index=False); pd.DataFrame(all_ssvi).to_csv(DATA/'reports'/'ssvi_fit_diagnostics.csv',index=False); (DATA/'reports'/'calibration_summary.json').write_text(json.dumps(manifest['calibration_summary'],indent=2)); (DATA/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(manifest['calibration_summary'],indent=2))
