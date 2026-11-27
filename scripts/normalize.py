# -*- coding: utf-8 -*-
"""Normalize a read-only connector snapshot; no credentials or source writes."""
import csv, io, json, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
raw=json.loads(Path(sys.argv[1]).read_text())
ASOF=raw.get('asOf','2026-11-26')
def n(v):
    if v is None or v=='':return None
    if isinstance(v,(int,float)):return v
    try:return float(str(v).replace('\xa0','').replace(' ','').replace('₽','').replace(',','.'))
    except ValueError:return None
def cell(r,i):return r[i] if i<len(r) else None
def dt(v):
    if isinstance(v,(int,float)) and 40000<v<60000:return (datetime(1899,12,30)+timedelta(days=v)).strftime('%Y-%m-%d')
    if isinstance(v,str) and re.fullmatch(r'\d{2}\.\d{2}\.2026',v.strip()):return datetime.strptime(v.strip(),'%d.%m.%Y').strftime('%Y-%m-%d')
    return None
def group(sku,name):
    name=name.lower()
    if sku.startswith('05-') or 'пухов' in name:return 'outer'
    if 'боди' in name:return 'body'
    if 'боксер' in name or 'трус' in name and 'топ' not in name:return 'panties'
    if name.startswith('шорт'):return 'shorts'
    if 'бюст' in name:return 'bras'
    if any(x in name for x in ['компл','и шорты','майка и','топ и']):return 'sets'
    return 'other'

catalog={};units=[]
for channel,key in [('wb','wb'),('ozon','ozon')]:
    for idx,r in enumerate(raw[key]['values'][8:],9):
        sku=str(cell(r,0) or '').strip()
        if not re.match(r'^\d{2}-\d{3}-',sku):continue
        name=str(cell(r,1) or sku)
        g=group(sku,name);catalog[sku]={'id':sku,'sku':sku,'name':name,'group':g,'segment':'other' if g=='outer' else 'lingerie'}
        fees=n(cell(r,11));log=n(cell(r,13 if channel=='wb' else 12));storage=n(cell(r,16 if channel=='wb' else 13));other=n(cell(r,15 if channel=='wb' else 14));penalty=n(cell(r,14)) if channel=='wb' else 0
        units.append({'sku':sku,'channel':channel,'period':'2026-11','asOf':ASOF,'revenue':n(cell(r,8)),'marketplaceRevenue':n(cell(r,9)),'cost':n(cell(r,10)),'fees':fees,'logistics':log,'storage':storage,'other':other,'penalty':penalty,'tax':n(cell(r,17 if channel=='wb' else 15)),'ads':n(cell(r,20 if channel=='wb' else 18)),'margin':n(cell(r,21 if channel=='wb' else 19)),'orders':n(cell(r,4)),'sales':n(cell(r,5)),'returns':n(cell(r,6)),'buyout':n(cell(r,22 if channel=='wb' else 20)),'sourceSheet':'Юнит ВБ ноябрь' if channel=='wb' else 'Юнит Озон ноябрь','sourceRow':idx})

stocks=[]
for idx,r in enumerate(raw['stock']['values'][2:],3):
    sku=str(cell(r,2) or '');kind=cell(r,4)
    if not sku or kind not in ['Итого','Цвет/размер']:continue
    if sku not in catalog:
        name=str(cell(r,3) or sku);g=group(sku,name);catalog[sku]={'id':sku,'sku':sku,'name':name,'group':g,'segment':'other' if g=='outer' else 'lingerie'}
    stocks.append({'sku':sku,'channel':{'Wildberries':'wb','Ozon':'ozon','ФФ':'ff'}.get(cell(r,1),'unknown'),'asOf':cell(r,0),'kind':kind,'variant':str(cell(r,5) or ''),'count':n(cell(r,6)),'incoming':n(cell(r,7)),'sales30':n(cell(r,8)),'velocity':n(cell(r,9)),'days':n(cell(r,10)),'daysWithIncoming':n(cell(r,11)),'value':n(cell(r,12)),'status':cell(r,13),'sourceRow':idx})

financial=[]
for offset,r in enumerate(raw['financial']['values']):
    row=offset+5
    if not cell(r,0):continue
    for month in range(1,12):
        for channel,col in [('all',3+(month-1)*3),('wb',4+(month-1)*3),('ozon',5+(month-1)*3)]:
            value=n(cell(r,col))
            if value is not None:financial.append({'period':f'2026-{month:02}','channel':channel,'label':str(r[0]).strip(),'value':value,'row':row})

mapping={}
for r in raw['nmMapping']['values']:
    if isinstance(cell(r,0),(int,float)) and cell(r,2):mapping[str(int(r[0]))]=str(r[2]).strip()
seo=[];summary=[];current_sku=None;model=None;query_mode=False
for i,r in enumerate(raw['seo']['values'],1):
    first=str(cell(r,0) or '')
    if 12<=i<=18:
        nm=re.search(r'\d{6,}',str(cell(r,1) or ''))
        summary.append({'model':first,'nmId':nm.group() if nm else None,'sku':mapping.get(nm.group()) if nm else None,'withAds':n(cell(r,2)),'organic':n(cell(r,3)),'competitor':str(cell(r,4) or ''),'competitorQueries':n(cell(r,5)),'gap':cell(r,6),'issue':cell(r,10),'action':cell(r,11)})
    match=re.search(r'мы\s+(\d{6,})',first)
    if match:
        current_sku=mapping.get(match.group(1));model=first;query_mode=False
    if first=='Запрос':query_mode=True;continue
    if not first:query_mode=False
    if query_mode and first!='Запрос' and isinstance(cell(r,1),(int,float)) and cell(r,2) is not None:
        seo.append({'query':first,'frequency':n(cell(r,1)),'position':n(cell(r,2)),'ourStatus':str(cell(r,2)),'ourDays':n(cell(r,3)),'competitorPosition':n(cell(r,4)),'competitorDays':n(cell(r,5)),'status':cell(r,6),'ads':cell(r,7),'action':cell(r,8),'sku':current_sku,'model':model,'sourceRow':i,'channel':'wb'})

tasks=[]
for owner,table in raw['tasks']:
    headers=table['values'][0]
    def val(r,label):return cell(r,headers.index(label)) if label in headers else None
    for idx,r in enumerate(table['values'][1:],2):
        title=val(r,'Задача')
        if not title or not str(title).strip():continue
        tasks.append({'id':f'{owner}:{idx}','title':str(title).strip(),'owner':str(val(r,'Ответственный') or owner),'created':dt(val(r,'Дата')),'dateText':str(val(r,'Дата') or ''),'due':dt(val(r,'Дедлайн')),'status':str(val(r,'Статус') or 'Не указан'),'priority':str(val(r,'Приоритет') or 'Не указан'),'direction':str(val(r,'Направление') or 'Не указано'),'comment':str(val(r,'Комментарий') or ''),'sourceSheet':owner,'sourceRow':idx})

supply=[]
for sheet,table in raw['supply']:
    days=[]
    for idx,r in enumerate(table['values'],1):
        r=[(datetime(1899,12,30)+timedelta(days=v)).strftime('%d.%m') if isinstance(v,(int,float)) and 40000<v<60000 else v for v in r]
        if any(re.fullmatch(r'\d{2}\.\d{2}',str(v or '')) for v in r):days=list(r);continue
        for j,v in enumerate(r):
            if v and j<len(days) and re.fullmatch(r'\d{2}\.\d{2}',str(days[j] or '')):
                supply.append({'date':datetime.strptime(str(days[j])+'.2026','%d.%m.%Y').strftime('%Y-%m-%d'),'title':str(v),'sheet':sheet,'row':idx,'status':'В источнике не указан'})

ff=[]
for idx,r in enumerate(raw['ff']['values'][1:],2):
    if cell(r,1) and cell(r,5):ff.append({'name':cell(r,0),'sku':str(cell(r,1)),'variant':str(cell(r,5)),'sourceRow':idx,'cost':n(cell(r,4)),'quantity':n(cell(r,30))})

cash=[]
parts=raw['cashCsv'].split('\f')
csvrows=list(csv.reader(io.StringIO(parts[0])))
headers=csvrows[0]
for col,h in enumerate(headers):
    if not re.fullmatch(r'\d{2}\.\d{2}-\d{2}\.\d{2}',h):continue
    a,b=h.split('-')
    if a.endswith('.11') or a.endswith('.12'):
        vals={r[1]:n(cell(r,col)) for r in csvrows[1:] if len(r)>1}
        cash.append({'label':h,'start':datetime.strptime(a+'.2026','%d.%m.%Y').strftime('%Y-%m-%d'),'end':datetime.strptime(b+'.2026','%d.%m.%Y').strftime('%Y-%m-%d'),'openingOrClosing':'Операционная деятельность (остаток)','balance':vals.get('Операционная деятельность (остаток)'),'income':vals.get('Поступления по продажам'),'payments':vals.get('Выплаты')})
planRows=list(csv.reader(io.StringIO(parts[2])))
out={'importedAt':raw['fetchedAt'],'asOf':ASOF,'sources':[{'id':m['id'],'title':m['title'],'url':m['url'],'modifiedAt':m['modified_time']} for m in raw['metadata']],'catalog':list(catalog.values()),'units':units,'financial':financial,'stock':stocks,'seo':seo,'seoSummary':summary,'tasks':tasks,'supply':supply,'ffArchive':ff,'cashWeeks':cash,'cashFilePlanRows':planRows,'closing':raw['closing']['values'],'limitations':['Это импорт снимка таблиц; автоматическое обновление дашборда ещё не настроено.','ОПиУ содержит месяцы; юнит-экономика — ноябрь по 26.11. Дневная детализация в этот импорт не включена.','Ноябрь имеет статус TEST_MARKETPLACES_ONLY в исходной витрине. Сентябрь и октябрь закрыты с оговорками.','Маржа по артикулам не является чистой прибылью: общие расходы по товарам в этом импорте не распределены.','SEO — агрегированный отчёт Wildbox за 12–25 ноября, Москва; рекламные показы не исключены. Дневной истории позиций нет.','Календарь поставок содержит события сентября–октября. Новые будущие сроки в нём не найдены.','Файл остатков ФФ содержит исторические даты; он не добавляется к текущему покрытию запасов повторно.','Платёжный календарь содержит плановые недельные остатки. Это не подтверждённые текущие деньги в банке.']}
(ROOT/'site/source-data.js').write_text('window.SOURCE_DATA = '+json.dumps(out,ensure_ascii=False,separators=(',',':'))+';\n')
print(json.dumps({k:len(v) for k,v in out.items() if isinstance(v,list)},ensure_ascii=False))
