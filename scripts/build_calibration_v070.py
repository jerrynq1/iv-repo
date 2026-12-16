from pathlib import Path
import json, math, shutil, sys, hashlib
import numpy as np, pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from qqq_lab.volatility import svi_total_variance, ssvi_total_variance
from scipy.optimize import least_squares
def fit_raw_svi(k, iv_decimal, T):
    k=np.asarray(k,dtype=float); iv=np.asarray(iv_decimal,dtype=float)
    mask=np.isfinite(k)&np.isfinite(iv)&(iv>0); k,iv=k[mask],iv[mask]
    if T<=0 or len(np.unique(k))<7: return {'status':'INSUFFICIENT_POINTS','n_points':int(len(k))}
    wobs=iv**2*float(T); lower=[1e-8,1e-6,-.999,-2.,1e-4]; upper=[max(10.,float(np.nanmax(wobs)*10)),10.,.999,2.,3.]
    x0=[max(float(np.nanmin(wobs))*.5,1e-5),.15,-.25,0.,.20]
    def fun(p): return svi_total_variance(k,*p)-wobs
    def jac(p):
        a,b,rho,m,sigma=p; x=k-m; root=np.sqrt(x*x+sigma*sigma)
        return np.column_stack([np.ones_like(k),rho*x+root,b*x,b*(-rho-x/root),b*sigma/root])
    res=least_squares(fun,x0=np.clip(x0,np.array(lower)+1e-8,np.array(upper)-1e-8),jac=jac,bounds=(lower,upper),loss='soft_l1',f_scale=.01,max_nfev=55,ftol=1e-5,xtol=1e-5,gtol=1e-5)
    a,b,rho,m,sigma=map(float,res.x); grid=np.linspace(min(-1.5,float(k.min())-.25),max(1.5,float(k.max())+.25),301); w=svi_total_variance(grid,a,b,rho,m,sigma); h=1e-4
    wp=(svi_total_variance(grid+h,a,b,rho,m,sigma)-svi_total_variance(grid-h,a,b,rho,m,sigma))/(2*h); wpp=(svi_total_variance(grid+h,a,b,rho,m,sigma)-2*w+svi_total_variance(grid-h,a,b,rho,m,sigma))/h**2
    from qqq_lab.volatility import svi_butterfly_g
    g=svi_butterfly_g(grid,w,wp,wpp); wing=b*(1+abs(rho)); rmse=float(np.sqrt(np.mean((svi_total_variance(k,*res.x)-wobs)**2)))
    return {'status':'FIT_OK' if res.success else 'FIT_FAILED','n_points':int(len(k)),'a':a,'b':b,'rho':rho,'m':m,'sigma':sigma,'rmse_total_variance':rmse,'cost':float(res.cost),'wing_slope_b_1plus_absrho':float(wing),'min_butterfly_g_grid':float(np.nanmin(g)),'positive_total_variance_grid':bool(np.all(w>0)),'butterfly_grid_nonnegative':bool(np.nanmin(g)>=-1e-6),'wing_slope_below_2':bool(wing<2),'arbitrage_grid_status':('NOT_EVALUATED_OPTIMIZER_FAILED' if not res.success else ('PASS_GRID_DIAGNOSTIC' if np.nanmin(g)>=-1e-6 and wing<2 and np.all(w>0) else 'REVIEW_GRID_DIAGNOSTIC')),'optimizer_success':bool(res.success)}

def fit_ssvi_global(slices):
    usable=[]
    for sl in slices:
        k=np.asarray(sl['k'],float); iv=np.asarray(sl['iv_decimal'],float); T=float(sl['T'])
        mask=np.isfinite(k)&np.isfinite(iv)&(iv>0); k,iv=k[mask],iv[mask]
        if T<=0 or len(np.unique(k))<7 or k.min()>0 or k.max()<0: continue
        w=iv**2*T; order=np.argsort(k); theta=float(np.interp(0.,k[order],w[order]))
        if theta>0: usable.append({'k':k,'w':w,'theta':theta,'T':T})
    if len(usable)<3: return {'status':'INSUFFICIENT_EXPIRIES','usable_expiries':len(usable)}
    def residual(p):
        rho,eta,gamma=p
        return np.concatenate([ssvi_total_variance(x['k'],x['theta'],rho,eta,gamma)-x['w'] for x in usable])
    res=least_squares(residual,x0=[-.25,.8,.5],bounds=([-.999,1e-6,0],[.999,10,1]),loss='soft_l1',f_scale=.01,max_nfev=500,ftol=1e-7,xtol=1e-7,gtol=1e-7)
    rho,eta,gamma=map(float,res.x); diags=[]; calendar=True
    for x in usable:
        theta,T=x['theta'],x['T']; phi=eta/(theta**gamma*(1+theta)**(1-gamma))
        diags.append({'T':T,'theta':theta,'phi':phi,'ssvi_cond_theta_phi':bool(theta*phi*(1+abs(rho))<4),'ssvi_cond_theta_phi2':bool(theta*phi**2*(1+abs(rho))<=4)})
    ordered=sorted(usable,key=lambda x:x['T']); grid=np.linspace(-1,1,151); prev=None
    for x in ordered:
        now=ssvi_total_variance(grid,x['theta'],rho,eta,gamma)
        if prev is not None and np.any(now<prev-1e-8): calendar=False
        prev=now
    return {'status':'FIT_OK' if res.success else 'FIT_FAILED','rho':rho,'eta':eta,'gamma':gamma,'usable_expiries':len(usable),'rmse_total_variance':float(np.sqrt(np.mean(residual(res.x)**2))),'ssvi_butterfly_sufficient_conditions_grid':bool(all(x['ssvi_cond_theta_phi'] and x['ssvi_cond_theta_phi2'] for x in diags)),'calendar_monotone_grid':bool(calendar),'expiry_diagnostics':diags,'note':'Numerical diagnostics on observed theta range; not a formal proof outside calibrated domain.'}

DATA=ROOT/'assets/data/volatility'
DAYS=DATA/'days'
CSV=ROOT/'inputs/QQQ_underlying_daily.csv'
RATE=0.0005
DIV=0.0094
DAYS_YEAR=365.0
spot=pd.read_csv(CSV)
spot['date']=pd.to_datetime(spot['date']).dt.strftime('%Y-%m-%d')
spotmap={r['date']:float(r['close']) for _,r in spot.iterrows()}
manifest=json.loads((DATA/'manifest.json').read_text())
all_svi=[]; all_ssvi=[]

for path in sorted(DAYS.glob('*.json')):
    day=json.loads(path.read_text())
    date=day['date']; S=spotmap.get(date)
    if S is None:
        day['calibration']={'status':'SKIPPED_NO_UNDERLYING','reason':'No exact-date QQQ close'}
        path.write_text(json.dumps(day,separators=(',',':'),allow_nan=False))
        continue
    ssvi_slices=[]
    for exp in day.get('expirations',[]):
        expiry=exp['expiration']; dte=int(exp['dte']); T=dte/DAYS_YEAR
        F=S*math.exp((RATE-DIV)*T)
        kvals=[]; ivs=[]; strikes=[]
        for side in ['C','P']:
            for p in exp.get('smile',{}).get(side,[]):
                K=float(p['strike']); iv=float(p['iv_pct'])/100.0
                k=math.log(K/F)
                p['forward']=F; p['log_moneyness']=k
                if math.isfinite(iv) and iv>0 and math.isfinite(k):
                    kvals.append(k); ivs.append(iv); strikes.append(K)
        if kvals:
            df=pd.DataFrame({'k':kvals,'iv':ivs,'strike':strikes}).groupby('strike',as_index=False).agg(k=('k','median'),iv=('iv','median')).sort_values('k')
        else:
            df=pd.DataFrame(columns=['k','iv'])
        fit={'status':'INSUFFICIENT_POINTS','n_points':len(df)}
        if T>0 and len(df)>=7:
            fit=fit_raw_svi(df.k.to_numpy(),df.iv.to_numpy(),T)
            if fit.get('status')=='FIT_OK':
                lo=min(-0.8,float(df.k.min())-0.12); hi=max(0.8,float(df.k.max())+0.12)
                grid=np.linspace(lo,hi,121)
                w=svi_total_variance(grid,fit['a'],fit['b'],fit['rho'],fit['m'],fit['sigma'])
                fitted_iv=np.sqrt(np.maximum(w,0)/T)*100
                obs_w=df.iv.to_numpy()**2*T
                model_w=svi_total_variance(df.k.to_numpy(),fit['a'],fit['b'],fit['rho'],fit['m'],fit['sigma'])
                fitted_obs=np.sqrt(np.maximum(model_w,0)/T)*100
                residual=(fitted_obs-df.iv.to_numpy()*100)
                fit['curve']={'k':grid.tolist(),'iv_pct':fitted_iv.tolist()}
                fit['observations']={'k':df.k.tolist(),'iv_pct':(df.iv*100).tolist(),'fitted_iv_pct':fitted_obs.tolist(),'residual_pp':residual.tolist()}
                fit['rmse_iv_pp']=float(np.sqrt(np.mean(residual**2)))
                fit['mae_iv_pp']=float(np.mean(np.abs(residual)))
                fit['parameters']={'a':fit['a'],'b':fit['b'],'rho':fit['rho'],'m':fit['m'],'sigma':fit['sigma']}
                ssvi_slices.append({'k':df.k.to_numpy(),'iv_decimal':df.iv.to_numpy(),'T':T})
        exp['svi']=fit
        all_svi.append({'date':date,'expiration':expiry,'dte':dte,'status':fit.get('status'),'n_points':fit.get('n_points'), 'rmse_total_variance':fit.get('rmse_total_variance'), 'rmse_iv_pp':fit.get('rmse_iv_pp'), 'mae_iv_pp':fit.get('mae_iv_pp'), 'min_butterfly_g_grid':fit.get('min_butterfly_g_grid'), 'arbitrage_grid_status':fit.get('arbitrage_grid_status')})
    ssvi=fit_ssvi_global(ssvi_slices) if len(ssvi_slices)>=3 else {'status':'INSUFFICIENT_EXPIRIES','usable_expiries':len(ssvi_slices)}
    if ssvi.get('status')=='FIT_OK':
        # Attach theta/T mapping for a true fitted surface; compute ATM total variance consistently.
        for d in ssvi.get('expiry_diagnostics',[]):
            d['iv_atm_pct']=math.sqrt(max(d['theta'],0)/d['T'])*100
        theta_by_T=sorted([(float(x['T']),float(x['theta'])) for x in ssvi.get('expiry_diagnostics',[])])
        kgrid=np.linspace(-0.8,0.8,41)
        tvals=sorted(set(float(x['T']) for x in ssvi.get('expiry_diagnostics',[])))
        z=[]
        for T in tvals:
            theta=float(np.interp(T,[x[0] for x in theta_by_T],[x[1] for x in theta_by_T]))
            w=ssvi_total_variance(kgrid,theta,ssvi['rho'],ssvi['eta'],ssvi['gamma'])
            z.append((np.sqrt(np.maximum(w,0)/T)*100).tolist())
        ssvi['surface']={'k':kgrid.tolist(),'T':tvals,'dte':[round(x*DAYS_YEAR,4) for x in tvals],'iv_pct_by_T':z}
        ssvi['fit_quality']='NUMERICAL_FIT_WITH_GRID_DIAGNOSTICS'
    day['ssvi']=ssvi
    day['calibration']={'status':'CALIBRATED','underlying_close':S,'forward_model':'F=S*exp((r-q)T)','risk_free_rate':RATE,'dividend_yield':DIV,'carry_basis':'USER_SUPPLIED_APPROXIMATION','time_basis':'ACT/365 calendar DTE'}
    day['surface_axis']='log_forward_moneyness'
    for p in day.get('surface_points',[]):
        K=float(p['strike']); T=float(p['dte'])/DAYS_YEAR
        F=S*math.exp((RATE-DIV)*T)
        p['forward']=F; p['log_moneyness']=math.log(K/F)
    path.write_text(json.dumps(day,separators=(',',':'),allow_nan=False))
    all_ssvi.append({'date':date,'status':ssvi.get('status'),'usable_expiries':ssvi.get('usable_expiries'),'rmse_total_variance':ssvi.get('rmse_total_variance'),'calendar_monotone_grid':ssvi.get('calendar_monotone_grid'),'ssvi_butterfly_sufficient_conditions_grid':ssvi.get('ssvi_butterfly_sufficient_conditions_grid')})

# Manifest metadata and file hashes/sizes
manifest['module_version']='0.7.0'
manifest['generated_at_utc']=pd.Timestamp.now(tz='UTC').isoformat()
manifest['method'].update({
 'underlying_available':True,'surface_axis':'log_forward_moneyness','forward_formula':'F = S * exp((r - q) * T)',
 'carry_status':'USER_SUPPLIED_APPROXIMATION','carry_basis':'Constant 2011 research approximation supplied by user; not a date-varying historical curve',
 'risk_free_rate_annual_decimal':RATE,'risk_free_rate_pct':RATE*100,
 'dividend_yield_annual_decimal':DIV,'dividend_yield_pct':DIV*100,
 'rate_dividend_note':'User-supplied 2011 approximations: 3M T-bill r=0.05% (0.0005), QQQ dividend yield q=0.94% (0.0094). Applied as continuously compounded annual decimals to every 2011 snapshot; not a date-varying historical curve.',
 'calibration_enabled':True,'calibration_engine':'Raw SVI per expiry; snapshot-wide SSVI','delta_convention_status':'SOURCE_DELTA_UNVERIFIED'
})
manifest['calibration_summary']={
 'raw_svi_expiry_fits':len(all_svi),'raw_svi_fit_ok':sum(x['status']=='FIT_OK' for x in all_svi),
 'raw_svi_fit_failed':sum(x['status']=='FIT_FAILED' for x in all_svi),
 'raw_svi_insufficient':sum(x['status']=='INSUFFICIENT_POINTS' for x in all_svi),
 'raw_svi_butterfly_grid_pass':sum(x.get('arbitrage_grid_status')=='PASS_GRID_DIAGNOSTIC' for x in all_svi),
 'raw_svi_butterfly_grid_review':sum(x.get('arbitrage_grid_status')=='REVIEW_GRID_DIAGNOSTIC' for x in all_svi),
 'raw_svi_optimizer_failed':sum(x.get('arbitrage_grid_status')=='NOT_EVALUATED_OPTIMIZER_FAILED' for x in all_svi),
 'ssvi_snapshots':len(all_ssvi),'ssvi_fit_ok':sum(x['status']=='FIT_OK' for x in all_ssvi),
 'ssvi_calendar_pass':sum(x['calendar_monotone_grid'] is True for x in all_ssvi),
 'ssvi_butterfly_sufficient_pass':sum(x['ssvi_butterfly_sufficient_conditions_grid'] is True for x in all_ssvi)
}
for d in manifest['days']:
 p=DATA/d['file']; d['size_bytes']=p.stat().st_size; d['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
(DATA/'reports').mkdir(exist_ok=True)
pd.DataFrame(all_svi).to_csv(DATA/'reports'/'svi_fit_diagnostics.csv',index=False)
pd.DataFrame(all_ssvi).to_csv(DATA/'reports'/'ssvi_fit_diagnostics.csv',index=False)
(DATA/'reports'/'calibration_summary.json').write_text(json.dumps(manifest['calibration_summary'],indent=2))
(DATA/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(manifest['calibration_summary'],indent=2))
print('snapshots',len(all_ssvi),'svi rows',len(all_svi))
