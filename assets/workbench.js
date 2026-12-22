const icons=[
'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
'M3 18l6-7 4 3 8-10m-6 0h6v6',
'M12 3 2 20h20zM12 9v5m0 3v.2',
'M4 20V11m8 9V4m8 16v-6',
'M4 4h5v5H4zM15 15h5v5h-5zM15 4h5v5h-5zM4 15h5v5H4zM9 6h6M6 9v6M9 17h6M17 9v6',
'M12 2v10h10A10 10 0 1 1 12 2M15 2v7h7a9 9 0 0 0-7-7',
'M4 4h16v13H9l-5 4zM8 8h8M8 12h5',
'M3 7l9-5 9 5-9 5zM3 7v10l9 5 9-5V7m-9 5v10',
'M9 13l4-4m-8 7-2-1V3h14v4M7 7h5M14 11a5 5 0 1 0 1 0zm4 8 4 3',
'M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6'
]
const sections={0:'Operations',3:'Analytics',7:'Planning & data'}
const safeText=x=>String(x??'—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
function navigation(){
 pages.push('Replenishment','Ask StockLab','Import sales','Store comparison','Policy replay','Product ledger')
 pages.forEach((p,i)=>{
  if(sections[i]){const heading=document.createElement('small');heading.textContent=sections[i];$('nav').append(heading)}
  const b=document.createElement('button')
  b.innerHTML='<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+(p==='Store comparison'?'M3 20h18M6 16V7m6 9V3m6 13v-5':icons[i]||'M4 4h16v16H4zM7 9h10M7 14h7')+'"/></svg>'+p
  b.onclick=()=>page(i);$('nav').append(b)
 })
 $('#jump').onclick=()=>page(8)
 const sync=()=>page(Math.max(0,pages.findIndex(p=>p.replaceAll(' ','-')===location.hash.slice(1))))
 addEventListener('hashchange',sync);sync()
}
function focusPage(i){
 const hash='#'+pages[i].replaceAll(' ','-')
 if(location.hash!==hash)history.pushState({},'',hash)
 document.title=pages[i]+' · StockLab'
 $('#group').textContent=sections[i<3?0:i<7?3:7]
 $('#jump').hidden=i===8
 document.querySelectorAll('nav button').forEach((b,j)=>{
  if(i===j){b.setAttribute('aria-current','page');b.scrollIntoView({block:'nearest',inline:'nearest'})}
  else b.removeAttribute('aria-current')
 })
 window.scrollTo(0,0)
}
function sparks(daily){
 document.querySelectorAll('.cards article').forEach((c,i)=>{
  const a=daily.map(r=>[r.demand,r.unmet,r.excess,r.stockouts][i])
  const lo=Math.min(...a),scale=26/(Math.max(...a)-lo||1)
  const pts=a.map((v,j)=>[200*j/Math.max(a.length-1,1),29-(v-lo)*scale].join(',')).join(' ')
  c.insertAdjacentHTML('beforeend','<svg class="spark" aria-hidden="true" viewBox="0 0 200 32" preserveAspectRatio="none"><polygon fill="currentColor" opacity=".09" points="0,32 '+pts+' 200,32"/><polyline fill="none" vector-effect="non-scaling-stroke" stroke-linejoin="round" stroke="currentColor" stroke-width="1.6" points="'+pts+'"/></svg>')
 })
}
function chooseStore(all=false){
 return '<label>Store<select id="scope">'+(all?'<option value="">All stores</option>':'')+d.clusters.map(r=>'<option value="'+r.store+'">'+r.store+' · '+safeText(d.sales.find(s=>s.store===r.store).city)+'</option>').join('')+'</select></label>'
}
function replenishment(){
 v.innerHTML='<section><h3>Plan the next order</h3><p>Use the last 30 days of simulated demand. Stock in transit counts toward your inventory position.</p><form id="rule"><div class="options">'+chooseStore()+number('onhand','On hand',60,100000)+number('road','In transit',0,100000)+number('lead','Lead time · days',2,90,1)+number('review','Review interval · days',1,60)+number('target','Cycle service · %',95,99,50)+'</div><button class="primary">Calculate order</button></form></section><div id="decision" role="status"></div>'
 const form=$('#rule'),out=$('#decision')
 form.querySelectorAll('input').forEach(e=>e.required=true)
 let version=0
 form.oninput=()=>{version++;out.textContent='Recalculate to apply your changes.'}
 form.onsubmit=async e=>{
  e.preventDefault()
  const id=++version
  const args={store:+$('#scope').value,stock:+$('#onhand').value,in_transit:+$('#road').value,lead_days:+$('#lead').value,review_days:+$('#review').value,service:+$('#target').value/100}
  out.textContent='Calculating…'
  try{
   const p=await api('inventory',args);if(id!==version)return
   exportsMap=[]
   out.innerHTML='<div class="callout"><h2>'+(p.order_quantity?'Order '+fmt(p.order_quantity)+' units':'No order needed')+'</h2><p>Store '+args.store+' · Position '+fmt(p.stock_position)+' · Reorder at or below '+fmt(p.reorder_point)+' units. Target '+fmt(p.target)+' units.</p></div>'+cards({'Safety stock':p.safety_stock,'Days of cover':p.days_cover??'—','Daily demand':p.daily_mean,'Daily deviation':p.daily_sd})+'<details><summary>Policy assumptions and export</summary><p>This rule assumes independent daily demand, a normal approximation, fixed lead time and no spoilage or backorders. The target covers lead time plus the review interval. No order is placed.</p>'+table([{...args,...p}],'replenishment')+'</details>'
  }catch(e){out.textContent=e.message}
 };form.requestSubmit()
}
function evidenceSearch(){
 v.innerHTML='<section><h3>Ask about inventory</h3><p>Search local excerpts or run a forecast or reorder calculation. Answers use retrieved text and model outputs. They never place orders.</p><form id="question"><div class="options"><label>Evidence<select id="collection"><option value="sales">Simulation</option><option value="documents">Indexed documents</option></select></label>'+chooseStore(true)+number('count','On hand',60)+'<label>Promotion<select id="offer"><option value="0">No</option><option value="1">Yes</option></select></label></div><textarea aria-label="Inventory question" required minlength="3" maxlength="400" id="ask">How does promotional demand compare to normal days?</textarea><div class="row"><button class="primary" id="submitQuestion">Find evidence</button><button type="button" data-example="Forecast demand tomorrow for store 3">Tomorrow’s demand</button><button type="button" data-example="What is the reorder point for store 7?">Reorder point</button><button type="button" data-example="What did the Isolation Forest detect?">Anomalies</button></div></form><small id="searchHelp">Choose a store for a store-specific metric. Leave All stores selected for city or network totals.</small></section><div id="answer" role="status"></div>'
 evidenceDesk()
 const form=$('#question'),out=$('#answer'),btn=$('#submitQuestion')
 $('#count').required=true
 let seq=0
 form.oninput=()=>{seq++;btn.disabled=false;out.replaceChildren();$('#searchHelp').textContent=$('#collection').value==='documents'?'Manage PDFs, Word, CSV and text below. Store-specific files require a store selection.':'The store and inventory inputs apply to the selected simulation.'}
 form.querySelectorAll('[data-example]').forEach(b=>b.onclick=()=>{$('#collection').value='sales';$('#scope').value='';$('#ask').value=b.dataset.example;form.oninput();form.requestSubmit()})
 form.onsubmit=async e=>{
  e.preventDefault()
  const id=++seq
  const req={question:$('#ask').value,store:+$('#scope').value||null,stock:+$('#count').value,promo:$('#offer').value==='1',mode:$('#collection').value}
  out.textContent='Checking local evidence…';btn.disabled=true
  try{
   const a=await api('ask',req);if(id!==seq)return
   out.innerHTML='<article><div class="overline">'+(a.supported?'Evidence found':'Needs more information')+'</div><div class="reply">'+safeText(a.answer)+'</div><small>'+safeText(a.trace.join(' → '))+' · '+fmt(a.ms)+' ms</small>'+a.hits.map((h,j)=>'<div class="cite"><b>'+safeText(h.source)+'</b> '+(h.version?'<small>Page '+h.page+' · '+safeText(h.version.slice(0,10))+' · cosine '+h.cosine+'</small>':'')+('<p>'+safeText(h.text)+'</p>')+'</div>').join('')+'</article>'
   if(a.result){const {inputs,...r}=a.result;exportsMap=[];out.innerHTML+='<details><summary>Calculation and inputs</summary>'+table([{...r,...(inputs||{})}],'calculation')+'</details>'}
  }catch(e){if(id===seq)out.textContent=e.message}finally{if(id===seq)btn.disabled=false}
 }
}
function importSales(){
 v.innerHTML='<section><h3>Validate daily inventory</h3><p>Upload one product per CSV. The local server checks the file in memory. Your simulation stays unchanged.</p><p>Required columns · store, day, promo, weekend, stock, demand, city, base. Day 0 is Monday. Use 0 or 1 for flags. Base is the store’s usual daily volume.</p><form id="upload"><div class="row"><input type="file" aria-label="Sales CSV" id="file" required accept=".csv,text/csv"><button class="primary">Check file</button><a href="/assets/example.csv" download>Example CSV ↓</a></div></form><small>UTF-8 · Up to 2 MB or 50,000 rows · A store needs seven days for an order suggestion.</small></section><div role="status" id="quality"></div>'
 const out=$('#quality'),form=$('#upload')
 let seq=0
 form.onchange=()=>{seq++;out.replaceChildren()}
 form.onsubmit=async e=>{
  e.preventDefault()
  const file=$('#file').files[0],id=++seq
  if(!file||file.size>2000000||!file.size){out.textContent='Choose a nonempty CSV up to 2 MB.';return}
  out.textContent='Validating sales…'
  try{
   const res=await localRequest('import',{method:'POST',headers:{'Content-Type':'text/csv'},body:file})
   const a=await res.json();if(id!==seq)return
   if(!res.ok)throw Error(a.detail||'Could not parse the selected file.')
   const q=a.quality
   exportsMap=[]
   out.innerHTML=cards({'Valid rows':q.rows,'Duplicates removed':q.duplicates,Stores:q.stores,'Stockout rate':pct(q.stockout_rate)})+'<article><h3>Inventory preview</h3><p>Days '+q.first_day+'–'+q.last_day+' · '+fmt(q.demand)+' units requested · '+fmt(q.shortage)+' unmet. Up to 200 stores shown. Uses the last recorded stock, a 2-day lead time, daily review and 95% cycle service. Lag 7 is a weekly baseline.</p>'+table(a.stores,'import_summary')+'<p>File SHA-256 · '+a.sha256+'</p></article>'
  }catch(e){if(id===seq)out.textContent=e.message}
 }
}

// Compare adjacent complete windows using observed demand, not censored sales.
function retailStats(rows,windowDays){
 const end=Math.max(...rows.map(r=>r.day))
 const ratio=(a,b)=>b>0?100*a/b:null
 return [...new Set(rows.map(r=>r.store))].map(store=>{
  const h=rows.filter(r=>r.store===store),now=h.filter(r=>r.day>end-windowDays)
  const past=h.filter(r=>r.day<=end-windowDays&&r.day>end-2*windowDays)
  const demand=sum(now,'demand'),prior=sum(past,'demand'),shortage=sum(now,'shortage'),stockoutDays=sum(now,'stockout')
  return {store,city:h[0].city,demand,prior,growth:ratio(demand-prior,prior),shortage,fulfilled:demand-shortage,fillRate:ratio(demand-shortage,demand),stockoutDays,stockoutPct:ratio(stockoutDays,now.length),excess:sum(now,'excess_stock')}
 })
}
function comparison(){
 const stores=retailStats(d.sales,30)
 const choose=(label,name,id)=>'<label>'+label+' <select id="'+name+'">'+stores.map(r=>'<option value="'+r.store+'" '+(r.store===id?'selected':'')+'>'+safeText(r.city)+' · '+r.store+'</option>').join('')+'</select></label>'
 v.innerHTML='<section><h3>Compare two stores</h3><div class="row">'+choose('First store','firstStore',2)+choose('Second store','nextStore',7)+'<label>Period <select id="compareDays"><option>30</option><option>14</option><option>7</option><option>60</option><option>90</option></select> days</label></div><div id="compareResult" aria-live="polite"></div></section><div id="allStores"></div>'
 function draw(){
  exportsMap=[]
  const days=+$('#compareDays').value,rows=retailStats(d.sales,days),a=rows.find(r=>r.store===+$('#firstStore').value),b=rows.find(r=>r.store===+$('#nextStore').value)
  const formatted=r=>Object.fromEntries(Object.entries(r).map(([k,n])=>[k.replace(/([A-Z])/g,' $1').toLowerCase(),['fillRate','growth','stockoutPct'].includes(k)?n===null?'—':n.toFixed(2)+'%':n]))
  const drawRow=r=>'<article><h3>'+safeText(r.city)+' · Store '+r.store+'</h3>'+cards({Demand:r.demand,Shortage:r.shortage,'Fill rate':formatted(r)['fill rate'],Growth:formatted(r).growth})+'</article>'
  $('#compareResult').innerHTML=a===b?'<p>Choose two different stores.</p>':'<div class="pair" style="grid-template-columns:repeat(auto-fit,minmax(min(290px,100%),1fr))">'+drawRow(a)+drawRow(b)+'</div><h3>Daily demand · packets</h3><div id="compareGraph"></div>'
  if(a!==b)plot('compareGraph',[a,b].map(r=>{const s=d.sales.filter(t=>t.store===r.store&&t.day>=180-days).sort((x,y)=>x.day-y.day);return {x:s.map(t=>t.day),y:s.map(t=>t.demand),name:'Store '+r.store,mode:'lines+markers'}}),{hovermode:'x unified'})
  $('#allStores').innerHTML='<section><h3>Shortages by store</h3><p>Days '+(180-days)+'–179 versus days '+(180-2*days)+'–'+(179-days)+'. Growth compares total demand. Fill rate is fulfilled units divided by units requested. Stockout frequency counts days with any shortage.</p>'+table(rows.sort((x,y)=>y.shortage-x.shortage).map(formatted),'store_comparison_'+days+'d')+'</section>'
 }
 for(const id of ['#firstStore','#nextStore','#compareDays'])$(id).onchange=draw
 draw()
}
