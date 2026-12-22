/* Portable browser inference. Export the reviewed scikit-learn weights with build_browser.py. */
function browserService(bundle){
 const {dashboard:db,forest,risk,review,knowledge}=bundle
 const sigmoid=x=>1/(1+Math.exp(-x))
 const dot=(x,y)=>x.reduce((v,f,i)=>v+f*y[i],0)
 function forestScore(values){
  const x=values.map(Math.fround)
  return forest.reduce((sum,t)=>{
   let i=0
   while(t[i].length>1){const [k,threshold,left,right]=t[i];i=x[k]<=threshold?left:right}
   return sum+t[i][0]
  },0)/forest.length
 }
 function forecast({store,stock,promotion}){
  const rows=db.sales.filter(r=>r.store===store).sort((a,b)=>a.day-b.day)
  const last=rows.at(-1),day=last.day+1
  const inputs={promo:+promotion,weekend:+(day%7>=5),base:last.base,lag_1:last.demand,lag_7:rows.at(-7).demand,rolling_mean_7:rows.slice(-7).reduce((n,r)=>n+r.demand,0)/7}
  const vec=Object.values(inputs),qty=Math.round(forestScore(vec))
  const scaled=[stock,...vec].map((v,i)=>(v-risk.mean[i])/risk.scale[i])
  return {store,day,stock,forecast:qty,gap:Math.max(0,qty-stock),risk:+sigmoid(dot(scaled,risk.weights)+risk.bias).toFixed(4),inputs:{...inputs,stock}}
 }
 function sentiment(text){
  const words=text.toLowerCase().match(/[a-z0-9]{2,}/g)||[]
  const grams=words.concat(words.slice(1).map((w,i)=>words[i]+' '+w))
  const counts=review.idf.map(()=>0)
  for(const gram of grams)if(Object.hasOwn(review.vocab,gram))counts[review.vocab[gram]]++
  const x=counts.map((n,i)=>n?(1+Math.log(n))*review.idf[i]:0),norm=Math.hypot(...x)
  if(!norm)throw Error('No recognized training vocabulary. Try a longer English review.')
  const raw=review.weights.map((w,i)=>dot(w,x)/norm+review.bias[i]),exp=raw.map(v=>Math.exp(v-Math.max(...raw))),total=exp.reduce((a,b)=>a+b)
  return {label:review.classes[raw.indexOf(Math.max(...raw))],probabilities:Object.fromEntries(review.classes.map((c,i)=>[c,exp[i]/total]))}
 }
 function inventory({store,stock,in_transit=0,lead_days=2,review_days=1,service=.95}){
  const rows=db.sales.filter(r=>r.store===store).sort((a,b)=>a.day-b.day).slice(-30)
  const mu=rows.reduce((n,r)=>n+r.demand,0)/rows.length
  const sd=Math.sqrt(rows.reduce((n,r)=>n+(r.demand-mu)**2,0)/(rows.length-1))
  const z=bundle.z[Math.round(service*100)-50]
  if(!Number.isFinite(z))throw Error('Choose a whole-number service target from 50 to 99%.')
  const threshold=n=>Math.ceil(mu*n+z*sd*Math.sqrt(n))
  const position=stock+in_transit,reorder=threshold(lead_days),target=threshold(lead_days+review_days)
  return {daily_mean:+mu.toFixed(3),daily_sd:+sd.toFixed(3),stock_position:position,safety_stock:Math.ceil(z*sd*Math.sqrt(lead_days)),reorder_point:reorder,target,order_quantity:position<=reorder?Math.max(0,target-position):0,days_cover:mu?+(position/mu).toFixed(2):null}
 }
 function find(req){
  const start=performance.now(),q=req.question.toLowerCase()
  const ids=new Set(Array.from(q.matchAll(/\bstore\s*#?\s*(\d+)/g),m=>+m[1]))
  if(req.store)ids.add(req.store)
  const store=Array.from(ids)[0]
  const done=(route,answer,hits=[],result=null)=>({answer,route,hits,result,supported:hits.length>0,trace:['Browser',route],ms:+(performance.now()-start).toFixed(2)})
  const missing=()=>done('clarify','Ask about a single store from 1 to 12 or a metric in this simulation.')
  if(ids.size>1||ids.size&&(!store||store>12)||/profit|revenue|weather|costs?|prices?|salary|suppliers?|next month/.test(q))return missing()
  if(/reorder|safety stock|days of cover|replenish/.test(q)){
   if(!store)return missing()
   const r=inventory({...req,store})
   return done('inventory','Store '+store+' · Suggested order '+r.order_quantity+' units. Reorder point '+r.reorder_point+'.',[{source:'Inventory policy',text:'2 lead days, 1 review day, 95% service.'}],r)
  }
  if(/tomorrow|next day|day 180/.test(q)&&/demand|risk|stockout|forecast|units/.test(q)){
   if(!store)return missing()
   const r=forecast({...req,store,promotion:req.promo})
   return done('forecast','Store '+store+' · Day 180 demand '+r.forecast+' units. Stockout risk '+(100*r.risk).toFixed(2)+'%.',[{source:'Fitted forest and logistic model',text:'Days 0–179 of simulated sales.'}],r)
  }
  const tokens=s=>(s.toLowerCase().match(/[a-z0-9]+/g)||[]).filter(w=>!('a an the is was of in what did for do i on at to are were and where from about it how'.split(' ').includes(w)))
  const rows=knowledge.map((text,i)=>({text,source:'K'+String(i+1).padStart(2,'0'),words:tokens(text),id:i+1}))
  for(const row of rows){
   row.score=0
   for(const w of new Set(tokens(q))){
    const n=row.words.filter(t=>t===w).length
    if(n)row.score+=Math.log(1+rows.length/rows.filter(r=>r.words.includes(w)).length)*n/(n+1)
   }
  }
  const best=rows.filter(r=>!store||r.id===store+6).sort((a,b)=>b.score-a.score)[0]
  if(!best||best.score<.6)return missing()
  return done('keyword search',best.text+' ['+best.source+']',[{source:best.source,text:'Simulation · knowledge_base.json'}])
 }
 return async function(path,args){
  switch(path){
   case 'dashboard':return db
   case 'forecast':return forecast(args)
   case 'features':return forestScore(args)
   case 'inventory':return inventory(args)
   case 'sentiment':return sentiment(args.review)
   case 'ask':return find(args)
   default:throw Error('Use the Python edition for this operation.')
  }
 }
}
if(typeof module!=='undefined')module.exports=browserService
