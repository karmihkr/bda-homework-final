"""Observable past-only predictors; simulation audit is deliberately not accepted."""
import numpy as np
import pandas as pd


def predictors(telemetry, incidents, cutoff):
    c=pd.Timestamp(cutoff)
    past=telemetry.loc[telemetry.timestamp.lt(c)&telemetry.timestamp.ge(c-pd.Timedelta(days=28))].copy()
    g=past.groupby('node_id');result=pd.DataFrame(index=g.size().index)
    for days in [3,7,28]:
        h=past.loc[past.timestamp.ge(c-pd.Timedelta(days=days))].copy()
        h['time']=(h.timestamp-c).dt.total_seconds()/86400
        h['warning']=h.level.eq('WARN').astype(float)
        grouped=h.groupby('node_id')
        for metric in ['load_pct','latency_ms','error_rate']:
            a=grouped[metric].agg(['mean','std','max'])
            for stat in a:result[f'{metric}_{stat}_{days}']=a[stat]
            h['_ty']=h.time*h[metric];h['_tt']=h.time**2
            sums=h.groupby('node_id').agg(n=(metric,'count'),t=('time','sum'),tt=('_tt','sum'),ty=('_ty','sum'),y=(metric,'sum'))
            den=sums.n*sums.tt-sums.t**2
            result[f'{metric}_slope_{days}']=(sums.n*sums.ty-sums.t*sums.y)/den.where(den>1e-10)
        result[f'count_{days}']=grouped.size().reindex(result.index,fill_value=0)
        result[f'warning_{days}']=grouped.warning.sum().reindex(result.index,fill_value=0)
    for metric in ['load_pct','latency_ms','error_rate']:
        result[f'{metric}_delta_3_28']=result[f'{metric}_mean_3']-result[f'{metric}_mean_28']
        result[f'{metric}_relative_7_28']=result[f'{metric}_mean_7']/result[f'{metric}_mean_28'].clip(lower=1e-6)
    result['days_since_measurement']=(c-g.timestamp.max()).dt.total_seconds()/86400
    gaps=past.sort_values('timestamp').groupby('node_id').timestamp.diff().dt.total_seconds()/86400
    result['gap_max']=gaps.groupby(past.node_id).max()
    result['missing_fraction7']=1-result.count_7/7
    # Registry delivery is delayed one day; ongoing events provide no future recovery duration.
    known=incidents.loc[incidents.timestamp.lt(c)&incidents.available_at.lt(c)]
    result['known_incidents28']=known.loc[known.timestamp.ge(c-pd.Timedelta(days=28))].groupby('node_id').size().reindex(result.index,fill_value=0)
    last=known.groupby('node_id').timestamp.max()
    result['days_since_incident']=(c-last).dt.total_seconds().div(86400).reindex(result.index).fillna(365)
    return result.replace([np.inf,-np.inf],np.nan).astype(float)


def snapshot(telemetry,incidents,cutoff,split):
    c=pd.Timestamp(cutoff);x=predictors(telemetry,incidents,c)
    future=incidents.loc[incidents.timestamp.ge(c)&incidents.timestamp.lt(c+pd.Timedelta(days=7))]
    x['target']=x.index.isin(set(future.node_id)).astype(int)
    x['cutoff']=c;x['label_end']=c+pd.Timedelta(days=7);x['split']=split
    return x.reset_index()


def build(telemetry,incidents,config):
    origin=pd.Timestamp(config['start'],tz='UTC');parts=[]
    for split in ['train','validation','test']:
        for day in config[f'{split}_cutoff_days']:
            parts.append(snapshot(telemetry,incidents,origin+pd.Timedelta(days=day),split))
    result=pd.concat(parts,ignore_index=True)
    for a,b in [('train','validation'),('validation','test')]:
        assert result.loc[result.split.eq(a),'label_end'].max()<=result.loc[result.split.eq(b),'cutoff'].min()-pd.Timedelta(days=7)
    return result
