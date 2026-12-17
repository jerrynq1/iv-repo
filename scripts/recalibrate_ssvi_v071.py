from pathlib import Path
import json,math
import numpy as np,pandas as pd
from scipy.optimize import least_squares
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'assets/data/volatility'; DAYS=DATA/'days'
def ssvi(k,theta,rho,eta,gamma):
 phi=eta/(theta**gamma*(1+theta)**(1-gamma)); return .5*theta*(1+rho*phi*k+np.sqrt((phi*k+rho)**2+1-rho*rho))
def pava(y):
 # Equal-weight pool-adjacent-violators increasing regression.
 blocks=[]
 for i,v in enumerate(y):
  blocks.append([i,i,float(v),1])
  while len(blocks)>1 and blocks[-2][2]>blocks[-1][2]:
   b=blocks.pop(); a=blocks.pop(); n=a[3]+b[3]; blocks.append([a[0],b[1],(a[2]*a[3]+b[2]*b[3])/n,n])
 out=np.empty(len(y))
 for a,b,v,n in blocks:out[a:b+1]=v
 return out
def fit(slices):
 if len(slices)<3:return {'status':'INSUFFICIENT_EXPIRIES','usable_expiries':len(slices)}
 slices=sorted(slices,key=lambda x:x['T']); raw=np.array([x['theta'] for x in slices]); adj=pava(raw)
 for x,t in zip(slices,adj):x['theta_adj']=float(t)
 def eta_max(rho,gamma):
  lim=[]
  for x in slices:
   th=x['theta_adj']; ar=1+abs(rho)
   lim.append(4*th**(gamma-1)*(1+th)**(1-gamma)/ar)
   lim.append(2*th**(gamma-.5)*(1+th)**(1-gamma)/math.sqrt(ar))
  return min(lim)*.999
 def unpack(p):
  rho,gamma,u=p; em=eta_max(rho,gamma); sig=1/(1+math.exp(-float(np.clip(u,-30,30)))); return rho,em*sig,gamma
 def resid(p):
  rho,eta,gamma=unpack(p); out=[]
  for x in slices:
   model=ssvi(x['k'],x['theta_adj'],rho,eta,gamma); ivfit=np.sqrt(np.maximum(model,1e-12)/x['T']); r=(ivfit-x['iv'])*100
   # Robustify observations explicitly while keeping the arbitrage parameterization hard-constrained.
   f=.75; out.extend((np.sign(r)*np.sqrt(2*f*f*(np.sqrt(1+(r/f)**2)-1))).tolist())
  return np.asarray(out)
 best=None; successful=[]; starts=[[-.3,.5,-1.5],[0,.5,-1.5],[.3,.7,-2.5]]
 for start_index,x0 in enumerate(starts):
  try:r=least_squares(resid,x0,bounds=([-.95,.01,-12],[.95,.99,12]),max_nfev=4000,ftol=1e-11,xtol=1e-11,gtol=1e-11)
  except Exception:continue
  sc=float(np.mean(resid(r.x)**2)); successful.append((sc,start_index,r))
  if best is None or sc<best[0]:best=(sc,start_index,r)
 if best is None:return {'status':'FIT_FAILED','usable_expiries':len(slices),'optimizer_attempts':len(starts),'optimizer_successful_starts':0}
 _,best_start,r=best; rho,eta,gamma=unpack(r.x); diags=[]; grid=np.linspace(-1,1,301); prev=None; cal=True
 for x in slices:
  th=x['theta_adj']; T=x['T']; phi=eta/(th**gamma*(1+th)**(1-gamma)); c1=th*phi*(1+abs(rho)); c2=th*phi**2*(1+abs(rho)); z=ssvi(grid,th,rho,eta,gamma)
  if prev is not None and np.any(z<prev-1e-8):cal=False
  prev=z
  diags.append({'T':T,'theta_raw':x['theta'],'theta':th,'theta_isotonic_adjustment':th-x['theta'],'phi':phi,'ssvi_cond_theta_phi':bool(c1<4),'ssvi_cond_theta_phi2':bool(c2<=4),'condition_1_value':c1,'condition_2_value':c2,'iv_atm_pct':math.sqrt(th/T)*100})
 kg=np.linspace(-.8,.8,61); ts=[x['T'] for x in slices]; zgrid=[]
 for x in slices:zgrid.append((np.sqrt(np.maximum(ssvi(kg,x['theta_adj'],rho,eta,gamma),0)/x['T'])*100).tolist())
 raw_res=[]
 for x in slices:raw_res.extend(((np.sqrt(np.maximum(ssvi(x['k'],x['theta_adj'],rho,eta,gamma),1e-12)/x['T'])*100-x['iv']*100).tolist()))
 return {'status':'FIT_OK' if r.success else 'FIT_FAILED','rho':rho,'eta':eta,'gamma':gamma,'usable_expiries':len(slices),'optimizer_success':bool(r.success),'optimizer_message':str(r.message),'optimizer_nfev':int(r.nfev),'optimizer_optimality':float(r.optimality),'optimizer_attempts':len(starts),'optimizer_successful_starts':len(successful),'optimizer_best_start':int(best_start),'rmse_iv_pp':float(np.sqrt(np.mean(np.square(raw_res)))),'ssvi_butterfly_sufficient_conditions_grid':bool(all(d['ssvi_cond_theta_phi'] and d['ssvi_cond_theta_phi2'] for d in diags)),'calendar_monotone_grid':bool(cal),'expiry_diagnostics':diags,'surface':{'k':kg.tolist(),'T':ts,'dte':[x*365 for x in ts],'iv_pct_by_T':zgrid},'theta_term_structure_method':'Equal-weight isotonic regression on observed ATM total variance to enforce non-decreasing theta(T).','note':'Eta is parameterized below the SSVI sufficient-condition upper bound for every fitted expiry. Calendar monotonicity is checked on a numerical k-grid; not a formal global proof.'}
rows=[]
for p in sorted(DAYS.glob('*.json')):
 d=json.loads(p.read_text()); slices=[]
 for e in d.get('expirations',[]):
  f=e.get('svi',{}); o=f.get('observations',{}); T=int(e['dte'])/365
  if T>0 and len(o.get('k',[]))>=7:
   k=np.asarray(o['k'],float); iv=np.asarray(o['iv_pct'],float)/100; theta=float(np.interp(0,np.sort(k),np.asarray(iv)[np.argsort(k)]**2*T))
   if theta>0:slices.append({'k':k,'iv':iv,'T':T,'theta':theta})
 ss=fit(slices); d['ssvi']=ss; p.write_text(json.dumps(d,separators=(',',':'),allow_nan=False))
 rows.append({'date':d['date'],'status':ss.get('status'),'usable_expiries':ss.get('usable_expiries'),'rmse_iv_pp':ss.get('rmse_iv_pp'),'calendar_monotone_grid':ss.get('calendar_monotone_grid'),'ssvi_butterfly_sufficient_conditions_grid':ss.get('ssvi_butterfly_sufficient_conditions_grid')})
pd.DataFrame(rows).to_csv(DATA/'reports/ssvi_fit_diagnostics.csv',index=False)
print(pd.DataFrame(rows).to_string(index=False));print(pd.DataFrame(rows).status.value_counts().to_dict(),pd.DataFrame(rows).calendar_monotone_grid.value_counts(dropna=False).to_dict(),pd.DataFrame(rows).ssvi_butterfly_sufficient_conditions_grid.value_counts(dropna=False).to_dict())
