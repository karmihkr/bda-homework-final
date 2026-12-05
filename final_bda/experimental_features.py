"""Past-only признаки для отдельного эксперимента; исходный DVC Parquet не меняется."""
import numpy as np
import pandas as pd

NUMERIC = {'load':'load_pct', 'latency':'latency_ms', 'error':'error_rate'}


def past_features(raw, cutoff):
    """Только timestamp < cutoff; никаких label/future полей и статистик test-популяции."""
    cutoff = pd.Timestamp(cutoff)
    past = raw.loc[raw.timestamp.lt(cutoff) & raw.timestamp.ge(cutoff-pd.Timedelta(days=30))].copy()
    hist = past.loc[past.timestamp.ge(cutoff-pd.Timedelta(days=7))].copy()
    hist = hist.sort_values(['node_id','timestamp'],kind='stable')
    g = hist.groupby('node_id',sort=True)
    result = pd.DataFrame(index=g.size().index)
    t = (hist.timestamp-(cutoff-pd.Timedelta(days=7))).dt.total_seconds()/86400
    hist['_t']=t;hist['_tt']=t*t
    for label,col in NUMERIC.items():
        base=g[col].agg(['mean','median','min','std','max','last'])
        result[f'shape_{label}_median']=base['median']
        result[f'shape_{label}_min']=base['min']
        result[f'shape_{label}_last']=base['last']
        result[f'shape_{label}_range']=base['max']-base['min']
        # error_rate_slope уже есть: не дублируем его.
        if label!='error':
            hist['_ty']=hist['_t']*hist[col]
            a=hist.groupby('node_id').agg(n=(col,'count'),t=('_t','sum'),tt=('_tt','sum'),ty=('_ty','sum'),v=(col,'sum'))
            den=a.n*a.tt-a.t*a.t
            result[f'shape_{label}_slope']=(a.n*a.ty-a.t*a.v)/den.where(den>1e-12)
        short=hist.loc[hist.timestamp.ge(cutoff-pd.Timedelta(days=3))].groupby('node_id')[col].agg(['mean','std'])
        recent=hist.loc[hist.timestamp.ge(cutoff-pd.Timedelta(days=1))].groupby('node_id')[col].mean()
        long=past.groupby('node_id')[col].agg(['mean','std'])
        result[f'short_{label}_mean3']=short['mean']
        result[f'short_{label}_mean1']=recent
        result[f'short_{label}_delta3_7']=short['mean']-base['mean']
        result[f'short_{label}_volatility_delta']=short['std']-base['std']
        result[f'long_{label}_mean30']=long['mean']
        result[f'long_{label}_std30']=long['std']
        result[f'long_{label}_relative7_30']=(base['mean']-long['mean'])/long['std'].where(long['std']>1e-9)
    for days in (1,3,30):
        sub=past.loc[past.timestamp.ge(cutoff-pd.Timedelta(days=days))]
        count=sub.groupby('node_id').size().reindex(result.index,fill_value=0)
        result[f'activity_count{days}']=count
        warnings=sub.loc[sub.level.eq('warn')].groupby('node_id').size().reindex(result.index,fill_value=0)
        result[f'activity_warn_rate{days}']=warnings/count.replace(0,np.nan)
    gaps=g.timestamp.diff().dt.total_seconds()/86400
    hist['_gap']=gaps
    hist['_high']=hist.error_rate.gt(.02).astype(float)
    hist['_prev_high']=hist.groupby('node_id')['_high'].shift(fill_value=0)
    hist['_pair_high']=hist['_high']*hist['_prev_high']
    ag=hist.groupby('node_id').agg(gap_mean=('_gap','mean'),gap_max=('_gap','max'),high_fraction=('_high','mean'),consecutive_high_pairs=('_pair_high','sum'))
    for col in ag:result[f'activity_{col}']=ag[col]
    warning_time=past.loc[past.level.eq('warn')].groupby('node_id').timestamp.max()
    result['activity_days_since_warn30']=((cutoff-warning_time).dt.total_seconds()/86400).reindex(result.index).fillna(31.)
    result['activity_available1']=result.activity_count1.gt(0).astype(float)
    result['activity_available3']=result.activity_count3.gt(0).astype(float)
    result['interaction_error_latency']=g.error_rate.mean()*g.latency_ms.mean()
    result['interaction_error_load']=g.error_rate.mean()*g.load_pct.mean()
    for col in ['temperature_c','active_sessions']:
        if col in hist:
            vals=pd.to_numeric(hist[col],errors='coerce')
            work=hist.assign(_value=vals).groupby('node_id')._value.agg(['mean','std'])
            for stat in work:result[f'extra_{col}_{stat}']=work[stat]
    return result.replace([np.inf,-np.inf],np.nan).astype(float)
