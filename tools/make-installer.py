# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Package the built runtime using a user-installed NSIS compiler."""
from pathlib import Path
import argparse,subprocess,shutil,json,hashlib,zipfile
from package_version import VERSION
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--nsis',help='Path to makensis.exe');parser.add_argument('--sources-only',action='store_true',help='Refresh sources/manifest while keeping the built installer');args=parser.parse_args()
compiler=args.nsis or shutil.which('makensis.exe') or shutil.which('makensis')
if not compiler and not args.sources_only:raise SystemExit('Install NSIS 3 and add makensis.exe to PATH, or use --nsis PATH.')
dist=ROOT/'release/dist-windows/AccostaCca'
if not (dist/'AccostaCca.exe').exists():raise SystemExit('Run tools/build-windows-package.py first.')
for path in dist.rglob('*'):
 if path.is_file():
  assert path.suffix.lower() not in ('.sqlite3','.db','.php','.bak'),path
  assert path.name not in ('connessione.json','anagrafica-accesso.json','printer-settings.json'),path
output=ROOT/f'release/AccostaCca-USB-{VERSION}';output.mkdir(exist_ok=True)
installer=output/f'Installa-Accosta-cca-{VERSION}.exe'
if args.sources_only:
 if not installer.exists():raise SystemExit('No installer to retain.')
else:subprocess.run([compiler,'/INPUTCHARSET','UTF8',f'/DAPP_VERSION={VERSION}',f'/DOUTPUT_FILE={installer}',f'/DDIST_DIR={dist}',f'/DLICENSE_FILE={ROOT/"LICENSE"}',f'/DAPP_ICON={ROOT/"src/garage.ico"}',str(ROOT/'tools/AccostaCca.nsi')],check=True,cwd=ROOT)
(output/'LEGGIMI.txt').write_text(f'Accosta ccà {VERSION}\nChiudere il programma ed eseguire {installer.name}.\nAggiornare sullo stesso account Windows, senza cancellare i dati.\nSu un nuovo PC seguire la prima configurazione.\nI dati non sono inclusi nell\'installer.\n',encoding='utf-8-sig')
with (output/'LEGGIMI.txt').open('a',encoding='utf-8') as instructions:
 instructions.write('\nPRENOTAZIONI LOCALI\nSpuntare Prenotazioni locali (senza sito) nella prima configurazione o nelle\nimpostazioni amministratore. La scheda Tariffe giornaliere appare solo con\nla spunta attiva: verificare prezzi e condizioni, salvare e riavviare.\nNessun trasferimento automatico delle prenotazioni tra sito e PC.\nLe prenotazioni locali non inviano email o coupon.\nQuesta versione Accosta ccà non aggiorna Garage Primavera 1.1.1.\n')
source_archive=output/f'Accosta-cca-{VERSION}-sorgenti.zip'
with zipfile.ZipFile(source_archive,'w',zipfile.ZIP_DEFLATED) as archive:
 for path in sorted(ROOT.rglob('*')):
  relative=path.relative_to(ROOT)
  if not path.is_file() or any(part in {'release','.git','__pycache__','.venv','.build-venv','.build-tools','licenze','dati-sviluppo','Dati'} for part in relative.parts):continue
  if len(relative.parts)>1 and relative.parts[0] not in {'src','tests','tools','docs','assets','third_party_licenses','third_party_sources'}:continue
  assert path.suffix.lower() not in {'.exe','.sqlite3','.db','.pyc','.zip','.xlsx','.csv','.jsonl'},relative
  if path.suffix=='.json':assert path.name=='barcode-code39.json',relative
  archive.write(path,f'accostacca-{VERSION}/'+relative.as_posix())
shutil.copy2(ROOT/'LICENSE',output/'LICENSE');shutil.copy2(ROOT/'NOTICE',output/'NOTICE')
manifest=dict(version=VERSION,files={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in output.iterdir() if p.is_file() and p.name!='MANIFEST.json'})
(output/'MANIFEST.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(installer)
