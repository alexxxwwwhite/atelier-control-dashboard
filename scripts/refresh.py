# -*- coding: utf-8 -*-
"""Read-only public Google exports. Full workbooks remain in temporary memory only."""
import concurrent.futures, datetime, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from xlsx_read import Workbook

ROOT=Path(__file__).resolve().parents[1]
CONFIG=json.loads((ROOT/'sources.json').read_text())

def download(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AtelierDashboard/1.0'}),timeout=180) as response:
                data=response.read(60*1024*1024)
            if not data.startswith(b'PK'):raise ValueError('Google export requires access or is not XLSX')
            return data
        except Exception:
            if attempt==3:raise
            time.sleep(2**attempt)

def read_source(source):
    data=download('https://docs.google.com/spreadsheets/d/'+source['id']+'/export?format=xlsx')
    book=Workbook(data)
    return source['key'],{key:book.rows(sheet,bounds) for key,sheet,bounds in source['ranges']}

def main():
    now=datetime.datetime.now(datetime.timezone.utc).isoformat()
    raw={'metadata':CONFIG['metadata'],'fetchedAt':now}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for key,values in pool.map(read_source,CONFIG['workbooks']):
            raw.update(values)
            print('Read source:',key,flush=True)
    raw['tasks']=[[s,raw.pop('task'+str(i))] for i,s in enumerate(['Владимир','Влада','Алеся'])]
    raw['supply']=[[s,raw.pop('supply'+str(i))] for i,s in enumerate(['Пуховики','Белье'])]
    # The Office file cannot be fetched anonymously. Preserve its dated, sanitized archive.
    raw['cashCsv']='x\n\f\f'
    source_dates=[r[1] for r in raw['current']['values'][2:] if len(r)>1 and isinstance(r[1],str) and len(r[1])==10]
    if not source_dates:raise ValueError('Missing source date')
    raw['asOf']=max(source_dates)
    if raw['asOf'][:7]!='2026-11':raise ValueError('Validate unit sheet mapping for new month')
    previous=json.loads((ROOT/'site/source-data.js').read_text().split('=',1)[1].strip().rstrip(';'))
    with tempfile.NamedTemporaryFile(mode='w',suffix='.json',encoding='utf-8') as f:
        json.dump(raw,f,ensure_ascii=False);f.flush()
        subprocess.run([sys.executable,str(ROOT/'scripts/normalize.py'),f.name],check=True)
    target=ROOT/'site/source-data.js'
    result=json.loads(target.read_text().split('=',1)[1].strip().rstrip(';'))
    result['cashWeeks']=previous['cashWeeks'];result['cashFilePlanRows']=previous['cashFilePlanRows']
    result['cashImportedAt']=previous.get('cashImportedAt',previous['importedAt'])
    current=raw['current']['values'][2:]
    dates=[r[1] for r in current if len(r)>1 and isinstance(r[1],str) and len(r[1])==10]
    if not dates:raise ValueError('Missing financial source as-of date')
    result['asOf']=max(dates)
    if result['asOf'][:7]!='2026-11':
        raise ValueError('New financial month: validate monthly unit sheet mapping before publication')
    result['refreshMode']='daily-public-sheets'
    result['limitations'][0]='Google Таблицы загружаются ежедневно. Файл ПК — отдельный датированный архив, автоматический доступ к нему закрыт.'
    target.write_text('window.SOURCE_DATA = '+json.dumps(result,ensure_ascii=False,separators=(',',':'))+';\n')
    subprocess.run([sys.executable,str(ROOT/'scripts/history.py')],check=True)

if __name__=='__main__':main()
