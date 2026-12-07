# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Exercise the real installer in an isolated folder, without desktop/registry changes."""
from pathlib import Path
import os,sys,subprocess,json,time,hashlib,argparse
from package_version import VERSION
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--previous-installer');args=parser.parse_args()
base=(ROOT/'release'/('installer-test-'+time.strftime('%Y%m%d-%H%M%S'))).resolve();base.mkdir()
program=base/'Programma';data=base/'Dati';data.mkdir()
assert program.resolve().is_relative_to(base) and data.resolve().is_relative_to(base)
os.environ['ACCOSTA_DATA_DIR']=str(data)
sys.path.insert(0,str(ROOT/'src'))
from customer_store import CustomerStore
from hourly_store import HourlyStore
from convention_store import ConventionStore
from customer_access import CustomerAccess
import operating_settings as settings
installer=ROOT/f'release/AccostaCca-USB-{VERSION}/Installa-Accosta-cca-{VERSION}.exe'
startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
def hashes():return {str(p.relative_to(data)):hashlib.sha256(p.read_bytes()).hexdigest() for p in data.rglob('*') if p.is_file()}
def install(package=installer):
 command=subprocess.list2cmdline([str(package),'/S','/NOLINKS','/NOREGISTER'])+' /D='+str(program)
 subprocess.run(command,check=True,timeout=180,startupinfo=startup)
 assert (program/'AccostaCca.exe').is_file()
install();assert not list(data.iterdir()),'Installer bundled operational data'
env=os.environ.copy();env['PATH']=os.environ['SYSTEMROOT']+'\\System32;'+os.environ['SYSTEMROOT'];env.pop('PYTHONHOME',None);env.pop('PYTHONPATH',None)
report=base/'frozen-check.json'
subprocess.run([str(program/'AccostaCca.exe'),'--verifica-pacchetto',str(report)],check=True,timeout=120,cwd=base,env=env,startupinfo=startup)
verified=json.loads(report.read_text(encoding='utf-8'));assert verified['ok'] and verified['version']==VERSION,verified
assert not list(data.iterdir()),'Package test wrote real user data'
customers=CustomerStore(data)
client=customers.save(dict(first_name='Mario',last_name='Test',address='Via di prova, 1',mobile='',monthly_amount='90',billing_mode='calendar',starts_on='2026-12-01'),[dict(plate='AB123CD',model='Veicolo di prova')])
customers.record_payment(client['id'],'2026-12-01',paid_on='2026-12-07',actor=dict(role='admin',name='Admin'))
HourlyStore().enter('TEST123','piccola',now=100000);ConventionStore().enter('',now=100000)
CustomerAccess().set_password('installer-test-password')
value=settings.load();value['rates'].reverse();value['company']['name']='ATTIVITÀ DI PROVA';settings.save(value)
if args.previous_installer:
 from settings_store import atomic_json
 legacy=dict(value)
 for key in ['local_bookings','daily_rates','daily_grace_minutes','daily_extra_cents','daily_extra_cap_cents']:legacy.pop(key)
 atomic_json(data/'impostazioni-operative.json',legacy)
 legacy_hashes=hashes();install(Path(args.previous_installer));assert hashes()==legacy_hashes
 install();assert hashes()==legacy_hashes and settings.load()==value
value['local_bookings']=True;settings.save(value)
from local_bookings import LocalBookingStore
from datetime import datetime
store=LocalBookingStore(clock=lambda:datetime(2026,12,1,10))
booking=store.create(dict(request_key='installer-local',name='Cliente locale',phone='3331234567',plate='LO123CA',model='Veicolo',language='it',parking_type='daily',vehicle_type='piccola',date_in='2026-12-01',time_in='10:00',date_out='2026-12-02',time_out='10:00'))
store.advance(booking['id'],'confermata')
before=hashes();install();assert hashes()==before
assert CustomerAccess().verify('installer-test-password') and settings.load()==value
assert LocalBookingStore().get(booking['id'])['status']=='checkin'
assert program.resolve().is_relative_to(base) and (program/'.garage-install').read_text().startswith('AccostaCca-')
subprocess.run([str(program/'Disinstalla.exe'),'/S'],check=True,timeout=60,cwd=base,startupinfo=startup)
deadline=time.monotonic()+40
while (program/'AccostaCca.exe').exists() and time.monotonic()<deadline:time.sleep(.2)
assert not (program/'AccostaCca.exe').exists() and hashes()==before
result=dict(ok=True,version=VERSION,clean_install_no_data=True,reinstall_preserved_customers_payments_stays_settings=True,local_booking_preserved=True,legacy_settings_upgrade=bool(args.previous_installer),uninstall_kept_data=True,no_real_registry_or_shortcuts_changed=True,frozen_check=verified)
(ROOT/'release/installer-test-results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print('OK: clean install, frozen selfcheck, data-preserving reinstall and uninstall')
