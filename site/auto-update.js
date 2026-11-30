'use strict';
// Read the published version again when a long-lived tab returns to the foreground.
let dashboardCheckInFlight=false;
const dashboardPreferenceKey='dashboard-refresh-preferences';
function saveDashboardPreferences(){
  const controls=Object.fromEntries(['period','segment','channel','group','dateFrom','dateTo'].map(id=>[id,$(id).value]));
  try{sessionStorage.setItem(dashboardPreferenceKey,JSON.stringify({controls,page,skus:[...selectedSkus],customRange,historyMonth,historyMetric,rFinance,rSales,scrollY:window.scrollY}));}catch{}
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
    render();window.scrollTo(0,Number(saved.scrollY)||0);
  }catch{}
}
async function checkDashboardUpdate(manual=false){
  if(dashboardCheckInFlight||document.visibilityState==='hidden')return;
  dashboardCheckInFlight=true;
  try{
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
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')checkDashboardUpdate();});
window.addEventListener('focus',()=>checkDashboardUpdate());
setInterval(()=>checkDashboardUpdate(),5*60*1000);
refreshNotice();
