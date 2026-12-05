"""Stochastic latent-state simulation; incident onsets are not feature thresholds."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

CONFIG = json.loads(Path(__file__).with_name('config.json').read_text())


def generate(seed, nodes=None, days=None, config=None):
    c = dict(CONFIG if config is None else config)
    nodes, days = nodes or c['nodes'], days or c['days']
    rng = np.random.default_rng(seed)
    origin = pd.Timestamp(c['start'],tz='UTC')
    ids = np.array([f'V2-{i:05d}' for i in range(nodes)])
    susceptibility = rng.lognormal(0,.45,nodes)
    load0 = rng.uniform(15,65,nodes); latency0=rng.uniform(12,35,nodes)
    error0=rng.uniform(.001,.006,nodes)
    profile=rng.uniform(0,2*np.pi,nodes);missing=rng.uniform(.5,1.5,nodes)*c['missing_daily']
    health=np.zeros(nodes);degrading=np.zeros(nodes,dtype=bool);recover=np.zeros(nodes,dtype=int)
    gaps=np.zeros(nodes,dtype=int);environment=0.; records=[];incidents=[];audit=[]
    for day in range(days):
        environment=.85*environment+rng.normal(0,.3)
        active=recover==0
        starts=active & ~degrading & (rng.random(nodes)<c['degradation_start_daily']*susceptibility)
        degrading[starts]=True
        heals=degrading & (rng.random(nodes)<c['degradation_recovery_daily'])
        degrading[heals]=False;health[heals]*=.2
        health=np.clip(np.where(degrading,health+c['health_increment']+rng.normal(0,.05,nodes),health*.75),0,6)
        gradual_p=1-np.exp(-c['base_hazard']*susceptibility*np.exp(c['health_hazard_coefficient']*health+.2*environment))
        shock=active & (rng.random(nodes)<c['sudden_hazard']*susceptibility)
        gradual=active & ~shock & (rng.random(nodes)<gradual_p)
        failure=shock|gradual
        onset_fraction=rng.uniform(.05,.95,nodes)
        duration=rng.integers(c['recovery_days_min'],c['recovery_days_max']+1,nodes)
        for i in np.flatnonzero(failure):
            onset=origin+pd.Timedelta(days=day+float(onset_fraction[i]))
            incidents.append({'incident_id':f'{seed}-{day}-{i}','node_id':ids[i],'timestamp':onset,
                'incident_type':'shock' if shock[i] else 'health_hazard','severity':'major',
                'duration_hours':int(duration[i]*24),'recovery_timestamp':onset+pd.Timedelta(days=int(duration[i])),
                'available_at':onset+pd.Timedelta(days=1),
                'scenario':'sudden' if shock[i] else ('gradual' if degrading[i] else 'background')})
        spike=rng.random(nodes)<c['false_spike_daily']
        gaps=np.maximum(gaps-1,0)
        new_gap=rng.random(nodes)<c['gap_start_daily']
        gaps[new_gap]=rng.integers(2,5,new_gap.sum())
        observed=(gaps==0)&(rng.random(nodes)>=missing)
        hour=rng.uniform(0,24,nodes)
        daily=np.sin(2*np.pi*hour/24+profile);weekly=np.sin(2*np.pi*day/7)
        # Measurements before an onset use pre-incident state; no backwards effect within the day.
        post_onset=failure & (hour/24>=onset_fraction)
        impact=(recover>0)|post_onset
        load=np.clip(load0+8*daily+3*weekly+2*health+rng.normal(0,4,nodes),0,100)
        latency=np.clip(latency0*(1+.10*health)+rng.normal(0,2+1.5*health,nodes)+spike*20+impact*70,1,500)
        error=np.clip(error0+.003*health+rng.normal(0,.001+.0007*health,nodes)+spike*.025+impact*.15,0,1)
        level=np.where(impact,'ERROR',np.where(error>.02,'WARN','INFO'))
        chosen=np.flatnonzero(observed)
        records.append(pd.DataFrame({'node_id':ids[chosen],
            'timestamp':origin+pd.to_timedelta(day+hour[chosen]/24,unit='D'),
            'load_pct':load[chosen],'latency_ms':latency[chosen],'error_rate':error[chosen],'level':level[chosen]}))
        audit.append(pd.DataFrame({'node_id':ids,'day':origin+pd.Timedelta(days=day),'latent_health':health.copy(),
            'degrading':degrading.copy(),'spike':spike,'observed':observed,'susceptibility':susceptibility}))
        recover=np.maximum(recover-1,0);recover[failure]=duration[failure]
        degrading[failure]=False;health[failure]=0
    telemetry=pd.concat(records,ignore_index=True).sort_values(['timestamp','node_id']).reset_index(drop=True)
    events=pd.DataFrame(incidents,columns=['incident_id','node_id','timestamp','incident_type','severity','duration_hours','recovery_timestamp','available_at','scenario'])
    for column in ['timestamp','recovery_timestamp','available_at']:
        events[column]=pd.to_datetime(events[column],utc=True)
    events=events.sort_values(['timestamp','node_id']).reset_index(drop=True)
    latent=pd.concat(audit,ignore_index=True)
    return telemetry,events,latent
