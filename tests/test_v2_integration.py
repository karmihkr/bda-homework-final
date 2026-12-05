from pathlib import Path
import json
import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select,func
from final_bda.pipeline_v2 import load_seed,run
from final_bda.database import engine_from_env,runs,model_metrics,predictions

ROOT=Path(__file__).resolve().parents[1]
needs_data=pytest.mark.skipif(not (ROOT/'data/telemetry_v2/canonical/manifest.json').exists(),reason='DVC v2 dataset not restored')


@needs_data
def test_v2_inference_idempotency_and_bi(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    url=f'sqlite:///{tmp_path}/v2.db'
    first=run(url,seeds=(71201,));second=run(url,seeds=(71201,))
    assert first[0]['run_id']==second[0]['run_id']
    e=engine_from_env(url)
    with e.connect() as c:
        assert c.scalar(select(func.count()).select_from(runs))==1
        assert c.scalar(select(func.count()).select_from(model_metrics))==4
        assert c.scalar(select(func.count()).select_from(predictions))==9600
    e.dispose();monkeypatch.setenv('DATABASE_URL',url)
    app=AppTest.from_file(ROOT/'final_bda/dashboard.py',default_timeout=30).run()
    assert not app.exception
    assert any('симулированных' in x.label for x in app.metric)
    assert len(app.dataframe)==5


@needs_data
@pytest.mark.parametrize('seed',[71201,71202,71203])
def test_saved_targets_features_and_selection_match_canonical(seed):
    from experiments.telemetry_v2.features import build
    from experiments.telemetry_v2.simulator import CONFIG
    base=ROOT/'data/telemetry_v2/canonical'/f'seed_{seed}'
    frame=pd.read_parquet(base/'features.parquet')
    rebuilt=build(pd.read_parquet(base/'telemetry.parquet'),pd.read_parquet(base/'incidents.parquet'),CONFIG)
    pd.testing.assert_frame_equal(frame,rebuilt)
    run_id,summary,metrics,pred=load_seed(seed)
    assert summary['mode']=='telemetry_v2' and len(pred)==9600
    frozen=json.loads((ROOT/'docs/telemetry_v2/selection_frozen.json').read_text())
    assert summary['selected']==frozen['selections'][str(seed)]['winner']


def test_optional_compose_preserves_default_services():
    import yaml
    base=yaml.safe_load((ROOT/'docker-compose.yml').read_text())
    extra=yaml.safe_load((ROOT/'docker-compose.v2.yml').read_text())
    assert set(base['services'])=={'pipeline','bi','db'}
    assert extra['services']['v2']['profiles']==['v2']
