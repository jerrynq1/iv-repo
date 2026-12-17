"""P4.4-P4.6 exposure analytics. Signed outputs are explicit hypothetical scenarios."""
from __future__ import annotations
import math
import numpy as np
from .greeks import bsm_price_and_greeks
from .gex import CONTRACT_MULTIPLIER, SCENARIOS


def _valid_contracts(rows):
    out=[]
    for r in rows:
        try:
            right=str(r['right']).upper(); k=float(r['strike']); iv=float(r['iv_decimal']); t=float(r['time_years']); oi=float(r['open_interest'])
            if right not in ('C','P') or not all(map(math.isfinite,(k,iv,t,oi))) or k<=0 or iv<=0 or t<=0 or oi<0: continue
            out.append({**r,'right':right,'strike':k,'iv_decimal':iv,'time_years':t,'open_interest':oi})
        except (KeyError,TypeError,ValueError):
            continue
    return out


def calculate_dex(rows, spot, multiplier=CONTRACT_MULTIPLIER):
    if int(multiplier) != CONTRACT_MULTIPLIER:
        raise ValueError('Module 4 contract multiplier is fixed at 100.')
    contracts=[]; by_strike={}; by_expiry={}; scenarios={k:0.0 for k in SCENARIOS}
    call=put=0.0
    for r in rows:
        delta=r.get('delta')
        if delta is None or not math.isfinite(float(delta)): continue
        delta=float(delta); oi=int(r['open_interest']); side='call' if r['right']=='C' else 'put'
        dex_contracts=delta*oi*100; dex_spot=dex_contracts*float(spot)
        item={'contract_id':r.get('contract_id'),'expiration':r.get('expiration'),'strike':r['strike'],'right':r['right'],'delta':delta,'open_interest':oi,'contract_multiplier':100,'dex_contracts':dex_contracts,'dex_spot_notional_usd':dex_spot}
        contracts.append(item); call += dex_spot if side=='call' else 0; put += dex_spot if side=='put' else 0
        for target,key in ((by_strike,r['strike']),(by_expiry,str(r['expiration']))):
            b=target.setdefault(key,{'call_dex_contracts':0.0,'put_dex_contracts':0.0,'call_dex_spot_usd':0.0,'put_dex_spot_usd':0.0,'contract_count':0})
            b[f'{side}_dex_contracts']+=dex_contracts; b[f'{side}_dex_spot_usd']+=dex_spot; b['contract_count']+=1
        for name,sgn in SCENARIOS.items(): scenarios[name]+=sgn[r['right']]*dex_spot
    def rows_out(d,key): return [{key:k,**v} for k,v in sorted(d.items(),key=lambda z:float(z[0]) if key=='strike' else str(z[0]))]
    return {'summary':{'call_dex_spot_notional_usd':call,'put_dex_spot_notional_usd':put,'unsigned_side_gross_abs_usd':sum(abs(x['dex_spot_notional_usd']) for x in contracts),'contract_count':len(contracts)},
            'by_strike':rows_out(by_strike,'strike'),'by_expiration':rows_out(by_expiry,'expiration'),'contracts':contracts,
            'signed_scenarios':{k:{'assumption':SCENARIOS[k]['description'],'net_dex_spot_notional_usd':v} for k,v in scenarios.items()},
            'methodology':{'contract_delta':'Delta * OI * 100','spot_notional':'Delta * OI * 100 * Spot','contract_multiplier':100,'signed_values_are_hypothetical_scenarios':True}}


def _bsm_one(spot, row, rate, dividend, iv, t, right):
    x=bsm_price_and_greeks(spot,float(row['strike']),t,float(rate),float(dividend),iv,right)
    return {k:float(v) for k,v in x.items() if k!='calculation_status' and np.ndim(v)==0 and math.isfinite(float(v))}


def calculate_advanced_greeks(rows, spot, rate, dividend, multiplier=CONTRACT_MULTIPLIER):
    if int(multiplier)!=100: raise ValueError('Contract multiplier must remain 100.')
    if not rows:
        return {'summary':{'contract_count':0,'skipped_count':0,'vanna_oi_weighted_sum':0.0,'charm_day_oi_weighted_sum':0.0,'vomma_oi_weighted_sum':0.0},'by_strike':[],'by_expiration':[],'contracts':[],'methodology':{'contract_multiplier':100}}
    strikes=np.asarray([r['strike'] for r in rows],float); ivs=np.asarray([r['iv_decimal'] for r in rows],float); ts=np.asarray([r['time_years'] for r in rows],float); rights=np.asarray([r['right'] for r in rows]); ois=np.asarray([int(r['open_interest']) for r in rows],float)
    hs=np.maximum(1e-4,ivs*1e-3); hs=np.minimum(hs,ivs*.49); ht=np.minimum(1/365,ts*.25)
    base=bsm_price_and_greeks(float(spot),strikes,ts,float(rate),float(dividend),ivs,rights)
    upv=bsm_price_and_greeks(float(spot),strikes,ts,float(rate),float(dividend),ivs+hs,rights)
    dnv=bsm_price_and_greeks(float(spot),strikes,ts,float(rate),float(dividend),ivs-hs,rights)
    upt=bsm_price_and_greeks(float(spot),strikes,ts+ht,float(rate),float(dividend),ivs,rights)
    dnt=bsm_price_and_greeks(float(spot),strikes,ts-ht,float(rate),float(dividend),ivs,rights)
    valid=(base['calculation_status']=='OK')&(upv['calculation_status']=='OK')&(dnv['calculation_status']=='OK')&(upt['calculation_status']=='OK')&(dnt['calculation_status']=='OK')
    vanna=(upv['delta']-dnv['delta'])/(2*hs); vomma=(upv['vega_per_1_00_vol']-dnv['vega_per_1_00_vol'])/(2*hs); charm=-(upt['delta']-dnt['delta'])/(2*ht)/365
    contracts=[]; by_strike={}; by_expiry={}
    for i,r in enumerate(rows):
        if not valid[i]: continue
        vals={'vanna_per_1_vol':float(vanna[i]),'charm_per_calendar_year':float(charm[i]*365),'charm_per_calendar_day':float(charm[i]),'vomma_per_1_vol':float(vomma[i])}; oi=int(ois[i])
        item={'contract_id':r.get('contract_id'),'expiration':r.get('expiration'),'strike':float(strikes[i]),'right':r['right'],'iv_decimal':float(ivs[i]),'time_years':float(ts[i]),'open_interest':oi,'contract_multiplier':100,**vals,'vanna_oi_weighted':vals['vanna_per_1_vol']*oi*100,'charm_day_oi_weighted':vals['charm_per_calendar_day']*oi*100,'vomma_oi_weighted':vals['vomma_per_1_vol']*oi*100,'oi_weighted':{k:v*oi*100 for k,v in vals.items()}}
        contracts.append(item)
        for target,key in ((by_strike,float(strikes[i])),(by_expiry,str(r.get('expiration')))):
            b=target.setdefault(key,{'contract_count':0,'open_interest':0,'vanna_oi_weighted':0.0,'charm_day_oi_weighted':0.0,'vomma_oi_weighted':0.0})
            b['contract_count']+=1; b['open_interest']+=oi; b['vanna_oi_weighted']+=vals['vanna_per_1_vol']*oi*100; b['charm_day_oi_weighted']+=vals['charm_per_calendar_day']*oi*100; b['vomma_oi_weighted']+=vals['vomma_per_1_vol']*oi*100
    def pack(d,key): return [{key:k,**v} for k,v in sorted(d.items(),key=lambda z:float(z[0]) if key=='strike' else str(z[0]))]
    return {'summary':{'contract_count':len(contracts),'skipped_count':len(rows)-len(contracts),'vanna_oi_weighted_sum':sum(x['oi_weighted']['vanna_per_1_vol'] for x in contracts),'charm_day_oi_weighted_sum':sum(x['oi_weighted']['charm_per_calendar_day'] for x in contracts),'vomma_oi_weighted_sum':sum(x['oi_weighted']['vomma_per_1_vol'] for x in contracts)},'by_strike':pack(by_strike,'strike'),'by_expiration':pack(by_expiry,'expiration'),'contracts':contracts,'methodology':{'vanna':'central finite difference dDelta/dsigma; sigma decimal','charm':'negative central finite difference dDelta/dT; calendar-time passage','vomma':'central finite difference dVega/dsigma; Vega per 1.00 volatility','exposure_weighting':'Greek * OI * 100','contract_multiplier':100,'finite_difference':{'vol_step_rule':'max(1e-4, IV*1e-3), lower IV probe constrained positive','time_step_rule':'min(1 calendar day, 25% of T)'}}}


def calculate_zero_gamma(rows, spot, rate, dividend, scenario='CALLS_SHORT_PUTS_LONG', grid_low=0.80, grid_high=1.20, grid_points=81, tolerance_usd=1.0):
    if scenario not in SCENARIOS: raise ValueError(f'Unknown signed scenario: {scenario}')
    if not (0<grid_low<1<grid_high) or grid_points<3: raise ValueError('Invalid supported spot grid.')
    valid=_valid_contracts(rows); signs=SCENARIOS[scenario]
    spots=np.linspace(float(spot)*grid_low,float(spot)*grid_high,int(grid_points))
    if not valid: return {'status':'NO_ELIGIBLE_CONTRACTS','roots':[],'grid':[],'scenario':scenario}
    strikes=np.array([x['strike'] for x in valid]); ivs=np.array([x['iv_decimal'] for x in valid]); ts=np.array([x['time_years'] for x in valid]); ois=np.array([x['open_interest'] for x in valid]); rights=np.array([x['right'] for x in valid]); sgn=np.array([signs[x] for x in rights])
    values=[]
    for px in spots:
        g=bsm_price_and_greeks(px,strikes,ts,float(rate),float(dividend),ivs,rights)['gamma']
        g=np.nan_to_num(g,nan=0.0)
        values.append(float(np.sum(g*ois*100*px*px*0.01*sgn)))
    vals=np.asarray(values); roots=[]; brackets=[]
    for i in range(len(spots)-1):
        a,b=vals[i],vals[i+1]
        if a==0: roots.append({'spot':float(spots[i]),'bracket':[float(spots[i]),float(spots[i])],'method':'grid_exact','residual_usd':float(a)})
        elif a*b<0:
            lo,hi=float(spots[i]),float(spots[i+1]); flo=a
            for _ in range(80):
                mid=(lo+hi)/2
                gm=bsm_price_and_greeks(mid,strikes,ts,float(rate),float(dividend),ivs,rights)['gamma']; fm=float(np.sum(np.nan_to_num(gm,nan=0.0)*ois*100*mid*mid*.01*sgn))
                if abs(fm)<=tolerance_usd or hi-lo<1e-8: lo=hi=mid; break
                if flo*fm<=0: hi=mid
                else: lo=mid; flo=fm
            root=(lo+hi)/2
            roots.append({'spot':root,'bracket':[float(spots[i]),float(spots[i+1])],'method':'bisection','residual_usd':fm})
    near_flat=bool(np.max(np.abs(vals))<=tolerance_usd)
    status='NEAR_ZERO_FLAT' if near_flat else ('NO_ROOT_IN_SUPPORTED_RANGE' if not roots else ('MULTIPLE_ROOTS' if len(roots)>1 else 'ONE_ROOT'))
    ix=int(np.argmin(np.abs(spots-float(spot)))); regime='POSITIVE' if vals[ix]>tolerance_usd else ('NEGATIVE' if vals[ix]<-tolerance_usd else 'NEAR_ZERO')
    return {'status':status,'scenario':scenario,'scenario_assumption':SCENARIOS[scenario]['description'],'spot_close':float(spot),'roots':roots,'distance_from_spot_pct':[{'spot':r['spot'],'distance_pct':(r['spot']/float(spot)-1)*100} for r in roots],
            'regime_at_spot':regime,'gex_at_spot_usd':float(vals[ix]),'supported_spot_range':[float(spots[0]),float(spots[-1])],'grid_points':int(grid_points),'root_tolerance_usd':float(tolerance_usd),'root_method':'sign-change detection + bisection; exact grid zeros retained','grid':[{'spot':float(x),'signed_gex_1pct_usd':float(y)} for x,y in zip(spots,vals)],
            'diagnostics':{'eligible_contracts':len(valid),'roots_found':len(roots),'multiple_roots_supported':True,'no_root_reported_without_fabrication':True,'flat_near_zero':near_flat},'warning':'Conditional model result under the selected hypothetical position-sign scenario; not observed dealer inventory or a price forecast.'}


def calculate_zero_gamma_scenarios(rows, spot, rate, dividend, grid_low=0.80, grid_high=1.20, grid_points=31, tolerance_usd=1.0):
    """Calculate all documented sign scenarios from one shared hypothetical-spot gamma grid."""
    from .gex import SCENARIOS
    valid=_valid_contracts(rows); spots=np.linspace(float(spot)*grid_low,float(spot)*grid_high,int(grid_points))
    if not valid: return {name:{'status':'NO_ELIGIBLE_CONTRACTS','roots':[],'grid':[],'scenario':name} for name in SCENARIOS}
    strikes=np.array([x['strike'] for x in valid]); ivs=np.array([x['iv_decimal'] for x in valid]); ts=np.array([x['time_years'] for x in valid]); ois=np.array([x['open_interest'] for x in valid]); rights=np.array([x['right'] for x in valid])
    gamma_grid=[]
    for px in spots:
        g=bsm_price_and_greeks(px,strikes,ts,float(rate),float(dividend),ivs,rights)['gamma']; gamma_grid.append(np.nan_to_num(g,nan=0.0))
    gamma_grid=np.asarray(gamma_grid); base=gamma_grid*ois[None,:]*100*spots[:,None]**2*.01
    results={}
    for name,signs in SCENARIOS.items():
        side_sign=np.array([signs[x] for x in rights]); vals=base@side_sign; roots=[]
        for i in range(len(spots)-1):
            a,b=float(vals[i]),float(vals[i+1])
            if a==0: roots.append({'spot':float(spots[i]),'bracket':[float(spots[i]),float(spots[i])],'method':'grid_exact','residual_usd':a})
            elif a*b<0:
                lo,hi=float(spots[i]),float(spots[i+1]); flo=a; fm=b
                for _ in range(32):
                    mid=(lo+hi)/2; gm=bsm_price_and_greeks(mid,strikes,ts,float(rate),float(dividend),ivs,rights)['gamma']; fm=float(np.sum(np.nan_to_num(gm,nan=0.0)*ois*100*mid*mid*.01*side_sign))
                    if abs(fm)<=tolerance_usd or hi-lo<1e-8: lo=hi=mid; break
                    if flo*fm<=0: hi=mid
                    else: lo=mid; flo=fm
                roots.append({'spot':(lo+hi)/2,'bracket':[float(spots[i]),float(spots[i+1])],'method':'bisection','residual_usd':fm})
        ix=int(np.argmin(np.abs(spots-float(spot)))); flat=bool(np.max(np.abs(vals))<=tolerance_usd); regime='POSITIVE' if vals[ix]>tolerance_usd else ('NEGATIVE' if vals[ix]<-tolerance_usd else 'NEAR_ZERO')
        status='NEAR_ZERO_FLAT' if flat else ('NO_ROOT_IN_SUPPORTED_RANGE' if not roots else ('MULTIPLE_ROOTS' if len(roots)>1 else 'ONE_ROOT'))
        results[name]={'status':status,'scenario':name,'scenario_assumption':SCENARIOS[name]['description'],'spot_close':float(spot),'roots':roots,'distance_from_spot_pct':[{'spot':r['spot'],'distance_pct':(r['spot']/float(spot)-1)*100} for r in roots],'regime_at_spot':regime,'gex_at_spot_usd':float(vals[ix]),'supported_spot_range':[float(spots[0]),float(spots[-1])],'grid_points':int(grid_points),'root_tolerance_usd':float(tolerance_usd),'root_method':'shared BSM gamma grid + sign-change detection + bisection','grid':[{'spot':float(x),'signed_gex_1pct_usd':float(y)} for x,y in zip(spots,vals)],'diagnostics':{'eligible_contracts':len(valid),'roots_found':len(roots),'multiple_roots_supported':True,'no_root_reported_without_fabrication':True,'flat_near_zero':flat},'warning':'Conditional model result under selected hypothetical position-sign scenario; not observed dealer inventory or a price forecast.'}
    return results
