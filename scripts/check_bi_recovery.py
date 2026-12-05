"""Проверить живой BI при кратком отключении БД собственного стека Compose."""
from pathlib import Path
import json
import os
import subprocess
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]

def docker(*args):
    return subprocess.check_output(['docker','compose',*args],cwd=root,text=True,stderr=subprocess.STDOUT)

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv('CHROME_BIN',
        '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'),headless=True,args=['--no-sandbox'])
    page = browser.new_page()
    page.goto(os.getenv('BI_URL','http://localhost:8501'),wait_until='networkidle')
    page.get_by_text('Сравнение моделей на test',exact=True).wait_for(timeout=30000)
    docker('stop','db')
    try:
        page.get_by_text('База временно недоступна или pipeline ещё не создал таблицы. '
                         'Повтор через 10 секунд.',exact=True).wait_for(timeout=45000)
        detected = True
    finally:
        docker('start','db')
    page.get_by_text('Сравнение моделей на test',exact=True).wait_for(timeout=45000)
    result = docker('exec','-T','bi','python','-c',
        'from final_bda.database import engine_from_env,read_dashboard; '
        'a,s,m,p=read_dashboard(engine_from_env()); '
        'assert len(a)==2 and len(m)==3 and len(p)>0; print(len(a))')
    browser.close()
(root/'docs/bi_recovery.json').write_text(json.dumps({'status':'PASS',
    'outage_detected_in_browser':detected,'recovered_without_bi_restart':True,
    'preserved_runs':int(result.strip())},ensure_ascii=False,indent=2))
print('PASS: BI показал недоступность БД и восстановил чтение без перезапуска BI')
