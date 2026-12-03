(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.FeatureMath=api;})(typeof window==='object'?window:globalThis,function(){
 const finite=v=>typeof v==='number'&&Number.isFinite(v);
 const sum=(rows,key)=>{const values=rows.map(r=>r[key]).filter(finite);return values.length?values.reduce((a,b)=>a+b,0):null;};
 const ratio=(a,b)=>finite(a)&&finite(b)&&b>0?a/b:null;
 const change=(a,b)=>finite(a)&&finite(b)&&b!==0?(a-b)/Math.abs(b):null;
 function funnel(rows,previous=false){const k=key=>previous?'previous'+key[0].toUpperCase()+key.slice(1):key;
   const channels=new Set(rows.map(r=>r.channel)),channel=channels.size===1?[...channels][0]:null;
   const views=sum(rows,k('views')),impressions=sum(rows,k('impressions')),carts=sum(rows,k('carts')),orders=sum(rows,k('orders')),adOrders=sum(rows,k('funnelOrders'));
   return {channel,views,impressions,carts,orders,orderAmount:sum(rows,k('orderAmount')),ctr:channel==='ozon'?ratio(views,impressions):null,cartCR:channel==='wb'?ratio(carts,views):null,orderCR:channel==='wb'?ratio(orders,views):channel==='ozon'?ratio(adOrders,views):null,adOrders};
 }
 function inventory(rows,demand,norm,withIncoming=false){
   const available=sum(rows,'available'),incoming=sum(rows,'incoming'),rate=sum(demand,'dailyDemand');
   const supply=finite(available)?available+(withIncoming&&finite(incoming)?incoming:0):null;
   const days=ratio(supply,rate),target=finite(norm)&&norm>0?norm:null;
   const skus=[...new Set(rows.map(r=>r.sku))],cover=[],deficits=[];let complete=skus.length>0;
   for(const sku of skus){const rs=rows.filter(r=>r.sku===sku),ds=demand.filter(d=>d.sku===sku),d=sum(ds,'dailyDemand'),a=sum(rs,'available'),inc=sum(rs,'incoming');if(d===null||a===null){complete=false;continue;}const stock=a+(withIncoming&&inc!==null?inc:0);if(d>0)cover.push(stock/d);if(target!==null)deficits.push(Math.max(0,Math.ceil(d*target-stock)));}
   const toSupply=complete&&target!==null?deficits.reduce((a,b)=>a+b,0):null;
   const belowSku=complete&&target!==null?cover.filter(d=>d<target).length:null;
   const status=!complete||target===null?'unknown':rate===0?'no-demand':cover.some(d=>d<target/2)?'critical':cover.some(d=>d<target)?'low':days>target*3?'excess':'normal';
   return {available,incoming,demand:complete?rate:null,days:complete?days:null,norm:target,toSupply,belowSku,status};
 }
 return {finite,sum,ratio,change,funnel,inventory};
});
