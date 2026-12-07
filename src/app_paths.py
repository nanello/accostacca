# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Bundled resources are read-only; user data survive program upgrades."""
from pathlib import Path
import os,sys

VERSION='1.2.0'

def resource_dir(): return Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))

def data_dir():
    override=os.environ.get('ACCOSTA_DATA_DIR')
    path=Path(override) if override else Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData/Local'))/'AccostaCca'/'Dati'
    path.mkdir(parents=True,exist_ok=True)
    return path
