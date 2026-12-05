"""Separate, frozen-protocol forward-time research. Does not change the app pipeline."""
from pathlib import Path
import argparse
import importlib.metadata
import json
import os
import time

os.environ.setdefault('OMP_NUM_THREADS', '4')
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

import telemetry_failure_modeling as legacy
from final_bda.features import validate_features
from final_bda.model_improvement import scored, budget_threshold, capacity_decisions

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / 'docs/roc_auc_06'
WORK = ROOT / 'outputs/roc_auc_06_v1'
ART = ROOT / 'artifacts/roc_auc_06_v1'
SEED = 42


def td(days):
    return pd.Timedelta(days, unit='D')


def folds(origin):
    """Seven-day targets; purge train → inner validation → outer assessment."""
    origin = pd.Timestamp(origin)
    return [{'id': i + 1, 'train_cutoffs': [origin + td(d) for d in range(7, outer - 27, 7)],
             'validation_cutoff': origin + td(outer - 14), 'outer_cutoff': origin + td(outer)}
            for i, outer in enumerate(range(42, 78, 7))]


def new_features(raw, cutoff, metadata):
    cutoff = pd.Timestamp(cutoff)
    past = raw.loc[raw.timestamp.lt(cutoff) & raw.timestamp.ge(cutoff - td(60))].copy()
    past = past.sort_values(['node_id', 'timestamp'], kind='stable')
    past['warn'] = past.level.eq('warn').astype(float)
    past['event'] = past.level.isin(['warn', 'error']).astype(float)
    g = past.groupby('node_id')
    out = pd.DataFrame(index=g.size().index)
    global_rate = float(past.event.mean())
    count = g.size()
    out['memory_smoothed_risk60'] = (g.event.sum() + 20 * global_rate) / (count + 20)
    out['memory_event_rate60'] = g.event.mean()
    out['memory_measurements60'] = count
    recent = past.loc[past.timestamp.ge(cutoff - td(7))].groupby('node_id')
    middle = past.loc[past.timestamp.ge(cutoff - td(14)) & past.timestamp.lt(cutoff - td(7))].groupby('node_id')
    out['memory_density_acceleration'] = recent.size().reindex(out.index, fill_value=0) - middle.size().reindex(out.index, fill_value=0)
    out['memory_warn_acceleration'] = recent.warn.mean().reindex(out.index).fillna(global_rate) - middle.warn.mean().reindex(out.index).fillna(global_rate)
    p14 = past.loc[past.timestamp.ge(cutoff - td(14))].groupby('node_id')
    out['memory_event_rate14'] = p14.event.mean()
    out['memory_measurements14'] = p14.size()
    warning = past.loc[past.warn.eq(1)].groupby('node_id').timestamp.max()
    out['memory_days_since_warn60'] = ((cutoff - warning).dt.total_seconds() / 86400).reindex(out.index).fillna(61)
    past['_week'] = ((cutoff - past.timestamp).dt.total_seconds() / (7 * 86400)).astype(int)
    event_weeks = past.loc[past.event.eq(1)].groupby('node_id')._week.nunique()
    out['memory_recurrence60'] = event_weeks.reindex(out.index, fill_value=0) / g._week.nunique()
    past['_gap'] = g.timestamp.diff().dt.total_seconds() / 86400
    gap = past.groupby('node_id')._gap.agg(['mean', 'std'])
    out['memory_gap_cv60'] = gap['std'] / gap['mean'].where(gap['mean'].gt(0))
    age = (cutoff - past.timestamp).dt.total_seconds() / 86400
    for column in ['load_pct', 'latency_ms', 'error_rate', 'warn']:
        for half in [2, 7, 21]:
            weights = np.exp2(-age / half).where(past[column].notna(), 0)
            weighted = (past[column].fillna(0) * weights).groupby(past.node_id).sum()
            out[f'ema_{column}_h{half}'] = weighted / weights.groupby(past.node_id).sum().replace(0, np.nan)
        out[f'ema_{column}_fast_slow'] = out[f'ema_{column}_h2'] - out[f'ema_{column}_h21']
        out[f'ema_{column}_last_deviation'] = g[column].last() - out[f'ema_{column}_h21']
    # Earliest public dictionary only; teacher/reference tables are not model inputs.
    meta = metadata.set_index('node_id')
    joined = past.join(meta[['node_type', 'region_id']], on='node_id', validate='many_to_one')
    region = joined.groupby('region_id')[['load_pct', 'latency_ms', 'error_rate', 'event']].mean()
    node_region = out.index.to_series().map(meta.region_id)
    for col in ['load_pct', 'latency_ms', 'error_rate']:
        baseline = node_region.map(region[col])
        out[f'peer_{col}_relative'] = (g[col].mean() - baseline) / baseline.abs().clip(lower=1e-8)
    out['peer_event_rate'] = node_region.map(region.event)
    types = out.index.to_series().map(meta.node_type)
    for value in ['BS', 'OLT', 'SW', 'CORE']:
        out[f'peer_type_{value}'] = types.eq(value).astype(float)
    return out.replace([np.inf, -np.inf], np.nan).astype(float)


def target(raw, nodes, cutoff, horizon, severity):
    cutoff = pd.Timestamp(cutoff)
    levels = ['warn', 'error'] if severity == 'combined' else [severity]
    future = raw.loc[raw.timestamp.ge(cutoff) & raw.timestamp.lt(cutoff + td(horizon)) & raw.level.isin(levels)]
    return nodes.isin(set(future.node_id)).astype('int8').to_numpy()


def estimator(kind):
    imputer = SimpleImputer(strategy='median', add_indicator=True, keep_empty_features=True)
    if kind == 'lr':
        return make_pipeline(imputer, StandardScaler(), LogisticRegression(C=.1, class_weight='balanced', max_iter=1500, random_state=SEED))
    if kind == 'hgb':
        return make_pipeline(imputer, HistGradientBoostingClassifier(max_iter=80, learning_rate=.05, max_depth=3,
            min_samples_leaf=100, l2_regularization=10, class_weight='balanced', early_stopping=False, random_state=SEED))
    if kind == 'rf':
        return make_pipeline(imputer, RandomForestClassifier(n_estimators=60, max_depth=6, min_samples_leaf=100,
            class_weight='balanced', max_features='sqrt', random_state=SEED, n_jobs=4))
    return legacy.xgb_model({'n_estimators':100, 'max_depth':2, 'learning_rate':.05, 'min_child_weight':50,
        'subsample':.85, 'colsample_bytree':.85, 'reg_lambda':20., 'scale_pos_weight':1.}, legacy.CONFIG)


def alerting(frame, score, thresholds):
    result = {'default_0.5': scored(frame.target, score, .5)}
    for budget, threshold in thresholds.items():
        result[f'val_budget_{budget}'] = scored(frame.target, score, threshold)
        result[f'capacity_{budget}'] = legacy.decision_metrics(frame.target, capacity_decisions(frame, score, int(budget)))
    return result


def baseline():
    f = validate_features(pd.read_parquet(ROOT / 'data/features.parquet'))
    val = f.loc[f.split.eq('validation')].reset_index(drop=True)
    test = f.loc[f.split.eq('test')].reset_index(drop=True)
    reference = json.loads((ROOT / 'docs/reference/evaluation.json').read_text())
    xgb = joblib.load(ROOT / 'processed/telemetry_failure/xgb_tuned.joblib')
    lr = joblib.load(ROOT / 'artifacts/model_improvement_v1/selected_model.joblib')
    oldp = xgb.predict_proba(test[legacy.FEATURES])[:, 1]
    lrp = lr['model'].predict_proba(test[lr['features']])[:, 1]
    saved = pd.read_parquet(ROOT / 'artifacts/model_improvement_v1/test_predictions.parquet')
    np.testing.assert_array_equal(saved.row_id, test.row_id)
    np.testing.assert_allclose(saved.baseline_score, oldp, atol=1e-12, rtol=0)
    np.testing.assert_allclose(saved.selected_score, lrp, atol=1e-12, rtol=0)
    threshold = reference['threshold']['threshold']
    actual = scored(test.target, oldp, threshold)
    for key in ['roc_auc', 'average_precision', 'TP', 'FP', 'FN', 'TN', 'precision', 'recall', 'f1']:
        assert actual[key] == reference['threshold']['test'][key], key
    parts = []
    for name in ['train', 'validation', 'test']:
        p = f.loc[f.split.eq(name)]
        parts.append({'split':name, 'rows':len(p), 'positives':int(p.target.sum()), 'negatives':int((p.target==0).sum()),
            'first_cutoff':p.cutoff.min(), 'last_cutoff':p.cutoff.max(), 'label_end':p.label_end.max(), 'history_start':p.history_start.min()})
    manifest = {'data_sha256':legacy.sha256(ROOT / 'data/features.parquet'), 'dvc':(ROOT/'data/features.parquet.dvc').read_text(),
        'schema':{c:str(t) for c,t in f.dtypes.items()}, 'features':legacy.FEATURES, 'target':'future WARN/ERROR, [cutoff, cutoff+7d)',
        'seed':42, 'splits':parts, 'XGBoost':actual, 'LR_candidate':scored(test.target, lrp, lr['thresholds']['20']),
        'xgb_params':xgb.get_params(deep=True), 'lr_params':lr['model'].get_params(deep=True),
        'test_reuse':'historical test inspected repeatedly; not independent',
        'versions':{n:importlib.metadata.version(n) for n in ['numpy','pandas','scikit-learn','xgboost','pyarrow']}}
    legacy.dump(DOC / 'baseline_manifest.json', manifest)
    print('Baseline verified against real saved predictions.', flush=True)
    return f


def build_research_data(raw, historical):
    metadata = pd.read_csv(ROOT / 'dataset/raw/dictionaries/nodes_snapshot_2025-10-01.csv')
    origin = raw.timestamp.min().floor('D')
    frames = []
    for day in range(7, 78, 7):
        cutoff = origin + td(day)
        frame = legacy.build_snapshot(raw, cutoff)
        extra = new_features(raw, cutoff, metadata)
        frame = frame.merge(extra, left_on='node_id', right_index=True, how='left', validate='one_to_one')
        for horizon in [1, 3, 7]:
            for severity in ['combined', 'warn', 'error']:
                frame[f'y_{severity}_{horizon}'] = target(raw, frame.node_id, cutoff, horizon, severity)
        assert np.array_equal(frame.target, frame.y_combined_7)
        frames.append(frame)
        print('Built cutoff', str(cutoff.date()), len(frame), flush=True)
    frame = pd.concat(frames, ignore_index=True)
    # Primary population and labels are exactly the historical task on its existing cutoffs.
    indexed = frame.set_index('row_id')
    for col in [*legacy.FEATURES, 'target', 'future_events', 'future_measurements']:
        np.testing.assert_allclose(indexed.loc[historical.row_id, col].to_numpy(dtype=float), historical[col].to_numpy(dtype=float), equal_nan=True, atol=0, rtol=0)
    groups = {'original':list(legacy.FEATURES)}
    for group in ['memory', 'ema', 'peers']:
        prefix = 'peer_' if group == 'peers' else group + '_'
        groups[group] = list(legacy.FEATURES) + [c for c in frame if c.startswith(prefix)]
    groups['all'] = list(dict.fromkeys(c for group in ['memory','ema','peers'] for c in groups[group]))
    forbidden = {'target','node_id','node_code','row_id','split','cutoff','region_id','label_end','history_start','hist_min','hist_max'}
    assert not forbidden.intersection(groups['all'])
    assert not any(c.startswith(('future_', 'label_', 'y_')) for c in groups['all'])
    frame.to_parquet(WORK / 'snapshots.parquet', index=False)
    legacy.dump(DOC / 'feature_schema.json', {'groups':groups, 'schema':{c:str(t) for c,t in frame.dtypes.items()},
        'snapshots_sha256':legacy.sha256(WORK / 'snapshots.parquet'),
        'old_experiment_review':'Existing 15 and previous 50 inspected. Repeated short/median/range30 features omitted. New directions are 60d shrinkage, recurrence, EMA and public peer groups.'})
    return frame, groups


def run():
    if (DOC / 'results.json').exists():
        raise RuntimeError('Completed experiment must not be overwritten.')
    protocol = json.loads((DOC / 'protocol.json').read_text())
    protocol_hash = legacy.sha256(DOC / 'protocol.json')
    assert protocol['selection_metric'].startswith('inner validation ROC-AUC')
    legacy.dump(DOC / 'code_manifest.json', {str(p.relative_to(ROOT)):legacy.sha256(p) for p in
        [Path(__file__), ROOT/'scripts/prepare_roc_auc_06.py']})
    for p in [WORK, ART]:
        p.mkdir(exist_ok=True, parents=True)
    historical = baseline()
    source = WORK / 'source'
    source.mkdir(exist_ok=True)
    raw, profile = legacy.load_data(ROOT / 'dataset', source)
    raw.to_parquet(WORK / 'raw.parquet', index=False)
    frame, groups = build_research_data(raw, historical)
    definitions = [('lr_original','lr','original'), ('lr_memory','lr','memory'), ('lr_ema','lr','ema'),
        ('lr_peers','lr','peers'), ('lr_all','lr','all'), ('hgb_original','hgb','original'),
        ('hgb_all','hgb','all'), ('xgb_original','xgb','original'), ('xgb_all','xgb','all'), ('rf_all','rf','all')]
    assert [x[0] for x in definitions] == protocol['candidates']
    plan = folds(raw.timestamp.min().floor('D'))
    legacy.dump(DOC / 'fold_definitions.json', plan)
    searches, results, predictions, secondary, selections = [], [], [], [], []
    for fold in plan:
        train = frame.loc[frame.cutoff.isin(fold['train_cutoffs'])].copy().reset_index(drop=True)
        val = frame.loc[frame.cutoff.eq(fold['validation_cutoff'])].copy().reset_index(drop=True).assign(split='validation')
        outer = frame.loc[frame.cutoff.eq(fold['outer_cutoff'])].copy().reset_index(drop=True)
        assert train.label_end.max() <= val.history_start.min()
        assert val.label_end.max() <= outer.history_start.min()
        assert len(set(train.row_id) & set(outer.row_id)) == 0
        trained, val_scores, rows = {}, {}, []
        for name, kind, group in definitions:
            model = estimator(kind)
            tick = time.perf_counter()
            with threadpool_limits(limits=4):
                model.fit(train[groups[group]], train.target)
                vp = model.predict_proba(val[groups[group]])[:,1]
            row = {'fold':fold['id'], 'candidate':name, 'group':group, 'fit_seconds':time.perf_counter()-tick,
                   'validation':scored(val.target, vp), 'parameters':model.get_params(deep=True)}
            trained[name] = model
            val_scores[name] = vp
            rows.append(row)
        winner = max(rows, key=lambda x:(x['validation']['roc_auc'], x['validation']['average_precision']))
        selected = winner['candidate']
        thresholds = {str(b):budget_threshold(val, val_scores[selected], b) for b in [10,20,50]}
        frozen = {'fold':fold, 'winner':winner, 'thresholds':thresholds, 'protocol_sha256':protocol_hash,
                  'selection_splits':['train','inner_validation'], 'outer_used':False}
        # Write selection BEFORE any candidate's outer predictions are calculated.
        frozen_path = DOC / f'selection_fold_{fold["id"]}.json'
        legacy.dump(frozen_path, frozen)
        selections.append(legacy.sha256(frozen_path))
        columns = groups[winner['group']]
        with threadpool_limits(limits=4):
            score = trained[selected].predict_proba(outer[columns])[:,1]
        payload = {'model':trained[selected], 'features':columns, 'thresholds':thresholds,
                   'fold':fold, 'protocol_sha256':protocol_hash}
        model_path = ART / f'fold_{fold["id"]}.joblib'
        joblib.dump(payload, model_path)
        restored = joblib.load(model_path)
        with threadpool_limits(limits=4):
            np.testing.assert_array_equal(score, restored['model'].predict_proba(outer[columns])[:,1])
        base_scores = {}
        base_ops = {}
        # Two fixed controls declared before all assessment, not an outer leaderboard.
        for name in ['lr_original', 'xgb_original']:
            with threadpool_limits(limits=4):
                bp = trained[name].predict_proba(outer[groups['original']])[:,1]
            base_scores[name] = bp
            bt = {str(b):budget_threshold(val, val_scores[name], b) for b in [10,20,50]}
            base_ops[name] = alerting(outer, bp, bt)
        pred = outer[['row_id','node_id','node_code','cutoff','target']].copy()
        pred['fold'] = fold['id']; pred['selected_score'] = score
        for name, bp in base_scores.items():
            pred[name+'_score'] = bp
        pred['threshold20'] = thresholds['20']
        predictions.append(pred)
        seen = outer.node_id.isin(set(train.node_id)).to_numpy()
        subgroups = {}
        for name, mask in [('seen',seen), ('unseen',~seen)]:
            y = outer.target.to_numpy()[mask]
            subgroups[name] = {'n':int(mask.sum()), 'positives':int(y.sum()),
                'metrics':scored(y,score[mask],thresholds['20']) if y.sum()>=20 and (1-y).sum()>=20 else None}
        result = {'fold':fold['id'], 'cutoff':fold['outer_cutoff'], 'selected':selected,
            'selected_metrics':scored(outer.target, score, thresholds['20']),
            'operational':alerting(outer,score,thresholds), 'controls':base_ops,
            'inner_best_auc':winner['validation']['roc_auc'],
            'counts':{k:{'n':len(x),'positive':int(x.target.sum()),'negative':int((x.target==0).sum())} for k,x in [('train',train),('validation',val),('outer',outer)]},
            'seen_unseen':subgroups,
            'node_persistence':{'historical_risk_future_pearson':outer.memory_smoothed_risk60.corr(outer.target),
                                'historical_event_rate_future_pearson':outer.memory_event_rate60.corr(outer.target)}}
        results.append(result); searches.extend(rows)
        legacy.dump(DOC / 'validation_search.json', searches)
        legacy.dump(DOC / 'outer_folds.json', results)
        print('Fold',fold['id'],str(fold['outer_cutoff'].date()),selected,'outer AUC',result['selected_metrics']['roc_auc'],flush=True)
        for severity in ['combined','warn','error']:
            for horizon in [1,3,7]:
                label = f'y_{severity}_{horizon}'
                counts = {k:int(x[label].sum()) for k,x in [('train',train),('validation',val),('outer',outer)]}
                row = {'fold':fold['id'], 'severity':severity, 'horizon':horizon, 'positives':counts,
                       'fixed_model':'LR original C=.1, not selected by outer or horizon'}
                if min(counts.values()) < 20:
                    row.update(status='NOT RELIABLY EVALUABLE', reason='fewer than20 positives in at least one split; no ROC-AUC reported')
                else:
                    model = estimator('lr')
                    with threadpool_limits(limits=4):
                        model.fit(train[groups['original']],train[label])
                        vp = model.predict_proba(val[groups['original']])[:,1]
                        sp = model.predict_proba(outer[groups['original']])[:,1]
                    threshold = budget_threshold(val.assign(target=val[label]),vp,20)
                    row.update(status='SEPARATE TASK',validation=scored(val[label],vp,threshold),outer=scored(outer[label],sp,threshold))
                secondary.append(row)
    predicted = pd.concat(predictions,ignore_index=True)
    predicted.to_parquet(ART / 'outer_predictions.parquet',index=False)
    legacy.dump(DOC / 'secondary_tasks.json',secondary)
    diagnostics = {'source_profile':profile, 'coverage_end_exclusive':raw.timestamp.max().floor('D')+td(1),
        'future_days_after_original_labels':int((raw.timestamp.max().floor('D')+td(1)-historical.label_end.max()).days),
        'independent_holdout':False, 'late_delivery_limitation':'no ingest_ts; event-time correctness only',
        'confirmed_incidents':False, 'feature_statistics':{}}
    for group in ['memory','ema','peers']:
        diagnostics['feature_statistics'][group] = {c:{'missing_fraction':float(frame[c].isna().mean()),'nunique':int(frame[c].nunique())}
            for c in groups[group] if c not in legacy.FEATURES}
    legacy.dump(DOC / 'target_diagnostics.json',diagnostics)
    chosen_auc = np.array([x['selected_metrics']['roc_auc'] for x in results])
    baseline_auc = np.array([x['controls']['lr_original']['default_0.5']['roc_auc'] for x in results])
    rng = np.random.default_rng(SEED)
    sample = rng.integers(0,len(results),(2000,len(results)))
    gain = (chosen_auc-baseline_auc)[sample].mean(axis=1)
    mean_ci = np.quantile(chosen_auc[sample].mean(axis=1),[.025,.975])
    gain_ci = np.quantile(gain,[.025,.975])
    ratios = [x['selected_metrics']['average_precision']/x['selected_metrics']['prevalence'] for x in results]
    chosen_cap = [x['operational']['capacity_20'] for x in results]
    baseline_cap = [x['controls']['lr_original']['capacity_20'] for x in results]
    success = bool(chosen_auc.mean()>=.60 and (chosen_auc>=.58).sum()>=5 and gain_ci[0]>0 and sum(x>=1.2 for x in ratios)>=5
        and sum(x['FP'] for x in chosen_cap)<=sum(x['FP'] for x in baseline_cap)
        and sum(x['TP'] for x in chosen_cap)>=sum(x['TP'] for x in baseline_cap))
    summary = {'protocol_sha256':protocol_hash, 'selection_file_hashes':selections,
        'outer_mean_auc':float(chosen_auc.mean()), 'outer_std_auc':float(chosen_auc.std(ddof=1)),
        'outer_mean_auc_95pct_week_resampling':mean_ci, 'paired_mean_gain_vs_lr_95pct':gain_ci,
        'outer_mean_ap':float(np.mean([x['selected_metrics']['average_precision'] for x in results])),
        'mean_ap_to_prevalence_ratio':float(np.mean(ratios)), 'highest_inner_validation_auc':max(x['validation']['roc_auc'] for x in searches),
        'robust_success':success, 'independent_holdout':False, 'pipeline_changed':False,
        'uncertainty_limitation':'six weekly folds are few and training sets overlap; percentile intervals descriptive, not independent future confirmation',
        'fixed_capacity20_totals':{'TP':sum(x['TP'] for x in chosen_cap),'FP':sum(x['FP'] for x in chosen_cap), 'FN':sum(x['FN'] for x in chosen_cap)},
        'baseline_lr_capacity20_totals':{'TP':sum(x['TP'] for x in baseline_cap),'FP':sum(x['FP'] for x in baseline_cap),'FN':sum(x['FN'] for x in baseline_cap)}}
    assert protocol_hash == legacy.sha256(DOC / 'protocol.json')
    legacy.dump(DOC / 'results.json',summary)
    legacy.dump(DOC / 'artifact_manifest.json',{str(p.relative_to(ROOT)):legacy.sha256(p) for p in ART.iterdir()})
    print('Completed frozen research:',summary,flush=True)


if __name__ == '__main__':
    run()
