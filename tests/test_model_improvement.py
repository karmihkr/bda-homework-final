import numpy as np
import pandas as pd
import pytest
from final_bda.features import demo_source
from final_bda.experimental_features import past_features
from final_bda.model_improvement import budget_threshold, capacity_decisions, scored


def test_new_features_ignore_cutoff_and_future_telemetry():
    raw=demo_source(nodes=4)
    cutoff=pd.Timestamp('2025-11-19',tz='UTC')
    before=past_features(raw,cutoff)
    changed=raw.copy()
    mask=changed.timestamp.ge(cutoff)
    changed.loc[mask,['load_pct','latency_ms','error_rate']]=999999
    changed.loc[mask,'level']='error'
    # Искусственная строка точно в cutoff также должна исключаться.
    changed=pd.concat([changed,pd.DataFrame([{'node_id':'FUTURE_ONLY','timestamp':cutoff,
        'level':'warn','load_pct':999,'latency_ms':999,'error_rate':1.}])],ignore_index=True)
    pd.testing.assert_frame_equal(before,past_features(changed,cutoff))
    assert 'FUTURE_ONLY' not in before.index


def test_long_baseline_and_short_delta_use_actual_past_values():
    cutoff=pd.Timestamp('2025-11-01',tz='UTC')
    raw=pd.DataFrame({'node_id':['A']*4,'timestamp':pd.to_datetime(['2025-10-10','2025-10-27','2025-10-30','2025-11-01'],utc=True),
        'level':['info','warn','info','error'],'load_pct':[10.,20.,40.,999.],
        'latency_ms':[10.,20.,40.,999.],'error_rate':[.01,.03,.01,1.]})
    row=past_features(raw,cutoff).loc['A']
    assert row['shape_load_median']==30
    assert row['long_load_mean30']==pytest.approx(70/3)
    assert row['short_load_mean3']==40
    assert row['short_load_delta3_7']==10
    assert row['activity_days_since_warn30']==5


def test_threshold_budget_ties_and_reject_test_selection():
    frame=pd.DataFrame({'split':['validation']*1000,'target':[1]+[0]*999})
    p=np.repeat(.2,1000)
    t=budget_threshold(frame,p,20)
    assert np.sum(p>=t)==0  # ties нельзя случайно обрезать через y
    with pytest.raises(ValueError):
        budget_threshold(frame.assign(split='test'),p,20)


def test_capacity_policy_is_label_free_and_respects_each_date():
    frame=pd.DataFrame({'row_id':[f'row-{i:04d}' for i in range(2000)],
        'cutoff':np.repeat(pd.to_datetime(['2025-12-10','2025-12-17'],utc=True),1000),'target':np.arange(2000)%2})
    p=np.repeat(.5,2000)
    d=capacity_decisions(frame,p,20)
    assert d.sum()==40
    assert np.array_equal(d,capacity_decisions(frame.assign(target=1-frame.target),p,20))
    assert (pd.Series(d).groupby(frame.cutoff).sum()==20).all()
    m=scored(frame.target,np.arange(2000)/2000,.98)
    assert m['TP']+m['FP']+m['TN']+m['FN']==len(frame)
    assert m['FN']==frame.target.sum()-m['TP']
