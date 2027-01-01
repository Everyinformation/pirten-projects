#!/usr/bin/env python3
from pathlib import Path
import shutil, tempfile, zipapp

def build(output='dist/minibrowser.pyz'):
    root=Path(__file__).resolve().parents[1]; target=root / output; target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        stage=Path(td); shutil.copytree(root/'minibrowser', stage/'minibrowser', ignore=shutil.ignore_patterns('__pycache__', '*.pyc')); (stage/'__main__.py').write_text('from minibrowser.__main__ import main\nmain()\n', encoding='utf-8')
        zipapp.create_archive(stage, target, interpreter='/usr/bin/env python3')
    return target
if __name__=='__main__': print(build())
