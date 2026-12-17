import math
import pytest
from qqq_lab.advanced_exposure import calculate_dex, calculate_advanced_greeks, calculate_zero_gamma_scenarios

BASE={'contract_id':'X1','expiration':'2027-01-15','strike':100.0,'right':'C','open_interest':10,'iv_decimal':0.25,'time_years':0.5,'delta':0.55}

def test_dex_units_and_fixed_multiplier():
    x=calculate_dex([BASE],100.0)
    c=x['contracts'][0]
    assert c['dex_contracts']==pytest.approx(550)
    assert c['dex_spot_notional_usd']==pytest.approx(55000)
    assert x['methodology']['contract_multiplier']==100
    with pytest.raises(ValueError): calculate_dex([BASE],100.0,50)

def test_advanced_greeks_are_finite_and_weighted():
    rows=[BASE,dict(BASE,contract_id='X2',right='P',delta=-0.45)]
    x=calculate_advanced_greeks(rows,100.0,0.0005,0.0094)
    assert x['summary']['contract_count']==2
    for c in x['contracts']:
        for k in ('vanna_per_1_vol','charm_per_calendar_day','vomma_per_1_vol','vanna_oi_weighted','charm_day_oi_weighted','vomma_oi_weighted'):
            assert math.isfinite(c[k])
            assert c['contract_multiplier']==100

def test_zero_gamma_scenarios_report_no_root_for_all_long_and_short():
    rows=[BASE,dict(BASE,contract_id='X2',right='P',delta=-0.45)]
    x=calculate_zero_gamma_scenarios(rows,100.0,0.0005,0.0094,grid_points=21)
    assert set(x)=={'ALL_LONG_OPTIONS','ALL_SHORT_OPTIONS','CALLS_SHORT_PUTS_LONG','CALLS_LONG_PUTS_SHORT'}
    assert x['ALL_LONG_OPTIONS']['status']=='NO_ROOT_IN_SUPPORTED_RANGE'
    assert x['ALL_SHORT_OPTIONS']['status']=='NO_ROOT_IN_SUPPORTED_RANGE'
    assert x['CALLS_SHORT_PUTS_LONG']['diagnostics']['eligible_contracts']==2
    assert x['CALLS_SHORT_PUTS_LONG']['root_method'].endswith('bisection')

def test_zero_gamma_rejects_unknown_scenario():
    from qqq_lab.advanced_exposure import calculate_zero_gamma
    with pytest.raises(ValueError): calculate_zero_gamma([BASE],100,.0005,.0094,'DEALER_NET')
