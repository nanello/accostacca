# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Include the unmodified Python source shipped for the GPL tkcalendar dependency."""
from pathlib import Path
import importlib.metadata,shutil
ROOT=Path(__file__).resolve().parents[1]
distribution=importlib.metadata.distribution('tkcalendar')
destination=ROOT/'third_party_sources'/('tkcalendar-'+distribution.version)
for path in distribution.files or []:
 if str(path).startswith('tkcalendar/') and path.suffix=='.py':
  target=destination/str(path);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(distribution.locate_file(path),target)
 elif path.name in {'LICENSE.txt','METADATA'} and '.dist-info' in str(path):
  destination.mkdir(parents=True,exist_ok=True);shutil.copy2(distribution.locate_file(path),destination/path.name)
(destination/'README.txt').write_text('Unmodified Python sources for the tkcalendar '+distribution.version+' package used by this build.\nOriginal authors and license: LICENSE.txt and METADATA.\nUpstream project: https://github.com/j4321/tkcalendar\nThese files are provided as dependency source, not a local replacement for pip installation.\nRegenerate with tools/collect-dependency-source.py when changing tkcalendar versions.\n',encoding='utf-8')
print(destination)
