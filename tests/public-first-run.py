# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Public branding, safe defaults and independent data paths."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import operating_settings as settings
import app_paths
from PIL import Image
from setup_ui import DEFAULT_URL
assert DEFAULT_URL==''
assert settings.DEFAULTS['company']==dict(name='ACCOSTA CCÀ',address='',phones='',hours_it='',hours_en='',qr_url='',logo='')
with TemporaryDirectory() as temporary:
 with patch.dict(os.environ,{'LOCALAPPDATA':temporary,'USERPROFILE':temporary},clear=True):
  path=app_paths.data_dir();assert path==Path(temporary)/'AccostaCca/Dati'
  assert not (Path(temporary)/'GaragePrimavera').exists()
 with patch.dict(os.environ,{'ACCOSTA_DATA_DIR':str(Path(temporary)/'test')}):assert app_paths.data_dir()==Path(temporary)/'test'
with Image.open(ROOT/'src/garage.ico') as icon:
 assert {(16,16),(32,32),(48,48),(256,256)}<=icon.ico.sizes()
assert (ROOT/'assets/app-symbol.png').read_bytes()==(ROOT/'src/app-symbol.png').read_bytes()
assert 'GNU GENERAL PUBLIC LICENSE' in (ROOT/'LICENSE').read_text(encoding='utf-8')
print('Public identity, independent empty data, no preconfigured website, approved icon and GPLv3 passed')
