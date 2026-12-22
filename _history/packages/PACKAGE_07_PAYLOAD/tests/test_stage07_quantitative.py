import math
import pytest
from src.quantitative import engine as q

def test_ar_ma_arma_arima():
    x=[10,11,12,13,14,15,16,17,18,19,20,21]
    assert math.isfinite(q.ar(x,1)['forecast'])
    assert len(q.ma(x,1)['residuals'])==len(x)
    assert q.arma(x,1,1)['model']=='ARMA'
    assert q.arima(x,1,1,0)['model']=='ARIMA'
    assert q.arima(x,1,1,0,seasonal_period=3)['model']=='SARIMA'

def test_garch_variants():
    x=[(-1)**i*(.01+i*.001) for i in range(30)]
    for name in ('GARCH','EGARCH','GJR-GARCH'):
        out=q.garch(x,variant=name)
        assert len(out['conditional_variance'])==len(x)
        assert out['forecast_variance']>0

def test_var_vecm_and_cointegration_diagnostic():
    a=list(range(1,21)); b=[2*x+3 for x in a]
    assert len(q.var({'a':a,'b':b},1)['forecast'])==2
    assert q.vecm({'a':a,'b':b},rank=1)['status']=='partial; rank is user-specified, not tested'
    assert q.engle_granger(a,b)['cointegration_decision'].startswith('undetermined')

def test_pca_factor_pcr():
    X=[[i,2*i+(i%3),i%4] for i in range(1,15)]; y=[3*r[0]+2 for r in X]
    assert q.pca(X,2)['model']=='PCA'
    assert q.factor_analysis(X,1)['model']=='FA_INITIALIZATION'
    assert len(q.pcr(X,y,2)['predictions'])==len(y)

def test_markov_and_hmm():
    m=q.markov_transition(['bull','bull','bear','bear','bull'])
    assert m['transition_counts']['bull']['bear']==1
    h=q.hmm_gaussian([-.2,-.1,-.15,.1,.2,.15]*4,2)
    assert len(h['state_path'])==24

def test_kalman_evt_copula_bayes():
    assert len(q.kalman_filter([1,1.1,.9,1.2])['filtered_state'])==4
    assert q.evt_tail(list(range(1,31)))['model']=='EVT_POT_MOMENT_ESTIMATE'
    assert -1<q.gaussian_copula_correlation(range(1,20),range(1,20))['rho']<1
    assert q.bayesian_normal_mean([1,2,3])['posterior_variance']>0

def test_panel_and_cross_section():
    panel=[]
    for e,shift in [('A',1),('B',3),('C',5)]:
        for x in range(1,5): panel.append({'entity':e,'x':x,'y':2*x+shift})
    assert abs(q.panel_fixed_effects(panel)['slope']-2)<1e-8
    rows=[{'x':[i],'y':2*i+1} for i in range(1,8)]
    assert abs(q.cross_sectional_regression(rows)['coefficients'][1]-2)<1e-8

def test_invalid_inputs_rejected():
    with pytest.raises(ValueError): q.ar([1,2],1)
    with pytest.raises(ValueError): q.garch([1,2,3,4,5,6,7,8,9,10,11,12],alpha=.5,beta=.6)
    with pytest.raises(ValueError): q.var({'a':[1,2,3,4,5],'b':[1,2]})
