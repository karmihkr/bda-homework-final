"""Optional v2 inference only. Original training pipeline is unchanged."""
from pathlib import Path
import argparse
import hashlib
import json
import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from final_bda.database import engine_from_env,wait_for_db,persist
from final_bda.model_improvement import scored

ROOT=Path(__file__).resolve().parents[1]


def load_seed(seed,root=ROOT):
    base=root/'data/telemetry_v2/canonical'
    manifest=json.loads((base/'manifest.json').read_text())
    for relative,info in manifest['files'].items():
        assert hashlib.sha256((base/relative).read_bytes()).hexdigest()==info['sha256'],relative
    path=root/'artifacts/telemetry_v2'/f'seed_{seed}'/'models.joblib'
    expected=json.loads((root/'docs/telemetry_v2/artifact_manifest.json').read_text())
    assert hashlib.sha256(path.read_bytes()).hexdigest()==expected[str(path.relative_to(root))]
    payload=joblib.load(path)
    f=pd.read_parquet(base/f'seed_{seed}/features.parquet')
    test=f.loc[f.split.eq('test')].reset_index(drop=True)
    pred=test[['node_id','cutoff','target']].copy()
    pred['row_id']=pred.node_id+'/'+pred.cutoff.astype(str);pred['node_code']=pred.node_id
    metrics={};scores={}
    evidence=json.loads((root/'docs/telemetry_v2/results.json').read_text())
    original=next(x for x in evidence['seeds'] if x['seed']==seed)
    for name,m in payload['models'].items():
        with threadpool_limits(limits=4):p=m.predict_proba(test[payload['features']])[:,1]
        t=payload['thresholds'][name]['20'];metric=scored(test.target,p,t)
        assert metric==original['models'][name]['test'],name
        scores[name]=p;metrics[name]=metric
    saved=pd.read_parquet(root/'artifacts/telemetry_v2'/f'seed_{seed}'/'test_predictions.parquet')
    assert np.array_equal(saved.target,pred.target)
    # BLAS/platform arithmetic can differ by a few ULP between macOS and Linux.
    # Metrics above remain checked exactly; probabilities use a strict absolute tolerance.
    differences={}
    for name,p in scores.items():
        relative_tolerance=4*np.finfo(np.float32).eps if p.dtype==np.float32 else 0
        np.testing.assert_allclose(saved[name],p,rtol=relative_tolerance,atol=1e-12)
        differences[name]=float(np.max(np.abs(saved[name].to_numpy()-p)))
    pred['scores']=[{name:float(p[i]) for name,p in scores.items()} for i in range(len(test))]
    identity={'version':manifest['version'],'seed':seed,'model_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'dataset_sha256':hashlib.sha256((base/f'seed_{seed}/features.parquet').read_bytes()).hexdigest(),
        'inference_code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    run_id=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    summary={'mode':'telemetry_v2','observations':len(f),'test_rows':len(test),'prevalence':float(test.target.mean()),
        'version':manifest['version'],'seed':seed,'selected':payload['selected'],'identity':identity,'run_id':run_id,
        'max_score_differences_from_reference':differences,'score_absolute_tolerance':1e-12,
        'float32_relative_tolerance':float(4*np.finfo(np.float32).eps),
        'metrics':metrics,'limitation':'Version B — синтетическая симуляция. Цель: onset симулированного инцидента за7 суток. Не реальные аварии и не исходный WARN/ERROR benchmark.',
        'score_histogram':np.histogram(scores[payload['selected']],bins=np.linspace(0,1,11))[0].tolist(),
        'histogram_bins':np.linspace(0,1,11).tolist()}
    return run_id,summary,metrics,pred


def run(url=None,seeds=(71201,71202,71203)):
    engine=engine_from_env(url);wait_for_db(engine);out=[]
    for seed in seeds:
        run_id,summary,metrics,pred=load_seed(seed)
        persist(engine,run_id,summary,metrics,pred);out.append(summary)
        print(f'v2 seed {seed}: {len(pred)} прогнозов сохранено; run_id={run_id}',flush=True)
    engine.dispose();return out


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url');p.add_argument('--seed',type=int,choices=[71201,71202,71203]);a=p.parse_args()
    run(a.url,(a.seed,) if a.seed else (71201,71202,71203))
