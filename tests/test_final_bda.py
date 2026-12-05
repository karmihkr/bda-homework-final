import json
from pathlib import Path
import os
import subprocess
import sys
import joblib
import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select, func
import telemetry_failure_modeling as legacy
from final_bda.features import demo_source, prepare, validate_features
from final_bda.pipeline import run
from final_bda.database import engine_from_env, read_dashboard, runs, predictions, model_metrics


@pytest.fixture(scope='module')
def features(tmp_path_factory):
    return prepare(tmp_path_factory.mktemp('features') / 'features.parquet', mode='demo')


def test_demo_is_deterministic():
    pd.testing.assert_frame_equal(demo_source(), demo_source())


def test_invalid_feature_tables_rejected(features):
    for broken in [features.drop(columns=['mean_load']), pd.concat([features,features.iloc[:1]]),
                   features.assign(target=3), features.assign(mean_load=np.inf),
                   features.assign(hist_max=features.cutoff), features.assign(node_code=None)]:
        with pytest.raises(ValueError):
            validate_features(broken)


def test_future_values_do_not_change_predictors():
    frame = demo_source()
    cutoff = pd.Timestamp('2025-11-19', tz='UTC')
    before = legacy.build_snapshot(frame, cutoff)
    frame.loc[frame.timestamp.ge(cutoff), ['load_pct','latency_ms','error_rate']] = 9999
    after = legacy.build_snapshot(frame, cutoff)
    pd.testing.assert_frame_equal(before[legacy.FEATURES], after[legacy.FEATURES])


def test_temporal_splits(features):
    assert validate_features(features).row_id.is_unique
    assert features.shape[0] == 1080
    assert features.loc[features.split.eq('train'), 'label_end'].max() <= features.loc[
        features.split.eq('validation'), 'history_start'].min()


def test_pipeline_artifacts_database_and_idempotency(tmp_path):
    url = f'sqlite:///{tmp_path}/results.db'
    out = tmp_path / 'out'
    first = run(output=out, search_count=1, url=url)
    engine = engine_from_env(url)
    a, s, m, p = read_dashboard(engine)
    assert len(a) == 1 and len(m) == 3 and len(p) == first['test_rows'] == 240
    model = joblib.load(out / 'XGBoost_tuned.joblib')
    f = pd.read_parquet(out / 'features_demo.parquet')
    test = f.loc[f.split.eq('test')]
    actual = model.predict_proba(legacy.predictors(test))[:,1]
    stored = pd.read_parquet(out / 'predictions.parquet')
    assert np.allclose(actual, [x['XGBoost tuned'] for x in stored.scores])
    second = run(output=out, search_count=1, url=url)
    assert first['run_id'] == second['run_id']
    for name in first['metrics']:
        assert first['metrics'][name]['roc_auc'] == second['metrics'][name]['roc_auc']
    with engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(runs)) == 1
        assert conn.scalar(select(func.count()).select_from(model_metrics)) == 3
        assert conn.scalar(select(func.count()).select_from(predictions)) == 240
    assert json.loads((out/'evaluation.json').read_text())['mode'] == 'demo'
    engine.dispose()


def test_postgres_schema_has_unique_keys():
    from sqlalchemy.schema import CreateTable
    from sqlalchemy.dialects import postgresql
    from final_bda.database import metadata
    for table in metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))
        assert 'PRIMARY KEY' in ddl
    assert [c.name for c in predictions.primary_key] == ['run_id','row_id']


def test_dashboard_import():
    from final_bda.dashboard import main
    assert callable(main)


def test_dashboard_renders_persisted_data(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    url = f'sqlite:///{tmp_path}/bi.db'
    run(output=tmp_path/'out', search_count=1, url=url)
    monkeypatch.setenv('DATABASE_URL', url)
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / 'final_bda/dashboard.py', default_timeout=30).run()
    assert not app.exception
    assert len(app.metric) == 3
    assert app.metric[1].value == '240'
    assert len(app.dataframe) == 3
    assert 'Компактная' in app.warning[0].value


def test_ci_contract():
    import yaml
    # BaseLoader не интерпретирует on как булево значение YAML 1.1.
    workflow = yaml.load(open('.github/workflows/ci.yml'), Loader=yaml.BaseLoader)
    assert 'push' in workflow['on']
    steps = workflow['jobs']['checks']['steps']
    commands = '\n'.join(x.get('run','') for x in steps)
    assert 'pytest' in commands and 'docker build' in commands and 'compose config' in commands
    compose = yaml.safe_load(open('docker-compose.yml'))
    assert set(compose['services']) == {'db','pipeline','bi'}
    assert compose['services']['pipeline']['depends_on']['db']['condition'] == 'service_healthy'
