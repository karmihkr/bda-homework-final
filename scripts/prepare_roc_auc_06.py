"""Read-only provenance investigation and protocol freeze, before model development."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import telemetry_failure_modeling as legacy
from generator.tdg import facts

DOC = ROOT / 'docs/roc_auc_06'


def prepare():
    if DOC.exists():
        raise RuntimeError('Research directory already exists; preserve it and choose a new version.')
    DOC.mkdir(parents=True)
    git_status = subprocess.check_output(['git', 'status', '--porcelain=v1'], cwd=ROOT, text=True)
    history = subprocess.check_output(['git', 'log', '-5', '--format=%h %s'], cwd=ROOT, text=True)
    paths = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines()
    protected = {ROOT / p for p in paths}
    for folder in ['processed/telemetry_failure', 'data', 'artifacts', 'presentation', 'docs']:
        protected.update(p for p in (ROOT / folder).rglob('*') if p.is_file() and not p.is_relative_to(DOC))
    protected.add(ROOT / '.git/index')
    protected = {p for p in protected if p.is_file()}
    legacy.dump(DOC / 'preservation_before.json', {str(p.relative_to(ROOT)): legacy.sha256(p) for p in sorted(protected)})
    legacy.dump(DOC / 'initial_worktree.json', {'status': git_status, 'history': history})
    passport = json.loads((ROOT / 'dataset/reference/passport.json').read_text())
    manifest = pd.read_csv(ROOT / 'dataset/MANIFEST.csv').set_index('path')
    nodes = pd.read_csv(ROOT / 'dataset/raw/dictionaries/nodes_snapshot_2025-10-01.csv')
    ctx = {'nodes': {'id': nodes.sort_values('node_id').node_id.to_numpy(dtype=object)},
           'start': np.datetime64(passport['period_start'])}
    records = []
    daily = []
    node_counts = []
    from telemetry_hw import discover
    for path in discover(ROOT / 'dataset'):
        content = path.read_bytes()
        count = len(content.splitlines())
        relative = str(path.relative_to(ROOT / 'dataset'))
        day = path.parent.name.removeprefix('dt=')
        d = int((np.datetime64(day) - ctx['start']) / np.timedelta64(1, 'D'))
        replay = facts.generate_telemetry(d, count, ctx, facts.day_rng(passport['seed'], d, 3),
                                          incident=(d == passport['broken_day_index']))
        replay_bytes = replay.to_json(orient='records', lines=True, force_ascii=False, date_format='iso').encode()
        digest = hashlib.sha256(content).hexdigest()
        row = {'path': relative, 'rows': count, 'bytes': len(content), 'sha256': digest,
               'manifest_match': digest == manifest.loc[relative, 'sha256'],
               'generator_replay_byte_match': replay_bytes == content}
        records.append(row)
        # Actual source records, not regenerated records, supply diagnostic counts.
        actual = pd.read_json(path, lines=True)
        severity = actual.groupby('level').size().to_dict()
        daily.append({'day': day, 'source': 'late_delivery' if 'late_delivery' in relative else 'raw', **severity})
        node_counts.append(actual.groupby(['node_id', 'level']).size().unstack(fill_value=0))
    legacy.dump(DOC / 'source_manifest.json', records)
    pd.DataFrame(daily).fillna(0).sort_values('day').to_csv(DOC / 'events_by_day_source.csv', index=False)
    counts = pd.concat(node_counts).groupby(level=0).sum().fillna(0)
    counts.join(nodes.set_index('node_id')[['node_type', 'region_id']]).to_csv(DOC / 'events_by_node.csv')
    counts.join(nodes.set_index('node_id')[['node_type', 'region_id']]).groupby('node_type')[['INFO', 'WARN', 'ERROR']].sum().to_csv(DOC / 'events_by_node_category.csv')
    dates = pd.DataFrame(daily).fillna(0)
    dates['week'] = pd.to_datetime(dates.day).dt.to_period('W').astype(str)
    dates.groupby('week')[['INFO', 'WARN', 'ERROR']].sum().to_csv(DOC / 'events_by_week.csv')
    evidence = {'files': len(records), 'rows': sum(x['rows'] for x in records),
                'manifest_matches': sum(x['manifest_match'] for x in records),
                'byte_exact_generator_replays': sum(x['generator_replay_byte_match'] for x in records),
                'passport': passport, 'code_sha256': {str(p.relative_to(ROOT)): legacy.sha256(p) for p in
                    [ROOT / 'generator/tdg/facts.py', ROOT / 'generator/tdg/__main__.py', ROOT / 'generator/tdg/config.py', ROOT / 'telemetry_hw.py']}}
    legacy.dump(DOC / 'provenance_verification.json', evidence)
    (DOC / 'data_provenance.md').write_text(f'''# Происхождение данных

Исследован существующий набор `dataset/`, а не вновь созданная выборка. Найдены исходный учебный генератор `generator/tdg/`, README генератора, паспорт и `MANIFEST.csv`.

Паспорт: версия {passport['generator_version']}, уровень {passport['level']}, seed {passport['seed']}, начало {passport['period_start']}, {passport['period_days']} суток, {passport['nodes']} узлов. Реальных измерений оператора или независимо подтверждённых аварий в этих источниках нет.

Проверены {len(records)} исходных JSONL: {sum(x['rows'] for x in records):,} строк. SHA-256 совпал с MANIFEST для {evidence['manifest_matches']} файлов. Текущий `facts.generate_telemetry`, seed из паспорта, поток `day_rng(seed, day, 3)` и наблюдаемое число строк воспроизвели побайтно {evidence['byte_exact_generator_replays']} файлов. Список и хеши — `source_manifest.json`. Проверка не перезаписывала dataset и не генерировала CDR/tickets.

Это сильное подтверждение конкретного механизма генерации **телеметрии при заданных суточных объёмах**. Полный процесс генерации комплекта, его первоначальное окружение и личность первоначального создателя независимо не восстановлены. Git содержит два исторических коммита, но не сертификат происхождения; история и текущее состояние сохранены в `initial_worktree.json`. Нет оснований приписывать данные реальному оператору.

Генератор выбирает node_id равномерно, load/latency/error_rate генерирует независимо для каждой записи; WARN задаётся по текущему error_rate >0.02 до округления. ERROR создаётся случайно в единственные сценарные сутки. Персистентная предаварийная динамика узла в этом коде не задана. Справочник содержит node_type и region_id; связи этих полей с риском WARN генератор не задаёт. Сценарий ERROR из паспорта используется только для проверки происхождения, никогда в X/y.

Источник модели: raw/telemetry и late_delivery/telemetry; правила чтения/UTC/нормализации — `telemetry_hw.py` и `telemetry_failure_modeling.py`. Существующие DVC Parquet и исторические модели сохраняются. ingest_ts у телеметрии отсутствует: event-time cutoff проверяем, фактическое время доставки полностью восстановить нельзя. Late-delivery не означает новую нетронутую будущую телеметрию.
''')
    protocol = {
        'version': 'roc_auc_06_v1', 'seed': 42,
        'primary': 'future WARN/ERROR in [cutoff, cutoff+7d), original history population [cutoff-7d, cutoff)',
        'selection_metric': 'inner validation ROC-AUC; AP secondary tie-break; then fixed candidate order',
        'weekly_cutoff_days': list(range(7, 78, 7)), 'outer_cutoff_days': list(range(42, 78, 7)),
        'inner_validation': 'outer cutoff minus 14 days; one full week of labels',
        'train': 'expanding weekly snapshots, cutoff <= outer cutoff minus 28 days; train labels end <= inner history start',
        'outer': '6 weekly assessment folds; inner labels end <= outer 7-day history start; no validation refit',
        'development_rule': 'Freeze all candidates, features, folds and thresholds before computing any new model results; no adaptive search after outer scores',
        'candidates': ['lr_original', 'lr_memory', 'lr_ema', 'lr_peers', 'lr_all', 'hgb_original', 'hgb_all', 'xgb_original', 'xgb_all', 'rf_all'],
        'parameters': {'LR': 'C=0.1, balanced, max_iter=1500, median+indicators, scaler',
                       'HGB': '80 iterations, learning_rate=.05, depth=3, leaf>=100, l2=10, balanced, early_stopping=False',
                       'XGB': '100 estimators, depth=2, lr=.05, child_weight=50, subsample/colsample=.85, lambda=20, unweighted, hist, n_jobs=4',
                       'RF': '60 estimators, depth=6, leaf>=100, balanced, sqrt features, n_jobs=4'},
        'groups': {'original': 'existing 15 predictors', 'memory': '14/60d rates, past-only smoothed node risk, recurrence, density acceleration, gap CV',
                   'ema': '2/7/21d half-life means within past 60d, fast-slow and recent-baseline differences',
                   'peers': 'earliest available static node type; past-only region mean deviations and historic WARN rates'},
        'thresholds': '0.5; numeric threshold selected on inner validation at 10/20/50 alerts per 1000, then frozen; separate label-free capacity top-K at each outer cutoff',
        'secondary': 'fixed LR original C=.1, same folds; WARN/ERROR combined, WARN-only and ERROR-only horizons 1/3/7; minimum20 positives in train/inner/outer, otherwise no AUC',
        'uncertainty': 'report all 6 outer folds and paired differences; 2000 paired resamples of whole weekly folds, not iid rows; only 6 dates limit inference',
        'test_reuse': 'entire original timeline already inspected; outer folds simulate forward information availability, not genuinely untouched holdout',
        'success': 'outer mean AUC>=.60, >=5/6 folds AUC>=.58, positive lower CI of mean AUC gain versus fixed original LR, AP/prevalence>=1.2 in >=5/6 folds, no worse FP or recall at fixed20 budget, reproducible; otherwise no promotion',
        'promotion': 'never automatic; preserve pipeline, README, presentation, DVC, historical evidence',
        'budget': '60 candidate fits + 6 selected predictions + fixed LR secondary fits; no LightGBM/CatBoost installation, calibration or random internal early-stopping split',
    }
    legacy.dump(DOC / 'protocol.json', protocol)
    print(json.dumps({k: evidence[k] for k in ['files', 'rows', 'manifest_matches', 'byte_exact_generator_replays']}))
    print('Provenance recorded and protocol frozen BEFORE new training.')


if __name__ == '__main__':
    prepare()
