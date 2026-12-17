"""Deterministic P4.8 scenario engine for QQQ EOD option snapshots.

All outputs are conditional BSM model simulations, never forecasts or observed dealer positions.
"""
from __future__ import annotations
from datetime import date, timedelta
import math
import numpy as np
from .greeks import bsm_price_and_greeks
from .advanced_exposure import SCENARIOS
from .gex import CONTRACT_MULTIPLIER

PRICE_SHOCKS = (-0.05, -0.02, 0.0, 0.02, 0.05)
IV_SHOCK_POINTS = (-5, -2, 0, 2, 5)
TIME_SHOCK_DAYS = (0, 1, 5)


def run_scenario(rows, *, snapshot_date, spot, rate, dividend,
                 price_shock=0.0, iv_shock_points=0.0, time_shock_days=0,
                 positioning_scenario="CALLS_SHORT_PUTS_LONG", multiplier=100):
    if int(multiplier) != CONTRACT_MULTIPLIER:
        raise ValueError("Module 4 contract multiplier is fixed at 100.")
    if positioning_scenario not in SCENARIOS:
        raise ValueError(f"Unknown positioning scenario: {positioning_scenario}")
    if not (-0.95 < float(price_shock) < 5.0):
        raise ValueError("Price shock is outside the supported domain.")
    if int(time_shock_days) < 0:
        raise ValueError("Time shock must be non-negative calendar days.")
    snap = date.fromisoformat(str(snapshot_date))
    valuation = snap + timedelta(days=int(time_shock_days))
    shocked_spot = float(spot) * (1.0 + float(price_shock))
    if not math.isfinite(shocked_spot) or shocked_spot <= 0:
        raise ValueError("Scenario spot must remain positive and finite.")

    valid=[]; skipped={"invalid_input":0,"expired_after_time_shock":0,"nonpositive_iv_after_shock":0,"bsm_invalid":0}
    for row in rows:
        try:
            expiry=date.fromisoformat(str(row["expiration"]))
            strike=float(row["strike"]); iv=float(row["iv"]); oi=float(row["open_interest"])
            right=str(row["right"]).upper()
            if right not in ("C","P") or not all(map(math.isfinite,(strike,iv,oi))) or strike<=0 or iv<=0 or oi<0:
                skipped["invalid_input"]+=1; continue
            dte=(expiry-valuation).days
            if dte<=0:
                skipped["expired_after_time_shock"]+=1; continue
            sigma=iv+float(iv_shock_points)/100.0
            if sigma<=0 or not math.isfinite(sigma):
                skipped["nonpositive_iv_after_shock"]+=1; continue
            valid.append((row,strike,sigma,dte/365.0,oi,right))
        except (KeyError,TypeError,ValueError,OverflowError):
            skipped["invalid_input"]+=1
    if not valid:
        return {"snapshot_date":str(snapshot_date),"valuation_date":valuation.isoformat(),"spot_base":float(spot),"spot_scenario":shocked_spot,
                "price_shock_pct":float(price_shock)*100,"iv_shock_points":float(iv_shock_points),"time_shock_calendar_days":int(time_shock_days),
                "positioning_scenario":positioning_scenario,"contract_multiplier":100,"status":"NO_VALID_CONTRACTS","contract_count":0,
                "skipped_counts":skipped,"metrics":{}}
    strikes=np.asarray([x[1] for x in valid]); ivs=np.asarray([x[2] for x in valid]); ts=np.asarray([x[3] for x in valid]); ois=np.asarray([x[4] for x in valid]); rights=np.asarray([x[5] for x in valid])
    calc=bsm_price_and_greeks(shocked_spot,strikes,ts,float(rate),float(dividend),ivs,rights)
    ok=np.asarray(calc["calculation_status"]=="OK")
    skipped["bsm_invalid"] += int((~ok).sum())
    if not ok.any():
        return {"snapshot_date":str(snapshot_date),"valuation_date":valuation.isoformat(),"spot_base":float(spot),"spot_scenario":shocked_spot,
                "price_shock_pct":float(price_shock)*100,"iv_shock_points":float(iv_shock_points),"time_shock_calendar_days":int(time_shock_days),
                "positioning_scenario":positioning_scenario,"contract_multiplier":100,"status":"NO_VALID_BSM_RESULTS","contract_count":0,
                "skipped_counts":skipped,"metrics":{}}
    def arr(k): return np.asarray(calc[k],dtype=float)[ok]
    oi=ois[ok]; rt=rights[ok]; strike=strikes[ok]; sigma=ivs[ok]; t=ts[ok]
    delta,gamma,theta,vega,rho=arr("delta"),arr("gamma"),arr("theta_per_day"),arr("vega_per_1_00_vol"),arr("rho_per_1_00_rate")
    call=rt=="C"; put=rt=="P"; weight=oi*100.0
    gex=gamma*weight*shocked_spot**2*0.01
    dex=delta*weight*shocked_spot
    signs=SCENARIOS[positioning_scenario]
    side_sign=np.where(call,signs["C"],signs["P"])
    # Finite-difference advanced Greeks with domain-safe IV/time probes.
    hs=np.minimum(np.maximum(1e-4,sigma*1e-3),sigma*.49)
    ht=np.minimum(1/365,t*.25)
    upv=bsm_price_and_greeks(shocked_spot,strike,t,float(rate),float(dividend),sigma+hs,rt)
    dnv=bsm_price_and_greeks(shocked_spot,strike,t,float(rate),float(dividend),sigma-hs,rt)
    upt=bsm_price_and_greeks(shocked_spot,strike,t+ht,float(rate),float(dividend),sigma,rt)
    dnt=bsm_price_and_greeks(shocked_spot,strike,t-ht,float(rate),float(dividend),sigma,rt)
    vvalid=(upv['calculation_status']=='OK')&(dnv['calculation_status']=='OK')&(upt['calculation_status']=='OK')&(dnt['calculation_status']=='OK')
    vanna=(upv['delta']-dnv['delta'])/(2*hs)
    vomma=(upv['vega_per_1_00_vol']-dnv['vega_per_1_00_vol'])/(2*hs)
    charm=-(upt['delta']-dnt['delta'])/(2*ht)/365.0
    def finite_sum(x,w=weight,mask=None):
        m=np.isfinite(x) if mask is None else (np.isfinite(x)&mask)
        return float(np.sum(x[m]*w[m])) if m.any() else None
    metrics={
      "unsigned_gex_1pct_usd":float(np.sum(gex)),
      "call_gex_1pct_usd":float(np.sum(gex[call])),"put_gex_1pct_usd":float(np.sum(gex[put])),
      "scenario_signed_gex_1pct_usd":float(np.sum(gex*side_sign)),
      "call_dex_spot_notional_usd":float(np.sum(dex[call])),"put_dex_spot_notional_usd":float(np.sum(dex[put])),
      "scenario_signed_dex_spot_notional_usd":float(np.sum(dex*side_sign)),
      "delta_oi_weighted_contracts":finite_sum(delta),"gamma_oi_weighted":finite_sum(gamma),
      "theta_oi_weighted_per_day":finite_sum(theta),"vega_oi_weighted_per_1_vol":finite_sum(vega),"rho_oi_weighted_per_1_rate":finite_sum(rho),
      "vanna_oi_weighted_per_1_vol":finite_sum(vanna,mask=vvalid),"charm_oi_weighted_per_day":finite_sum(charm,mask=vvalid),"vomma_oi_weighted_per_1_vol":finite_sum(vomma,mask=vvalid),
      "open_interest_weighted_contracts":float(np.sum(weight)),
    }
    return {"snapshot_date":str(snapshot_date),"valuation_date":valuation.isoformat(),"spot_base":float(spot),"spot_scenario":shocked_spot,
      "price_shock_pct":float(price_shock)*100,"iv_shock_points":float(iv_shock_points),"time_shock_calendar_days":int(time_shock_days),
      "positioning_scenario":positioning_scenario,"positioning_assumption":SCENARIOS[positioning_scenario]["description"],
      "contract_multiplier":100,"status":"OK","contract_count":int(ok.sum()),"advanced_greek_valid_count":int(vvalid.sum()),
      "skipped_counts":skipped,"metrics":metrics,
      "units":{"gex":"USD-equivalent for 1% underlying move","dex":"USD spot-notional","iv_shock":"volatility points","time_shock":"calendar days"}}


def run_standard_scenarios(rows, *, snapshot_date, spot, rate, dividend, positioning_scenario="CALLS_SHORT_PUTS_LONG"):
    out=[]
    for px in PRICE_SHOCKS:
        for iv in IV_SHOCK_POINTS:
            for days in TIME_SHOCK_DAYS:
                out.append(run_scenario(rows,snapshot_date=snapshot_date,spot=spot,rate=rate,dividend=dividend,
                    price_shock=px,iv_shock_points=iv,time_shock_days=days,
                    positioning_scenario=positioning_scenario,multiplier=CONTRACT_MULTIPLIER))
    return out
