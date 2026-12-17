from datetime import date
import pytest
from qqq_lab.scenarios import run_scenario, run_standard_scenarios
from qqq_lab.historical_research import chronological_research

ROWS=[
 {'contract_id':'C1','expiration':'2027-01-15','strike':100,'right':'C','iv':.25,'open_interest':100,'volume':10},
 {'contract_id':'P1','expiration':'2027-01-15','strike':100,'right':'P','iv':.30,'open_interest':80,'volume':12},
 {'contract_id':'C2','expiration':'2027-01-15','strike':110,'right':'C','iv':.28,'open_interest':50,'volume':5},
]

def call(**kw):
    args=dict(snapshot_date='2026-12-17',spot=100,rate=.0005,dividend=.0094)
    args.update(kw)
    return run_scenario(ROWS,**args)

def test_base_scenario_is_deterministic():
    a=call();b=call()
    assert a==b
    assert a['status']=='OK' and a['contract_multiplier']==100
    assert a['metrics']['unsigned_gex_1pct_usd']>=0

def test_price_shock_changes_spot_and_exposure():
    base=call();up=call(price_shock=.02)
    assert up['spot_scenario']==pytest.approx(102)
    assert up['metrics']['unsigned_gex_1pct_usd']!=pytest.approx(base['metrics']['unsigned_gex_1pct_usd'])

def test_iv_shock_is_volatility_points_not_percent():
    up=call(iv_shock_points=2)
    assert up['iv_shock_points']==2
    assert up['status']=='OK'

def test_time_shock_excludes_expired_contracts():
    rows=[{**ROWS[0],'expiration':'2026-12-18'}]
    r=run_scenario(rows,snapshot_date='2026-12-17',spot=100,rate=0,dividend=0,time_shock_days=1)
    assert r['status']=='NO_VALID_CONTRACTS'
    assert r['skipped_counts']['expired_after_time_shock']==1

def test_iv_shock_that_crosses_zero_is_excluded_not_clipped():
    rows=[{**ROWS[0],'iv':.02}]
    r=run_scenario(rows,snapshot_date='2026-12-17',spot=100,rate=0,dividend=0,iv_shock_points=-5)
    assert r['status']=='NO_VALID_CONTRACTS'
    assert r['skipped_counts']['nonpositive_iv_after_shock']==1

def test_multiplier_is_fixed():
    with pytest.raises(ValueError):call(multiplier=10)

def test_standard_grid_has_75_scenarios():
    out=run_standard_scenarios(ROWS,snapshot_date='2026-12-17',spot=100,rate=0,dividend=0)
    assert len(out)==75
    assert len({(x['price_shock_pct'],x['iv_shock_points'],x['time_shock_calendar_days']) for x in out})==75

def test_historical_research_is_chronological_and_repeatable():
    rows=[]
    for i in range(80):
        close=100+i*.1
        rows.append({'snapshot_date':f'2020-{1+i//28:02d}-{1+i%28:02d}','spot_close':close,
          'unsigned_gex_to_spot2':1+i*.01,'scenario_signed_gex_to_spot2':.5+i*.005,
          'dex_spot_to_spot2':-.2+i*.002,'zero_gamma_distance_pct':i*.01,'top_strike_gex_share':.1+i*.001,
          'forward_return_1_snapshot':.001,'forward_return_5_snapshot':.004})
    a=chronological_research(rows);b=chronological_research(rows)
    assert a==b
    assert a['horizons']['1']['leakage_checks']['random_shuffle'] is False
    assert a['horizons']['1']['train_dates'][1] < a['horizons']['1']['test_dates'][0]
