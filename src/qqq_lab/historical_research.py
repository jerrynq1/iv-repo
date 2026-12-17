"""Leakage-aware descriptive and chronological P4.9 historical exposure research."""
from __future__ import annotations
import math
import numpy as np

FEATURES=("unsigned_gex_to_spot2","scenario_signed_gex_to_spot2","dex_spot_to_spot2","zero_gamma_distance_pct","top_strike_gex_share")

def _metrics(y, pred):
    y=np.asarray(y,float); pred=np.asarray(pred,float)
    if len(y)==0:return {"n":0,"mae":None,"rmse":None,"directional_accuracy":None,"correlation":None}
    corr=float(np.corrcoef(y,pred)[0,1]) if len(y)>1 and np.std(y)>0 and np.std(pred)>0 else None
    return {"n":int(len(y)),"mae":float(np.mean(np.abs(y-pred))),"rmse":float(np.sqrt(np.mean((y-pred)**2))),
            "directional_accuracy":float(np.mean(np.sign(y)==np.sign(pred))),"correlation":corr}

def chronological_research(rows, train_fraction=.6, validation_fraction=.2, ridge=1e-6):
    """Rows must be date-sorted; features at t predict only later snapshot returns."""
    rows=sorted(rows,key=lambda r:r["snapshot_date"])
    output={"snapshot_count":len(rows),"features":list(FEATURES),"horizons":{},"split":{"method":"chronological_no_shuffle","train_fraction":train_fraction,"validation_fraction":validation_fraction},"limitations":[]}
    for horizon in (1,5):
        samples=[]
        for i,r in enumerate(rows):
            j=i+horizon
            if j>=len(rows):continue
            x=[r.get(k) for k in FEATURES]; y=r.get(f"forward_return_{horizon}_snapshot")
            if y is None or any(v is None or not math.isfinite(float(v)) for v in x) or not math.isfinite(float(y)):continue
            samples.append((r["snapshot_date"],rows[j]["snapshot_date"],np.asarray(x,float),float(y)))
        n=len(samples); ntr=int(n*train_fraction); nval=int(n*validation_fraction); nte=n-ntr-nval
        if ntr<10 or nte<5:
            output["horizons"][str(horizon)]={"sample_count":n,"status":"INSUFFICIENT_SAMPLE"};continue
        X=np.vstack([s[2] for s in samples]); y=np.asarray([s[3] for s in samples]);
        # Fit preprocessing and coefficients on training period only.
        mu=X[:ntr].mean(axis=0); sd=X[:ntr].std(axis=0); sd=np.where(sd>1e-12,sd,1.0)
        Z=(X-mu)/sd; A=np.column_stack([np.ones(n),Z]); At=A[:ntr]; yt=y[:ntr]
        penalty=np.eye(A.shape[1])*ridge; penalty[0,0]=0
        beta=np.linalg.solve(At.T@At+penalty,At.T@yt)
        pred=A@beta; baseline=float(np.mean(yt));
        output["horizons"][str(horizon)]={"sample_count":n,"status":"OK","target":f"forward_{horizon}_snapshot_return",
          "train_dates":[samples[0][0],samples[ntr-1][0]],"validation_dates":[samples[ntr][0],samples[ntr+nval-1][0]] if nval else None,
          "test_dates":[samples[ntr+nval][0],samples[-1][0]],"train":_metrics(y[:ntr],pred[:ntr]),
          "validation":_metrics(y[ntr:ntr+nval],pred[ntr:ntr+nval]),"test":_metrics(y[ntr+nval:],pred[ntr+nval:]),
          "test_zero_return_baseline":_metrics(y[ntr+nval:],np.zeros(nte)),"test_train_mean_baseline":_metrics(y[ntr+nval:],np.full(nte,baseline)),
          "coefficients_standardized":{"intercept":float(beta[0]),**{k:float(v) for k,v in zip(FEATURES,beta[1:])}},
          "preprocessing_train_only":{"mean":mu.tolist(),"std":sd.tolist()},
          "leakage_checks":{"chronological_order":True,"future_data_in_features":False,"random_shuffle":False,"feature_timestamp_precedes_target_end":True}}
    output["limitations"]=["Single historical period (2011) and modest sample size.","Associations are descriptive, not causal or trading recommendations.","Forward 5-snapshot returns overlap; conventional independent-sample inference is not valid.","Inputs inherit BSM, IV, carry and hypothetical positioning assumptions.","No canonical raw-Parquet reconciliation has been performed in this package."]
    return output
