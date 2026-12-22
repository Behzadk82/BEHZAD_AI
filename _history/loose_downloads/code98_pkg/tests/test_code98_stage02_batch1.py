import math
import pytest
from src.indicators import registry
from src.indicators.mother_catalog import build_mapped_catalog
from src.indicators.advanced_service import AdvancedIndicatorService
from src.indicators.stage02_batch1 import vortex, linear_regression_indicator, stochastic, relative_vigor_index, cmo, IndicatorInputError


def test_five_mother_references_have_distinct_executable_mappings():
    rows=build_mapped_catalog(registry.CATALOG)
    wanted={"01.2.1.018":"VORTEX","01.2.1.022":"LINEAR_REGRESSION_INDICATOR","01.2.2.003":"STOCHASTIC","01.2.2.012":"RVI","01.2.2.013":"CMO"}
    by_id={x['reference_id']:x for x in rows}
    for ref,key in wanted.items():
        assert by_id[ref]['implementation_status']=='implemented'
        assert by_id[ref]['implementation_key']==key
        assert callable(registry.FUNCTIONS[key])
    assert len({by_id[x]['reference_id'] for x in wanted})==5


def test_service_dispatch_and_output_contracts():
    svc=AdvancedIndicatorService.__new__(AdvancedIndicatorService)
    base=list(range(1,41)); high=[x+2 for x in base]; low=[x-2 for x in base]
    open_=[x-.5 for x in base]
    cases=[
      ("VORTEX",{"high":high,"low":low,"close":base},{"period":5},{"vortex_plus","vortex_minus"}),
      ("LINEAR_REGRESSION_INDICATOR",{"values":base},{"period":5},{"slope","intercept","r_squared"}),
      ("STOCHASTIC",{"high":high,"low":low,"close":base},{"k_period":5,"d_period":3},{"k","d"}),
      ("RVI",{"open":open_,"high":high,"low":low,"close":base},{"period":5,"signal":3},{"rvi","signal"}),
      ("CMO",{"close":base},{"period":5},{"value"}),
    ]
    for name,inputs,params,expected in cases:
        out=svc.calculate(name,inputs,params,persist=False)
        assert out['persisted'] is False and out['trading_signal'] is False
        assert set(out['outputs'])==expected
        assert all(len(s)==len(base) for s in out['outputs'].values())


def test_numerical_ranges_and_linear_regression():
    base=list(range(1,31)); high=[x+2 for x in base]; low=[x-2 for x in base]
    v=vortex(high,low,base,5)
    assert v['vortex_plus'][-1] == pytest.approx(1.25)
    assert v['vortex_minus'][-1] == pytest.approx(0.75)
    lr=linear_regression_indicator(base,5)
    assert lr['slope'][-1] == pytest.approx(1.0)
    assert lr['r_squared'][-1] == pytest.approx(1.0)
    st=stochastic(high,low,base,5,3)
    assert 0 <= st['k'][-1] <= 100
    rv=relative_vigor_index([x-.5 for x in base],high,low,base,5,3)
    assert rv['rvi'][-1] is not None
    cm=cmo(base,5)
    assert cm['value'][-1] == pytest.approx(100.0)


def test_invalid_inputs_rejected():
    with pytest.raises(IndicatorInputError): vortex([1,2],[2,1],[1,2],2)
    with pytest.raises(IndicatorInputError): linear_regression_indicator([1,2],0)
    with pytest.raises(IndicatorInputError): stochastic([1,2],[0,1],[.5,1.5],True,2)
    with pytest.raises(IndicatorInputError): cmo([1,float('nan'),3],2)
