"""Реальный screenshot работающего локального Streamlit, без фиктивных чисел."""
from pathlib import Path
import os
import re
from playwright.sync_api import sync_playwright
root = Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    chrome = os.getenv('CHROME_BIN', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    browser = p.chromium.launch(executable_path=chrome,headless=True,args=['--no-sandbox'])
    page = browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
    page.goto(os.getenv('BI_URL','http://localhost:8501'),wait_until='networkidle')
    page.get_by_text('Сравнение моделей на test',exact=True).wait_for(timeout=60000)
    if os.getenv('SELECT_MODE'):
        page.get_by_role('combobox').click()
        page.get_by_role('option', name=re.compile('^' + os.environ['SELECT_MODE'] + ' ·')).click()
        page.get_by_text('84,981', exact=True).wait_for(timeout=30000)
    page.get_by_text('Сравнение моделей на test',exact=True).click()
    page.wait_for_timeout(2000)  # Дождаться отрисовки canvas таблицы после смены запуска.
    page.screenshot(path=str(root/os.getenv('SCREENSHOT_PATH','docs/dashboard_demo.png')))
    browser.close()
