# -*- coding: utf-8 -*-
"""Keep monthly actuals and user-authored plans separate; never invent historic targets."""
import calendar, csv, io, json, os, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def build(data, plans):
    records={}
    def entry(period,channel,direction='all'):
        return records.setdefault((period,channel,direction),{'period':period,'channel':channel,'direction':direction,'revenuePlan':None,'marginPlan':None,'revenueFact':None,'marginFact':None,'asOf':data['asOf'] if period==data['asOf'][:7] else period,'source':'ОПиУ','provisional':period==data['asOf'][:7]})
    for row in data['financial']:
        if row['channel'] not in ('wb','ozon') or row['row'] not in (7,46):continue
        e=entry(row['period'],row['channel'])
        e['revenueFact' if row['row']==7 else 'marginFact']=row['value']
    for snapshot in data.get('unitSnapshots',[]):
        if snapshot['channel']!='ozon':continue
        for direction,group in [('lingerie',False),('outer',True)]:
            rows=[u for u in data['units'] if u['period']==snapshot['period'] and u['channel']=='ozon' and any(p['sku']==u['sku'] and (p['group']=='outer')==group for p in data['catalog'])]
            if rows:
                e=entry(snapshot['period'],'ozon',direction);e['source']='Юнит-экономика · сохранённый снимок';e['asOf']=snapshot['asOf'];e['provisional']=int(snapshot['asOf'][-2:])<calendar.monthrange(int(snapshot['period'][:4]),int(snapshot['period'][5:]))[1]
                for key in ('revenue','margin'):
                    vals=[u[key] for u in rows if isinstance(u[key],(int,float))]
                    e[key+'Fact']=sum(vals) if vals else None
    archive=data.get('cashFilePlanRows',[])
    for direction,offset in [('outer',0),('lingerie',1)]:
        e=entry('2026-10','ozon',direction);e['source']='ПК · архив октября';e['provisional']=False
        for label,key in [('выручка','revenue'),('маржа','margin')]:
            rows=[r for r in archive if len(r)>3 and r[1]==label]
            if len(rows)>offset:
                e[key+'Plan']=float(rows[offset][2]);e[key+'Fact']=float(rows[offset][3])
    # Explicit empty Kit rows make unsupported marketplace data visible.
    entry(data['asOf'][:7],'kit')['source']='Источник Яндекс Кит не подключён'
    for p in plans:
        e=entry(p['period'],p['channel'],p['direction'])
        for key in ('revenue','margin'):
            raw=p.get(key+'_plan','').strip()
            if raw:
                val=float(raw.replace(' ','').replace(',','.'))
                if val<=0:raise ValueError('Plan must be positive')
                e[key+'Plan']=val
    return sorted(records.values(),key=lambda e:(e['period'],e['channel'],e['direction']),reverse=True)

def main():
    data=json.loads((ROOT/'site/source-data.js').read_text().split('=',1)[1].strip().rstrip(';'))
    url=os.environ.get('PLAN_SHEET_CSV_URL','').strip()
    text=(ROOT/'plans.csv').read_text(encoding='utf-8-sig')
    if url:
        if not url.startswith('https://docs.google.com/spreadsheets/'):raise ValueError('Plan URL must be a Google Sheets CSV link')
        with urllib.request.urlopen(url,timeout=60) as response:text=response.read().decode('utf-8-sig')
        if '<html' in text.lower():raise ValueError('Plan CSV is not accessible')
    plans=list(csv.DictReader(io.StringIO(text)))
    for p in plans:
        if 'Месяц' in p:
            p.update(period=p['Месяц'],channel={'Wildberries':'wb','Ozon':'ozon','Яндекс Кит':'kit'}.get(p['Площадка'],p['Площадка']),direction={'Все':'all','Бельё':'lingerie','Пуховики':'outer'}.get(p['Направление'],p['Направление']),revenue_plan=p['План выручки'],margin_plan=p['План маржи'])
    keys=set()
    for p in plans:
        key=(p['period'],p['channel'],p['direction'])
        if key in keys:raise ValueError('Duplicate plan key')
        keys.add(key)
        if p['channel'] not in ('wb','ozon','kit') or p['direction'] not in ('all','lingerie','outer'):raise ValueError('Unknown channel or direction')
    rows=build(data,plans)
    previous_path=ROOT/'site/plan-history.json'
    previous=json.loads(previous_path.read_text())['rows'] if previous_path.exists() else []
    prior={(r['period'],r['channel'],r['direction']):r for r in previous}
    for r in rows:
        old=prior.get((r['period'],r['channel'],r['direction']),{})
        if r['period']<data['asOf'][:7]:
            for k in ('revenuePlan','marginPlan'):
                if r[k] is None:r[k]=old.get(k)
    out={'updatedAt':data['importedAt'],'rows':rows,'planSource':'Google Таблица' if url else 'plans.csv в репозитории'}
    (ROOT/'site/plan-history.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')))

if __name__=='__main__':main()
