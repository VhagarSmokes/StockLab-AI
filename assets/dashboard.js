const $=s=>document.querySelector(s), v=$('#view'), f=$('#filters')
const pages=['Overview','Demand forecast','Inventory risk','Model performance','Deep learning','Store segments','Customer feedback']
let d,serial=0,exportsMap=[]
const fmt=x=>typeof x==='number'?x.toLocaleString('en-US',{maximumFractionDigits:4}):safeText(x)
const pct=x=>(100*x).toFixed(2)+'%', sum=(a,k)=>a.reduce((t,r)=>t+r[k],0)
const cards=o=>'<div class="cards">'+Object.entries(o).map(([k,x])=>`<article><small>${k}</small><strong>${fmt(x)}</strong></article>`).join('')+'</div>'
function table(a,name){
 if(!a.length)return '<p>No matching records.</p>'
 const keys=Object.keys(a[0]),id=exportsMap.push([a,name])-1
 return '<div class="scroll"><table><thead><tr>'+keys.map(k=>'<th>'+k.replaceAll('_',' ')+'</th>').join('')+'</tr></thead><tbody>'+a.map(r=>'<tr>'+keys.map(k=>'<td>'+fmt(r[k])+'</td>').join('')+'</tr>').join('')+`</tbody></table></div><button onclick="download(${id})">Download CSV</button>`
}
function download(i){
 const [a,n]=exportsMap[i],keys=Object.keys(a[0]),csv=[keys,...a.map(r=>keys.map(k=>r[k]))].map(row=>row.map(x=>'"'+String(typeof x==='string'&&/^[=+@-]/.test(x)?"'"+x:x).replaceAll('"','""')+'"').join(',')).join('\n')
 const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));link.download=n+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}
function plot(id,traces,extra={}){
 const axis={gridcolor:'#24313d',automargin:true}
 Plotly.newPlot(id,traces,{paper_bgcolor:'transparent',plot_bgcolor:'transparent',font:{family:'Inter, sans-serif',color:'#a4b5ca',size:11},colorway:['#79e6b9','#93b6ff','#efa365','#f68499'],height:325,margin:{l:42,r:20,t:30,b:40},legend:{orientation:'h',y:1.18},xaxis:axis,yaxis:axis,...extra},{responsive:true,displayModeBar:false})
}
function line(a,keys){plot('line',keys.map(k=>({x:a.map(r=>r.day),y:a.map(r=>r[k]),name:k.replaceAll('_',' '),mode:'lines'})),{hovermode:'x unified'})}
async function api(path,data){
 const res=await localRequest(path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})
 if(!res.ok){const body=await res.json().catch(()=>({}));throw Error(typeof body.detail==='string'?body.detail:'Request failed ('+res.status+'). Check the inputs or retry.')}
 return res.json()
}
const number=(k,label,x,max=10000,min=0)=>`<label>${label} <input type="number" id="${k}" min="${min}" max="${max}" value="${x}"></label>`
const image=n=>`<details><summary>View original report</summary><img src="/assets/${n}_dashboard.png" alt="${n} report"></details>`
function page(i){
 focusPage(i)
 $('h1').textContent=pages[i];document.querySelectorAll('nav button').forEach((b,j)=>b.classList.toggle('active',i===j))
 f.innerHTML=[1,3,4].includes(i)?'<label>Store <select id="store">'+d.clusters.map(r=>`<option value="${r.store}">${r.store} · ${d.sales.find(s=>s.store===r.store).city}</option>`).join('')+'</select></label>':''
 if(i===0)f.innerHTML=[...new Set(d.sales.map(r=>r.city))].map(c=>`<label><input type="checkbox" value="${c}">${c}</label>`).join('')+'<select aria-label="Period" id="period"><option value="180">All days</option>'+[30,14,7].map(n=>`<option value="${n}">Last ${n} days</option>`).join('')+'</select><label><input type="checkbox" id="smooth">7-day average</label>'
 if(i===1)f.innerHTML+=number('stock','Planned packets',60)+'<label><input type="checkbox" id="promo">Promotion planned</label>'
 if(i===2)f.innerHTML=number('threshold','Alert threshold (%)',50,95,5)+number('loss','Unmet ₹',30)+number('waste','Unused ₹',10)+number('buffer','Buffer',0,25,-10)
 f.className='row';f.onchange=()=>render(i);render(i)
}
async function render(i){
 const id=++serial;exportsMap=[]
 if(pages[i]==='Policy replay')return replayView()
 if(pages[i]==='Product ledger')return movementView()
 if(pages[i]==='Store comparison')return comparison()
 if(i>=7)return [replenishment,evidenceSearch,importSales][i-7]()
 const store=+($('#store')?.value||1),match=r=>r.store===store
 if([...f.querySelectorAll('input[type=number]')].some(x=>!x.value||!x.checkValidity())){v.textContent='Enter whole numbers within the allowed range.';return}
 if(i===0){
 const cities=[...f.querySelectorAll('input[value]:checked')].map(x=>x.value)
 const a=d.sales.filter(r=>(!cities.length||cities.includes(r.city))&&r.day>=180-$('#period').value)
 const group=(key,rows)=>[...new Set(rows.map(r=>r[key]))].map(x=>{const b=rows.filter(r=>r[key]===x);return {[key]:x,city:b[0].city,demand:sum(b,'demand'),stock:sum(b,'stock'),unmet:sum(b,'shortage'),excess:sum(b,'excess_stock'),stockouts:sum(b,'stockout'),rate:pct(sum(b,'stockout')/b.length)}})
 const stores=group('store',a).sort((a,b)=>b.unmet-a.unmet),top=stores.slice(0,6).reverse(),daily=group('day',a)
 v.innerHTML=`<p>${cities.join(', ')||'All cities'} · Days ${daily[0].day}–179 · ${stores.length} stores · ${fmt(a.length)} store-days</p>`+cards({Demand:sum(a,'demand'),'Unmet demand':sum(a,'shortage'),'Excess stock':sum(a,'excess_stock'),'Stockout rate':pct(sum(a,'stockout')/a.length)})+'<div class="pair"><section><h3>Demand and available stock</h3><div id="line"></div></section><section><h3>Largest shortages</h3><div id="bars"></div></section></div><section><h3>Store breakdown</h3>'+table(stores,'stores')+'</section><details><summary>City totals and promotion history</summary>'+table(group('city',a),'cities')+'<div id="box"></div>'+table(a,'sales_selection')+'</details>'
 sparks(daily)
 line($('#smooth').checked?daily.map((r,j)=>{const b=daily.slice(Math.max(0,j-6),j+1);return {day:r.day,demand:sum(b,'demand')/b.length,stock:sum(b,'stock')/b.length}}):daily,['demand','stock'])
 plot('bars',[{type:'bar',orientation:'h',width:.58,y:top.map(r=>r.city+' · '+r.store),x:top.map(r=>r.unmet),marker:{color:top.map((_,i)=>i===top.length-1?'#ffb786':'#657e9b')},text:top.map(r=>String(r.unmet)),textposition:'auto'}],{yaxis:{type:'category',automargin:true},xaxis:{gridcolor:'#24313d',rangemode:'tozero'}})
 $('details').ontoggle=()=>{if($('details').open)plot('box',[0,1].map(p=>({type:'box',name:p?'Promotion':'Regular',y:a.filter(r=>r.promo===p).map(r=>r.demand)})))}
 }else if(i===1){
 v.textContent='Calculating forecast…'
 try{const r=await api('forecast',{store,promotion:$('#promo').checked,stock:+$('#stock').value});if(id!==serial)return
 v.innerHTML='<p>Day '+r.day+' · Estimated next-day demand in packets</p>'+cards({Forecast:r.forecast,Planned:r.stock,'Gap to cover':r.gap,'Above forecast':Math.max(0,r.stock-r.forecast),'Stockout risk':pct(r.risk)})+'<section><h3>Last 30 days</h3><div id="line"></div></section><details><summary>Model inputs</summary>'+table([r.inputs],'inputs')+table(d.sales.filter(match).slice(-7),'history')+'</details>';line(d.sales.filter(match).slice(-30),['demand','stock'])}catch(e){if(id===serial)v.textContent=e.message}
 }else if(i===2){
 const flags=d.risk.filter(r=>r.stockout_probability>=+$('#threshold').value/100).sort((a,b)=>b.stockout_probability-a.stockout_probability),hits=sum(flags,'stockout'),actual=sum(d.risk,'stockout')
 const l=+$('#loss').value,w=+$('#waste').value,c=g=>Math.max(g,0)*l+Math.max(-g,0)*w
 const rows=d.forecasts.map(r=>{const proposal=Math.max(0,Math.round(r.predicted_demand)+Number($('#buffer').value));return {...r,proposal,original_cost:c(r.demand-r.stock),proposed_cost:c(r.demand-proposal)}})
 const old=sum(rows,'original_cost'),next=sum(rows,'proposed_cost'),u=l*d.summary.shortage,x=w*d.summary.excess
 v.innerHTML='<p>Test days 150–179</p>'+cards({Alerts:flags.length,Missed:actual-hits,'False alarms':flags.length-hits,Recall:pct(hits/actual)})+'<details><summary>Flagged store-days</summary>'+table(flags,'alerts')+'</details><h3>Simulated cost · all 180 days (₹)</h3>'+cards({Shortage:u,Excess:x,Total:u+x})+'<h3>Policy replay · final 30 days (₹)</h3><p>Each day starts fresh with forecast plus buffer.</p>'+cards({Original:old,Proposed:next,Reduction:old-next})+table(rows,'policy_replay')
 }else if(i===3){
 const m=d.metrics;v.innerHTML='<p>Held-out test · days 150–179</p>'+cards({MAE:m.mae,RMSE:m.rmse,'MAE reduction vs lag 7':pct(1-m.mae/m.baseline_mae),'ROC AUC':m.auc})+'<div id="line"></div><h3>Validation · days 120–149</h3>'+table(d.reports.model_comparison,'regression')+table(d.reports.classification_comparison,'classification')+image('classification')+table(d.forecasts.filter(match),'forecasts');line(d.forecasts.filter(match),['demand','predicted_demand','lag_7'])
 }else if(i===4){
 v.innerHTML='<p>Test days 150–179 · CNN and RNN use seven prior demand values. Random Forest also uses store and calendar features.</p><div id="line"></div><h3>Mean absolute error · all stores</h3>'+cards(Object.fromEntries(['CNN','RNN','predicted_demand'].map(k=>[k==='predicted_demand'?'Random Forest':k,d.deep.reduce((s,r)=>s+Math.abs(r.actual-r[k]),0)/d.deep.length])))+table(d.reports.deep_learning_comparison,'neural')+image('deep_learning')+table(d.deep,'neural_predictions');line(d.deep.filter(match),['actual','CNN','RNN','predicted_demand'])
 }else if(i===5){
 v.innerHTML='<h3>K-means · PCA projection, days 0–149</h3><div id="pca"></div>'+table(d.clusters,'clusters')+'<h3>Isolation Forest · days 150–179</h3><div id="scatter"></div>'+table(d.anomalies.filter(r=>r.anomaly===-1),'flagged')
 function scatter(id,a,k,x,y){plot(id,[...new Set(a.map(r=>r[k]))].map(n=>{const b=a.filter(r=>r[k]===n);return {name:k==='cluster'?'Cluster '+n:n===-1?'Review':'Typical',mode:k==='cluster'?'markers+text':'markers',textposition:'top center',text:b.map(r=>'Store '+r.store+(r.day?' · Day '+r.day:'')),x:b.map(r=>r[x]),y:b.map(r=>r[y])}}),{xaxis:{title:{text:x}},yaxis:{title:{text:y}}})}
 scatter('pca',d.clusters,'cluster','PC1','PC2');scatter('scatter',d.anomalies,'anomaly','stock','demand')
 }else{
 v.innerHTML='<p>TF-IDF and logistic regression · handcrafted English examples. Probabilities are uncalibrated.</p><textarea aria-label="Customer review" maxlength="2000">The product was good but delivery was terrible</textarea><button id="analyze">Analyse review</button><div id="result" aria-live="polite"></div><h3>Illustrative examples</h3>'+table(d.reports.sentiment_results,'reviews')
 $('#analyze').onclick=async()=>{const out=$('#result');try{const r=await api('sentiment',{review:$('textarea').value});out.innerHTML='<h3>'+r.label+'</h3>'+cards(Object.fromEntries(Object.entries(r.probabilities).map(([k,x])=>[k,pct(x)])))}catch(e){out.textContent=e.message}}
 }
}
api('dashboard').then(data=>{d=data;navigation()}).catch(e=>{v.textContent=e.message+' ';const a=document.createElement('button');a.textContent='Retry';a.onclick=()=>location.reload();v.append(a)})
