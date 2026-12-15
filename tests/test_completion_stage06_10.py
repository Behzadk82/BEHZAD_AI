import pytest
from src.quant_ai_sentiment.engine import standardize_features

def test_standardize_fit_flag_and_reuse_training_parameters():
    fit = standardize_features([[1, 10], [3, 30]])
    assert fit['fit_on_supplied_rows'] is True
    reused = standardize_features([[5, 50]], means=fit['means'], scales=fit['scales'])
    assert reused['fit_on_supplied_rows'] is False
    assert reused['values'] == [[3.0, 3.0]]

def test_standardize_requires_means_and_scales_together():
    with pytest.raises(ValueError):
        standardize_features([[1, 2]], means=[1, 2])
