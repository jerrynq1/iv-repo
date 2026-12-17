#!/usr/bin/env python3
"""Deterministic schema, unit, aggregation and root-diagnostic QA for P4.4-P4.7."""
import json, math, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; BASE=ROOT/'assets/data/exposure'
def read(p): return json.loads(p.read_text())
def close(a,b,tol=1e-7): return math.isclose(float(a),float(b),rel_tol=tol,abs_tol=tol)
def main():
 m=read(BASE/'manifest.json'); dates=sorted(x['date'] for x in m['datasets']['dex']['days']); assert len(dates)==197
 checked=0; root_counts={}
 for d in dates:
  dx=read(BASE/'dex/days'/f'{d}.json'); ax=read(BASE/'advanced/days'/f'{d}.json'); zx=read(BASE/'zero_gamma/days'/f'{d}.json')
  assert dx['contract_multiplier']==ax['contract_multiplier']==zx['contract_multiplier']==100
  assert len(dx['by_strike_expiration'])>0 and len(ax['by_strike_expiration'])>0
  assert set(zx['scenarios'])=={'ALL_LONG_OPTIONS','ALL_SHORT_OPTIONS','CALLS_SHORT_PUTS_LONG','CALLS_LONG_PUTS_SHORT'}
  # DEX spot-notional aggregates must reconcile to the sum of cross-tab cells.
  for side in ('call','put'):
   val=sum(float(x[f'{side}_dex_spot_notional_usd']) for x in dx['by_strike_expiration'])
   assert close(val,dx['summary'][f'{side}_dex_spot_notional_usd'],tol=1e-6)
  for metric,summary in [('vanna_oi_weighted','vanna_oi_weighted_sum'),('charm_day_oi_weighted','charm_day_oi_weighted_sum'),('vomma_oi_weighted','vomma_oi_weighted_sum')]:
   val=sum(float(x[metric]) for x in ax['by_strike_expiration'])
   assert close(val,ax['summary'][summary],tol=1e-6)
  for name,z in zx['scenarios'].items():
   assert z['status'] in ('ONE_ROOT','MULTIPLE_ROOTS','NO_ROOT_IN_SUPPORTED_RANGE','NEAR_ZERO_FLAT')
   for root in z['roots']:
    assert z['supported_spot_range'][0] <= root['spot'] <= z['supported_spot_range'][1]
    assert math.isfinite(root['residual_usd'])
   root_counts[z['status']]=root_counts.get(z['status'],0)+1
  checked+=1
 h=read(BASE/'historical_comparison.json'); assert len(h['days'])==197
 for name in ('dex','advanced','zero_gamma'):
  for item in m['datasets'][name]['days']:
   p=BASE/item['file']; assert p.exists(); assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256']
 print(f'P4.4-P4.7 QA PASS: {checked} snapshots; 788 scenario diagnostics; {root_counts}')
if __name__=='__main__': main()
