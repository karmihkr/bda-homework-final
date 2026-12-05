"""Панель читает только транзакционно сохранённые результаты из базы."""
import pandas as pd
import os
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError
from final_bda.database import engine_from_env, read_dashboard


@st.cache_resource
def get_engine(url=None):
    return engine_from_env(url)


@st.fragment(run_every='10s')
def panel():
    try:
        engine = get_engine(os.environ.get('DATABASE_URL'))
        listing, _, _, _ = read_dashboard(engine)
        if listing.empty:
            st.info('Ожидание первого завершённого запуска pipeline. Обновление каждые 10 секунд.')
            return
        selected = st.selectbox('Запуск', listing.run_id.tolist(),
            format_func=lambda x: f'{listing.set_index("run_id").loc[x,"mode"]} · {x[:12]}')
        _, summary, metrics, sample = read_dashboard(engine, selected)
    except SQLAlchemyError:
        st.warning('База временно недоступна или pipeline ещё не создал таблицы. Повтор через 10 секунд.')
        return
    if summary['mode'] == 'demo':
        st.warning('Компактная техническая демонстрация. Метрики не относятся к полному исследованию.')
    st.caption(summary['limitation'])
    is_v2 = summary['mode'] == 'telemetry_v2'
    if is_v2:
        st.subheader(f'Симуляция v2 · {summary["version"]} · seed {summary["seed"]}')
    cols = st.columns(3)
    cols[0].metric('Наблюдения узел × время', f'{summary["observations"]:,}')
    cols[1].metric('Независимый test', f'{summary["test_rows"]:,}')
    cols[2].metric('Доля симулированных инцидентов' if is_v2 else 'Доля WARN/ERROR на test', f'{summary["prevalence"]:.2%}')
    st.subheader('Сравнение моделей на test')
    st.dataframe(metrics.drop(columns=['run_id']).rename(columns={'model':'Модель','roc_auc':'ROC-AUC',
        'average_precision':'AP','threshold':'Порог'}), hide_index=True, width='stretch')
    st.bar_chart(metrics.set_index('model')[['roc_auc','average_precision']].rename(
        columns={'roc_auc':'ROC-AUC','average_precision':'AP'}), stack=False)
    chosen = summary['selected'] if is_v2 else 'XGBoost tuned'
    row = metrics.loc[metrics.model.eq(chosen)].iloc[0]
    st.subheader('Матрица ошибок ' + chosen)
    st.dataframe(pd.DataFrame([[row.TN,row.FP],[row.FN,row.TP]],
        index=['Факт 0','Факт 1'], columns=['Прогноз 0','Прогноз 1']))
    st.caption(f'Порог по validation: {row.threshold:.6f}; test не участвует в подборе.')
    if is_v2:
        details=pd.DataFrame([{'Модель':name,**{k:m[k] for k in ['precision','recall','f1','FP','FN','alerts_per_1000']}} for name,m in summary['metrics'].items()])
        st.dataframe(details,hide_index=True,width='stretch')
        st.subheader('Распределение риска: весь test выбранной модели')
        st.bar_chart(pd.Series(summary['score_histogram'],index=[f'{v:.1f}–{v+.1:.1f}' for v in summary['histogram_bins'][:-1]],name='Число прогнозов'))
        comparison=[]
        for key in listing.loc[listing['mode'].eq('telemetry_v2'),'run_id']:
            _,s,_,_=read_dashboard(engine,key);m=s['metrics'][s['selected']]
            comparison.append({'Seed':s['seed'],'Модель':s['selected'],'ROC-AUC':m['roc_auc'],'AP':m['average_precision'],'Доля класса':s['prevalence']})
        st.subheader('Version B: выбранные модели по seed')
        st.dataframe(pd.DataFrame(comparison),hide_index=True,width='stretch')
    st.subheader('Сохранённые прогнозы: первые 500 строк')
    st.dataframe(sample.drop(columns=['run_id']), hide_index=True, width='stretch')
    st.info('Version B — отдельный симуляционный сценарий; качество на реальной сети не проверено. Контроли и ограничения описаны в исследовательском отчёте.' if is_v2 else 'ROC-AUC около 0,5 и AP около доли класса означают отсутствие полезного ранжирования. '
            'Для решения о внедрении нужны независимая разметка инцидентов и проверка на реальных данных.')


def main():
    st.set_page_config(page_title='BDA · телеметрия', layout='wide')
    st.title('Телеметрия: исходный WARN/ERROR и симуляция v2')
    st.caption('Карина Кротова · B24-CBS-01 · индивидуальный учебный проект')
    panel()


if __name__ == '__main__':
    main()
