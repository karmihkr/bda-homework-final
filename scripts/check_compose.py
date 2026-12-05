"""Проверка реального стека Compose; БД не публикуется на хост."""
import json
import argparse
from pathlib import Path
import subprocess
import time
import urllib.request


def docker(*args):
    return subprocess.check_output(['docker','compose',*args], text=True)


def records():
    return docker('exec','-T','db','sh','-c',
        'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT '
        '(SELECT count(*) FROM runs), (SELECT count(*) FROM model_metrics), '
        '(SELECT count(*) FROM predictions);"').strip()



def sanitized_services(raw):
    parsed = [json.loads(line) for line in raw.splitlines() if line]
    if len(parsed) == 1 and isinstance(parsed[0], list):
        parsed = parsed[0]
    fields = ('Service','Image','State','Health','ExitCode','Ports')
    return [{key: item.get(key) for key in fields} for item in parsed]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='Дополнительно проверить DVC-признаки полного набора')
    args = parser.parse_args()
    docker('up','--build','-d')
    for _ in range(120):
        services = [json.loads(x) for x in docker('ps','--all','--format','json').splitlines() if x]
        # Compose v2 возвращает JSONL; некоторые версии возвращают массив.
        if services and isinstance(services[0], list):
            services = services[0]
        batch = next((s for s in services if s['Service'] == 'pipeline'), None)
        if batch and batch['State'] == 'exited':
            assert batch['ExitCode'] == 0, docker('logs','pipeline')
            break
        time.sleep(2)
    else:
        raise RuntimeError('pipeline не завершился за 240 секунд')
    before = records()
    run_count, model_count, prediction_count = map(int, before.split('|'))
    assert run_count == 1 and model_count == 3 and prediction_count > 0, before
    address = docker('port','bi','8501').strip()
    for _ in range(30):
        try:
            with urllib.request.urlopen(f'http://{address}/_stcore/health', timeout=3) as r:
                assert r.status == 200
            break
        except OSError:
            time.sleep(2)
    else:
        raise RuntimeError('BI не запустился')
    # Проверяем чтение PostgreSQL тем же слоем данных, который использует BI.
    result = docker('exec','-T','bi','python','-c',
        'from final_bda.database import engine_from_env,read_dashboard; '
        'a,s,m,p=read_dashboard(engine_from_env()); '
        'assert len(a)==1 and len(m)==3 and len(p)>0; print(s["test_rows"])')
    docker('run','--rm','pipeline')
    after = records()
    assert before == after, (before, after)
    report = {'status':'PASS', 'demo_before_repeat':before, 'demo_after_repeat':after,
              'bi_test_rows':int(result.strip()), 'bi_health_url':f'http://{address}/_stcore/health'}
    if args.full:
        command = ['run','--rm','pipeline','python','-m','final_bda.pipeline','--mode','full',
                   '--output','outputs/compose-full','--search-count','2']
        docker(*command)
        full_before = records()
        docker(*command)
        full_after = records()
        assert full_before == full_after
        assert int(full_before.split('|')[0]) == 2
        payload = docker('exec','-T','bi','python','-c',
            'import json; from final_bda.database import engine_from_env,read_dashboard; '
            'e=engine_from_env(); a,s,m,p=read_dashboard(e); '
            'key=a.loc[a["mode"].eq("full"),"run_id"].iloc[0]; '
            'a,s,m,p=read_dashboard(e,key); assert len(m)==3 and len(p)>0; '
            'print(json.dumps(s))')
        report['full'] = {'before_repeat':full_before, 'after_repeat':full_after,
                          'summary':json.loads(payload)}
    report['services'] = sanitized_services(docker('ps','--all','--format','json'))
    root = Path(__file__).resolve().parents[1]
    (root/'docs').mkdir(exist_ok=True)
    (root/'docs/compose_validation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print(f'PASS: PostgreSQL {after}; BI health + чтение {result.strip()}; повтор без дублей')
    if args.full:
        print(f'PASS: полный режим и повтор PostgreSQL {full_after}')


if __name__ == '__main__':
    main()
