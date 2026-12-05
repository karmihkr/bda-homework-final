import io

import joblib
import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from final_bda.features import demo_source
from final_bda.roc_auc_06 import new_features, target, folds, td, estimator
from final_bda.model_improvement import scored


def metadata(raw):
    nodes = sorted(raw.node_id.unique())
    return pd.DataFrame({'node_id':nodes, 'node_type':['BS']*len(nodes), 'region_id':[1]*len(nodes)})


def test_memory_ema_peer_features_ignore_all_future_values_and_nodes():
    raw = demo_source(nodes=4)
    cutoff = pd.Timestamp('2025-11-19',tz='UTC')
    before = new_features(raw,cutoff,metadata(raw))
    mutated = raw.copy()
    mask = mutated.timestamp.ge(cutoff)
    mutated.loc[mask,['load_pct','latency_ms','error_rate']] = 99999
    mutated.loc[mask,'level'] = 'error'
    extra = mutated.iloc[[-1]].assign(node_id='FUTURE_ONLY',timestamp=cutoff)
    mutated = pd.concat([mutated,extra],ignore_index=True)
    pd.testing.assert_frame_equal(before,new_features(mutated,cutoff,metadata(raw)))
    assert 'FUTURE_ONLY' not in before.index


def test_ema_weights_and_sixty_day_boundary_are_exact():
    c = pd.Timestamp('2025-12-01',tz='UTC')
    raw = pd.DataFrame({'node_id':['A']*4,'timestamp':[c-td(61),c-td(2),c-td(1),c],
        'level':['error','warn','info','error'],'load_pct':[999.,10.,20.,999.],
        'latency_ms':[999.,10.,20.,999.],'error_rate':[1.,.03,.01,1.]})
    f = new_features(raw,c,metadata(raw)).loc['A']
    assert f['memory_measurements60']==2
    assert f['ema_load_pct_h2']==pytest.approx((10*2**-1+20*2**-.5)/(2**-1+2**-.5))
    assert f['memory_days_since_warn60']==2
    assert f['memory_event_rate60']==.5


def test_targets_use_future_interval_and_node_identity_without_same_window_leakage():
    c = pd.Timestamp('2025-11-01',tz='UTC')
    raw = pd.DataFrame({'node_id':['A','B','C','D','A'], 'timestamp':[c-td(1),c,c+td(1),c+td(3),c+td(7)],
                        'level':['error','warn','error','warn','error']})
    nodes = pd.Series(['A','B','C','D','NO_MEASUREMENTS'])
    np.testing.assert_array_equal(target(raw,nodes,c,1,'combined'),[0,1,0,0,0])
    np.testing.assert_array_equal(target(raw,nodes,c,3,'combined'),[0,1,1,0,0])
    np.testing.assert_array_equal(target(raw,nodes,c,7,'warn'),[0,1,0,1,0])
    np.testing.assert_array_equal(target(raw,nodes,c,7,'error'),[0,0,1,0,0])


def test_forward_folds_are_purged_and_assessment_outcomes_do_not_overlap():
    plan = folds(pd.Timestamp('2025-10-01',tz='UTC'))
    assert len(plan)==6
    for f in plan:
        assert max(f['train_cutoffs'])+td(7)<=f['validation_cutoff']-td(7)
        assert f['validation_cutoff']+td(7)<=f['outer_cutoff']-td(7)
        assert f['outer_cutoff'] not in f['train_cutoffs']
    for a,b in zip(plan,plan[1:]):
        assert a['outer_cutoff']+td(7)<=b['outer_cutoff']


@pytest.mark.parametrize('kind',['lr','hgb','xgb'])
def test_seeded_fits_and_serialized_predictions_are_reproducible(kind):
    rng = np.random.default_rng(42)
    x = pd.DataFrame(rng.normal(size=(500,3)),columns=['a','b','c'])
    y = (x.a>.6).astype(int)
    x.loc[::13,'b'] = np.nan
    with threadpool_limits(limits=4):
        first = estimator(kind).fit(x.iloc[:400],y.iloc[:400])
        second = estimator(kind).fit(x.iloc[:400],y.iloc[:400])
        p = first.predict_proba(x.iloc[400:])
        np.testing.assert_array_equal(p,second.predict_proba(x.iloc[400:]))
        stream = io.BytesIO();joblib.dump(first,stream);stream.seek(0)
        np.testing.assert_array_equal(p,joblib.load(stream).predict_proba(x.iloc[400:]))


def test_metrics_have_known_ranking_and_confusion_values():
    result = scored([0,0,1,1],[.1,.8,.4,.9],.5)
    assert result['confusion_matrix']==[[1,1],[1,1]]
    assert result['roc_auc']==.75
    assert result['average_precision']==pytest.approx(5/6)
    assert result['f1']==result['precision']==result['recall']==.5
    assert result['alerts_per_1000']==500
