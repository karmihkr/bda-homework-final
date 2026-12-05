"""Запуск модели на проверенных признаках и сохранение результатов в БД."""
import argparse
import hashlib
import importlib.metadata
import json
import logging
import os
import platform
from pathlib import Path
import joblib
import pandas as pd
import telemetry_failure_modeling as legacy
from final_bda.features import prepare, validate_features
from final_bda.database import engine_from_env, wait_for_db, persist


def run(mode='demo', features='data/features.parquet', output='outputs/demo', search_count=2, url=None):
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    legacy.configure_logging(out)
    config = json.loads(json.dumps(legacy.CONFIG))
    config['search_count'] = int(search_count)
    legacy.apply_config(config)
    frame = (prepare(out / 'features_demo.parquet', mode='demo') if mode == 'demo'
             else validate_features(pd.read_parquet(features)))
    feature_path = out / 'features_demo.parquet' if mode == 'demo' else Path(features)
    versions = {x: importlib.metadata.version(x) for x in ('numpy','pandas','scikit-learn','xgboost','pyarrow')}
    code = {p.name: legacy.sha256(p) for p in [Path(__file__), Path('final_bda/features.py'),
             Path('final_bda/database.py'), Path('telemetry_failure_modeling.py'), Path('telemetry_hw.py')]}
    identity = {'data_sha256': legacy.sha256(feature_path), 'config': config, 'versions': versions,
                'code': code, 'mode': mode, 'environment': {'python': platform.python_version(),
                'platform': platform.platform(), 'machine': platform.machine()}}
    run_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    train, val, test = [frame.loc[frame.split.eq(s)].reset_index(drop=True)
                        for s in ('train', 'validation', 'test')]
    training = legacy.train_model(train, val, out, int(search_count), config)
    probabilities, _ = legacy.evaluate(training['models'], test)
    threshold = training['threshold']
    # Для tuned используется порог, замороженный на validation.
    scores = {name: legacy.metrics(test.target, p, threshold if name == 'XGBoost tuned' else .5)
              for name, p in probabilities.items()}
    pred = test[['row_id','node_code','cutoff','target']].copy()
    pred['scores'] = [{k: float(v[i]) for k, v in probabilities.items()} for i in range(len(test))]
    pred.to_parquet(out / 'predictions.parquet', index=False)
    for name, model in training['models'].items():
        joblib.dump(model, out / (name.replace(' ', '_') + '.joblib'))
    training['models']['XGBoost tuned'][-1].get_booster().save_model(out / 'xgb_tuned.ubj')
    summary = {'mode': mode, 'observations': len(frame), 'test_rows': len(test),
        'positives': int(test.target.sum()), 'prevalence': float(test.target.mean()),
        'features': legacy.FEATURES, 'threshold': threshold, 'identity': identity,
        'run_id': run_id, 'metrics': scores,
        'limitation': 'Синтетические данные; цель WARN/ERROR, не подтверждённые аварии.'}
    legacy.dump(out / 'evaluation.json', summary)
    summary = json.loads((out / 'evaluation.json').read_text())
    engine = engine_from_env(url)
    wait_for_db(engine)
    persist(engine, run_id, summary, scores, pred)
    engine.dispose()
    logging.getLogger('telemetry_pipeline').info('В БД сохранён запуск %s: %d test-строк', run_id, len(test))
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=['demo','full'], default=os.getenv('PIPELINE_MODE','demo'))
    p.add_argument('--features', default='data/features.parquet')
    p.add_argument('--output')
    p.add_argument('--search-count', type=int, default=int(os.getenv('SEARCH_COUNT','2')))
    a = p.parse_args()
    run(a.mode, a.features, a.output or f'outputs/{a.mode}', a.search_count)
