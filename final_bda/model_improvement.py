"""Ограниченный эксперимент с замороженным выбором; python -m final_bda.model_improvement.

Исторические модели, данные DVC и основной pipeline не перезаписываются.
"""
from pathlib import Path
import hashlib
import importlib.metadata
import json
import platform
import time
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, average_precision_score
import telemetry_failure_modeling as legacy
from final_bda.features import validate_features
from final_bda.experimental_features import past_features

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/model_improvement'
ART=ROOT/'artifacts/model_improvement_v1'
WORK=ROOT/'outputs/model_improvement_v1'
SEED=42


def scored(y,p,threshold=.5):
    m=legacy.metrics(y,p,threshold)
    m['prevalence']=float(np.mean(y))
    m['confusion_matrix']=[[m['TN'],m['FP']],[m['FN'],m['TP']]]
    return m


def budget_threshold(validation,p,budget):
    threshold,_,_=legacy.choose_threshold(validation,p,{'max_alerts_per_1000':budget,'desired_recall':.6})
    return threshold


def capacity_decisions(frame,p,budget):
    """Заранее фиксированный top-K на дату: tie-break row_id, метки не используются."""
    decisions=np.zeros(len(frame),dtype=bool)
    work=frame[['row_id','cutoff']].reset_index(drop=True).assign(score=np.asarray(p))
    for _,g in work.groupby('cutoff'):
        k=int(np.floor(len(g)*budget/1000))
        indices=g.sort_values(['score','row_id'],ascending=[False,True],kind='stable').index[:k]
        decisions[indices]=True
    return decisions


def operating(frame,p,thresholds):
    result={'default_0.5':scored(frame.target,p,.5)}
    for b,t in thresholds.items():
        result[f'val_budget_{b}']=scored(frame.target,p,t)
        d=capacity_decisions(frame,p,int(b))
        result[f'fixed_capacity_{b}']=legacy.decision_metrics(frame.target,d)
        cool=legacy.suppression(frame,p,t,14)
        before=legacy.metrics(frame.target,p,t);after=legacy.decision_metrics(frame.target,cool)
        result[f'cooldown14_budget_{b}']={**after,'removed_FP':before['FP']-after['FP'],'lost_TP':before['TP']-after['TP']}
    return result


def paired_bootstrap(frame,old,new,iterations=100):
    codes,unique=pd.factorize(frame.node_code)
    rng=np.random.default_rng(SEED);values=[]
    y=frame.target.to_numpy()
    for _ in range(iterations):
        weight=np.bincount(rng.integers(0,len(unique),len(unique)),minlength=len(unique))[codes]
        values.append([roc_auc_score(y,new,sample_weight=weight)-roc_auc_score(y,old,sample_weight=weight),
                       average_precision_score(y,new,sample_weight=weight)-average_precision_score(y,old,sample_weight=weight)])
    arr=np.asarray(values)
    return {'iterations':iterations,'cluster':'node_code; both test dates retained together',
            'delta_roc_auc_95pct':np.quantile(arr[:,0],[.025,.975]).tolist(),
            'delta_ap_95pct':np.quantile(arr[:,1],[.025,.975]).tolist(),
            'limitation':'Only two test dates; node bootstrap does not quantify future-period uncertainty or selection bias.'}


def run():
    for p in (DOC,ART,WORK):p.mkdir(exist_ok=True,parents=True)
    if (DOC/'evaluation.json').exists():
        raise RuntimeError('Эксперимент уже завершён. Используйте отдельный experiment id; результаты не перезаписываются.')
    started=time.perf_counter()
    protocol=json.loads((DOC/'protocol.json').read_text())
    config=json.loads(json.dumps(legacy.CONFIG));config['search_count']=2
    legacy.apply_config(config)
    f=validate_features(pd.read_parquet(ROOT/'data/features.parquet'))
    parts={s:f.loc[f.split.eq(s)].reset_index(drop=True) for s in ['train','validation','test']}
    train,val,test=(parts[k] for k in ['train','validation','test'])
    schema={k:str(v) for k,v in f.dtypes.items()}
    legacy.dump(DOC/'baseline_manifest.json',{'dataset_sha256':legacy.sha256(ROOT/'data/features.parquet'),
        'dvc':(ROOT/'data/features.parquet.dvc').read_text(),'full_schema':schema,'predictors':legacy.FEATURES,
        'configuration':config,'seed':SEED,'splits':json.loads((ROOT/'docs/reference/split_summary.json').read_text()),
        'environment':{'python':platform.python_version(),'platform':platform.platform(),
          'versions':{n:importlib.metadata.version(n) for n in ['numpy','pandas','scikit-learn','xgboost','pyarrow']}},
        'protocol_sha256':legacy.sha256(DOC/'protocol.json')})
    # 1. Воспроизведение фактических сохранённых моделей, до новых признаков/поиска.
    old_out=ROOT/'processed/telemetry_failure'
    old_models={name:joblib.load(old_out/file) for name,file in [
        ('LogisticRegression','logistic.joblib'),('XGBoost baseline','xgb_baseline.joblib'),('XGBoost tuned','xgb_tuned.joblib')]}
    ref=json.loads((ROOT/'docs/reference/evaluation.json').read_text())
    historical={};historical_probs={}
    old_val=old_models['XGBoost tuned'].predict_proba(val[legacy.FEATURES])[:,1]
    old_test=old_models['XGBoost tuned'].predict_proba(test[legacy.FEATURES])[:,1]
    old_thresholds={str(b):budget_threshold(val,old_val,b) for b in [10,20,50]}
    assert abs(old_thresholds['20']-ref['threshold']['threshold'])<1e-12
    for name,model in old_models.items():
        p=model.predict_proba(test[legacy.FEATURES])[:,1]
        m=scored(test.target,p,ref['threshold']['threshold'] if name=='XGBoost tuned' else .5)
        for k in ['roc_auc','average_precision']:
            assert abs(m[k]-ref['test_metrics'][name][k])<1e-7
        historical[name]={'test':m,'params':model.get_params(deep=True)}
        historical_probs[name]=p
    legacy.dump(DOC/'historical_baseline.json',{'models':historical,'operational':operating(test,old_test,old_thresholds),
        'validation_thresholds':old_thresholds,'validation':scored(val.target,old_val,old_thresholds['20']),
        'artifact_reproduction':'PASS: saved artifact predictions reproduce historical metrics'})
    print('Historical baseline reproduced',flush=True)
    # 2. Свежий расчёт тем же legacy pipeline и тем же бюджетом поиска, без подмены Linux/macOS.
    baseline_dir=WORK/'fresh_baseline';baseline_dir.mkdir(exist_ok=True)
    fresh=legacy.train_model(train,val,baseline_dir,2,config)
    joblib.dump(fresh['models'],ART/'fresh_baseline_models.joblib')
    freshp=fresh['models']['XGBoost tuned'].predict_proba(test[legacy.FEATURES])[:,1]
    fresh_metrics=scored(test.target,freshp,fresh['threshold'])
    legacy.dump(DOC/'fresh_baseline.json',{'test':fresh_metrics,'validation':fresh['validation_metrics'],
        'params':{n:m.get_params(deep=True) for n,m in fresh['models'].items()},'search':fresh['search'],
        'threshold':fresh['threshold_info'],'platform':platform.platform()})
    pd.DataFrame({'row_id':test.row_id,'target':test.target,'saved_linux_score':old_test,'fresh_local_score':freshp}).to_parquet(ART/'baseline_predictions.parquet',index=False)
    # 3. Сырые данные и диагностика.
    source_dir=WORK/'source';source_dir.mkdir(exist_ok=True)
    raw,profile=legacy.load_data(ROOT/'dataset',source_dir)
    raw.to_parquet(WORK/'raw_normalized.parquet',index=False)
    daily=raw.groupby([raw.timestamp.dt.floor('D'),'level']).size().unstack(fill_value=0)
    daily.to_csv(DOC/'events_by_day.csv')
    end=raw.timestamp.max().floor('D')+pd.Timedelta(days=1)
    unseen_start=f.label_end.max()
    future_days=(end-unseen_start).days
    diagnosis={'source_profile':profile,'future_unseen_start':str(unseen_start),'source_end_exclusive':str(end),
        'remaining_future_days':future_days,'untouched_7day_holdout_available':future_days>=7,
        'previous_test_inspected':True,'confirmed_incidents_available':False,
        'error_days':[str(x) for x in daily.index[daily.get('error',pd.Series(0,index=daily.index)).gt(0)]],
        'features':{},'splits':{},'node_drift':{}}
    for s,part in parts.items():
        diagnosis['splits'][s]={'rows':len(part),'prevalence':float(part.target.mean()),
            'nodes':int(part.node_code.nunique()),'no_future_measurements':int(part.future_measurements.eq(0).sum()),
            'one_history_measurement':int(part.measurement_count.eq(1).sum()),
            'history_ERROR_nodes':int(part.error_count.gt(0).sum())}
    for col in legacy.FEATURES:
        stats={s:{'missing_fraction':float(p[col].isna().mean()),'nunique':int(p[col].nunique()),
                  'dominant_fraction':float(p[col].value_counts(normalize=True,dropna=False).max()),
                  'mean':p[col].mean(),'std':p[col].std(),'target_correlation':p[col].corr(p.target) if p[col].nunique()>1 else None}
               for s,p in parts.items()}
        sd=train[col].std()
        stats['val_standardized_mean_shift']=(val[col].mean()-train[col].mean())/sd if sd>0 else None
        stats['test_standardized_mean_shift']=(test[col].mean()-train[col].mean())/sd if sd>0 else None
        diagnosis['features'][col]=stats
    train_nodes=set(train.node_code)
    for s in ['validation','test']:
        diagnosis['node_drift'][s]={'unseen_nodes':len(set(parts[s].node_code)-train_nodes),
            'max_absolute_node_observation_share_change':float((parts[s].node_code.value_counts(normalize=True)-train.node_code.value_counts(normalize=True)).abs().max())}
    diagnosis['window_dependence']={'label_windows_within_split_nonoverlap':True,
        'train_label_end_le_validation_history_start':bool(train.label_end.max()<=val.history_start.min()),
        'validation_label_end_le_test_history_start':bool(val.label_end.max()<=test.history_start.min()),
        'same_nodes_repeated':True,'long_baseline_train_validation_history_overlaps':True,
        'long_history_explanation':'Past observations can recur as features, never future rows; labels stay disjoint. No iid-row uncertainty claims.'}
    diagnosis['shap_top']=pd.read_csv(old_out/'shap_importance.csv').head(10).to_dict('records')
    legacy.dump(DOC/'diagnosis.json',diagnosis)
    # 4. Те же строки/цели, только дополнительные признаки из прошлого.
    enhanced=[]
    for cutoff,part in f.groupby('cutoff',sort=True):
        extra=past_features(raw,cutoff)
        joined=part.merge(extra,left_on='node_id',right_index=True,how='left',validate='one_to_one')
        enhanced.append(joined)
        print('Past-only features',str(cutoff),len(extra.columns),flush=True)
    ef=pd.concat(enhanced,ignore_index=True).set_index('row_id').loc[f.row_id].reset_index()
    assert ef.row_id.equals(f.row_id) and np.array_equal(ef.target,f.target)
    assert all(not c.startswith(('future_','label_')) for c in set(ef)-set(f))
    extras=[c for c in ef if c not in f]
    columns=list(legacy.FEATURES)
    groups={'original':columns,'short':columns+[c for c in extras if c.startswith('short_')], 'all':columns+extras}
    ef.to_parquet(WORK/'features_enhanced.parquet',index=False)
    legacy.dump(DOC/'feature_schema.json',{'groups':groups,'schema':{k:str(v) for k,v in ef.dtypes.items()},
        'file_sha256':legacy.sha256(WORK/'features_enhanced.parquet'),
        'availability':'Every feature uses timestamp < cutoff; 30-day baselines use only historical measurements',
        'forbidden_predictors':['node_id','node_code','row_id','cutoff','split','target','future_events','future_measurements','label_min','label_max','label_end']})
    ep={s:ef.loc[ef.split.eq(s)].reset_index(drop=True) for s in parts}
    ratio=float((train.target==0).sum()/train.target.sum())
    definitions=[('lr_original_C01','original','lr',{'C':.1}),('lr_short_C01','short','lr',{'C':.1}),
        ('lr_all_C01','all','lr',{'C':.1}),('lr_all_C1','all','lr',{'C':1.}),
        ('rf_original','original','rf',{}),('rf_all','all','rf',{}),
        ('xgb_original_unweighted','original','xgb',{'max_depth':2,'scale_pos_weight':1.}),
        ('xgb_all_unweighted','all','xgb',{'max_depth':2,'scale_pos_weight':1.}),
        ('xgb_all_weighted','all','xgb',{'max_depth':2,'scale_pos_weight':np.sqrt(ratio)}),
        ('xgb_all_depth3','all','xgb',{'max_depth':3,'scale_pos_weight':1.})]
    candidates=[];models={};validation_probs={}
    # Ни один challenger здесь не получает test-прогнозов.
    for name,group,kind,params in definitions:
        if kind=='lr':
            model=make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),
                StandardScaler(),LogisticRegression(C=params['C'],class_weight='balanced',max_iter=1500,random_state=SEED))
        elif kind=='rf':
            model=make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),
                RandomForestClassifier(n_estimators=80,max_depth=8,min_samples_leaf=100,class_weight='balanced',max_features='sqrt',n_jobs=4,random_state=SEED))
        else:
            model=legacy.xgb_model({'n_estimators':100,'learning_rate':.05,'min_child_weight':50,
                'subsample':.85,'colsample_bytree':.85,'reg_lambda':20.,**params},config)
        tick=time.perf_counter();model.fit(ep['train'][groups[group]],ep['train'].target)
        duration=time.perf_counter()-tick
        vp=model.predict_proba(ep['validation'][groups[group]])[:,1]
        folds=[]
        for c,part in ep['validation'].groupby('cutoff'):
            idx=part.index.to_numpy();folds.append({'cutoff':str(c),**scored(part.target,vp[idx])})
        row={'name':name,'feature_group':group,'features':groups[group],'fit_seconds':duration,
             'validation':scored(val.target,vp),'validation_dates':folds,'parameters':model.get_params(deep=True)}
        candidates.append(row);models[name]=model;validation_probs[name]=vp
        legacy.dump(DOC/'validation_candidates.json',candidates)
        print(name,'validation AP',row['validation']['average_precision'],'seconds',round(duration,2),flush=True)
    winner=max(candidates,key=lambda x:x['validation']['average_precision'])
    name=winner['name'];vp=validation_probs[name];model=models[name]
    thresholds={str(b):budget_threshold(val,vp,b) for b in [10,20,50]}
    frozen={'selected':winner,'thresholds':thresholds,'protocol':protocol,'test_used_for_selection':False,
            'model_fit_splits':['train'],'selected_on':['validation'], 'selection_metric':'average_precision'}
    legacy.dump(DOC/'selection_frozen.json',frozen)
    joblib.dump({'model':model,'features':winner['features'],'thresholds':thresholds,'seed':SEED},ART/'selected_model.joblib')
    frozen_hash=legacy.sha256(DOC/'selection_frozen.json')
    # 5. Единственное раскрытие challenger test после фиксации выбора.
    p=model.predict_proba(ep['test'][winner['features']])[:,1]
    selected=scored(test.target,p,thresholds['20']);op=operating(test,p,thresholds)
    pd.DataFrame({'row_id':test.row_id,'node_code':test.node_code,'cutoff':test.cutoff,'target':test.target,
                  'baseline_score':old_test,'selected_score':p}).to_parquet(ART/'test_predictions.parquet',index=False)
    pd.DataFrame({'row_id':val.row_id,'node_code':val.node_code,'cutoff':val.cutoff,'target':val.target,
                  'baseline_score':old_val,'selected_score':vp}).to_parquet(ART/'validation_predictions.parquet',index=False)
    ci=paired_bootstrap(test,old_test,p)
    # 6. Отдельные цели/горизонты; фиксированная модель, отсутствует выбор лучшего горизонта.
    secondary=[]
    for horizon in [1,3,7]:
        for target in ['warn','error']:
            labels=[]
            for cutoff,part in f.groupby('cutoff',sort=True):
                future=raw.loc[raw.timestamp.ge(cutoff)&raw.timestamp.lt(cutoff+pd.Timedelta(days=horizon))&raw.level.eq(target)]
                nodes=set(future.node_id)
                labels.append(pd.Series(part.node_id.isin(nodes).astype('int8').to_numpy(),index=part.row_id))
            y=pd.concat(labels).loc[f.row_id].to_numpy()
            counts={s:int(y[f.split.eq(s)].sum()) for s in parts}
            row={'horizon':horizon,'target':target,'positives':counts,'selection':'fixed LR C=0.1; no horizon/model selection'}
            if any(v<20 for v in counts.values()):
                row.update(status='NOT RELIABLY EVALUABLE',reason='Less than 20 positives in at least one chronological split')
            else:
                sub=make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),StandardScaler(),
                    LogisticRegression(C=.1,class_weight='balanced',max_iter=1500,random_state=SEED))
                sub.fit(train[columns],y[f.split.eq('train')])
                sp=sub.predict_proba(val[columns])[:,1];vf=val.assign(target=y[f.split.eq('validation')])
                threshold=budget_threshold(vf,sp,20)
                st=sub.predict_proba(test[columns])[:,1]
                row.update(status='EVALUATED AS SEPARATE TASK',validation=scored(vf.target,sp,threshold),
                    test=scored(y[f.split.eq('test')],st,threshold),threshold=threshold)
                if horizon==7:assert np.array_equal(y,f.target), '7-day WARN should equal original labels on these splits'
            secondary.append(row)
    legacy.dump(DOC/'secondary_tasks.json',secondary)
    historical_selected=scored(test.target,old_test,old_thresholds['20'])
    val_gain=winner['validation']['average_precision']>ref['validation_metrics']['XGBoost tuned']['average_precision']
    promotion=bool(val_gain and ci['delta_roc_auc_95pct'][0]>0 and ci['delta_ap_95pct'][0]>0 and future_days>=7)
    result={'experiment':ART.name,'selected_name':name,'baseline_saved_linux':historical_selected,
        'baseline_fresh_local':fresh_metrics,'selected_challenger':selected,
        'validation_selected':winner['validation'],'validation_baseline':scored(val.target,old_val),
        'operational_baseline':operating(test,old_test,old_thresholds),'operational_selected':op,
        'uncertainty':ci,'thresholds_baseline':old_thresholds,'thresholds_selected':thresholds,
        'delta_roc_auc':selected['roc_auc']-historical_selected['roc_auc'],
        'delta_average_precision':selected['average_precision']-historical_selected['average_precision'],
        'promotion':promotion,'independent_untouched_test':False,
        'decision':'Retain original pipeline unless all prespecified promotion gates pass; historical test is not untouched',
        'selection_frozen_sha256':frozen_hash,'elapsed_seconds':time.perf_counter()-started}
    assert frozen_hash==legacy.sha256(DOC/'selection_frozen.json')
    assert not promotion, 'Untouched 7-day holdout must be checked before promotion integration'
    legacy.dump(DOC/'evaluation.json',result)
    legacy.dump(DOC/'artifact_manifest.json',{str(p.relative_to(ROOT)):legacy.sha256(p) for p in ART.iterdir() if p.is_file()})
    print('FINISHED',name,json.dumps(selected),flush=True)


if __name__=='__main__':
    import argparse
    import re
    import shutil
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',default='model_improvement_v1')
    args=parser.parse_args()
    if not re.fullmatch(r'[a-z0-9_]+',args.run_id):
        parser.error('run-id: только a-z, 0-9 и underscore')
    if args.run_id!='model_improvement_v1':
        original=DOC
        DOC=ROOT/'docs'/args.run_id
        ART=ROOT/'artifacts'/args.run_id
        WORK=ROOT/'outputs'/args.run_id
        if DOC.exists():
            parser.error('Выберите новый run-id: папка уже существует')
        DOC.mkdir(parents=True)
        for filename in ['protocol.json','preserved_before.json']:
            shutil.copyfile(original/filename,DOC/filename)
    run()
