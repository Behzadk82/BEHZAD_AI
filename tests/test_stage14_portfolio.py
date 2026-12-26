import math, pytest
from src.portfolio.optimization import equal_weight, covariance_matrix, portfolio_metrics, min_variance_weights, risk_parity_weights, max_sharpe_weights, black_litterman_posterior
from src.portfolio.analytics import capm_beta, active_share, tracking_error, fama_french_three_factor

def sample(): return {'A':[.01,.02,-.01,.03,.01], 'B':[.005,.01,.002,.008,.006]}
def test_equal_weight(): assert equal_weight(['A','B'])=={'A':.5,'B':.5}
def test_covariance_shape():
    names,c=covariance_matrix(sample()); assert names==['A','B'] and len(c)==2 and len(c[0])==2
    assert c[0][1]==pytest.approx(c[1][0])
def test_min_variance_simplex():
    w=min_variance_weights(sample()); assert sum(w.values())==pytest.approx(1) and min(w.values())>=0
def test_risk_parity_simplex():
    w=risk_parity_weights(sample()); assert sum(w.values())==pytest.approx(1) and min(w.values())>=0
def test_max_sharpe_simplex():
    w=max_sharpe_weights(sample()); assert sum(w.values())==pytest.approx(1) and min(w.values())>=0
def test_portfolio_metrics():
    w={'A':.5,'B':.5}; m=portfolio_metrics(w,sample()); assert m['observations']==5 and m['annualized_volatility']>=0
def test_capm_beta(): assert capm_beta([1,2,3,4],[1,2,3,4])==pytest.approx(1)
def test_active_share(): assert active_share({'A':.6,'B':.4},{'A':.5,'B':.5})==pytest.approx(.1)
def test_tracking_error_zero(): assert tracking_error([1,2,3],[1,2,3])==pytest.approx(0)
def test_ff3_ols():
    m=[0,1,0,1,2,3]; smb=[1,0,1,0,1,-1]; hml=[0,1,2,0,-1,1]
    y=[.01+.5*m[i]+.2*smb[i]-.1*hml[i] for i in range(6)]
    out=fama_french_three_factor(y,m,smb,hml); assert out['status']=='ESTIMATED_OLS' and out['market_beta']==pytest.approx(.5)
def test_black_litterman_posterior():
    out=black_litterman_posterior([.05,.06],[[.04,0],[0,.09]],.05,[.02],[[1,0]],[[.01]])
    assert len(out['posterior_returns'])==2 and out['method']=='BLACK_LITTERMAN'
def test_factor_style_allocation():
    from src.portfolio.analytics import factor_style_allocation
    assert factor_style_allocation({'A':.5,'B':.5},{'A':{'value':1},'B':{'value':-1}})['value']==pytest.approx(0)
def test_invalid_return_lengths():
    with pytest.raises(ValueError): covariance_matrix({'A':[1,2], 'B':[1]})

def test_non_finite_return_series_are_rejected():
    with pytest.raises(ValueError):
        capm_beta([0.01, float("nan"), 0.02], [0.01, 0.02, 0.03])


def test_boolean_or_negative_weights_are_rejected():
    with pytest.raises(ValueError):
        active_share({"A": True, "B": 0.0}, {"A": 0.5, "B": 0.5})
    with pytest.raises(ValueError):
        active_share({"A": -0.1, "B": 1.1}, {"A": 0.5, "B": 0.5})


def test_tracking_error_requires_positive_annualization_factor():
    with pytest.raises(ValueError):
        tracking_error([1, 2, 3], [1, 2, 3], periods_per_year=0)
