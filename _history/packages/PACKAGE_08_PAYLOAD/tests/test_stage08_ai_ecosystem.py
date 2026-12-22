from src.ai_ecosystem import all_components, categories, get_component, plan_profile
from src.ai_ecosystem.modeling import chronological_holdout, fit_optional_estimator
import pytest

def test_full_inventory_categories_and_unique_ids():
    items=all_components()
    assert len(categories())==18
    assert len(items)>=170
    assert len({x["id"] for x in items})==len(items)
    assert any(x["name"]=="ONNX Runtime" for x in items)  # duplicates retain independent IDs

def test_required_catalog_entries_present():
    for name in ["PyTorch","XGBoost","LangGraph","Qdrant","TimesFM","SHAP","NIST AI RMF","FLUX.1","NVIDIA CUDA Toolkit"]:
        assert get_component(name)

def test_termux_profile_never_bulk_installs():
    p=plan_profile("termux_core")
    assert p["install"]==[] and p["automatic_install"] is False

def test_linux_profiles_are_explicit_and_separate():
    assert "transformers" in plan_profile("linux_nlp")["install"]
    assert "torch" in plan_profile("linux_cuda")["install"]

def test_chronological_split_no_shuffle():
    x=chronological_holdout([[i] for i in range(10)],list(range(10)),.2)
    assert x["train_indices"]==list(range(8))
    assert x["test_indices"]==[8,9]
    assert x["leakage_guard"] is True

def test_invalid_chronological_split_rejected():
    with pytest.raises(ValueError): chronological_holdout([1,2],[1],.2)

def test_optional_estimator_contract():
    class M:
        def fit(self,X,y): self.v=sum(y)/len(y); return self
        def predict(self,X): return [self.v for _ in X]
    out=fit_optional_estimator(M(),[[1],[2]],[1,2],[[3]])
    assert out["fit_status"]=="completed" and out["predictions"]==[1.5]
