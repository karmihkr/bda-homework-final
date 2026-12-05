import io
import joblib
import numpy as np
import pandas as pd
import pytest
from experiments.telemetry_v2.simulator import generate,CONFIG
from experiments.telemetry_v2.features import predictors,snapshot,build
from experiments.telemetry_v2.run import model,validate_simulation
from final_bda.model_improvement import scored


@pytest.fixture(scope='module')
def simulation():return generate(71000,200,100)


def test_deterministic_generation(simulation):
    for a,b in zip(simulation,generate(71000,200,100)):pd.testing.assert_frame_equal(a,b)


def test_incident_order_duration_scenarios_missingness_and_heterogeneity(simulation):
    raw,events,audit=simulation
    result=validate_simulation(raw,events,audit)
    assert result['baseline_node_load_std']>5
    assert result['false_warning_observations']>0
    assert events.timestamp.is_monotonic_increasing
    assert events.available_at.gt(events.timestamp).all()
    assert raw.groupby('node_id').timestamp.diff().dt.total_seconds().max()>2*86400


def test_future_telemetry_and_incident_mutation_does_not_change_features(simulation):
    raw,events,_=simulation;c=pd.Timestamp('2026-03-01',tz='UTC')
    before=predictors(raw,events,c);changed=raw.copy();future=changed.timestamp.ge(c)
    changed.loc[future,['load_pct','latency_ms','error_rate']]=999999
    altered=events.copy();mask=altered.timestamp.ge(c);altered.loc[mask,'node_id']='FUTURE'
    extra=changed.iloc[[0]].assign(timestamp=c,node_id='FUTURE_ONLY')
    pd.testing.assert_frame_equal(before,predictors(pd.concat([changed,extra]),altered,c))
    assert not any(any(s in col for s in ['latent','health','scenario','incident_id','future']) for col in before)


def test_registry_delivery_delay_and_future_recovery_are_respected(simulation):
    raw,events,_=simulation;c=pd.Timestamp('2026-03-01',tz='UTC');ev=events.iloc[[0]].copy()
    node=raw.node_id.iloc[0];ev['node_id']=node;ev['timestamp']=c-pd.Timedelta(hours=2);ev['available_at']=c+pd.Timedelta(hours=22)
    f=predictors(raw,ev,c);assert f.loc[node,'known_incidents28']==0
    ev['available_at']=c-pd.Timedelta(hours=1)
    before=predictors(raw,ev,c);assert before.loc[node,'known_incidents28']==1
    ev['recovery_timestamp']=c+pd.Timedelta(days=999);ev['scenario']='outcome_shortcut'
    pd.testing.assert_frame_equal(before,predictors(raw,ev,c))


def test_target_includes_left_and_excludes_right_boundary(simulation):
    raw,events,_=simulation;c=pd.Timestamp('2026-03-01',tz='UTC');nodes=raw.node_id.unique()[:3]
    ev=events.iloc[:3].copy();ev['node_id']=nodes;ev['timestamp']=[c,c+pd.Timedelta(days=7),c-pd.Timedelta(seconds=1)]
    ev['available_at']=ev.timestamp+pd.Timedelta(days=1)
    s=snapshot(raw,ev,c,'test').set_index('node_id')
    assert s.loc[nodes[0],'target']==1 and s.loc[nodes[1],'target']==s.loc[nodes[2],'target']==0


def test_planned_splits_and_no_overlapping_outcome_windows():
    origin=pd.Timestamp(CONFIG['start'],tz='UTC')
    for a,b in [('train','validation'),('validation','test')]:
        assert max(CONFIG[a+'_cutoff_days'])+7<=min(CONFIG[b+'_cutoff_days'])-7
    for split in ['train','validation','test']:
        cuts=CONFIG[split+'_cutoff_days'];assert all(b-a>=7 for a,b in zip(cuts,cuts[1:]))
    assert max(CONFIG['test_cutoff_days'])+7<=CONFIG['days']


def test_normalization_is_train_only_and_serialization_is_exact():
    rng=np.random.default_rng(42);x=pd.DataFrame(rng.normal(size=(200,3)));y=(x[0]>0).astype(int)
    m=model('lr_C1').fit(x.iloc[:150],y.iloc[:150]);mean=m[1].mean_.copy()
    score=m.predict_proba(x.iloc[150:])[:,1];m.predict_proba(x.iloc[150:]*999)
    np.testing.assert_array_equal(mean,m[1].mean_)
    repeated=model('lr_C1').fit(x.iloc[:150],y.iloc[:150]);np.testing.assert_array_equal(score,repeated.predict_proba(x.iloc[150:])[:,1])
    stream=io.BytesIO();joblib.dump(m,stream);stream.seek(0)
    np.testing.assert_array_equal(score,joblib.load(stream).predict_proba(x.iloc[150:])[:,1])


def test_confusion_and_rank_metrics_are_real():
    m=scored([0,0,1,1],[.1,.8,.4,.9],.5)
    assert m['confusion_matrix']==[[1,1],[1,1]] and m['roc_auc']==.75
    assert m['average_precision']==pytest.approx(5/6)
