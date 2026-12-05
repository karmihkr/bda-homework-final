"""Признаки существующего исследования; отдельный компактный технический режим."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
import telemetry_failure_modeling as legacy


def demo_source(nodes=120, seed=42):
    """Независимые синтетические события, не подвыборка полного эксперимента."""
    rng = np.random.default_rng(seed)
    n = nodes * 90
    return pd.DataFrame({
        'node_id': np.tile([f'ND{x:06d}' for x in range(nodes)], 90),
        'timestamp': pd.date_range('2025-10-01', periods=90, tz='UTC').repeat(nodes),
        'level': rng.choice(['info', 'warn', 'error'], n, p=[.98, .018, .002]),
        'load_pct': rng.uniform(5, 95, n),
        'latency_ms': rng.lognormal(3, .4, n),
        'error_rate': rng.uniform(0, .03, n),
    })


def validate_features(frame):
    required = {*legacy.FEATURES, 'row_id', 'node_code', 'cutoff', 'split', 'target',
                'hist_min', 'hist_max', 'history_start', 'label_end', 'future_measurements',
                'future_events', 'label_min', 'label_max'}
    if required - set(frame):
        raise ValueError(f'Отсутствуют колонки: {sorted(required - set(frame))}')
    if frame.empty or frame.row_id.isna().any() or not frame.row_id.is_unique:
        raise ValueError('Таблица пуста или нарушен уникальный row_id')
    if frame[list(required - set(legacy.FEATURES) - {'label_min','label_max'})].isna().any().any():
        raise ValueError('Пропуски в ключах, временных границах или метке')
    if not frame.target.isin([0, 1]).all() or set(frame.split) != {'train', 'validation', 'test'}:
        raise ValueError('Некорректная метка или набор временных срезов')
    values = frame[legacy.FEATURES].to_numpy(dtype=float)
    if np.isinf(values).any():
        raise ValueError('Бесконечные значения признаков')
    for name in legacy.FEATURES:
        if not pd.api.types.is_numeric_dtype(frame[name]) or frame[name].isna().all():
            raise ValueError(f'Недопустимый признак: {name}')
    if not (frame.hist_min.ge(frame.history_start) & frame.hist_max.lt(frame.cutoff)
            & frame.hist_min.le(frame.hist_max) & frame.label_end.gt(frame.cutoff)).all():
        raise ValueError('Нарушена временная граница признаков')
    if not (frame.label_end.eq(frame.cutoff + legacy.days_delta(legacy.HORIZON))
            & frame.history_start.eq(frame.cutoff - legacy.days_delta(legacy.WINDOW))
            & frame.target.eq(frame.future_events.gt(0).astype(int))
            & frame.future_measurements.ge(frame.future_events)).all():
        raise ValueError('Некорректный горизонт или несогласованная метка')
    positive = frame.loc[frame.target.eq(1)]
    if not (positive.label_min.ge(positive.cutoff)
            & positive.label_max.lt(positive.label_end)).all():
        raise ValueError('Положительная метка вне будущего окна')
    for _, part in frame.groupby('split'):
        if part.target.nunique() != 2:
            raise ValueError('Каждый срез должен содержать оба класса')
        cuts = sorted(part.cutoff.unique())
        if any(b - a < legacy.days_delta(legacy.HORIZON) for a, b in zip(cuts, cuts[1:])):
            raise ValueError('Пересечение окон метки')
    parts = [frame.loc[frame.split.eq(s)] for s in ('train', 'validation', 'test')]
    for left, right in zip(parts, parts[1:]):
        if left.label_end.max() > right.history_start.min():
            raise ValueError('Пересечение истории и меток между срезами')
    return frame


def prepare(output=Path('data/features.parquet'), dataset=Path('dataset'), mode='full'):
    output, dataset = Path(output), Path(dataset)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Аудит генерации отделён от исторических результатов.
    audit = output.parent / ('audit_' + mode)
    audit.mkdir(exist_ok=True)
    legacy.apply_config(legacy.CONFIG)
    if mode == 'demo':
        source = demo_source()
        origin = {'mode': 'demo', 'seed': 42, 'source': 'final_bda.features.demo_source'}
    else:
        fingerprint, inputs = legacy.input_fingerprint(dataset, legacy.CONFIG)
        source, profile = legacy.load_data(dataset, audit)
        origin = {'mode': 'full', 'fingerprint': fingerprint, 'inputs': inputs, 'source': profile}
    frame, _ = legacy.build_dataset(source, audit)
    validate_features(frame)
    frame.to_parquet(output, index=False)
    metadata = {'rows': len(frame), 'columns': len(frame.columns),
                'schema': {k: str(v) for k, v in frame.dtypes.items()},
                'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'provenance': origin}
    legacy.dump(output.with_suffix('.manifest.json'), metadata)
    return frame


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=['demo', 'full'], default='full')
    p.add_argument('--dataset', type=Path, default=Path('dataset'))
    p.add_argument('--output', type=Path, default=Path('data/features.parquet'))
    a = p.parse_args()
    prepare(a.output, a.dataset, a.mode)
