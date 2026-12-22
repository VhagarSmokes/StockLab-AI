const movementExample=[{"store": "Delhi-1", "sku": "Curd", "through": "2025-01-02", "days": 2, "closing": 17, "low_stock": false, "sold": 33, "lost_units": 0, "sales_INR": 627.0, "unmet_value_INR": 0.0, "turnover": 2.2373, "fill_pct": 100.0}, {"store": "Delhi-1", "sku": "Milk", "through": "2025-01-02", "days": 2, "closing": 3, "low_stock": true, "sold": 55, "lost_units": 5, "sales_INR": 1540.0, "unmet_value_INR": 140.0, "turnover": 5.1163, "fill_pct": 91.67}, {"store": "Pune-2", "sku": "Bread", "through": "2025-01-02", "days": 2, "closing": 9, "low_stock": false, "sold": 51, "lost_units": 0, "sales_INR": 1887.0, "unmet_value_INR": 0.0, "turnover": 4.1633, "fill_pct": 100.0}]
/* Pure simulation replay is available in both editions. Imported records stay local. */
let operatorKey=''
const isBrowserEdition=()=>typeof stockData!=='undefined'
async function localRequest(path,init={}){
 const request=()=>fetch('/api/'+path,{...init,headers:{...init.headers,...(operatorKey?{'X-API-Key':operatorKey}:{})}})
 let r=await request()
 if(r.status===401&&!operatorKey){
  const modal=document.createElement('dialog')
  modal.innerHTML='<form method="dialog"><h2>Operator access</h2><label>Local API key <input type="password" required maxlength="256" autocomplete="off"></label> <button class="primary" value="yes">Unlock</button> <button value="no" formnovalidate>Cancel</button></form>'
  document.body.append(modal)
  await new Promise(resolve=>{modal.onclose=resolve;modal.showModal()})
  if(modal.returnValue==='yes')operatorKey=modal.querySelector('input').value
  modal.remove()
  if(operatorKey)r=await request()
 }
 if(r.status===401)operatorKey=''
 return r
}
async function rawAPI(path,file,type){
 const r=await localRequest(path,file?{method:'POST',headers:{'Content-Type':type},body:file}:{})
 const j=await r.json()
 if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:'Check your inputs and try again.')
 return j
}
function replayView(){
 v.innerHTML='<section><h3>Replay a perishable stock policy</h3><p>How would the order have changed if a shortage cost more than an unsold packet? Each day starts fresh. The rolling policy uses only the prior 30 days.</p><form id="play"><div class="options">'+chooseStore()+number('horizon','Days to replay',30,150,1)+number('under','Shortage · ₹ per unit',30,100000,1)+number('over','Leftover · ₹ per unit',10,100000,1)+'</div><button class="primary">Replay policy</button></form></section><div id="policyResults" role="status"></div>'
 const form=$('#play'),out=$('#policyResults')
 form.querySelectorAll('input').forEach(x=>x.required=true)
 form.oninput=()=>out.replaceChildren()
 form.onsubmit=e=>{
  e.preventDefault();exportsMap=[]
  const sales=d.sales.filter(r=>r.store===+$('#scope').value).sort((a,b)=>a.day-b.day)
  const u=+$('#under').value,o=+$('#over').value,days=+$('#horizon').value,q=u/(u+o),rows=[]
  for(let i=sales.length-days;i<sales.length;i++){
   const x=sales[i]
   rows.push({day:x.day,demand:x.demand,quantile:sales.slice(i-30,i).map(r=>r.demand).sort((a,b)=>a-b)[Math.ceil(q*30)-1],weekly:sales[i-7].demand,recorded:x.stock})
  }
  const results=['quantile','weekly','recorded'].map(label=>{
   const missing=rows.map(r=>Math.max(0,r.demand-r[label])),shortage=missing.reduce((x,y)=>x+y,0),excess=rows.reduce((x,r)=>x+Math.max(0,r[label]-r.demand),0)
   return {policy:label,shortage,excess,stockout_days:missing.filter(Boolean).length,fill_pct:sum(rows,'demand')?+(100*(1-shortage/sum(rows,'demand'))).toFixed(2):null,cost_INR:shortage*u+excess*o}
  })
  out.innerHTML='<section><h3>Store '+$('#scope').value+' · days '+rows[0].day+'–179</h3><p>Target quantile '+pct(q)+'. Weekly uses the demand seven days earlier. Recorded uses simulated opening stock. Total cost includes lost demand and excess units only.</p>'+table(results,'policy_costs')+'<div id="policyPlot"></div><details><summary>Review each day</summary>'+table(rows,'policy_days')+'</details></section>'
  plot('policyPlot',['demand','weekly','quantile'].map((key,j)=>({x:rows.map(r=>r.day),y:rows.map(r=>r[key]),name:key,mode:days===1?'markers':'lines',line:{width:j===0?3:1.6}})))
 }
 form.requestSubmit()
}
function movementView(){
 const portable=isBrowserEdition()
 v.innerHTML='<section><h3>Product ledger</h3><p>Track milk, curd and bread separately. Turnover divides cost of goods sold by average daily inventory value. Lost units are reported demand that could not be fulfilled.</p><div class="row"><button id="showSample">Example batch</button><a href="'+(portable?'assets/':'/assets/')+'movements.csv" download>Download CSV template</a></div>'+
 (portable?'<p>The example is simulated. Run the Python edition to validate and save your own CSV.</p>':'<form id="batch"><div class="row"><label>Movement CSV <input type="file" id="movementFile" accept=".csv" required></label><button class="primary">Preview</button><button type="button" id="saveMovements" disabled>Commit preview</button><button type="button" id="readSaved">Saved history</button></div></form><small>Use the template headers. Enter unit costs and prices in paise. Closing units must match the next opening balance. Committing writes to local SQLite.</small>')+'</section><div role="status" id="movementResult"></div>'
 const out=$('#movementResult')
 function display(label,rows){
  exportsMap=[]
  out.innerHTML='<section><h3>'+safeText(label)+'</h3>'+cards({'Product / store pairs':rows.length,'At or below threshold':rows.filter(x=>x.low_stock).length,'Reported lost units':sum(rows,'lost_units'),'Sales · ₹':sum(rows,'sales_INR')})+table(rows,'movement_summary')+'</section>'
 }
 let pending=null,serial=0
 function cancel(){serial++;pending=null;if(!portable)$('#saveMovements').disabled=true}
 $('#showSample').onclick=()=>{cancel();display('Illustrative records · 1–2 January 2025',movementExample)}
 $('#showSample').click()
 if(portable)return
 const file=$('#movementFile')
 file.onchange=()=>{cancel();out.replaceChildren()}
 async function run(mode){
  const chosen=mode==='save'?pending:file.files[0]
  cancel();const id=serial;out.textContent='Checking inventory…'
  try{
   if(mode!=='read'&&(!chosen||chosen.size>2000000))throw Error('Choose a CSV under 2 MB.')
   const r=await rawAPI('movements'+(mode==='save'?'?commit=true':''),mode==='read'?null:chosen,'text/csv')
   if(id!==serial)return
   if(mode==='preview'){pending=chosen;$('#saveMovements').disabled=!r.added}
   display((mode==='preview'?'Preview · '+r.added+' new, '+r.duplicates+' duplicates':mode==='save'?'Saved':'Local history')+' · '+r.rows+' rows',r.products)
  }catch(err){if(id===serial)out.textContent=err.message}
 }
 $('#batch').onsubmit=e=>{e.preventDefault();run('preview')}
 $('#saveMovements').onclick=()=>run('save')
 $('#readSaved').onclick=()=>run('read')
}
function evidenceDesk(){
 if(isBrowserEdition())return
 $('#collection').insertAdjacentHTML('beforeend','<option value="ledger">Saved product ledger</option>')
 const panel=document.createElement('details')
 panel.innerHTML='<summary>Manage indexed documents</summary><form id="docUpload"><p>Use trusted PDF, DOCX, CSV or TXT files up to 2 MB. Files are indexed in your configured database. The store selected above controls visibility.</p><div class="row"><label>Source ID<input id="sourceName" maxlength="40" pattern="[A-Za-z0-9_\\-]+" required></label><input id="sourceFile" aria-label="Source file" type="file" accept=".pdf,.txt,.csv,.docx" required></div><div class="row"><label><input type="checkbox" id="docReplace"> Replace existing source</label><button class="primary">Index document</button><button type="button" id="docList">Refresh list</button><button type="button" id="docHistory">Version history</button></div></form><p id="docStatus" role="status"></p><div id="sources"></div>'
 v.append(panel)
 const note=$('#docStatus'),list=$('#sources')
 async function refresh(){
  try{
   const rows=await rawAPI('documents')
   list.textContent=rows.length?'':'No indexed documents yet.'
   for(const row of rows){
    const p=document.createElement('p'),b=document.createElement('button')
    p.textContent=row.name+' · '+(row.store?'Store '+row.store:'All stores')+' · '+row.chunks+' chunks · '+row.version.slice(0,10)+' '
    b.textContent='Remove'
    b.onclick=async()=>{
     if(!confirm('Delete all indexed excerpts for '+row.name+'?'))return
     try{await rawAPI('documents/remove?'+new URLSearchParams({name:row.name,version:row.version}),new Blob(['{}']),'application/json');note.textContent='Source removed.';await refresh()}catch(err){note.textContent=err.message}
    }
    p.append(b);list.append(p)
   }
  }catch(err){note.textContent=err.message}
 }
 $('#docList').onclick=refresh
 $('#docHistory').onclick=async()=>{
  try{
   const rows=await rawAPI('documents/history')
   list.textContent=rows.length?'Latest 100 events · removal keeps a record of the ID and digest only.':'No revision history yet.'
   for(const row of rows){
    const p=document.createElement('p')
    p.textContent=row.name+' · '+row.event+' · '+row.version.slice(0,12)+' · '+new Date(row.changed).toLocaleString()
    list.append(p)
   }
  }catch(err){note.textContent=err.message}
 }
 panel.ontoggle=()=>{if(panel.open)refresh()}
 $('#docUpload').onsubmit=async e=>{
  e.preventDefault()
  const file=$('#sourceFile').files[0],name=$('#sourceName').value,params=new URLSearchParams({name,ext:file.name.split('.').pop().toLowerCase(),replace:$('#docReplace').checked})
  if($('#scope').value)params.set('store',$('#scope').value)
  note.textContent='Embedding excerpts…'
  try{
   if(file.size>2000000)throw Error('Choose a document under 2 MB.')
   const result=await rawAPI('documents?'+params,file,'application/octet-stream')
   if(!panel.isConnected)return
   $('#collection').value='documents';$('#docReplace').checked=false
   note.textContent='Indexed '+result.chunks_changed+' new chunks. Ask a question above.'
   await refresh()
  }catch(err){note.textContent=err.message}
 }
}

