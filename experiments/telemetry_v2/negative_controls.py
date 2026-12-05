"""Predeclared repeated train-label permutations; no model selection or threshold tuning."""
import json
import time
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score
from threadpoolctl import threadpool_limits
import telemetry_failure_modeling as legacy
from .run import ROOT,DOC,WORK,model


def main():
    dest=DOC/'negative_control_results.json'
    if dest.exists():raise RuntimeError('Completed controls are preserved.')
    seeds=list(range(910000,910032))
    protocol={'permutation_seeds':seeds,'simulation_seeds':[71201,71202,71203],
        'pipeline':'entire selected model pipeline; no test/validation fit; no thresholds or hyperparameter search',
        'evaluation':'all validation/test labels unchanged; tests used solely for diagnostic null distribution',
        'warning_rule':'report if mean null AUC outside[.45,.55]; not automatic proof of leakage; original vs null rank descriptive',
        'label':'32 independent row permutations of TRAIN only; repeated node observations and dates retained'}
    legacy.dump(DOC/'negative_control_protocol.json',protocol)
    previous=json.loads((DOC/'results.json').read_text());rows=[];summary={}
    for entry in previous['seeds']:
        seed=entry['seed'];selected=entry['selected'];f=pd.read_parquet(WORK/f'seed_{seed}/features.parquet')
        train=f.loc[f.split.eq('train')];val=f.loc[f.split.eq('validation')];test=f.loc[f.split.eq('test')]
        from .run import ART
        import joblib
        bundle=joblib.load(ART/f'seed_{seed}/models.joblib');features=bundle['features']
        original=pd.read_parquet(ART/f'seed_{seed}/test_predictions.parquet')[selected].to_numpy()
        # Exactly reproduce the old single-shuffle LR, which had a different family for two seeds.
        rng=np.random.default_rng(seed+100);old=model('lr_C1')
        with threadpool_limits(limits=4):
            old.fit(train[features],rng.permutation(train.target.to_numpy()))
            oldscore=old.predict_proba(test[features])[:,1]
        oldauc=float(roc_auc_score(test.target,oldscore));assert abs(oldauc-entry['controls']['shuffled_labels']['roc_auc'])<1e-12
        for permseed in seeds:
            rng=np.random.default_rng(permseed+seed);m=model(selected)
            with threadpool_limits(limits=4):
                m.fit(train[features],rng.permutation(train.target.to_numpy()))
                vp=m.predict_proba(val[features])[:,1];tp=m.predict_proba(test[features])[:,1]
            rows.append({'simulation_seed':seed,'permutation_seed':permseed,'model':selected,
                'validation_auc':float(roc_auc_score(val.target,vp)),'test_auc':float(roc_auc_score(test.target,tp)),
                'spearman_with_true_model_score':float(spearmanr(tp,original).statistic)})
        a=np.array([r['test_auc'] for r in rows if r['simulation_seed']==seed]);observed=entry['models'][selected]['test']['roc_auc']
        scorecorr=float(spearmanr(oldscore,original).statistic)
        summary[str(seed)]={'selected':selected,'n_permutations':32,'mean':float(a.mean()),'std':float(a.std(ddof=1)),
            'min':float(a.min()),'max':float(a.max()),'quantiles':np.quantile(a,[.025,.25,.5,.75,.975]).tolist(),
            'original_auc':observed,'null_at_least_original':int((a>=observed).sum()),
            'descriptive_permutation_tail_fraction':float((1+(a>=observed).sum())/33),
            'old_single_shuffle_reproduced':oldauc,'old_shuffle_spearman_with_true_score':scorecorr,
            'train_rows':len(train),'test_rows':len(test),'test_positives':int(test.target.sum()),
            'test_nodes':int(test.node_id.nunique()),'test_cutoffs':int(test.cutoff.nunique()),
            'mean_outside_warning_range':bool(not .45<=a.mean()<=.55)}
        print(seed,summary[str(seed)],flush=True)
    legacy.dump(dest,{'protocol':protocol,'summary':summary,'runs':rows})
    fig,ax=plt.subplots(1,3,figsize=(12,3.8))
    for a,(seed,s) in zip(ax,summary.items()):
        vals=[r['test_auc'] for r in rows if str(r['simulation_seed'])==seed]
        a.hist(vals,bins=10,color='#7900FF',alpha=.7);a.axvline(.5,color='gray',ls='--');a.axvline(s['original_auc'],color='#FF4F12',label='Исходная модель v2')
        a.set(title=f'Симуляция {seed}',xlabel='ROC-AUC после перестановки train-меток',ylabel='Число перестановок');a.legend(fontsize=8)
    fig.tight_layout();fig.savefig(DOC/'figures/negative_controls.png',dpi=160);plt.close(fig)
    lines=['# Повторные отрицательные контроли Version B','',
        'Протокол и 32 seed перестановок сохранены до рефитов. Для каждого simulation seed переобучен весь выбранный pipeline на перемешанных только TRAIN-метках. Validation/test метки не менялись. Модели, гиперпараметры, генератор и пороги основного исследования не подбирались заново.','',
        '| Seed | Модель | Среднее AUC | Std | Min–max | Квантили 2.5–97.5% | Исходный AUC | Null ≥ исходного |',
        '|---|---|---:|---:|---|---|---:|---:|']
    for seed,s in summary.items():lines.append(f'| {seed} | {s["selected"]} | {s["mean"]:.6f} | {s["std"]:.6f} | {s["min"]:.6f}–{s["max"]:.6f} | {s["quantiles"][0]:.6f}–{s["quantiles"][-1]:.6f} | {s["original_auc"]:.6f} | {s["null_at_least_original"]}/32 |')
    lines+=['','## Причина прежних крайних значений','',
        'Прежние одиночные LR-контроли воспроизведены точно. Их ранговая корреляция с score исходной модели:', '']
    for seed,s in summary.items():lines.append(f'- {seed}: AUC {s["old_single_shuffle_reproduced"]:.6f}; Spearman {s["old_shuffle_spearman_with_true_score"]:.6f}.')
    lines+=['','Признаки сильно коррелированы и измеряют общий скрытый процесс деградации. При перемешивании меток случайно обученные коэффициенты могут оказаться направлены вдоль или против реального риск-направления; высокий/низкий одиночный AUC сам по себе не доказывает утечку. Корреляции score и повторная null-распределённость позволяют проверить это объяснение, но не устанавливают единственную причину. '
        'Каждый test имеет 1200 повторяющихся узлов и лишь8 календарных cutoff; строки не независимы. Row-permutation разрушает структуру меток и не является строгим exchangeability-тестом зависимой временной выборки. Квантили отражают случайность перестановок, не confidence interval будущей сети. Доля tail — описательная, не доказательство статистической значимости.','',
        'Дополнительно ранее выполненная независимая перестановка признаков дала test AUC 0.499042/0.480623/0.487391. Mutation-тесты и проверка разрешённого X подтверждают отсутствие доступа к будущему и латентным полям в проверенных путях. '
        'Итог нужно трактовать только как проверку синтетического сценария; внешняя реалистичность и production-применимость не подтверждены.','',
        '![Распределения отрицательного контроля](figures/negative_controls.png)','']
    (DOC/'negative_control_report.md').write_text('\n'.join(lines))


if __name__=='__main__':main()
