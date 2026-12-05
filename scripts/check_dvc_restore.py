"""Безопасное восстановление в изолированную папку: оригинал не изменяется."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
from dvc.config import Config

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--remote', action='store_true', help='Проверить Google Drive вместо локального cache')
    a = p.parse_args()
    expected = digest(ROOT/'data/features.parquet')
    with tempfile.TemporaryDirectory(prefix='bda-dvc-restore-') as name:
        temp = Path(name)
        (temp/'.dvc').mkdir(); (temp/'data').mkdir()
        for path in ('config','config.local'):
            if (ROOT/'.dvc'/path).exists():
                shutil.copy2(ROOT/'.dvc'/path, temp/'.dvc'/path)
        shutil.copy2(ROOT/'data/features.parquet.dvc', temp/'data/features.parquet.dvc')
        config = Config(dvc_dir=str(temp/'.dvc'))
        with config.edit() as conf:
            conf.setdefault('core', {})['no_scm'] = True
            conf['core']['autostage'] = False
            conf['core']['site_cache_dir'] = str(temp/'.dvc/tmp/site-cache')
            conf.setdefault('cache', {})['dir'] = str(temp/'.dvc/cache')
            if not a.remote:
                conf.setdefault('remote', {})['local_cache'] = {'url': str(ROOT/'.dvc/cache')}
                conf['core']['remote'] = 'local_cache'
        dvc = str(ROOT/'.venv/bin/dvc') if (ROOT/'.venv/bin/dvc').exists() else 'dvc'
        subprocess.run([dvc,'pull','-r','gdrive_storage' if a.remote else 'local_cache'], cwd=temp,check=True)
        assert digest(temp/'data/features.parquet') == expected
        print('PASS: SHA-256 восстановленного Parquet совпадает; оригинал сохранён; '
              + ('Google Drive' if a.remote else 'только локальный cache, не Google Drive'))


if __name__ == '__main__':
    main()
