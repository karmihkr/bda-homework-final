"""Frozen simulator study: pilot, all validation selections, then untouched test."""
from pathlib import Path
import json
import time
import importlib.metadata
import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from xgboost import XGBClassifier
from threadpoolctl import threadpool_limits
import telemetry_failure_modeling as legacy
from final_bda.model_improvement import scored,budget_threshold,capacity_decisions
from .simulator import CONFIG,generate
from .features import build

ROOT=Path(__file__).resolve().parents[2]
DOC=ROOT/'docs/telemetry_v2'
WORK=ROOT/'outputs/telemetry_v2'
ART=ROOT/'artifacts/telemetry_v2'
NAMES=CONFIG['candidate_names']


def model(name):
    if name.startswith('lr'):
        return make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),StandardScaler(),
            LogisticRegression(C=1 if name=='lr_C1' else .1,max_iter=1500,random_state=42))
    regular=name=='xgb_regularized'
    return make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),XGBClassifier(
        n_estimators=120 if regular else 80,max_depth=2 if regular else 3,learning_rate=.05 if regular else .1,
        min_child_weight=40 if regular else 1,reg_lambda=15 if regular else 1,
        subsample=.85,colsample_bytree=.85,objective='binary:logistic',eval_metric='logloss',
        tree_method='hist',n_jobs=4,random_state=42))


def operations(frame,p,thresholds):
    out={'default_0.5':scored(frame.target,p,.5)}
    for b,t in thresholds.items():
        out[f'val_budget_{b}']=scored(frame.target,p,t)
        out[f'capacity_{b}']=legacy.decision_metrics(frame.target,capacity_decisions(frame,p,int(b)))
    return out


def validate_simulation(raw,events,audit):
    assert raw.timestamp.is_monotonic_increasing and not raw.duplicated(['node_id','timestamp']).any()
    assert events.incident_id.is_unique and events.recovery_timestamp.gt(events.timestamp).all()
    assert raw.load_pct.between(0,100).all() and raw.error_rate.between(0,1).all()
    assert raw.latency_ms.gt(0).all()
    assert events.scenario.eq('gradual').any() and events.scenario.eq('sudden').any()
    assert events.timestamp.dt.to_period('W').nunique()>5
    assert .01<audit.observed.eq(False).mean()<.5
    # Actual warning observations with no event during the subsequent seven days.
    false=0
    for node,g in raw.loc[raw.level.eq('WARN')].groupby('node_id'):
        et=events.loc[events.node_id.eq(node),'timestamp'].astype('int64').to_numpy()
        t=g.timestamp.astype('int64').to_numpy();idx=np.searchsorted(et,t)
        if len(et):
            delta=et[np.minimum(idx,len(et)-1)]-t
            false+=int(((idx==len(et))|(delta>=7*86400*10**9)).sum())
        else:false+=len(t)
    assert false>0
    return {'records':len(raw),'nodes':raw.node_id.nunique(),'incidents':len(events),
        'scenarios':events.scenario.value_counts().to_dict(),'incident_weeks':events.timestamp.dt.strftime('%Y-%U').nunique(),
        'missing_fraction':float(1-audit.observed.mean()),'false_warning_observations':false,
        'baseline_node_load_std':float(raw.groupby('node_id').load_pct.mean().std())}


def main():
    if (DOC/'results.json').exists():raise RuntimeError('Completed study preserved; choose a new version.')
    for p in [DOC,WORK,ART]:p.mkdir(parents=True,exist_ok=True)
    started=time.perf_counter()
    legacy.dump(DOC/'protocol.json',CONFIG)
    protocol_hash=legacy.sha256(DOC/'protocol.json')
    legacy.dump(DOC/'code_manifest.json',{str(p.relative_to(ROOT)):legacy.sha256(p) for p in Path(__file__).parent.glob('*.py')})
    raw,events,audit=generate(CONFIG['pilot_seed'],CONFIG['pilot_nodes'],CONFIG['pilot_days'])
    pilot=validate_simulation(raw,events,audit)
    raw2,events2,audit2=generate(CONFIG['pilot_seed'],CONFIG['pilot_nodes'],CONFIG['pilot_days'])
    pd.testing.assert_frame_equal(raw,raw2);pd.testing.assert_frame_equal(events,events2);pd.testing.assert_frame_equal(audit,audit2)
    legacy.dump(DOC/'pilot_validation.json',{'status':'PASS','deterministic_replay':'PASS',**pilot})
    print('Pilot verified',pilot,flush=True)
    # All simulator parameters and seeds fixed above; no changes permitted in response to metrics.
    contexts=[];manifest={};validation=[]
    for seed in CONFIG['seeds']:
        dest=WORK/f'seed_{seed}';dest.mkdir(exist_ok=True)
        raw,events,audit=generate(seed)
        diagnostic=validate_simulation(raw,events,audit)
        for name,value in [('telemetry',raw),('incidents',events),('simulator_audit',audit)]:value.to_parquet(dest/f'{name}.parquet',index=False)
        frame=build(raw,events,CONFIG)
        features=[c for c in frame if c not in ['node_id','cutoff','target','label_end','split']]
        assert not any(any(s in f for s in ['latent','scenario','incident_id','future','health']) for f in features)
        frame.to_parquet(dest/'features.parquet',index=False)
        parts={s:frame.loc[frame.split.eq(s)].reset_index(drop=True) for s in ['train','validation','test']}
        distribution={s:{'n':len(f),'positive':int(f.target.sum()),'prevalence':float(f.target.mean()),
            'first_cutoff':f.cutoff.min(),'last_cutoff':f.cutoff.max(),'label_end':f.label_end.max()} for s,f in parts.items()}
        assert all(.005<r['prevalence']<.5 and r['positive']>=30 for r in distribution.values())
        train,val=parts['train'],parts['validation'];models={};vp={};rows=[]
        for name in NAMES:
            tick=time.perf_counter();m=model(name)
            with threadpool_limits(limits=4):m.fit(train[features],train.target);p=m.predict_proba(val[features])[:,1]
            row={'seed':seed,'name':name,'validation':scored(val.target,p),'seconds':time.perf_counter()-tick,'parameters':m.get_params(deep=True)}
            models[name]=m;vp[name]=p;rows.append(row);validation.append(row)
        winner=max(rows,key=lambda x:(x['validation']['roc_auc'],x['validation']['average_precision']))['name']
        thresholds={name:{str(b):budget_threshold(val,vp[name],b) for b in CONFIG['alert_budgets']} for name in NAMES}
        # Negative controls fixed independently of any test observations.
        rng=np.random.default_rng(seed+100);control=model('lr_C1');perm=model('lr_C1')
        with threadpool_limits(limits=4):
            control.fit(train[features],rng.permutation(train.target.to_numpy()))
            xp=train[features].copy()
            for c in features:xp[c]=rng.permutation(xp[c].to_numpy())
            perm.fit(xp,train.target)
        # Repeat fit of the chosen model on identical train data before test.
        repeat=model(winner)
        with threadpool_limits(limits=4):
            repeat.fit(train[features],train.target)
            np.testing.assert_array_equal(vp[winner],repeat.predict_proba(val[features])[:,1])
        data_manifest={str(p.relative_to(ROOT)):legacy.sha256(p) for p in dest.glob('*.parquet')}
        manifest[str(seed)]={'diagnostics':diagnostic,'splits':distribution,'files':data_manifest,'features':features}
        contexts.append((seed,models,parts,features,winner,thresholds,control,perm))
        print('Validation done; test sealed:',seed,winner,flush=True)
    legacy.dump(DOC/'data_manifest.json',manifest);legacy.dump(DOC/'validation_candidates.json',validation)
    frozen={'protocol_sha256':protocol_hash,'test_used':False,'selections':{str(s):{'winner':w,'thresholds':t} for s,_,_,_,w,t,_,_ in contexts}}
    legacy.dump(DOC/'selection_frozen.json',frozen);frozen_hash=legacy.sha256(DOC/'selection_frozen.json')
    results=[]
    for seed,models,parts,features,winner,thresholds,control,perm in contexts:
        test=parts['test'];pred=test[['node_id','cutoff','target']].copy();pred['row_id']=pred.node_id+'/'+pred.cutoff.astype(str)
        pred['node_code']=pred.node_id
        seed_results={}
        for name,m in models.items():
            with threadpool_limits(limits=4):p=m.predict_proba(test[features])[:,1]
            pred[name]=p
            seed_results[name]={'test':scored(test.target,p,thresholds[name]['20']),
                'brier':float(brier_score_loss(test.target,p)),'operational':operations(pred,p,thresholds[name])}
        with threadpool_limits(limits=4):cp=control.predict_proba(test[features])[:,1]
        rng=np.random.default_rng(seed+200);xp=test[features].copy()
        for c in features:xp[c]=rng.permutation(xp[c].to_numpy())
        with threadpool_limits(limits=4):pp=perm.predict_proba(xp)[:,1]
        pred['shuffled_labels']=cp;pred['permuted_features']=pp
        controls={'shuffled_labels':scored(test.target,cp),'permuted_features':scored(test.target,pp)}
        ad=ART/f'seed_{seed}';ad.mkdir(exist_ok=True)
        pred.to_parquet(ad/'test_predictions.parquet',index=False)
        vpframe=parts['validation'][['node_id','cutoff','target']].copy()
        for name,m in models.items():
            with threadpool_limits(limits=4):vpframe[name]=m.predict_proba(parts['validation'][features])[:,1]
        vpframe.to_parquet(ad/'validation_predictions.parquet',index=False)
        joblib.dump({'models':models,'selected':winner,'features':features,'thresholds':thresholds,'seed':seed,'config':CONFIG},ad/'models.joblib')
        loaded=joblib.load(ad/'models.joblib')
        for name,m in loaded['models'].items():
            with threadpool_limits(limits=4):np.testing.assert_array_equal(pred[name],m.predict_proba(test[features])[:,1])
        results.append({'seed':seed,'selected':winner,'models':seed_results,'controls':controls})
        print('Test evaluated:',seed,winner,seed_results[winner]['test']['roc_auc'],'controls',controls['shuffled_labels']['roc_auc'],flush=True)
    assert frozen_hash==legacy.sha256(DOC/'selection_frozen.json')
    legacy.dump(DOC/'results.json',{'seeds':results,'selection_frozen_sha256':frozen_hash,'elapsed_seconds':time.perf_counter()-started,
        'versions':{n:importlib.metadata.version(n) for n in ['numpy','pandas','scikit-learn','xgboost','pyarrow']},
        'meaning':'New synthetic scenario; no comparison as improvement on original WARN/ERROR task'})
    legacy.dump(DOC/'artifact_manifest.json',{str(p.relative_to(ROOT)):legacy.sha256(p) for p in ART.rglob('*') if p.is_file()})
    print('FINISHED',flush=True)


if __name__=='__main__':main()
