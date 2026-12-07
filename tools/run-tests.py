# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Run the Windows GUI regression suite with disposable per-test data."""
from pathlib import Path
import os,sys,subprocess,tempfile,json
ROOT=Path(__file__).resolve().parents[1]
(ROOT/'release').mkdir(exist_ok=True)
def run(path):
 with tempfile.TemporaryDirectory(prefix='garage-test-') as temporary:
  env=os.environ.copy();env['ACCOSTA_DATA_DIR']=temporary
  process=subprocess.run([sys.executable,str(path)],cwd=ROOT,env=env,capture_output=True,timeout=120)
  return dict(test=path.name,exit_code=process.returncode,output=(process.stdout+process.stderr).decode('utf-8',errors='replace')[-2400:])
# Tk windows share the Windows input focus: run GUI tests sequentially.
results=[run(path) for path in sorted((ROOT/'tests').glob('*.py'))]
(ROOT/'release/test-results.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
for row in results:print(json.dumps(row,ensure_ascii=True),flush=True)
sys.exit(any(row['exit_code'] for row in results))
