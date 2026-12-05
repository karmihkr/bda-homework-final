"""Воспроизвести данные в НОВОМ каталоге; без обучения и изменения canonical."""
import argparse
import json
from pathlib import Path
import pandas as pd
from .simulator import CONFIG,generate
from .features import build


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seed',type=int,choices=CONFIG['seeds'],required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():p.error('Каталог уже существует; укажите новый путь.')
    raw,events,_=generate(a.seed);features=build(raw,events,CONFIG);a.output.mkdir(parents=True)
    for name,value in [('telemetry',raw),('incidents',events),('features',features)]:value.to_parquet(a.output/f'{name}.parquet',index=False)
    base=Path(__file__).resolve().parents[2]/'data/telemetry_v2/canonical'/f'seed_{a.seed}'
    if base.exists():
        for name,value in [('telemetry',raw),('incidents',events),('features',features)]:pd.testing.assert_frame_equal(value,pd.read_parquet(base/f'{name}.parquet'))
        print('PASS: значения и dtypes совпадают с canonical; обучение не запускалось.')
    (a.output/'config.json').write_text(json.dumps(CONFIG,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
