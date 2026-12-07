# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Explicit allow-list build. No development config, databases or API bridge enter the EXE."""
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
import subprocess,sys,json,hashlib,importlib.metadata,shutil
from package_version import VERSION
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'src'; work=ROOT/'release/build-windows'; dist=ROOT/'release/dist-windows'
assert source.resolve().is_relative_to(ROOT.resolve()) and work.resolve().is_relative_to(ROOT.resolve()) and dist.resolve().is_relative_to(ROOT.resolve())
work.mkdir(parents=True,exist_ok=True)
version_template=(ROOT/'tools/garage-version.txt').read_text(encoding='utf-8')
version_resource=work/'version-resource.txt'
version_resource.write_text(version_template.replace('(1,0,0,0)','('+VERSION.replace('.',',')+',0)').replace("'1.0.0'",repr(VERSION)),encoding='utf-8')
with Image.open(source/'app-symbol.png') as logo:
    flat=Image.new('RGBA',logo.size,'white'); flat.alpha_composite(logo.convert('RGBA'))
    bounds=ImageOps.invert(flat.convert('L')).getbbox(); flat=flat.crop(bounds)
    symbol=flat.copy(); symbol.thumbnail((218,170))
    icon=Image.new('RGB',(256,256),'white'); draw=ImageDraw.Draw(icon); draw.rounded_rectangle((3,3,252,252),radius=28,outline='black',width=8)
    icon.paste(symbol.convert('RGB'),((256-symbol.width)//2,(256-symbol.height)//2))
    icon.save(source/'garage.ico',format='ICO',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    icon.save(work/'icon-preview.png')
# Keep dependency licences alongside the runtime. The user never has to download dependencies.
licences=source/'licenze'; licences.mkdir(exist_ok=True)
for distribution in importlib.metadata.distributions():
    name=distribution.metadata.get('Name','library')
    for path in distribution.files or []:
        if any(term in path.name.lower() for term in ('license','licence','copying')) and distribution.locate_file(path).is_file():
            try: shutil.copy2(distribution.locate_file(path),licences/(name+'-'+path.name))
            except OSError: pass
for path in (ROOT/'third_party_licenses').iterdir():
    if path.is_file():shutil.copy2(path,licences/path.name)
for name in ['LICENSE','NOTICE']:
    shutil.copy2(ROOT/name,licences/('PROJECT-'+name))
python_license=Path(sys.base_prefix)/'LICENSE.txt'
if python_license.exists(): shutil.copy2(python_license,licences/'Python-LICENSE.txt')
cmd=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--windowed','--onedir',
     '--name','AccostaCca','--icon',str(source/'garage.ico'),'--paths',str(source),
     '--distpath',str(dist),'--workpath',str(work/'pyinstaller'),'--specpath',str(work),
     '--hidden-import','babel.numbers','--hidden-import','babel.dates',
     '--hidden-import','tzdata','--collect-data','tzdata',
     '--version-file',str(version_resource),
     '--collect-data','babel',
     '--add-data',str(source/'receipt-logo.png')+';.',
     '--add-data',str(source/'barcode-code39.json')+';.',
     '--add-data',str(source/'garage.ico')+';.',
     '--add-data',str(licences)+';licenze',str(source/'launcher.py')]
subprocess.run(cmd,cwd=source,check=True)
print('Windowed EXE and bundled runtime built: '+str(dist/'AccostaCca/AccostaCca.exe'))
