const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const script=fs.readFileSync('site/auto-update.js','utf8');
function setup(published,active='BODY',error=false){
 const calls={reload:0,saved:[],toasts:[]};
 const c={LIVE:{importedAt:'2026-11-29T15:30:00Z',catalog:[]},document:{visibilityState:'visible',activeElement:{tagName:active},addEventListener(){}},window:{location:{reload(){calls.reload++}},addEventListener(){},scrollY:120},sessionStorage:{getItem(){return null},removeItem(){},setItem(k,v){calls.saved.push(JSON.parse(v))}},fetch:async()=>{if(error)throw Error('network');return {ok:true,json:async()=>({updatedAt:published})}},$:()=>({value:'all'}),page:'finance',selectedSkus:new Set(['sku-1']),customRange:['2026-11-01','2026-11-28'],historyMonth:'2026-10',historyMetric:'margin',rFinance:'profit',rSales:'products',setInterval(){},refreshNotice(){},toast:m=>calls.toasts.push(m)};
 vm.createContext(c);vm.runInContext(script,c);return {c,calls};
}
(async()=>{
 let t=setup('2026-11-29T15:30:00Z');await t.c.checkDashboardUpdate();assert.equal(t.calls.reload,0);
 t=setup('2026-11-30T10:00:00Z');await t.c.checkDashboardUpdate();assert.equal(t.calls.reload,1);assert.equal(t.calls.saved[0].page,'finance');assert.equal(t.calls.saved[0].controls.channel,'all');
 t=setup('2026-11-30T10:00:00Z','INPUT');await t.c.checkDashboardUpdate();assert.equal(t.calls.reload,0);await t.c.checkDashboardUpdate(true);assert.equal(t.calls.reload,1);
 t=setup('invalid');await t.c.checkDashboardUpdate(true);assert.equal(t.calls.reload,0);assert.equal(t.calls.toasts.length,1);
 t=setup(null,'BODY',true);await t.c.checkDashboardUpdate(true);assert.equal(t.calls.reload,0);assert.equal(t.calls.toasts.length,1);
 console.log('Auto-update: unchanged, new version, input protection, invalid date, network failure passed');
})().catch(e=>{console.error(e);process.exit(1)});
