"""Русский отчёт и графики исключительно из фактических сохранённых артефактов."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from sklearn.metrics import roc_curve,precision_recall_curve
import telemetry_failure_modeling as legacy
from .run import ROOT,DOC,ART,WORK


def main():
    read=lambda n:json.loads((DOC/n).read_text());results=read('results.json');manifest=read('data_manifest.json');config=read('protocol.json');controls=read('supplemental_controls.json')
    figdir=DOC/'figures';figdir.mkdir(exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
    def save(name):
        plt.tight_layout();plt.savefig(figdir/name,dpi=160);plt.close()
    primary=results['seeds'][0];seed=primary['seed'];folder=WORK/f'seed_{seed}'
    raw=pd.read_parquet(folder/'telemetry.parquet');events=pd.read_parquet(folder/'incidents.parquet')
    audit=pd.read_parquet(folder/'simulator_audit.parquet')
    illustrated=events.assign(day=events.timestamp.dt.floor('D')).merge(audit[['node_id','day','latent_health']],on=['node_id','day'])
    # Illustration only; audit never enters the predictor API or model selection.
    incident=illustrated.loc[illustrated.scenario.eq('gradual')&illustrated.latent_health.ge(2)&illustrated.timestamp.ge(raw.timestamp.min()+pd.Timedelta(days=35))].iloc[0]
    node=incident.node_id;t=incident.timestamp
    g=raw.loc[raw.node_id.eq(node)&raw.timestamp.between(t-pd.Timedelta(days=28),t+pd.Timedelta(days=7))]
    fig,ax=plt.subplots(2,1,figsize=(10,6),sharex=True)
    for a,col,label in zip(ax,['latency_ms','error_rate'],['Задержка, мс','Доля ошибок']):
        a.plot(g.timestamp,g[col],marker='.',label=f'Наблюдения узла {node}');a.axvline(t,color='red',label='Начало симулированного инцидента');a.set_ylabel(label);a.legend()
    ax[-1].xaxis.set_major_locator(mdates.AutoDateLocator(minticks=4,maxticks=6))
    ax[-1].xaxis.set_major_formatter(mdates.DateFormatter('%d.%m.%Y'))
    ax[0].set_title('Пример скрытого ухудшения и восстановления: реальные выходы симулятора');save('degradation.png')
    normal=raw.loc[raw.node_id.ne(node)].groupby('node_id').filter(lambda x: x.error_rate.max()<.05)
    plt.figure(figsize=(10,3))
    if len(normal):
        n=normal.node_id.iloc[0];p=normal.loc[normal.node_id.eq(n)].head(35);plt.plot(p.timestamp,p.latency_ms,marker='.',label=f'Спокойный наблюдаемый участок {n}')
    plt.ylabel('Задержка, мс');plt.title('Пример спокойной телеметрии, без утверждения о скрытом состоянии');plt.legend();save('normal.png')
    plt.figure(figsize=(10,3))
    events.set_index('timestamp').resample('7D').size().plot.bar();plt.xticks(rotation=60,fontsize=7);plt.ylabel('Симулированные инциденты');plt.title(f'Частота инцидентов, seed {seed}');save('incidents.png')
    predictions=pd.read_parquet(ART/f'seed_{seed}/test_predictions.parquet')
    fig,ax=plt.subplots(1,2,figsize=(11,4))
    for name in config['candidate_names']:
        fpr,tpr,_=roc_curve(predictions.target,predictions[name]);ax[0].plot(fpr,tpr,label=name)
        prec,rec,_=precision_recall_curve(predictions.target,predictions[name]);ax[1].plot(rec,prec,label=name)
    ax[0].plot([0,1],[0,1],'--',color='gray');ax[0].set(xlabel='Доля ложных срабатываний',ylabel='Полнота',title='ROC на отложенном test')
    ax[1].axhline(predictions.target.mean(),ls='--',color='gray',label='Доля положительного класса');ax[1].set(xlabel='Полнота',ylabel='Точность',title='Precision–Recall на test')
    for a in ax:a.legend(fontsize=8)
    save('roc_pr.png')
    cm=np.array(primary['models'][primary['selected']]['test']['confusion_matrix']);plt.figure(figsize=(4,4));plt.imshow(cm,cmap='Blues')
    for (i,j),v in np.ndenumerate(cm):plt.text(j,i,str(v),ha='center',va='center')
    plt.xticks([0,1],['Нет сигнала','Тревога']);plt.yticks([0,1],['Нет инцидента','Инцидент']);plt.xlabel('Прогноз');plt.ylabel('Факт симуляции');plt.title('Матрица ошибок выбранной модели');save('confusion.png')
    fig,ax=plt.subplots(1,2,figsize=(10,4));x=np.arange(3)
    for i,name in enumerate(config['candidate_names']):
        for a,key in zip(ax,['roc_auc','average_precision']):a.bar(x+(i-1.5)*.18,[s['models'][name]['test'][key] for s in results['seeds']],width=.18,label=name)
    for a,title in zip(ax,['ROC-AUC','Средняя точность (AP)']):a.set_xticks(x,[str(s['seed']) for s in results['seeds']]);a.set_title(title);a.set_xlabel('Начальное состояние симуляции');a.legend(fontsize=7)
    save('models_seeds.png')
    fig,ax=plt.subplots(1,2,figsize=(10,4))
    for s in results['seeds']:
        ops=s['models'][s['selected']]['operational'];b=[10,20,50]
        ax[0].plot(b,[ops[f'val_budget_{v}']['alerts_per_1000'] for v in b],marker='o',label=str(s['seed']))
        ax[1].plot(b,[ops[f'capacity_{v}']['recall'] for v in b],marker='o',label=str(s['seed']))
    ax[0].set(xlabel='Бюджет на validation / 1000',ylabel='Фактические тревоги test / 1000',title='Перенос численного порога')
    ax[1].set(xlabel='Строгая ёмкость / 1000',ylabel='Полнота test',title='Отдельная политика top-K')
    for a in ax:a.legend(title='Seed')
    save('alerts.png')
    # Lightweight, separate data metadata; large raw/latent tables remain in ignored outputs/.
    datadir=ROOT/'data/telemetry_v2';datadir.mkdir(exist_ok=True)
    legacy.dump(datadir/'generator_config.json',config);legacy.dump(datadir/'manifest.json',manifest)
    lines=['# Version B: исследование симулированных сетевых инцидентов','',
        '**Это новая синтетическая задача, а не улучшение на исходном наборе WARN/ERROR.** '
        'Исходный XGBoost имел ROC-AUC 0.490520884 и AP 0.023886681; предыдущее forward-time исследование — средний AUC 0.502946860. '
        'В исходном генераторе узлы и значения телеметрии выбирались без устойчивого предаварийного процесса, ERROR возникали в одни сценарные сутки. '
        'Проверены сохранённые результаты и происхождение исходного набора: 90 JSONL, seed 20260827; данные не изменялись.','',
        '## Предположения и механизм','',
        'v2 — иллюстративная имитационная модель, не откалиброванная по данным оператора. Параметры, диапазоны и закономерности не являются доказанными эксплуатационными нормами. '
        'Единицы сохранены: load_pct 0–100%, latency_ms в мс, error_rate 0–1. У узлов различаются базовые load/latency/error и латентная восприимчивость. '
        'Суточная и недельная вариация нагрузки, случайные пропуски и разрывы 2–4 дня добавлены как явно новые допущения.','',
        'Скрытый процесс здоровья развивается по дням: случайный вход в деградацию, рост тяжести, возможность самовосстановления. '
        'Инциденты выбираются независимыми случайными бросками с hazard, зависящим от скрытого здоровья, восприимчивости и общего AR(1) окружения. '
        'Отдельный случайный shock-hazard создаёт внезапные инциденты без обязательного измеримого предвестника. '
        'Латентное здоровье влияет на среднее и дисперсию телеметрии; некausal временные всплески могут завершиться без инцидента. '
        'При инциденте моделируется восстановление 1–6 дней. Измерение до времени начала инцидента не получает его последствий. '
        'Общая среда влияет на hazard, но не имеет собственного наблюдаемого датчика — ограничение модели.','',
        'Метки берутся из отдельного журнала onset событий, не из порогов итоговых признаков. '
        'Журнал содержит ID, узел, onset, тип, severity, duration, recovery и сценарий. Это ground truth только внутри симуляции. '
        'Скрытый audit сохранён отдельно; API признаков его не принимает.','',
        '## Замороженный протокол и признаки','',
        f'Пилот: {config["pilot_nodes"]} узлов × {config["pilot_days"]} суток, seed {config["pilot_seed"]}. Повторная генерация побайтно эквивалентна на уровне DataFrame. '
        f'Основные seed заранее: {config["seeds"]}; каждый — {config["nodes"]} узлов × {config["days"]} суток. '
        'Параметры симулятора не менялись после получения качества. Данные разных seed не объединяются при обучении.','',
        'Единица прогноза — узел/cutoff; метка означает onset в [cutoff, cutoff+7 суток). '
        'Наблюдения строго timestamp < cutoff. Окна 3/7/28 суток: mean/std/max/slope нагрузки, задержки и ошибок, short–long изменения, '
        'число измерений/WARN, давность измерения, максимальный gap, доля отсутствующих суток. История инцидентов доступна с задержкой сутки; '
        'будущая длительность и recovery не входят в признаки. Imputer/scaler обучаются только на train. '
        'Weekly outcome windows не перекрываются. Между split есть purge не менее 7 суток до следующего короткого окна; '
        '28-дневная история может повторно использовать старые наблюдения — это допустимые лаги, а не независимые строки.','',
        'Train cutoff: 05.02–30.04.2026; validation: 21.05–18.06.2026; test: 09.07–27.08.2026, последняя метка заканчивается 03.09.2026. '
        'Test зарезервирован до обучения. Победители и пороги **для всех трёх seed** записаны в selection_frozen.json до любых test-предсказаний. '
        'ROC-AUC основной критерий, AP разрешает ties; 4 конфигурации, без поиска по test. LR C=1/0.1, без class_weight; '
        'XGBoost default: 80 деревьев depth3, lr0.1; regularized: 120 depth2, lr0.05, min_child_weight40, lambda15. '
        'Никакой калибровки по test. Brier score сохранён как проверка вероятностей, а не доказательство калибровки.','',
        '## Объём и распределение','',
        '| Seed | Измерения | Инциденты | Gradual / sudden / background | Пропуски | Ложные WARN с полным будущим окном |',
        '|---|---:|---:|---|---:|---:|']
    for s in results['seeds']:
        seed=s['seed'];d=manifest[str(seed)]['diagnostics'];sc=d['scenarios'];z=controls[str(seed)]
        lines.append(f'| {seed} | {d["records"]} | {d["incidents"]} | {sc["gradual"]} / {sc["sudden"]} / {sc["background"]} | {d["missing_fraction"]:.2%} | {z["complete_window_false_warning_observations"]} |')
    lines+=['','Каждый seed содержит 37 недель с инцидентами. Первичный диагностический счётчик false warnings включал конец периода; '
        'в таблице выше исправлена только интерпретация: считаются WARN с полностью наблюдаемыми последующими 7 сутками. Данные и модели не менялись.','',
        '| Seed | Split | Строк | Положительных | Доля класса |','|---|---|---:|---:|---:|']
    for seed,m in manifest.items():
        for split,s in m['splits'].items():lines.append(f'| {seed} | {split} | {s["n"]} | {s["positive"]} | {s["prevalence"]:.4%} |')
    lines+=['','## Фактические результаты','',
        'Таблица всех предобъявленных моделей; строка с выбором определяется только validation. '
        'Precision/Recall/F1 и FP/FN относятся к порогу каждого кандидата, выбранному на validation при бюджете ≤20/1000.','',
        '| Seed | Модель | Выбрана | Test AUC | AP | Precision | Recall | F1 | FP | FN | Тревог/1000 | Brier |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for s in results['seeds']:
        for name,value in s['models'].items():
            m=value['test'];lines.append(f'| {s["seed"]} | {name} | {"да" if name==s["selected"] else "нет"} | {m["roc_auc"]:.9f} | {m["average_precision"]:.9f} | {m["precision"]:.6f} | {m["recall"]:.6f} | {m["f1"]:.6f} | {m["FP"]} | {m["FN"]} | {m["alerts_per_1000"]:.3f} | {value["brier"]:.6f} |')
    lines+=['','| Seed | Выбранная модель | 95% node-bootstrap AUC | 95% AP |','|---|---|---|---|']
    for s in results['seeds']:
        z=controls[str(s['seed'])];lines.append(f'| {s["seed"]} | {s["selected"]} | {z["selected_node_bootstrap_auc_95pct"]} | {z["selected_node_bootstrap_ap_95pct"]} |')
    lines+=['','100 ресемплов с группировкой по узлу сохраняют зависимость повторных cutoff одного узла. '
        'Это приблизительные интервалы внутри симуляции; они не покрывают неопределённость её механизма и общих календарных шоков. Всего 8 test-дней cutoff и 3 seed.','',
        '## Операционные пороги','',
        '| Seed | Политика | TP | TN | FP | FN | Precision | Recall | F1 | Тревог/1000 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for s in results['seeds']:
        for name,m in s['models'][s['selected']]['operational'].items():
            lines.append(f'| {s["seed"]} | {name} | {m["TP"]} | {m["TN"]} | {m["FP"]} | {m["FN"]} | {m["precision"]:.6f} | {m["recall"]:.6f} | {m["f1"]:.6f} | {m["alerts_per_1000"]:.3f} |')
    lines+=['','Численный validation-порог не гарантирует тот же объём на test. Capacity — отдельная top-K политика на каждый cutoff с tie-break node_id, без использования y. '
        'Бюджеты гипотетические; стоимость FP/FN и ёмкость инженеров не измерены. Порог не изменяет ROC-AUC.','',
        '## Отрицательные контроли и ограничения вывода','',
        '| Seed | Test AUC: shuffled train labels | Test AUC: permuted features | Средний validation AUC 12 дополнительных shuffle |','|---|---:|---:|---:|']
    for s in results['seeds']:
        z=controls[str(s['seed'])];lines.append(f'| {s["seed"]} | {s["controls"]["shuffled_labels"]["roc_auc"]:.6f} | {s["controls"]["permuted_features"]["roc_auc"]:.6f} | {z["validation_shuffle_mean_auc"]:.6f} |')
    lines+=['','**Единичный label-shuffle не прошёл строгую проверку близости к 0.50 на каждом seed.** '
        'После обнаружения разброса отдельно зафиксирован supplemental_control_protocol: 12 перестановок на seed оцениваются только на validation. '
        'Результаты всех перестановок сохранены. Это диагностическое дополнение после просмотра исходных контролей, не часть первоначального выбора. '
        'При коррелированных признаках одного скрытого процесса случайные коэффициенты могут случайно выстроиться вдоль или против реального риска; '
        'это возможное объяснение широкого разброса, а не доказанная причина. Независимая перестановка признаков дала значения около случайного уровня. '
        'Mutation-тесты и проверка API не обнаружили доступа к будущему или латентным полям. Контроли не являются универсальным доказательством отсутствия утечки.','',
        'Во всех трёх заранее заданных seed выбранная по validation модель имеет test ROC-AUC выше 0.60, AP значительно выше prevalence. '
        'Результат честно достигнут **в этом новом симуляторе** без настройки генератора по test. Это не результат на реальной сети и не улучшение исходного benchmark. '
        'Сложность сценария зависит от вручную заданной связи health–telemetry–hazard; нужна внешняя проверка правдоподобия, больше seed и иных механизмов. '
        'Не рекомендуем production deployment.','',
        '## Файлы, запуск и интеграция','',
        'Исходные dataset, DVC Parquet, модели, Compose, DB, BI, CI и шесть слайдов сохранены. '
        'README дополнен отдельной секцией. Локальный дополнительный demo: `python -m experiments.telemetry_v2.demo --seed 71201`; '
        'он читает v2 predictions, не пишет в PostgreSQL. Docker/BI не переключены на v2. '
        'Большие raw/features/audit находятся в игнорируемом `outputs/telemetry_v2/`; метаданные — `data/telemetry_v2/`; модели — `artifacts/telemetry_v2/`. '
        'Новые DVC metadata не создавались, dvc push не выполнялся и для исходных данных не нужен. Для публикации самих v2-данных отдельно добавить их в DVC и затем синхронизировать вручную.','',
        'Генерация/обучение: `python -m experiments.telemetry_v2.run` (отказывается перезаписывать завершённый results.json). '
        'Проверка моделей: `python -m experiments.telemetry_v2.verify`; отчёт/графики: `python -m experiments.telemetry_v2.report`; '
        'тесты: `python -m pytest -q`. Конфигурация, версии пакетов, параметры моделей и SHA-256 сохранены.','',
        'Предложение для слайда 4: отдельная пометка «Version B — альтернативный синтетический сценарий, simulated incident onset», '
        'три test AUC/AP и ограничения контролей. Не заменять исходные метрики и не называть это ростом качества на прежней задаче. '
        'Презентация в этом задании не менялась; дата/повторяющийся footer не возвращались.','',
        '## Графики','']
    for p in sorted(figdir.glob('*.png')):lines.append(f'![{p.stem}](figures/{p.name})\n')
    (DOC/'final_report.md').write_text('\n'.join(lines))
    print('Русский отчёт и',len(list(figdir.glob('*.png'))),'графиков сохранены')


if __name__=='__main__':main()
