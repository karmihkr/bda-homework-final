"""Единая транзакционная схема PostgreSQL; SQLite служит локальной проверке."""
import os
import time
import pandas as pd
from sqlalchemy import (create_engine, MetaData, Table, Column, String, Integer, Float,
                        JSON, ForeignKey, select, delete)
from sqlalchemy.exc import OperationalError

metadata = MetaData()
runs = Table('runs', metadata,
    Column('run_id', String(64), primary_key=True), Column('mode', String(16), nullable=False),
    Column('observations', Integer, nullable=False), Column('test_rows', Integer, nullable=False),
    Column('summary', JSON, nullable=False))
model_metrics = Table('model_metrics', metadata,
    Column('run_id', ForeignKey('runs.run_id', ondelete='CASCADE'), primary_key=True),
    Column('model', String(64), primary_key=True), Column('roc_auc', Float),
    Column('average_precision', Float), Column('threshold', Float),
    Column('TP', Integer), Column('TN', Integer), Column('FP', Integer), Column('FN', Integer))
predictions = Table('predictions', metadata,
    Column('run_id', ForeignKey('runs.run_id', ondelete='CASCADE'), primary_key=True),
    Column('row_id', String(128), primary_key=True), Column('node_code', String(64)),
    Column('cutoff', String(64)), Column('target', Integer), Column('scores', JSON, nullable=False))


def engine_from_env(url=None):
    url = url or os.environ.get('DATABASE_URL', 'sqlite:///outputs/local.db')
    kwargs = {'connect_args': {'connect_timeout': 5}} if url.startswith('postgresql') else {}
    return create_engine(url, pool_pre_ping=True, **kwargs)


def wait_for_db(engine, attempts=12, delay=2):
    for i in range(attempts):
        try:
            with engine.connect() as conn:
                conn.execute(select(1))
            return
        except OperationalError:
            if i == attempts - 1:
                raise
            time.sleep(delay)


def persist(engine, run_id, summary, scores, frame):
    metadata.create_all(engine)
    metrics_rows = [dict(run_id=run_id, model=name,
        **{k: value.get(k) for k in ('roc_auc','average_precision','threshold','TP','TN','FP','FN')})
        for name, value in scores.items()]
    rows = [dict(run_id=run_id, row_id=str(r.row_id), node_code=str(r.node_code),
        cutoff=str(r.cutoff), target=int(r.target), scores=r.scores) for r in frame.itertuples()]
    # Сериализуем параллельные повторные запуски одного run_id в PostgreSQL.
    with engine.begin() as conn:
        if engine.dialect.name == 'postgresql':
            from sqlalchemy import text
            conn.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(run_id[:15], 16)})
        for table in (predictions, model_metrics, runs):
            conn.execute(delete(table).where(table.c.run_id == run_id))
        conn.execute(runs.insert(), dict(run_id=run_id, mode=summary['mode'],
            observations=summary['observations'], test_rows=len(frame), summary=summary))
        conn.execute(model_metrics.insert(), metrics_rows)
        for offset in range(0, len(rows), 2000):
            conn.execute(predictions.insert(), rows[offset:offset+2000])


def read_dashboard(engine, run_id=None):
    with engine.connect() as conn:
        listing = pd.read_sql(select(runs.c.run_id, runs.c.mode, runs.c.observations), conn)
        if listing.empty:
            return listing, None, pd.DataFrame(), pd.DataFrame()
        selected = run_id or listing.iloc[-1].run_id
        summary = conn.execute(select(runs.c.summary).where(runs.c.run_id == selected)).scalar_one()
        metrics = pd.read_sql(select(model_metrics).where(model_metrics.c.run_id == selected), conn)
        sample = pd.read_sql(select(predictions).where(predictions.c.run_id == selected).limit(500), conn)
    return listing, summary, metrics, sample
