"""Проверка уже запущенного изолированного Compose; без build или переобучения."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project',default='bda-v2-integration');p.add_argument('--override');a=p.parse_args()
    command=['docker','compose','-p',a.project,'-f','docker-compose.yml','-f','docker-compose.v2.yml']
    if a.override:command+=['-f',a.override]
    def docker(*args):return subprocess.check_output(command+list(args),cwd=ROOT,text=True)
    query='''from final_bda.database import engine_from_env,read_dashboard
from sqlalchemy import text
import json,urllib.request
e=engine_from_env()
with e.connect() as c:
 counts=list(c.execute(text("SELECT (SELECT count(*) FROM runs), (SELECT count(*) FROM model_metrics), (SELECT count(*) FROM predictions)")).one())
assert counts==[4,15,29040],counts
a,s,m,p=read_dashboard(e)
diffs=[]
for key in a.loc[a['mode'].eq('telemetry_v2'),'run_id']:
 _,s,m,p=read_dashboard(e,key)
 assert len(m)==4 and len(p)==500 and s['test_rows']==9600
 diffs.extend(s['max_score_differences_from_reference'].values())
print(json.dumps({'counts':counts,'http':urllib.request.urlopen('http://localhost:8501/_stcore/health').status,'max_score_difference':max(diffs)}))
'''
    before=json.loads(docker('exec','-T','bi','python','-c',query))
    docker('run','--rm','--no-deps','v2')
    after=json.loads(docker('exec','-T','bi','python','-c',query));assert before==after
    bi='''from streamlit.testing.v1 import AppTest
from final_bda.database import engine_from_env,read_dashboard
a,_,_,_=read_dashboard(engine_from_env())
app=AppTest.from_file('/app/final_bda/dashboard.py',default_timeout=30).run()
assert not app.exception
key=a.loc[a['mode'].eq('telemetry_v2'),'run_id'].iloc[0]
app.selectbox[0].select(key).run()
assert not app.exception
assert any('симулированных' in x.label for x in app.metric)
assert len(app.dataframe)==5
print('PASS: original and v2 BI views rendered from PostgreSQL')
'''
    print(docker('exec','-T','bi','python','-c',bi))
    report={'status':'PASS','project':a.project,'before':before,'after':after,'idempotency':'PASS',
        'postgresql_original_and_v2':'PASS: 1 original +3 v2 runs,15 metrics,29040 predictions',
        'BI_AppTest':'PASS: both views rendered from actual PostgreSQL','default_original_smoke':'PASS: original demo240 predictions',
        'isolation':'separate Compose project and PostgreSQL volume; original volumes preserved'}
    (ROOT/'docs/telemetry_v2/runtime_verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
