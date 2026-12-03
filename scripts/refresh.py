# -*- coding: utf-8 -*-
"""Read-only exports, automatic month discovery, isolated optional-source failures."""
import concurrent.futures, datetime, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from xlsx_read import Workbook
from sync_core import source_period, discover_unit_sheet, validate_unit, merge_history
ROOT=Path(__file__).resolve().parents[1]
CONFIG=json.loads((ROOT/'sources.json').read_text())

def download(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AtelierDashboard/1.0'}),timeout=120) as response:data=response.read(60*1024*1024)
            if not data.startswith(b'PK'):raise ValueError('Google export requires access or is not XLSX')
            return data
        except Exception:
            if attempt==3:raise
            time.sleep(2**attempt)

def read_source(source):
    book=Workbook(download('https://docs.google.com/spreadsheets/d/'+source['id']+'/export?format=xlsx'))
    if source['key']=='finance':
        current=book.rows('Авто_текущий',(1,1,11,2000));period,asof=source_period(current['values'])
        out={'current':current,'period':period,'asOf':asof,'unitSheets':{},'unitProblems':[]}
        for channel in ('wb','ozon'):
            name=discover_unit_sheet(book.sheets,channel,period)
            if not name:
                out[channel]={'values':[]};out['unitProblems'].append('Нет юнит-листа '+channel+' за '+period);continue
            table=book.rows(name,(1,1,48 if channel=='wb' else 41,10000))
            try:validate_unit(table,channel,period)
            except ValueError as exc:
                out[channel]={'values':[]};out['unitProblems'].append(str(exc)+' ('+name+')');continue
            out[channel]=table;out['unitSheets'][channel]=name
        for key,sheet,bounds in source['ranges']:
            if key in ('current','wb','ozon'):continue
            if key=='financial':bounds=[2,5,200,76]
            if key=='stock':bounds=[1,1,14,10000]
            out[key]=book.rows(sheet,bounds)
        out['financeStatus']=', '.join(sorted({str(r[7]) for r in current['values'][2:] if len(r)>7}))
        out['extraWarnings']=[]
        for key,sheet,bounds in [
            ('funnel','Авто_Конверсии',(1,1,31,20000)),
            ('ozonInventory','Остатки Озон',(1,1,26,20000)),
            ('wbInventory','Остатки ВБ',(1,1,15,20000)),
            ('ozonOrders','Заказы Озон',(1,1,28,20000)),
        ]:
            try:out[key]=book.rows(sheet,bounds)
            except Exception:out['extraWarnings'].append('Не удалось прочитать '+sheet);out[key]={'values':[]}
        # Verify period identity using current revenue, preventing old-year headers being relabelled.
        from sync_core import financial_columns
        col=next(c for p,c in financial_columns(out['financial'],period) if p==period)
        for r in current['values'][2:]:
            if len(r)>5 and r[3]=='revenue_seller_price' and r[2] in ('Wildberries','Ozon'):
                value=out['financial']['values'][2][col+(1 if r[2]=='Wildberries' else 2)]
                if not isinstance(value,(int,float)) or abs(value-r[5])>1:raise ValueError('Период выручки в ОПиУ не совпадает с текущей витриной')
        return out
    return {key:book.rows(sheet,bounds) for key,sheet,bounds in source['ranges']}

def load_data():
    return json.loads((ROOT/'site/source-data.js').read_text().split('=',1)[1].strip().rstrip(';'))

def write_data(data):
    (ROOT/'site/source-data.js').write_text('window.SOURCE_DATA = '+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';\n')

def main():
    now=datetime.datetime.now(datetime.timezone.utc).isoformat();previous=load_data()
    raw={'metadata':CONFIG['metadata'],'fetchedAt':now,'sourceHealth':{}}
    failed={};oldhealth=previous.get('sourceHealth',{})
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures={pool.submit(read_source,s):s['key'] for s in CONFIG['workbooks']}
        for future in concurrent.futures.as_completed(futures):
            key=futures[future]
            try:
                raw.update(future.result());raw['sourceHealth'][key]={'status':'ok','lastSuccessAt':now};print('Read source:',key,flush=True)
            except Exception as exc:
                if key=='finance':raise ValueError('Не удалось обновить финансовый источник: '+type(exc).__name__+': '+str(exc)) from exc
                failed[key]=str(exc);raw['sourceHealth'][key]={'status':'error','lastSuccessAt':oldhealth.get(key,{}).get('lastSuccessAt',previous['importedAt']),'message':'Источник недоступен; сохранён предыдущий снимок'}
    for key in ('seo','ff'):raw.setdefault(key,{'values':[]})
    raw['tasks']=[[s,raw.pop('task'+str(i),{'values':[['Задача']]})] for i,s in enumerate(['Владимир','Влада','Алеся'])]
    raw['supply']=[[s,raw.pop('supply'+str(i),{'values':[]})] for i,s in enumerate(['Пуховики','Белье'])]
    raw['cashCsv']='x\n\f\f'
    with tempfile.NamedTemporaryFile(mode='w',suffix='.json',encoding='utf-8') as f:
        json.dump(raw,f,ensure_ascii=False);f.flush();subprocess.run([sys.executable,str(ROOT/'scripts/normalize.py'),f.name],check=True)
    result=load_data()
    for key,fields in {'seo':['seo','seoSummary'],'ff':['ffArchive'],'tasks':['tasks'],'supply':['supply']}.items():
        if key in failed:
            for field in fields:result[field]=previous.get(field,[])
    result['cashWeeks']=previous['cashWeeks'];result['cashFilePlanRows']=previous['cashFilePlanRows'];result['cashImportedAt']=previous.get('cashImportedAt',previous['importedAt'])
    result['refreshMode']='daily-public-sheets';result['unitProblems']=raw['unitProblems']
    result['limitations'][0]='Ежедневная загрузка Google Таблиц; периоды определяются автоматически. ПК — датированный архив, доступ без входа закрыт.'
    result=merge_history(previous,result)
    from enrich import enrich
    result=enrich(raw,result,previous)
    import csv
    links=[]
    for row in csv.DictReader((ROOT/'product-links.csv').read_text().splitlines()):
        platform=(row.get('platform') or row.get('Площадка') or '').strip().lower()
        platform={'wildberries':'wb','вб':'wb','озон':'ozon','яндекс кит':'kit'}.get(platform,platform)
        card=(row.get('card_id') or row.get('Общая карточка') or '').strip()
        article=(row.get('article') or row.get('Артикул') or '').strip()
        if platform in ('wb','ozon','kit') and card and article:links.append({'channel':platform,'cardId':card,'sku':article})
    result['productLinks']=links
    archive=ROOT/'site/archive';archive.mkdir(exist_ok=True)
    for period in sorted({u['period'] for u in result['units']}):
        snapshots=[s for s in result['unitSnapshots'] if s['period']==period]
        data={'period':period,'snapshots':snapshots,'units':[u for u in result['units'] if u['period']==period]}
        (archive/(period+'.json')).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    write_data(result)
    subprocess.run([sys.executable,str(ROOT/'scripts/history.py')],check=True)
    warnings=list(raw['unitProblems'])+raw.get('extraWarnings',[])+[k+': источник недоступен, используется старый снимок' for k in failed]
    if (datetime.datetime.now(datetime.timezone.utc).date()-datetime.date.fromisoformat(result['asOf'])).days>2:warnings.append('Финансовый источник содержит дату старше двух дней')
    health={'status':'warning' if warnings else 'ok','checkedAt':now,'lastSuccessAt':now,'asOf':result['asOf'],'warnings':warnings,'sources':result['sourceHealth']}
    (ROOT/'site/sync-status.json').write_text(json.dumps(health,ensure_ascii=False))

def run_transaction():
    # A failed validation must never leave a partially normalized dataset published.
    targets=[ROOT/'site/source-data.js',ROOT/'site/plan-history.json']
    backups={p:p.read_bytes() for p in targets}
    archive=ROOT/'site/archive';old_archives={p:p.read_bytes() for p in archive.glob('*.json')} if archive.exists() else {}
    try:main()
    except Exception:
        for p,content in backups.items():p.write_bytes(content)
        if archive.exists():
            for p in archive.glob('*.json'):
                if p in old_archives:p.write_bytes(old_archives[p])
                else:p.unlink()
        data=load_data()
        status={'status':'error','checkedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'lastSuccessAt':data['importedAt'],'asOf':data['asOf'],'warnings':['Загрузка или проверка источника не прошла. Показаны последние успешные данные; подробности — в журнале GitHub Actions.']}
        (ROOT/'site/sync-status.json').write_text(json.dumps(status,ensure_ascii=False))
        raise

if __name__=='__main__':run_transaction()
