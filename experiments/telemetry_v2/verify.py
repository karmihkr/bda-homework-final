"""Recompute saved evidence and diagnose null controls; never select models here."""
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score,average_precision_score
from threadpoolctl import threadpool_limits
import telemetry_failure_modeling as legacy
from final_bda.model_improvement import scored,budget_threshold
from .run import ROOT,DOC,ART,WORK,model


def main():
    result=json.loads((DOC/'results.json').read_text());data=json.loads((DOC/'data_manifest.json').read_text())
    fixed=json.loads((DOC/'selection_frozen.json').read_text())
    assert legacy.sha256(DOC/'selection_frozen.json')==result['selection_frozen_sha256']
    assert not fixed['test_used']
    # Supplemental diagnostic specified after seeing broad single-shuffle variance.
    protocol={'shuffle_repeats':12,'seed_formula':'seed*100+repeat','evaluation':'validation ONLY; no test retuning',
        'purpose':'investigate single-shuffle variability; does not change generator, selected model or thresholds',
        'uncertainty':'100 paired node-cluster bootstrap samples of saved test predictions; descriptive, only8 test dates'}
    legacy.dump(DOC/'supplemental_control_protocol.json',protocol)
    checks={};diagnostic={}
    for seed_result in result['seeds']:
        seed=seed_result['seed'];dest=ART/f'seed_{seed}';bundle=joblib.load(dest/'models.joblib')
        frame=pd.read_parquet(WORK/f'seed_{seed}/features.parquet');features=bundle['features']
        train=frame.loc[frame.split.eq('train')];val=frame.loc[frame.split.eq('validation')].reset_index(drop=True);test=frame.loc[frame.split.eq('test')].reset_index(drop=True)
        ptest=pd.read_parquet(dest/'test_predictions.parquet');pval=pd.read_parquet(dest/'validation_predictions.parquet')
        for name,m in bundle['models'].items():
            with threadpool_limits(limits=4):
                np.testing.assert_array_equal(m.predict_proba(test[features])[:,1],ptest[name])
                np.testing.assert_array_equal(m.predict_proba(val[features])[:,1],pval[name])
            t=bundle['thresholds'][name]
            assert scored(test.target,ptest[name],t['20'])==seed_result['models'][name]['test']
            for b in [10,20,50]:assert budget_threshold(val,pval[name],b)==t[str(b)]
        null=[]
        for repeat in range(12):
            rng=np.random.default_rng(seed*100+repeat);m=model('lr_C1')
            with threadpool_limits(limits=4):
                m.fit(train[features],rng.permutation(train.target.to_numpy()))
                p=m.predict_proba(val[features])[:,1]
            null.append(float(roc_auc_score(val.target,p)))
        selected=seed_result['selected'];p=ptest[selected].to_numpy();y=test.target.to_numpy()
        codes,unique=pd.factorize(test.node_id);rng=np.random.default_rng(seed+900);boot=[]
        for _ in range(100):
            w=np.bincount(rng.integers(0,len(unique),len(unique)),minlength=len(unique))[codes]
            boot.append([roc_auc_score(y,p,sample_weight=w),average_precision_score(y,p,sample_weight=w)])
        ci=np.quantile(boot,[.025,.975],axis=0)
        raw=pd.read_parquet(WORK/f'seed_{seed}/telemetry.parquet');events=pd.read_parquet(WORK/f'seed_{seed}/incidents.parquet')
        end=pd.Timestamp(bundle['config']['start'],tz='UTC')+pd.Timedelta(days=bundle['config']['days'])
        false=0
        for node,g in raw.loc[raw.level.eq('WARN')&raw.timestamp.lt(end-pd.Timedelta(days=7))].groupby('node_id'):
            et=events.loc[events.node_id.eq(node),'timestamp'].astype('int64').to_numpy();t=g.timestamp.astype('int64').to_numpy();idx=np.searchsorted(et,t)
            if len(et):false+=int(((idx==len(et))|(et[np.minimum(idx,len(et)-1)]-t>=7*86400*10**9)).sum())
            else:false+=len(t)
        diagnostic[str(seed)]={'validation_shuffle_auc':null,'validation_shuffle_mean_auc':float(np.mean(null)),
            'selected_node_bootstrap_auc_95pct':ci[:,0].tolist(),'selected_node_bootstrap_ap_95pct':ci[:,1].tolist(),
            'complete_window_false_warning_observations':false}
        checks[str(seed)]='PASS: actual models → saved validation/test predictions → metrics and thresholds'
    for p,h in json.loads((DOC/'artifact_manifest.json').read_text()).items():assert legacy.sha256(ROOT/p)==h,p
    checks['artifacts']='PASS: hashes match'
    legacy.dump(DOC/'supplemental_controls.json',diagnostic)
    legacy.dump(DOC/'verification.json',checks)
    print('PASS: saved model predictions, metrics, thresholds, hashes; supplemental controls saved')


if __name__=='__main__':main()
