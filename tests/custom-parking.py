# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
from pathlib import Path
import tempfile,sys,types,sqlite3
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='unused',API_KEY='test')
from hourly_store import HourlyStore,total
from booking_editor import normalized
with tempfile.TemporaryDirectory() as folder:
    path=Path(folder)/'parcheggio-orario.sqlite3'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE stays(code TEXT PRIMARY KEY,plate TEXT NOT NULL,category TEXT NOT NULL,rate_cents INTEGER NOT NULL CHECK(rate_cents>0),started_at REAL NOT NULL,ended_at REAL,charged_hours INTEGER,amount_cents INTEGER)')
        db.execute("INSERT INTO stays VALUES('OLD','AA123BB','piccola',300,1000,NULL,NULL,NULL)")
    db.close()
    store=HourlyStore(folder)
    assert store.get('OLD')['fixed_cents'] is None
    row=store.enter('CD456EF','personalizzato',now=1000,fixed_amount='12,50')
    assert total(row,1001)==(0,1250) and total(row,1000000)==(0,1250)
    row,changed=store.close(row['code'],now=1000000)
    assert changed and row['amount_cents']==1250 and store.receipt_data(row)['fixed_cents']==1250
    assert not store.close(row['code'],now=2000000)[1]
    assert store.close('OLD',now=1000+3600)[0]['amount_cents']==300
    for invalid in ('','NaN','-5','1.234'):
        try: store.enter('ZZ999ZZ','personalizzato',fixed_amount=invalid)
        except ValueError: pass
        else: raise AssertionError(invalid)
data=dict(name='Test',email='',phone='',plate='AB123CD',model='Fiat',vehicle_type='personalizzato',date_in='17/11/2026',date_out='17/11/2026',time_in='10:00',time_out='10:15',price='42,50')
assert normalized(data)['price']=='42.50'
try: normalized(dict(data,model=''))
except ValueError: pass
else: raise AssertionError('Missing model accepted')
print('Fixed local amounts, old database migration, duplicate closure and custom booking fields passed')
