# -*- coding: utf-8 -*-
"""Period discovery and idempotent history merging, independent of network access."""
import calendar, datetime, re

MONTHS=('январь','февраль','март','апрель','май','июнь','июль','август','сентябрь','октябрь','ноябрь','декабрь')

def source_period(rows):
    observations=[]
    for r in rows[2:]:
        if len(r)<6 or not re.fullmatch(r'\d{4}-\d{2}',str(r[0])):continue
        period=str(r[0]);date=str(r[1])
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date) or date[:7]!=period:raise ValueError('Несогласованные период и дата финансового источника')
        datetime.date.fromisoformat(date);observations.append((period,date))
    if not observations:raise ValueError('Нет даты финансовых данных в Авто_текущий')
    periods={p for p,_ in observations}
    if len(periods)!=1:raise ValueError('В текущей витрине смешаны разные месяцы')
    dates={d for _,d in observations}
    if len(dates)!=1:raise ValueError('В текущей витрине смешаны разные даты снимков')
    return observations[0]

def discover_unit_sheet(names,channel,period):
    year,month=map(int,period.split('-'));ru=MONTHS[month-1]
    prefix='юнит вб' if channel=='wb' else 'юнит озон'
    matches=[]
    for name in names:
        s=' '.join(name.lower().split())
        if not s.startswith(prefix+' '):continue
        tail=s[len(prefix)+1:]
        if tail in (ru,f'{ru} {year}',f'{year} {ru}',period):matches.append(name)
    if len(matches)>1:raise ValueError('Несколько юнит-листов одного периода: '+', '.join(matches))
    return matches[0] if matches else None

def validate_unit(table,channel,period):
    rows=table['values'];month=int(period[5:])
    if len(rows)<8 or len(rows[6])<2 or str(rows[6][1]) not in (str(month),str(float(month))):raise ValueError('Месяц внутри юнит-листа не совпадает с витриной')
    header=rows[7]
    margin=21 if channel=='wb' else 19
    if len(header)<=margin or 'выручка' not in str(header[8]).lower() or 'маржа' not in str(header[margin]).lower():raise ValueError('Изменилась структура юнит-листа')

def financial_columns(table,period):
    rows=table['values'];header=rows[0];year=int(period[:4]);current_month=int(period[5:]);result=[]
    if len(rows)<3 or 'ВЫРУЧКА' not in str(rows[2][0]).upper():raise ValueError('Изменилась структура ОПиУ')
    for i,h in enumerate(header):
        h=str(h or '').strip().lower()
        if not h.startswith('итого '):continue
        month=next((m for m,name in enumerate(MONTHS,1) if h==f'итого {name}' or h==f'итого {name} {year}'),None)
        if month is None or month>current_month:continue
        if i+2>=len(header) or str(header[i+1]).upper()!='WB' or str(header[i+2]).upper()!='OZON':raise ValueError('Не распознаны площадки в заголовке ОПиУ')
        result.append((f'{year}-{month:02}',i))
    if not any(p==period for p,_ in result):raise ValueError('В ОПиУ нет столбцов текущего месяца')
    return result

def merge_history(previous,current):
    covered=set(current['financialPeriods'])
    current['financial']=[r for r in previous.get('financial',[]) if r['period'] not in covered]+current['financial']
    loaded={(s['period'],s['channel']) for s in current['unitSnapshots']}
    current['units']=[r for r in previous.get('units',[]) if (r['period'],r['channel']) not in loaded]+current['units']
    snapshots={(s['period'],s['channel']):s for s in previous.get('unitSnapshots',[])}
    for u in previous.get('units',[]):
        snapshots.setdefault((u['period'],u['channel']),{'period':u['period'],'channel':u['channel'],'asOf':u['asOf'],'sourceSheet':u['sourceSheet'],'loadedAt':previous['importedAt']})
    snapshots.update({(s['period'],s['channel']):s for s in current['unitSnapshots']})
    current['unitSnapshots']=list(snapshots.values())
    catalog={p['sku']:p for p in previous.get('catalog',[])};catalog.update({p['sku']:p for p in current['catalog']});current['catalog']=list(catalog.values())
    keys=[(u['period'],u['channel'],u['sku']) for u in current['units']]
    if len(keys)!=len(set(keys)):raise ValueError('Повторяющиеся артикулы в месячном снимке')
    return current
