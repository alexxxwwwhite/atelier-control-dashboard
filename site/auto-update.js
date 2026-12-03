'use strict';
// Read the published version again when a long-lived tab returns to the foreground.
let dashboardCheckInFlight=false;
let syncHealth=null;
function showSyncHealth(status){
  if(!status||!['ok','warning','error'].includes(status.status))return;
  syncHealth=status;
  let box=$('syncHealth');
  if(!box){box=document.createElement('div');box.id='syncHealth';box.className='info';box.setAttribute('role','status');notice.insertAdjacentElement('afterend',box);}
  box.hidden=status.status==='ok';
  box.textContent=(status.status==='error'?'Обновление не удалось. ':'Часть данных требует внимания. ')+(status.warnings||[]).join(' ')+' Проверено '+new Date(status.checkedAt).toLocaleString('ru-RU',{timeZone:'Europe/Moscow'})+' МСК.';
}
async function loadSyncHealth(){
  if(window.location.protocol==='file:')return;
  try{const r=await fetch('sync-status.json?check='+Date.now(),{cache:'no-store'});if(r.ok)showSyncHealth(await r.json());}catch{}
}
const dashboardPreferenceKey='dashboard-refresh-preferences';
function saveDashboardPreferences(){
  const controls=Object.fromEntries(['period','segment','channel','group','dateFrom','dateTo'].map(id=>[id,$(id).value]));
  try{sessionStorage.setItem(dashboardPreferenceKey,JSON.stringify({controls,page,skus:[...selectedSkus],customRange,historyMonth,historyMetric,rFinance,rSales,featureState:typeof fModel==='undefined'?null:{model:fModel,color:fColor,salesTab:fSalesTab,level:fFunnelLevel,inventoryView:fInventoryView},scrollY:window.scrollY}));}catch{}
}
function restoreDashboardPreferences(){
  try{
    const raw=sessionStorage.getItem(dashboardPreferenceKey);if(!raw)return;
    sessionStorage.removeItem(dashboardPreferenceKey);const saved=JSON.parse(raw);
    for(const [id,value] of Object.entries(saved.controls||{})){const el=$(id);if(!el)continue;if(el.tagName!=='SELECT'||[...el.options].some(o=>o.value===value))el.value=value;}
    if(pageDefs.some(p=>p[0]===saved.page))page=saved.page;
    selectedSkus.clear();for(const sku of saved.skus||[])if(LIVE.catalog.some(p=>p.sku===sku))selectedSkus.add(sku);
    if(Array.isArray(saved.customRange)&&saved.customRange.length===2)customRange=saved.customRange;
    if(typeof saved.historyMonth==='string')historyMonth=saved.historyMonth;
    if(['revenue','margin'].includes(saved.historyMetric))historyMetric=saved.historyMetric;
    if(['profit','cash'].includes(saved.rFinance))rFinance=saved.rFinance;
    if(['products','returns'].includes(saved.rSales))rSales=saved.rSales;
    if(saved.featureState&&typeof fModel!=='undefined'){const f=saved.featureState;fModel=LIVE.catalog.some(p=>p.model===f.model)?f.model:'all';fColor=f.color==='unknown'||LIVE.catalog.some(p=>p.color===f.color)?f.color:'all';if(['products','funnel','trend','heat'].includes(f.salesTab))fSalesTab=f.salesTab;if(['model','color','sku','glue'].includes(f.level))fFunnelLevel=f.level;if(['items','locations'].includes(f.inventoryView))fInventoryView=f.inventoryView;}
    render();window.scrollTo(0,Number(saved.scrollY)||0);
  }catch{}
}
async function checkDashboardUpdate(manual=false){
  if(dashboardCheckInFlight||document.visibilityState==='hidden')return;
  dashboardCheckInFlight=true;
  try{
    await loadSyncHealth();
    const response=await fetch('plan-history.json?version-check='+Date.now(),{cache:'no-store'});
    if(!response.ok)throw Error('version');const published=await response.json();
    const next=Date.parse(published.updatedAt),current=Date.parse(LIVE.importedAt);
    if(!Number.isFinite(next))throw Error('version');
    if(next>current){
      // Avoid interrupting text entry. A manual click may refresh immediately.
      if(!manual&&['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName))return;
      saveDashboardPreferences();window.location.reload();return;
    }
    if(manual)toast('На экране последняя опубликованная версия. Дата самих финансовых данных указана сверху.');
  }catch{if(manual)toast('Не удалось проверить обновление. Проверьте соединение и повторите.');}
  finally{dashboardCheckInFlight=false;}
}
restoreDashboardPreferences();
loadSyncHealth();
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')checkDashboardUpdate();});
window.addEventListener('focus',()=>checkDashboardUpdate());
setInterval(()=>checkDashboardUpdate(),5*60*1000);
refreshNotice();
