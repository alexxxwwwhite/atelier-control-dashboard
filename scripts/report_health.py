# -*- coding: utf-8 -*-
"""One owner-visible GitHub issue per ongoing outage, closed after recovery."""
import json, os, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TITLE='[Автоконтроль] Дашборд: требуется проверить обновление'

def request(method,path,payload=None):
    base='https://api.github.com/repos/'+os.environ['GITHUB_REPOSITORY']
    headers={'Authorization':'Bearer '+os.environ['GITHUB_TOKEN'],'Accept':'application/vnd.github+json','User-Agent':'DashboardHealth','X-GitHub-Api-Version':'2022-11-28'}
    req=urllib.request.Request(base+path,data=json.dumps(payload).encode() if payload is not None else None,headers=headers,method=method)
    with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)

def report(status,api=request):
    issues=api('GET','/issues?state=open&creator=github-actions%5Bbot%5D&per_page=100')
    current=next((i for i in issues if i['title']==TITLE and 'pull_request' not in i),None)
    if status['status']=='ok':
        if current:api('PATCH','/issues/'+str(current['number']),{'state':'closed','state_reason':'completed'})
        return
    # Do not include workbook contents, access tokens, or arbitrary exception strings.
    body='Автоматическое обновление требует внимания. Последние успешные данные сохранены.\n\n'+ '\n'.join('- '+str(w) for w in status.get('warnings',[]))+'\n\n[Открыть журнал обновлений](https://github.com/'+os.environ.get('GITHUB_REPOSITORY','alexxxwwwhite/atelier-control-dashboard')+'/actions).\n\nПосле успешного восстановления эта запись закроется автоматически.'
    if current:
        if current.get('body')!=body:api('PATCH','/issues/'+str(current['number']),{'body':body})
    else:api('POST','/issues',{'title':TITLE,'body':body})

if __name__=='__main__':
    status=json.loads((ROOT/'site/sync-status.json').read_text())
    if os.environ.get('WORKFLOW_STATUS','success')!='success':
        status={'status':'error','warnings':['Проверка или публикация дашборда не завершилась успешно. Смотрите журнал GitHub Actions.']}
    report(status)
