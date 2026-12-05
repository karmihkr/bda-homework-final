"""Сверка отчёта с реальными моделями, score и validation-порогами."""
from pathlib import Path
import hashlib
import json
import sys
import joblib
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import telemetry_failure_modeling as legacy
from final_bda.features import validate_features
from final_bda.model_improvement import scored, operating, budget_threshold

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/model_improvement'
ART=ROOT/'artifacts/model_improvement_v1'


def check():
    report=json.loads((DOC/'evaluation.json').read_text())
    for path,expected in json.loads((DOC/'preserved_before.json').read_text()).items():
        assert legacy.sha256(ROOT/path)==expected, f'Исторический файл изменён: {path}'
    for path,expected in json.loads((DOC/'artifact_manifest.json').read_text()).items():
        assert legacy.sha256(ROOT/path)==expected, f'Артефакт эксперимента изменён: {path}'
    f=validate_features(pd.read_parquet(ROOT/'data/features.parquet'))
    test=f.loc[f.split.eq('test')].reset_index(drop=True)
    val=f.loc[f.split.eq('validation')].reset_index(drop=True)
    saved=pd.read_parquet(ART/'test_predictions.parquet')
    vp=pd.read_parquet(ART/'validation_predictions.parquet')
    pd.testing.assert_series_equal(saved.row_id,test.row_id)
    assert np.array_equal(saved.target,test.target)
    payload=joblib.load(ART/'selected_model.joblib')
    if set(payload['features']) <= set(f):
        enhanced=f
    else:
        enhanced=pd.read_parquet(ROOT/'outputs/model_improvement_v1/features_enhanced.parquet')
    ep=enhanced.set_index('row_id')
    p=payload['model'].predict_proba(ep.loc[test.row_id,payload['features']])[:,1]
    pval=payload['model'].predict_proba(ep.loc[val.row_id,payload['features']])[:,1]
    np.testing.assert_allclose(p,saved.selected_score,rtol=0,atol=1e-12)
    np.testing.assert_allclose(pval,vp.selected_score,rtol=0,atol=1e-12)
    original=joblib.load(ROOT/'processed/telemetry_failure/xgb_tuned.joblib')
    old=original.predict_proba(test[legacy.FEATURES])[:,1]
    np.testing.assert_allclose(old,saved.baseline_score,rtol=0,atol=1e-12)
    oldval=original.predict_proba(val[legacy.FEATURES])[:,1]
    np.testing.assert_allclose(oldval,vp.baseline_score,rtol=0,atol=1e-12)
    old_thresholds={str(b):budget_threshold(val,oldval,b) for b in [10,20,50]}
    assert old_thresholds==report['thresholds_baseline']
    assert scored(test.target,old,old_thresholds['20'])==report['baseline_saved_linux']
    assert operating(test,old,old_thresholds)==report['operational_baseline']
    fresh=joblib.load(ART/'fresh_baseline_models.joblib')['XGBoost tuned']
    freshp=fresh.predict_proba(test[legacy.FEATURES])[:,1]
    bp=pd.read_parquet(ART/'baseline_predictions.parquet')
    pd.testing.assert_series_equal(bp.row_id,test.row_id)
    np.testing.assert_allclose(freshp,bp.fresh_local_score,rtol=0,atol=1e-12)
    np.testing.assert_allclose(old,bp.saved_linux_score,rtol=0,atol=1e-12)
    assert scored(test.target,freshp,report['baseline_fresh_local']['threshold'])==report['baseline_fresh_local']
    for b in [10,20,50]:
        t=budget_threshold(val,pval,b)
        assert t==payload['thresholds'][str(b)]
        assert scored(val.target,pval,t)['alerts_per_1000']<=b+1e-12
    actual=scored(test.target,p,payload['thresholds']['20'])
    assert actual==report['selected_challenger']
    assert operating(test,p,payload['thresholds'])==report['operational_selected']
    assert legacy.sha256(DOC/'selection_frozen.json')==report['selection_frozen_sha256']
    frozen=json.loads((DOC/'selection_frozen.json').read_text())
    assert not frozen['test_used_for_selection'] and frozen['model_fit_splits']==['train']
    candidates=json.loads((DOC/'validation_candidates.json').read_text())
    assert len(candidates)==10
    assert max(candidates,key=lambda x:x['validation']['average_precision'])['name']==report['selected_name']
    # Уже имевшаяся LR: дополнительное сравнение baseline, без нового выбора модели.
    lr=joblib.load(ROOT/'processed/telemetry_failure/logistic.joblib')
    lrval=lr.predict_proba(val[legacy.FEATURES])[:,1];lrtest=lr.predict_proba(test[legacy.FEATURES])[:,1]
    ts={str(b):budget_threshold(val,lrval,b) for b in [10,20,50]}
    legacy.dump(DOC/'existing_lr_baseline.json',{'test':scored(test.target,lrtest,ts['20']),
        'operational':operating(test,lrtest,ts),'validation_thresholds':ts,
        'meaning':'Already present historical LR C=1, not a new improvement or test-selected candidate'})
    train=f.loc[f.split.eq('train')]
    trainp=payload['model'].predict_proba(ep.loc[train.row_id,payload['features']])[:,1]
    legacy.dump(DOC/'selected_train_diagnostic.json',{'metrics':scored(train.target,trainp,payload['thresholds']['20']),
        'meaning':'Training diagnostic only; not a claim about generalization'})
    results={'saved_model_prediction_match':'PASS','baseline_metrics_reproduced':'PASS',
        'baseline_all_operational_policies_recomputed':'PASS','artifact_manifest_hashes':'PASS',
        'fresh_baseline_predictions_and_metrics':'PASS',
        'feature_schema_and_temporal_guards':'PASS','frozen_validation_only_selection':'PASS',
        'thresholds_and_operational_counts':'PASS','historical_artifact_hashes_unchanged':'PASS',
        'no_new_untouched_7day_holdout':'BLOCKED: only 6 future days available; original test already inspected',
        'main_pipeline_model_change':'NOT RUN: promotion criteria unmet; original pipeline retained'}
    legacy.dump(DOC/'verification.json',results)
    print('PASS: models → saved predictions → metrics; validation thresholds; preserved DVC and historical artifacts')


if __name__=='__main__':
    check()
