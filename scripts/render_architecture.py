"""Извлечь Mermaid из architecture.md и отрендерить PNG через Mermaid CLI."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
code = re.search(r'```mermaid\n(.*?)```', (root/'architecture.md').read_text(), re.S).group(1)
with tempfile.TemporaryDirectory() as temp:
    temp = Path(temp)
    (temp/'diagram.mmd').write_text(code)
    config = {'args': ['--no-sandbox']}
    if os.getenv('CHROME_BIN'):
        config['executablePath'] = os.environ['CHROME_BIN']
    (temp/'puppeteer.json').write_text(json.dumps(config))
    subprocess.run([os.getenv('MMDC','mmdc'), '-i', str(temp/'diagram.mmd'), '-o',
        str(root/'architecture.png'), '-p', str(temp/'puppeteer.json'),
        '-b', 'white', '--size', '2400', '-s', '2'], check=True)
