# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Small dependency-free XLSX export. Every string is a literal cell, never a formula."""
from pathlib import Path
from datetime import date
from tempfile import NamedTemporaryFile
from xml.sax.saxutils import escape
import os,re,zipfile

HEADERS=('Codice','Nome','Cognome','Indirizzo','Cellulare','Vetture','Canone mensile','Modalità','Decorrenza','Stato','Note')

def text(value):
    return escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', str(value or '')))

def save_customer_list(destination,customers):
    path=Path(destination)
    rows=[HEADERS]
    for customer in customers:
        rows.append((str(customer['code']),customer.get('first_name',''),customer.get('last_name',''),customer.get('address',''),customer.get('mobile',''),
            '\n'.join(' — '.join(v for v in (vehicle.get('plate',''),vehicle.get('model','')) if v) for vehicle in customer.get('vehicles',[])),
            customer['monthly_cents']/100,'Mese intero' if customer['billing_mode']=='calendar' else 'Da data a data',
            date.fromisoformat(customer['starts_on']).strftime('%d/%m/%Y'),'Attivo' if customer['active'] else 'Disattivato',customer.get('notes','')))
    ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    data=[]
    for number,row in enumerate(rows,1):
        cells=[]
        for column,value in enumerate(row):
            coordinate=chr(65+column)+str(number)
            if number>1 and column==6:
                cells.append(f'<c r="{coordinate}" s="2"><v>{value:.2f}</v></c>')
            else:
                style=1 if number==1 else 3
                cells.append(f'<c r="{coordinate}" t="inlineStr" s="{style}"><is><t xml:space="preserve">{text(value)}</t></is></c>')
        data.append(f'<row r="{number}">'+''.join(cells)+'</row>')
    widths=(12,20,22,36,20,48,18,22,16,16,45)
    cols=''.join(f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>' for i,width in enumerate(widths,1))
    sheet=f'<worksheet xmlns="{ns}"><dimension ref="A1:K{len(rows)}"/><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{cols}</cols><sheetData>'+''.join(data)+f'</sheetData><autoFilter ref="A1:K{len(rows)}"/></worksheet>'
    styles=f'''<styleSheet xmlns="{ns}"><numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.00 &quot;€&quot;"/></numFmts><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1F2B3A"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'''
    content='''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'''
    relns='http://schemas.openxmlformats.org/package/2006/relationships'
    package_rels=f'<Relationships xmlns="{relns}"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    workbook=f'<workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Clienti" sheetId="1" r:id="rId1"/></sheets></workbook>'
    rels=f'<Relationships xmlns="{relns}"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'
    with NamedTemporaryFile(prefix='clienti-',suffix='.xlsx',dir=path.parent,delete=False) as temporary:
        staging=Path(temporary.name)
    try:
        with zipfile.ZipFile(staging,'w',zipfile.ZIP_DEFLATED) as archive:
            for name,xml in {'[Content_Types].xml':content,'_rels/.rels':package_rels,'xl/workbook.xml':workbook,'xl/_rels/workbook.xml.rels':rels,'xl/styles.xml':styles,'xl/worksheets/sheet1.xml':sheet}.items():
                archive.writestr(name,'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'+xml)
        os.replace(staging,path)
    finally:
        staging.unlink(missing_ok=True)
