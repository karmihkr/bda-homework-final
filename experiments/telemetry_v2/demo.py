"""Локальная демонстрация v2; оригинальный pipeline и PostgreSQL не используются."""
import argparse
import json
import pandas as pd
from .run import DOC,ART


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--seed',type=int,default=71201);a=parser.parse_args()
    results=json.loads((DOC/'results.json').read_text());s=next(x for x in results['seeds'] if x['seed']==a.seed)
    p=pd.read_parquet(ART/f'seed_{a.seed}/test_predictions.parquet');last=p.loc[p.cutoff.eq(p.cutoff.max())]
    print('Симуляционный сценарий Version B. Это не реальные аварии и не исходная задача WARN/ERROR.')
    print('Модель выбрана по validation:',s['selected'])
    print(last.sort_values(s['selected'],ascending=False)[['node_id','cutoff',s['selected']]].head(10).to_string(index=False))


if __name__=='__main__':main()
