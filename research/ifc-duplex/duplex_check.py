"""PropMind Research R01. Duplex Apartment. Run with Python 3.9+ from the input directory.

BSI (2020) "Duplex Apartment Test Files," buildingSMART International.
https://github.com/buildingsmart-community/Community-Sample-Test-Files/tree/7ddf57a201f88a0c213d5322b02ed15e94a60a40/IFC%202.3.0.1%20(IFC%202x3)/Duplex%20Apartment
Source files CC BY 4.0, https://creativecommons.org/licenses/by/4.0/
Unmodified input. Derived outputs select four IFC classes, join COBie by ID, and flag exceptions.
Narrow parser for these two verified files only. No geometry, macros or network access.
"""
from pathlib import Path
from collections import Counter, defaultdict
from xml.etree import ElementTree as ET
import csv, hashlib, json, re, zipfile

IFC = Path('Duplex_MEP_20110907.ifc')
XLSX = Path('2012-03-23-Duplex-Handover.xlsx')
HASHES = {IFC:'13976a8e223f177a6d7123679e4b02e750cd90c13f7bb20c593be125d9407119',
          XLSX:'26cdaf0bbf34b67f0f68c78de5bc3c1c3a285df97223c2704c9175b1936fdd4a'}
CLASSES = {c.upper():c for c in ('IfcFlowMovingDevice','IfcFlowController',
                                 'IfcFlowTerminal','IfcDistributionControlElement')}

def model():
    units,sets,serial = {},{},{}
    links=defaultdict(list)
    spaces=0
    entity=re.compile(r'^#(\d+)=(IFC[A-Z0-9]+)\((.*)\);$')
    for line in IFC.read_text(encoding='latin-1').splitlines():
        if not (row:=entity.match(line)):
            continue
        sid,cls,body=row.groups()
        if cls=='IFCSPACE':
            spaces+=1
        elif cls in CLASSES:
            gid,label=re.match(r"'([^']+)',#\d+,'((?:[^']|'')*)',",body).groups()
            units[sid]=(gid,CLASSES[cls],label.replace("''","'"))
        elif cls=='IFCPROPERTYSINGLEVALUE' and body.startswith("'SerialNumber',"):
            serial[sid]=re.fullmatch(r"'SerialNumber',\$,IFCLABEL\('([^']*)'\),\$",body)[1]
        elif cls=='IFCPROPERTYSET':
            sets[sid]=re.findall(r'#(\d+)',body.rsplit('(',1)[1])
        elif cls=='IFCRELDEFINESBYPROPERTIES':
            refs=re.search(r'\((#[0-9,#]+)\),#(\d+)$',body)
            if refs:
                for target in re.findall(r'#(\d+)',refs[1]):
                    links[target].append(refs[2])
    if len(set(u[0] for u in units.values()))!=len(units):
        raise ValueError('IFC key not unique')
    assets=[]
    for sid,(gid,kind,label) in units.items():
        vals=[serial[p] for ps in links[sid] for p in sets.get(ps,[]) if p in serial]
        if len(vals)!=1:
            raise ValueError('Unexpected serial property count: '+sid)
        assets.append(dict(step=sid,global_id=gid,ifc_class=kind,ifc_name=label,ifc_serial=vals[0]))
    return spaces,assets

def components():
    with zipfile.ZipFile(XLSX) as z:
        strings=[''.join(t.itertext()) for t in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        tab=ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')[7]
        if tab.get('name')!='Component':
            raise ValueError('Invalid sheet')
        book=ET.fromstring(z.read('xl/worksheets/sheet8.xml'))
    index=defaultdict(list)
    for r in book.findall('.//{*}row'):
        vals={}
        for c in r.findall('{*}c'):
            col=re.match('[A-Z]+',c.get('r'))[0]
            raw=c.findtext('{*}v','')
            vals[col]=strings[int(raw)] if c.get('t')=='s' and raw else raw
        if r.get('r')=='1':
            if [vals[k] for k in 'AEIJ']!=['Name','Space','ExtIdentifier','SerialNumber']:
                raise ValueError('Invalid column layout')
        elif vals.get('I'):
            index[vals['I']].append((r.get('r'),vals.get('A',''),vals.get('E',''),vals.get('J','')))
    return index

def main():
    for src,expected in HASHES.items():
        if hashlib.sha256(src.read_bytes()).hexdigest()!=expected:
            raise ValueError('Input hash mismatch: '+src.name)
    spaces,assets=model()
    cobie=components()
    for a in assets:
        match=cobie.get(a['global_id'],[])
        if len(match)>1:
            raise ValueError('Multiple matches')
        row,name,space,sn=match[0] if match else ('','','','')
        a.update(cobie_row=row,component=name,cobie_space=space,cobie_serial=sn)
    serials=Counter(a['cobie_serial'] for a in assets if a['cobie_serial'])
    for a in assets:
        n=serials[a['cobie_serial']]
        a['serial_occurrences']=n
        a['check']=('NO_ID_MATCH' if not a['cobie_row'] else 'REPEATED_SERIAL' if n>1 else 'ID_MATCH')
    report=dict(ifc_spaces=spaces,sample_size=len(assets),classes=Counter(a['ifc_class'] for a in assets),
                ifc_serial_placeholders=sum(a['ifc_serial']=='SerialNumber' for a in assets),
                component_rows_with_id=sum(map(len,cobie.values())),
                matched=sum(bool(a['cobie_row']) for a in assets),serials_filled=sum(serials.values()),
                distinct_serials=len(serials),repeated_values=sum(n>1 for n in serials.values()),
                counts=Counter(a['check'] for a in assets))
    with open('duplex-register.csv','w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(assets[0]))
        writer.writeheader()
        writer.writerows(assets)
    result=json.dumps(report,indent=2,sort_keys=True)
    Path('duplex-summary.json').write_text(result+'\n',encoding='utf-8')
    print(result)

if __name__=='__main__':
    main()
