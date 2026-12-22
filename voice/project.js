const profile={name:'StockLab',accent:'#79e6b9',bottom:14,
 intro:'Ask about simulated demand, store comparisons, reorder quantities or shortages.',
 scope:'Vapi can request read-only answers from the simulation. The voice tool has no access to uploaded files or indexed documents. Never share private inventory information aloud.',
 examples:['Forecast store 3','Compare stores 2 and 7','Reorder for store 8','Growth at store 5','Stockout frequency','Store ranking'],
 usage:'Use store from 1 to 12. For comparison send store and otherStore. Use stock when supplied, otherwise assume 60 on hand. Promotion defaults to false.',
 topics:{forecast:'Next-day demand and stockout risk',reorder:'Suggested order quantity',growth:'30-day growth vs preceding 30 days',compare:'Compare demand and shortages at two stores',frequency:'Stockout frequency',ranking:'Largest shortages',summary:'Simulation totals',model:'Forecast validation'},
 fields:{store:{type:'integer',minimum:1,maximum:12},otherStore:{type:'integer',minimum:1,maximum:12},stock:{type:'integer',minimum:0,maximum:10000},promotion:{type:'boolean'}}}
function parse(q){
 const a=q.match(/stores?\s*#?\s*(-?\d+)/),b=q.match(/(?:and|vs\.?|versus|with|to)\s*(?:store\s*)?#?\s*(-?\d+)/),qty=q.match(/(?:stock(?: of)?|with|on hand)\s*(-?\d+)/)
 const topic=/compar|versus|\bvs\b/.test(q)?'compare':/reorder|replenish|safety stock/.test(q)?'reorder':/growth|trend/.test(q)?'growth':/rank|largest|highest/.test(q)?'ranking':/model|mae|accuracy/.test(q)?'model':/tomorrow|forecast|next day|risk/.test(q)?'forecast':/stockout|frequency/.test(q)?'frequency':/sales|summary|demand|shortage/.test(q)?'summary':''
 const params={topic}
 if(a)params.store=+a[1]
 if(b&&topic==='compare')params.otherStore=+b[1]
 if(qty&&topic!=='compare')params.stock=+qty[1]
 if(/promo/.test(q)&&!/(?:no|without)\s+promo/.test(q))params.promotion=true
 return params
}
async function execute({topic,store,otherStore,stock=60,promotion=false}){
 if(!d?.sales)throw Error('Wait for the simulation to load.')
 const wrap=(text,i,source='Simulation · days 150–179')=>({text,source,open:()=>{page(i);if(store&&i===1){document.querySelector('#store').value=store;document.querySelector('#stock').value=stock;document.querySelector('#promo').checked=promotion;render(1)}
  if(store&&i===7){
   document.querySelector('#scope').value=store
   document.querySelector('#onhand').value=stock
   document.querySelector('#rule').requestSubmit()
  }
  if(store&&pages[i]==='Store comparison'){
   const first=document.querySelector('#firstStore'),next=document.querySelector('#nextStore')
   first.value=store;next.value=otherStore||(store===7?2:7)
   first.dispatchEvent(new Event('change'))
  }
 }})
 if(topic==='model')return wrap('The forecast mean absolute error is '+d.metrics.mae.toFixed(2)+' units. The weekly baseline error is '+d.metrics.baseline_mae.toFixed(2)+' units.',3)
 if(topic==='ranking'){
  const top=window.retailStats(d.sales,30).sort((a,b)=>b.shortage-a.shortage).slice(0,3)
  return wrap('Highest shortages over 30 days. '+top.map(r=>'Store '+r.store+', '+r.shortage+' units').join('. ')+'.',pages.indexOf('Store comparison'))
 }
 if(!store&&!['frequency','summary'].includes(topic))throw Error('Specify a store number from 1 to 12.')
 if(topic==='forecast'){
  const r=await api('forecast',{store,stock,promotion})
  return wrap('Store '+store+'. Day '+r.day+' forecast '+r.forecast+' packets, with '+stock+' planned and promotion '+(promotion?'on':'off')+'. Stockout risk '+(100*r.risk).toFixed(1)+' percent.',1,'Fitted forest and logistic model')
 }
 if(topic==='reorder'){
  const r=await api('inventory',{store,stock,in_transit:0,lead_days:2,review_days:1,service:.95})
  return wrap('Store '+store+' with '+stock+' on hand. Reorder point '+r.reorder_point+' units. Suggested order '+r.order_quantity+' units, assuming two lead days and 95 percent service. No order was placed.',7,'Simulation · 30-day policy')
 }
 if(topic==='compare'&&(!otherStore||store===otherStore))throw Error('Choose two different stores, such as stores 2 and 7.')
 const rows=window.retailStats(d.sales,30)
 const one=n=>{const r=rows.find(v=>v.store===n);return 'Store '+n+' had '+r.demand+' units requested, '+r.shortage+' unmet and '+r.stockoutDays+' stockout days. Demand growth was '+(r.growth===null?'unavailable':r.growth.toFixed(1)+' percent')+'.'}
 if(store)return wrap('Last 30 days. '+one(store)+(topic==='compare'?' '+one(otherStore):''),pages.indexOf('Store comparison'))
 return wrap('Across all 180 simulated days, demand was '+d.summary.demand+' units, shortage was '+d.summary.shortage+' and '+(100*d.summary.stockout_rate).toFixed(2)+' percent of store days had stockouts.',0,'Simulation · 2,160 store-days')
}
module.exports={profile,parse,execute}
