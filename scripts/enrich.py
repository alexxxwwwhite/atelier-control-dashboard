# -*- coding: utf-8 -*-
"""Publish aggregate business analytics only; never publish buyers or order identifiers."""
import datetime, math, re
from collections import defaultdict

def value(row,index):return row[index] if index<len(row) else None
def number(v):
    if v is None or v=='':return None
    try:n=float(str(v).replace('\xa0','').replace(' ','').replace(',','.'))
    except (ValueError,TypeError):return None
    return n if math.isfinite(n) else None
def iso(v):
    if isinstance(v,(int,float)) and 40000<v<60000:return (datetime.datetime(1899,12,30)+datetime.timedelta(days=v)).date().isoformat()
    s=str(v or '')
    if re.match(r'^\d{4}-\d{2}-\d{2}',s):return s[:10]
    return None

def model_of(article):
    match=re.match(r'^(\d{2}-\d{3})(?:-|$)',article)
    return match.group(1) if match else None

def color_of(name):
    s=name.lower().replace('ё','е')
    for pattern,label in [('темно.?сер|т\\.?сер','Тёмно-серый'),('черн','Чёрный'),('бел','Белый'),('беж','Бежевый'),('корич','Коричневый'),('розов','Розовый'),('сер','Серый'),('син','Синий'),('красн','Красный'),('зелен','Зелёный')]:
        if re.search(pattern,s):return label
    return None

def enrich(raw,data,previous):
    catalog={p['sku']:p for p in data['catalog']}
    def base(article):
        article=str(article or '').strip()
        matches=[s for s in catalog if article==s or article.startswith(s+'-')]
        return max(matches,key=len) if matches else article
    for p in catalog.values():p.update(model=model_of(p['sku']),color=color_of(p['name']))
    metrics=[]
    for r in raw.get('current',{}).get('values',[])[2:]:
        if len(r)>7 and r[2] in ('Wildberries','Ozon'):
            metrics.append({'channel':'wb' if r[2]=='Wildberries' else 'ozon','period':r[0],'asOf':r[1],'key':r[3],'value':number(r[5]),'unit':r[6],'status':r[7],'source':value(r,8)})
    data['metrics']=metrics
    rows=raw.get('funnel',{}).get('values',[])
    funnel=[];daily={(r['date'],r['channel'],r['article']):r for r in previous.get('demandDaily',[])}
    if len(rows)>2:
        headers=rows[1]
        def get(r,k):return value(r,headers.index(k)) if k in headers else None
        for r in rows[2:]:
            if get(r,'platform') not in ('WB','Ozon') or not get(r,'article'):continue
            channel='wb' if get(r,'platform')=='WB' else 'ozon';article=str(get(r,'article'));sku=base(article)
            name=str(get(r,'product') or sku)
            if sku not in catalog:
                g='outer' if sku.startswith('05-') or 'пухов' in name.lower() else 'other'
                catalog[sku]={'id':sku,'sku':sku,'name':name,'group':g,'segment':'other' if g=='outer' else 'unknown','model':model_of(sku),'color':color_of(name)}
            rec={'sku':sku,'article':article,'channel':channel,'periodCode':get(r,'period_code'),'from':get(r,'current_from'),'to':get(r,'current_to'),'previousFrom':get(r,'comparison_from'),'previousTo':get(r,'comparison_to'),'asOf':get(r,'as_of'),'status':get(r,'status'),'source':get(r,'source')}
            for dest,key in [('impressions','impressions'),('views','card_views'),('carts','carts'),('orders','orders'),('orderAmount','order_amount'),('funnelOrders','funnel_orders')]:
                rec[dest]=number(get(r,key));rec['previous'+dest[0].upper()+dest[1:]]=number(get(r,'comparison_'+key))
            funnel.append(rec)
            if rec['periodCode']=='day':
                for day,prefix in [(rec['to'],''),(rec['previousTo'],'previous')]:
                    if not day:continue
                    item={'date':day,'channel':channel,'article':article,'sku':sku,'source':rec['source'],'status':rec['status']}
                    for k in ['impressions','views','carts','orders','orderAmount','funnelOrders']:item[k]=rec[(prefix+k[0].upper()+k[1:]) if prefix else k]
                    # A current observation takes precedence over a later comparative snapshot.
                    key=(day,channel,article)
                    if not prefix or key not in daily:daily[key]=item
    data['funnel']=funnel if rows else previous.get('funnel',[])
    cutoff=(datetime.date.fromisoformat(data['asOf'])-datetime.timedelta(days=365)).isoformat()
    data['demandDaily']=[r for r in daily.values() if r['date']>=cutoff]
    data['catalog']=list(catalog.values())

    # Warehouse quantities come only from the dated API-derived coverage report.
    warehouse=[]
    for r in raw['stock']['values'][2:]:
        if value(r,4)!='Склад' or value(r,1) not in ('Wildberries','Ozon'):continue
        warehouse.append({'channel':'wb' if r[1]=='Wildberries' else 'ozon','sku':str(r[2]),'location':str(r[5]),'asOf':r[0],'available':number(value(r,6)),'incoming':number(value(r,7)),'size':None,'cluster':None})
    ozon=raw.get('ozonInventory',{}).get('values',[])
    warehouse_clusters={};variant_stock=[]
    for r in ozon[2:]:
        if not value(r,12):continue
        warehouse_clusters[str(r[12])]=str(value(r,11) or '')
        article=str(value(r,6) or '');sku=base(str(value(r,5) or article));size=article[len(sku)+1:] if article.startswith(sku+'-') else None
        if sku in catalog and value(r,8):catalog[sku].setdefault('marketplaceSkus',[]).append(str(value(r,8)))
        variant_stock.append({'channel':'ozon','sku':sku,'article':article,'marketplaceSku':str(value(r,8) or ''),'size':size,'location':str(r[12]),'cluster':str(value(r,11) or ''),'available':number(value(r,13)),'incoming':number(value(r,23)),'returning':number(value(r,24))})
    for r in warehouse:
        if r['channel']=='ozon':r['cluster']=warehouse_clusters.get(r['location']) or None
    # Legacy undated stock exports may provide cluster labels, but their quantities are
    # usable only if every product reconciles to the dated coverage snapshot.
    authoritative=defaultdict(float);legacy=defaultdict(float)
    for r in data['stock']:
        if r['channel']=='ozon' and r['kind']=='Итого' and r['count'] is not None:authoritative[r['sku']]+=r['count']
    for r in variant_stock:
        if r['available'] is not None:legacy[r['sku']]+=r['available']
    reconciled=bool(authoritative) and set(authoritative)==set(legacy) and all(abs(v-legacy[k])<.01 for k,v in authoritative.items())
    data['inventorySizeRows']=[{'channel':r['channel'],'sku':r['sku'],'size':r['variant'],'available':r['count'],'incoming':r['incoming'],'asOf':r['asOf']} for r in data['stock'] if r['kind']=='Цвет/размер']
    data['clusterInventory']=warehouse
    data['inventoryVariants']=variant_stock if reconciled else []
    data['clusterInventoryInfo']={'asOf':data['stock'][0]['asOf'] if data['stock'] else None,'variantReconciled':reconciled,'source':'Покрытие запасов','mappingSource':'Остатки Озон','warning':None if reconciled else 'Количества старой выгрузки Ozon не совпадают с датированным отчётом. Используются актуальные складские строки; размеров по кластерам нет.'}

    # Regional demand is never manufactured from total product sales.
    orders=raw.get('ozonOrders',{}).get('values',[]);regional=defaultdict(float);dates=[];seen=set()
    end=datetime.date.fromisoformat(data['asOf']);start=(end-datetime.timedelta(days=27)).isoformat()
    for r in orders[2:]:
        date=iso(value(r,3))
        if date:dates.append(date)
        if not date or not start<=date<=data['asOf'] or 'отмен' in str(value(r,5)).lower():continue
        sku=base(str(value(r,0) or value(r,12) or ''));cluster=str(value(r,27) or '')
        key=(value(r,2),value(r,11),value(r,12))
        if key in seen:continue
        seen.add(key);quantity=number(value(r,17))
        if cluster and quantity is not None:regional[(sku,cluster)]+=quantity
    latest=max(dates) if dates else None
    complete=bool(dates) and latest>=data['asOf'] and min(dates)<=start
    data['regionalDemand']=[{'sku':sku,'cluster':cluster,'channel':'ozon','dailyDemand':q/28,'from':start,'to':data['asOf']} for (sku,cluster),q in regional.items()] if complete else []
    data['regionalDemandInfo']={'from':start,'to':data['asOf'],'sourceLatest':latest,'complete':complete,'method':'Неотменённые заказы по кластеру доставки за 28 дней; не выкупы','warning':None if complete else 'Нет полной выгрузки заказов по кластерам за последние 28 дней. Запас в днях и рекомендации к поставке не рассчитываются.'}
    for p in catalog.values():
        if 'marketplaceSkus' in p:p['marketplaceSkus']=sorted(set(p['marketplaceSkus']))
    return data
