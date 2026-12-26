import pytest
from src.ai_ecosystem import all_components, categories, get_component, get_components_by_name, plan_profile, validate_inventory, roadmap_coverage
from src.ai_ecosystem.modeling import fit_optional_estimator, dataset_fingerprint, model_card
from src.ai_ecosystem.evaluation.splits import chronological_holdout, walk_forward_splits, purged_time_splits
from src.ai_ecosystem.evaluation.metrics import regression_metrics, classification_metrics
from src.ai_ecosystem.evaluation.drift import assess_drift
from src.ai_ecosystem.evaluation.monitoring import evaluate_model_health
from src.ai_ecosystem.evaluation.drift import population_stability_index, mean_shift
from src.ai_ecosystem.features.selection import variance_filter, correlation_prune

def test_catalog_is_complete_and_ids_are_unique():
 items=all_components(); assert len(items)==211; assert len(categories())==18; assert len({x['id'] for x in items})==211; assert len(roadmap_coverage())==22; assert validate_inventory()['unique_ids']; assert validate_inventory()['missing_required_metadata_ids']==[]

def test_duplicate_names_keep_independent_ids():
 matches=get_components_by_name('ONNX Runtime'); assert len(matches)>=2; assert len({x['id'] for x in matches})==len(matches)

def test_required_ecosystem_entries_resolve():
 for name in ['PyTorch','XGBoost','LangGraph','Qdrant','TimesFM','SHAP','NIST AI RMF','FLUX.1','NVIDIA CUDA Toolkit']: assert get_component(name)['name']==name

def test_runtime_profiles_are_separate_and_no_auto_install():
 for profile in ['termux_arm64','linux_cpu','linux_gpu','cloud']:
  plan=plan_profile(profile); assert plan['automatic_install'] is False; assert plan['requires_operator_review'] is True
 assert plan_profile('termux_arm64')['policy']=='core_only_no_bulk_install'

def test_chronological_split_preserves_order():
 out=chronological_holdout([[i] for i in range(10)],list(range(10)),0.2); assert out['train_indices']==list(range(8)); assert out['test_indices']==[8,9]; assert out['leakage_guard'] is True

def test_walk_forward_and_purged_splits_do_not_leak():
 folds=walk_forward_splits(20,min_train_size=8,test_size=3); assert folds
 for f in folds: assert max(f['train_indices']) < min(f['test_indices'])
 assert len(purged_time_splits(30,n_splits=3,embargo=1))==3

def test_optional_estimator_and_metrics_contract():
 class MeanRegressor:
  def fit(self,X,y): self.mean=sum(y)/len(y); return self
  def predict(self,X): return [self.mean for _ in X]
 out=fit_optional_estimator(MeanRegressor(),[[1],[2],[3]],[1.,2.,3.],[[4],[5]]); assert out['fit_status']=='completed'; assert len(out['predictions'])==2
 assert regression_metrics([1,2],[1,3])['mae']==0.5; assert classification_metrics([1,0],[1,1])['accuracy']==0.5

def test_dataset_fingerprint_and_model_card_are_traceable():
 digest=dataset_fingerprint([[1],[2]],[3,4]); assert len(digest)==64
 card=model_card(model_name='baseline',model_version='1',task='regression',feature_names=['x'],parameters={},dataset_hash=digest); assert card['dataset_hash']==digest

def test_feature_selection_and_drift_diagnostics():
 vf=variance_filter([[1,2],[1,4],[1,6]]); assert 'selected_indices' in vf
 cp=correlation_prune([[1,2],[2,4],[3,6]],threshold=0.9); assert 'selected_indices' in cp
 assert population_stability_index([1,2,3,4],[1,2,3,5]) >= 0; assert mean_shift([1,2,3],[2,3,4])['standardized_mean_shift'] > 0


def test_evaluation_metrics_and_drift_reject_boolean_or_invalid_thresholds():
 import pytest
 with pytest.raises(ValueError):
  regression_metrics([1, True], [1, 2])
 with pytest.raises(ValueError):
  regression_metrics([1, float("nan")], [1, 2])
 with pytest.raises(ValueError):
  assess_drift([1, 2], [1, 2], psi_warning=0.3, psi_critical=0.2)
 with pytest.raises(ValueError):
  assess_drift([1, 2], [1, 2], mean_shift_warning=True)


def test_model_monitoring_distinguishes_missing_metrics_from_healthy():
 result = evaluate_model_health(
  reference_features={"close": [1, 2, 3]},
  current_features={"close": [1, 2, 3]},
  max_error_rate=0.1,
 )
 assert result["status"] == "awaiting_metrics"
 assert result["not_evaluated"] == ["observed_error_rate"]
 with pytest.raises(ValueError):
  evaluate_model_health(
   reference_features={"close": [1, 2, 3]},
   current_features={"close": [1, 2, 3]},
   max_error_rate=float("nan"),
   observed_error_rate=0.0,
  )
