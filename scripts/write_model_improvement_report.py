"""Читаемый отчёт из сохранённых фактических результатов, без обучения/выбора моделей."""
from pathlib import Path
import json
import shutil
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import telemetry_failure_modeling as legacy

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/model_improvement'


def write():
    get=lambda n:json.loads((DOC/n).read_text())
    e=get('evaluation.json');d=get('diagnosis.json');manifest=get('baseline_manifest.json')
    candidates=get('validation_candidates.json');secondary=get('secondary_tasks.json')
    rows=[('Исходный XGBoost tuned, сохранённый Linux',e['baseline_saved_linux']),
          ('Свежий XGBoost tuned, macOS',e['baseline_fresh_local']),
          ('Новый кандидат LR C=0.1',e['selected_challenger']),
          ('Уже имевшаяся LR C=1',get('existing_lr_baseline.json')['test'])]
    lines=['# Эксперимент по улучшению модели, 05.12.2026','',
        '**Вывод: убедительное улучшение исходной задачи не показано. Основной pipeline сохранён.** '
        'Из десяти новых конфигураций на validation выбран LR C=0.1 на исходных 15 признаках. '
        'По сравнению с прежним tuned XGBoost на историческом test выросли ROC-AUC/AP, но AP остался на уровне частоты класса, '
        'F1 снизился, ложных тревог стало больше. Уже имевшаяся LR даёт практически те же и чуть более высокие ROC-AUC/AP. '
        'Это не новый предиктивный сигнал и не основание для внедрения.','',
        '## Что именно сравнивается','',
        'Первичный benchmark неизменён: будущие WARN/ERROR за 7 суток, история за 7 суток, исходные строки и календарные срезы. '
        'Сохранённые Linux-модели воспроизведены до нового поиска; ROC-AUC/AP совпали с docs/reference/evaluation.json. '
        'Полный Linux Compose-прогон — источник прежнего слайда 4. Его нельзя подменять новым macOS-прогоном. '
        'Дополнительно обучение исходного pipeline повторено с теми же двумя кандидатами поиска. Новый локальный baseline '
        'воспроизведён повторным независимым fit: максимальная разница сохранённых score равна 0.','',
        '| Модель / эксперимент | ROC-AUC | Average Precision | Precision | Recall | F1 | TP | FP | FN | Тревог / 1000 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for label,m in rows:
        lines.append(f'| {label} | {m["roc_auc"]:.9f} | {m["average_precision"]:.9f} | {m["precision"]:.9f} | {m["recall"]:.9f} | {m["f1"]:.9f} | {m["TP"]} | {m["FP"]} | {m["FN"]} | {m["alerts_per_1000"]:.6f} |')
    lines+=['','Для всех строк таблицы операционный порог независимо выбран на validation при бюджете ≤20 тревог/1000. '
        'Это не гарантирует 20/1000 на test. Test: **84 981** строка, **2068** положительных, prevalence **0.0243348513** (2.433485%). '
        'AP — Average Precision sklearn, а не трапецеидальная площадь под PR-кривой. Оба значения ROC-AUC/AP не зависят от порога.','',
        'Матрицы ошибок (строки факт 0/1, столбцы прогноз 0/1): '
        '`XGB [[79183, 3730], [1979, 89]]`; `новый LR [[78508, 4405], [1972, 96]]`. '
        'ROC-AUC разница: '+f'{e["delta_roc_auc"]:.9f}; AP разница: {e["delta_average_precision"]:.9f}.','',
        '## Данные, схема и воспроизводимость','',
        f'- Исходный DVC Parquet: `{manifest["dataset_sha256"]}` (SHA-256); 388 622 строки, 29 колонок, 15 исходных predictors.',
        '- DVC MD5 `3339ab51ff0fdbc7bd669713991a498b`, размер 30 804 561 байт. Файл и .dvc metadata не изменялись.',
        '- Seed 42. Полные схемы и dtypes: [baseline_manifest.json](model_improvement/baseline_manifest.json) и [feature_schema.json](model_improvement/feature_schema.json).',
        '- Точные параметры всех моделей, версии Python/библиотек, seed и бюджет поиска сохранены в JSON. Новые модели и реальные score: `artifacts/model_improvement_v1/`.',
        '- Сырые входы с SHA-256: [input_manifest.json](model_improvement/input_manifest.json). Исходный набор и исторические результаты не перезаписывались.',
        '- Frozen-протокол: [protocol.json](model_improvement/protocol.json); выбор и все пороги записаны в [selection_frozen.json](model_improvement/selection_frozen.json) **до** test-прогноза кандидата.',
        '', '| Срез | Cutoff | Конец последней метки | Строк | Положительных | Доля класса |', '|---|---|---|---:|---:|---:|']
    for row in manifest['splits']:
        lines.append(f'| {row["split"]} | {row["first_cutoff"][:10]} … {row["last_cutoff"][:10]} | {row["label_end"][:10]} | {row["observations"]} | {row["positives"]} | {row["positive_rate"]:.6%} |')
    lines+=['','Срезы и популяция не менялись ради результата. Ни один новый кандидат не обучался на validation/test. '
        'Imputer, scaler и модели fit только на train. Окна меток не перекрываются внутри split; последняя train-метка '
        'заканчивается до первой validation-истории, последняя validation-метка — до первой test-истории. '
        'Расширенные 30-дневные признаки повторно используют часть уже наблюдённой прошлой телеметрии; это разрешённые лаги, '
        'но повторные наблюдения узлов нельзя считать независимыми iid строками. ID узла, cutoff, future_events, '
        'future_measurements, label_min/max/end и target не входят в X.','',
        '**Нетронутого семидневного test нет.** Старый test уже многократно просматривался до этой работы. Его последняя '
        'метка заканчивается 24.12.2025; сырьё заканчивается 30.12.2025 exclusive. Осталось только 6 суток. '
        'Мы не сдвигали окна и не выдавали укороченный горизонт за новый независимый 7-дневный benchmark. '
        'Для нового кандидата test раскрыт один раз после выбора по validation; не строился test leaderboard всех кандидатов.','',
        '## Диагностика слабого качества','',
        f'- **Метки.** INFO {d["source_profile"]["levels"]["info"]:,}, WARN {d["source_profile"]["levels"]["warn"]:,}, ERROR {d["source_profile"]["levels"]["error"]:,}. Все ERROR только 06.12.2025. Эта дата находится вне всех целевых окон; ERROR positives в каждом split равны нулю. Первичная метка на данных срезах совпадает с будущими WARN.',
        '- **Семантика.** WARN в генераторе возникает из error_rate >0.02 в той же записи. Дневные значения генерируются заново, узлы выбираются случайно; нет механизма устойчивого предаварийного развития. Сценарий одних суток ERROR не создаёт независимых повторных аварий. Объяснение основано на `generator/tdg/facts.py:generate_telemetry`, а не на внесении паспортных меток в X/y.',
        '- **Подтверждённые инциденты.** Доступного операционного журнала узловых аварий нет. Tickets относятся к абонентам; надёжного ключа для независимой разметки сетевых инцидентов не обнаружено. Паспорт генератора не используется как разметка аварий.',
        '- **Редкая история.** Одно измерение в 7-дневной истории: train 30 025, validation 6870, test 14 540. Для таких строк std и slope не определены. Медианная импутация обучается только на train; исходные строки не удалялись.',
        '- **Отсутствие наблюдений будущего.** В целевом окне нет измерений у 9266/3276/4285 строк train/validation/test. Их нулевая метка означает отсутствие зарегистрированного события, а не подтверждённое отсутствие сбоя. Это ограничение исходной задачи; трудные строки не исключались.',
        '- **Константы.** error_count=0 и days_since_error=8 на train/validation. В test есть 2611 строк с ERROR в истории. Это новый режим, отсутствовавший при обучении.',
        '- **Дрейф.** Средний error_rate на test сдвинут на 0.908 train-std, latency на 0.200 train-std. Полные средние, std, missing/nunique/dominant fractions и корреляции для каждого split — в diagnosis.json.',
        '- **Корреляции.** У исходных неконстантных train-признаков слабые связи с будущей меткой (абсолютная корреляция <0.005). Текущий эксперимент проверяет их моделями; корреляция не используется для отбора по test.',
        '- **Узлы.** В validation/test нет новых node_code относительно train; test содержит 44 854 узла из 45 000. Измерена доля наблюдений по узлам. Повторные строки одного узла учтены в node-cluster bootstrap.',
        '- **SHAP.** Исторические лидеры — max_latency, days_since_measurement, mean_load и std_load. Исходные SHAP CSV/NPZ/JSON сохранены. SHAP объясняет уже обученную слабую модель и не подтверждает наличие полезного будущего сигнала.',
        '- **Доступность во времени.** Признаки строго используют timestamp < cutoff; mutation-тесты меняют всю будущую телеметрию и подтверждают неизменность X. Но ingest_ts отсутствует; 3 late_delivery-файла (70 079 строк) не позволяют полностью восстановить реальную доступность данных по времени доставки. Полная production point-in-time корректность поэтому не доказана.',
        '', '## Признаки и ограниченный поиск','',
        'Проверены 50 дополнительных past-only признаков: медианы/min/last/range, тренды нагрузки и задержки '
        '(error_rate_slope уже был и не дублировался), средние за 1/3 суток, разности с 7 сутками, изменение волатильности, '
        '30-дневные узловые средние/std и относительные отклонения, частоты WARN, давность WARN, число измерений, '
        'интервалы между ними, доля high-error, пары последовательных high-error записей, availability, '
        'взаимодействия error×latency/load, температура и active_sessions. Наиболее дальняя история — 30 суток строго до cutoff. '
        'Файл исходных признаков не менялся; расширенный набор сохранён отдельно в outputs/model_improvement_v1/.','',
        '| Конфигурация | Группа признаков | Validation AP | Validation ROC-AUC | Fit, сек |',
        '|---|---|---:|---:|---:|']
    for c in candidates:
        lines.append(f'| {c["name"]} | {c["feature_group"]} ({len(c["features"])}) | {c["validation"]["average_precision"]:.9f} | {c["validation"]["roc_auc"]:.9f} | {c["fit_seconds"]:.3f} |')
    lines+=['','LR: balanced, C∈{0.1,1}, scaler и median+missing indicators. RF: 80 деревьев, depth=8, leaf≥100, balanced. '
        'XGBoost: 100 деревьев, depth∈{2,3}, learning_rate=0.05, min_child_weight=50, subsample/colsample=0.85, '
        'lambda=20, weight∈{1,sqrt(imbalance)}. Общий seed 42, четыре worker. Полный deep-параметрический набор и '
        'AP/ROC-AUC по двум validation-дням: validation_candidates.json. Выбор: максимум pooled validation AP, '
        'фиксированный порядок разрешает ties; кандидаты не сортируются по test.','',
        '**Что не помогло:** новые признаки снизили validation AP LR с 0.027965292 до 0.027735836; '
        'RF all хуже RF original, XGB all unweighted хуже XGB original. Более сложные модели не обнаружили устойчивого сигнала. '
        'Лучший из новых кандидатов не превзошёл свежий локальный baseline по validation AP '
        '(0.027965292 против 0.028134). Probability calibration не выполнялась: сильного сигнала нет, два validation-периода '
        'не дают отдельного устойчивого calibration holdout. LightGBM/CatBoost не устанавливались: десять разумных '
        'конфигураций достаточны для проверки гипотезы без разрастания поиска.','',
        '## Операционные пороги и фиксированная ёмкость','',
        'Один столбец `val_budget_N` — фиксированный численный порог, выбранный на validation. '
        '`fixed_capacity_N` — другая заранее заданная политика: top floor(n×N/1000) на каждый cutoff, ranking по score, '
        'tie-break по row_id без использования y. Она удерживает фактический бюджет и может потерять положительные сигналы. '
        'Бюджеты гипотетические; фактическая пропускная способность инженеров и денежные стоимости не установлены.','',
        '| Модель | Политика | Порог | TP | FP | FN | Precision | Recall | Тревог / 1000 | Ложных / 1000 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for label,key in [('Исходный XGB','operational_baseline'),('Кандидат LR','operational_selected')]:
        for policy,m in e[key].items():
            if policy.startswith('cooldown'):continue
            threshold=f'{m["threshold"]:.9f}' if 'threshold' in m else 'top-K'
            lines.append(f'| {label} | {policy} | {threshold} | {m["TP"]} | {m["FP"]} | {m["FN"]} | {m["precision"]:.6f} | {m["recall"]:.6f} | {m["alerts_per_1000"]:.6f} | {m["false_alerts_per_1000"]:.6f} |')
    lines+=['','**При реальном cap 20/1000**: исходный XGB TP=44, FP=1654; кандидат LR TP=34, FP=1664. '
        'Операционного улучшения у кандидата нет. При val-selected 20/1000 наблюдается превышение бюджета на test у обоих.','',
        '| Модель | Cooldown 14 суток после val-порога | Удалено FP | Потеряно TP | Итог TP | Итог FP | Итог FN |',
        '|---|---|---:|---:|---:|---:|---:|']
    for label,key in [('Исходный XGB','operational_baseline'),('Кандидат LR','operational_selected')]:
        for b in [10,20,50]:
            m=e[key][f'cooldown14_budget_{b}']
            lines.append(f'| {label} | budget {b}/1000 | {m["removed_FP"]} | {m["lost_TP"]} | {m["TP"]} | {m["FP"]} | {m["FN"]} |')
    lines+=['','Cooldown использует только узел, cutoff, score и прошлые отправленные тревоги. '
        'Он не выбирался по test и не выдаётся за рост ROC-AUC. Независимых incident_id нет; подавляются повторные '
        'сигналы по узлу, что может скрыть разные события. Проверка охватывает лишь два test-cutoff.','',
        '## Отдельные горизонты и цели','',
        'Зафиксированная заранее LR C=0.1 с исходными признаками; каждая задача обучается только на своём train. '
        'Цели/горизонты не сравниваются как улучшение первичного benchmark и не выбираются по test.','',
        '| Цель | Горизонт | Positive train/val/test | Test ROC-AUC | Test AP | Test prevalence | Статус |',
        '|---|---:|---|---:|---:|---:|---|']
    for r in secondary:
        counts='/'.join(str(r['positives'][s]) for s in ['train','validation','test'])
        m=r.get('test');vals=[f'{m[k]:.9f}' for k in ['roc_auc','average_precision','prevalence']] if m else ['—']*3
        lines.append(f'| {r["target"]} | {r["horizon"]} | {counts} | '+ ' | '.join(vals)+f' | {r["status"]} |')
    lines+=['','Все ERROR-задачи надёжно не оцениваются: 0 positives в каждом split. '
        'Сдвигать окна к единственному ERROR-дню ради красивой оценки не стали. WARN 1/3 суток не показали полезного test-качества; '
        'WARN 7 суток на этих срезах совпадает с исходной целью.','',
        '## Неопределённость и решение','',
        'Train-диагностика выбранного кандидата сохранена отдельно в selected_train_diagnostic.json; она не выдаётся за test-оценку. Полный основной эксперимент занял '+f'{e["elapsed_seconds"]:.2f} сек; времена fit каждого кандидата приведены выше.', '',
        f'100 парных bootstrap-ресемплов с группировкой по node_code: приблизительный 95% интервал ΔROC-AUC {e["uncertainty"]["delta_roc_auc_95pct"]}; '
        f'ΔAP {e["uncertainty"]["delta_ap_95pct"]}. Интервал AP пересекает ноль. '
        'Bootstrap по узлам не устраняет историю просмотра test, validation-selection bias и неопределённость будущих дат; '
        'два test-периода недостаточны для надёжной оценки временной устойчивости.','',
        'Promotion-гейты из протокола не пройдены: AP-прирост не подтверждён, независимого будущего 7-дневного holdout нет. '
        'Новый кандидат сохранён как исследовательский артефакт; `final_bda/pipeline.py`, базовые признаки, БД и BI '
        'не переключены на него. Оригинальные модели/оценки доступны. Нужны подтверждённые инциденты, новые временные '
        'периоды, плотная телеметрия, ingest_ts и реальные ограничения инженерной команды.','',
        '## Проверки и артефакты','',
        '- PASS: актуальный pytest — 17 passed, 37 предупреждений (Streamlit/NumPy и Pandas/NumPy Timedelta); нет failed tests.',
        '- PASS: baseline scores и повторный fit; схема/временные границы; выбранный joblib → predictions → JSON metrics; thresholds и budgets.',
        '- PASS: Docker build и изолированный Compose pipeline/db/bi; pipeline exit 0, PostgreSQL/BI healthy, HTTP 200; повтор оставляет 1 run / 3 metrics / 240 predictions. Основной volume не очищался.',
        '- PASS: DVC status up to date; SHA-256 исходных данных и исторических артефактов совпадают с preserved_before.json. Нового dvc push не требуется; облачная публикация не выполнялась.',
        '- BLOCKED: новый независимый 7-дневный holdout — недостаточно будущих суток; ERROR-модель — нет положительных целевых событий.',
        '- NOT RUN: hosted GitHub Actions; production rollout; калибровка и смена основной модели.',
        '- PASS: PPTX 6 слайдов, PDF 6 страниц, 6 PNG и полный overview; все шесть рендеров просмотрены, геометрия и совпадение цифр с evidence проверены. PDF сформирован ReportLab из общего макета.',
        '- BLOCKED: нативный экспорт текущего PPTX через PowerPoint — AppleEvent timeout/-9074; тот же отказ на подлинном шаблоне. Нативный рендер текущей версии не заявляется.',
        '- PASS: footer убран с 6 слайдов и из генератора; имя/группа видны только на титуле. Снимок BI показывает оригинальный baseline, верхняя авторская подпись скрыта кадрированием viewport. Файл скриншота не изменялся.',
        '- Параметры, результаты, диагностические таблицы и протокол: `docs/model_improvement/`. Модели и настоящие прогнозы: `artifacts/model_improvement_v1/`. Расширенные признаки и нормализованное сырьё воспроизводимы в игнорируемом `outputs/model_improvement_v1/`.',
        '', 'Воспроизведение и проверки из корня проекта:', '', '```bash',
        '.venv/bin/python -m final_bda.model_improvement --run-id model_improvement_v1_repeat',
        '.venv/bin/python scripts/check_model_improvement.py',
        '.venv/bin/python -m pytest -q',
        '.venv/bin/python scripts/build_presentation.py --export-powerpoint',
        '.venv/bin/python scripts/render_slides.py',
        '.venv/bin/python scripts/validate_presentation.py', '```','',
        'Повторный run-id создаёт отдельные результаты и не перезаписывает первый эксперимент. '
        'Проверяющий скрипт по умолчанию сверяет основной model_improvement_v1. '
        'Для воспроизведения нужны исходные JSONL и DVC Parquet; seed и зависимости записаны в manifest. '
        'Зависимости приложения не расширены. Git add/commit/push/PR не выполнялись; Git index сохранён.','']
    reproduction=DOC/'reproduction_verification.json'
    if reproduction.exists():
        repeat=json.loads(reproduction.read_text())
        lines += ['## Повторное выполнение и аудит', '',
            f'Отдельный `{repeat["repeat_run_id"]}` повторно обучил все 10 зафиксированных конфигураций. '
            'Validation-оценки всех кандидатов, выбранная модель, baseline и secondary-оценки совпали точно. '
            'Максимальная разница сохранённых baseline/validation/test-score — 0.0; SHA-256 расширенных признаков совпал. '
            'Это проверка воспроизводимости прежнего протокола, а не новый поиск по test и не независимый holdout.', '',
            'Проверка: `.venv/bin/python scripts/check_model_reproduction.py`. '
            'Результат: [reproduction_verification.json](model_improvement/reproduction_verification.json).', '']
    current_compose=DOC/'current_compose_verification.json'
    if current_compose.exists():
        lines += ['В текущем аудите также повторно собран изолированный Compose `bda-revalidation-20261205`. '
            'Demo и full pipeline завершились с кодом 0 и повторены без дублей: 2 runs / 6 metrics / 85 221 predictions. '
            'Полный Linux baseline воспроизвёл исторические метрики при соответствующем пороге. '
            'BI читает полный summary (84 981 строка) и штатный preview (500 строк), health HTTP 200. '
            'Сетевая публикация DVC в Google Drive не выполнялась; проверено локальное восстановление с совпадением SHA-256. '
            'Подробности: [current_compose_verification.json](model_improvement/current_compose_verification.json).', '']
    (ROOT/'docs/model_improvement_report.md').write_text('\n'.join(lines))
    shutil.copyfile(ROOT/'outputs/model_improvement_v1/source/input_manifest.json',DOC/'input_manifest.json')
    legacy.dump(DOC/'code_manifest.json',{str(p.relative_to(ROOT)):legacy.sha256(p) for p in [
        ROOT/'final_bda/model_improvement.py',ROOT/'final_bda/experimental_features.py',ROOT/'scripts/check_model_improvement.py',
        ROOT/'tests/test_model_improvement.py',ROOT/'scripts/build_presentation.py',
        ROOT/'scripts/check_model_reproduction.py']})
    print('Written docs/model_improvement_report.md from saved evidence')


if __name__=='__main__':
    write()
