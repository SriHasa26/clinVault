import {api,icon,esc,num,card,row,status,heading,time} from './ui.js'

export async function integrity(node,result){
 const {receipt,canonical_payload}=result
 try{
  const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical_payload))
  const hex=Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('')
  const payload=JSON.parse(canonical_payload)
  const equal=(a,b)=>a===b||!!(a&&b&&typeof a==='object'&&typeof b==='object'&&
   Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>Object.hasOwn(b,k)&&equal(a[k],b[k])))
  const {checksum,...rest}=receipt
  const ok=hex===checksum&&equal(payload,rest)&&result.count===receipt.count
  node.innerHTML=ok?status('Checksum matches','ok'):status('Integrity failed','bad')
  return ok
 }catch{node.textContent='Integrity unavailable';return false}
}
const op={gt:'>',ge:'≥',eq:'=',le:'≤',lt:'<'}
const timing={any_time:'At any time',after_first_use:'After first use',on_or_after_first_use:'On or after first use',before_first_use:'Before first use'}
const options=items=>Object.entries(items).map(([k,v])=>`<option value="${esc(k)}">${esc(v)}</option>`).join('')

export function studio(main,s,official){
 const labs=[...s.lab_tests]
 const original=official.query.labs[0]
 if(!labs.some(l=>l.code===original.code&&l.unit===original.unit))labs.unshift(original)
 main.innerHTML=heading('Research Studio','Build a cohort with structured criteria. All conditions must hold.')+
 `<section class="feature"><div><b>Official research question</b><p>${esc(official.question)}</p></div>
 <button id="load">Load official research question</button></section>
 <div class="split"><section><h2>${icon('studio')} Cohort criteria</h2>
 <form><label>Diagnosis code · SNOMED<input name="dx" pattern="([0-9]{1,7}\x2d[0-9]|[0-9]{6,18}|[A-Z]{2,10})" list="codes" placeholder="Any diagnosis" maxlength="18"></label>
 <datalist id="codes">${s.diagnoses.map(d=>`<option value="${esc(d.code)}">${esc(d.description||'')}</option>`).join('')}</datalist>
 <label>Generic medication<input name="drug" pattern="[a-z][a-z0-9 ]{1,59}" list="drugs" placeholder="Any medication" maxlength="60"></label>
 <datalist id="drugs">${s.drug_ingredients.map(d=>`<option>${esc(d)}</option>`).join('')}</datalist>
 <div class="two"><label>Min age at first use<input type="number" name="min" min="0" max="90"></label>
 <label>Max age at first use<input type="number" name="max" min="0" max="90"></label></div>
 <label>Laboratory test · Code and unit<select name="lab"><option value="">Any test</option>
 ${labs.map((l,i)=>`<option value="${i}">${esc(l.code+' · '+(l.description||'Lab')+' ('+l.unit+')')}</option>`).join('')}</select></label>
 <div class="two"><label>Comparison<select name="operator">${options(op)}</select></label>
 <label>Threshold<input type="number" step="any" name="value"></label></div>
 <label>Timing relative to medication<select name="timing">${options(timing)}</select></label>
 <p id="preview"></p><button class="primary">Execute research query ${icon('arrow')}</button>
 <button type="button" id="clear">Clear</button></form></section>
 <div id="result" aria-live="polite"></div></div>`
 const form=main.querySelector('form'), fields=form.elements,out=main.querySelector('#result')
 let serial=0
 function read(){
  const f=Object.fromEntries(new FormData(form)),q={},terms=[]
  if(f.dx.trim()){q.diagnoses=[f.dx.trim()];terms.push('diagnosis '+q.diagnoses[0])}
  if(f.drug.trim()){
   q.drug={ingredient:f.drug.trim()}
   for(const k of ['min','max'])if(f[k])q.drug[k+'_age']=Number(f[k])
   terms.push(q.drug.ingredient+(f.min?' from age '+f.min:'')+(f.max?' through age '+f.max:'')+' at first use')
  }
  const l=labs[f.lab]
  if(l){
   q.labs=[{code:l.code,unit:l.unit,operator:f.operator,value:Number(f.value),timing:f.timing}]
   terms.push(l.code+' '+op[f.operator]+' '+(f.value||'…')+' '+l.unit+' '+timing[f.timing].toLowerCase())
  }
  return [q,terms.length?'How many patients meet all criteria — '+terms.join(', ')+'?':'Choose at least one criterion.']
 }
 function edit(){
  serial++
  const drug=!!fields.drug.value.trim(),lab=!!fields.lab.value
  fields.min.disabled=fields.max.disabled=!drug
  fields.operator.disabled=fields.value.disabled=!lab
  fields.value.required=lab
  fields.timing.disabled=!drug||!lab
  main.querySelector('#preview').textContent=read()[1]
  out.innerHTML=card('Research result','<p>Execute the query to evaluate the privacy policy and request a receipt.</p>')
 }
 function reveal(){
  if(matchMedia('(max-width:820px)').matches)out.scrollIntoView({block:'start'})
 }
 function load(){
  const q=official.query
  const values={dx:q.diagnoses[0],drug:q.drug.ingredient,min:q.drug.min_age,max:'',
   lab:labs.findIndex(l=>l.code===original.code&&l.unit===original.unit),...original}
  for(const k of Object.keys(values))if(fields[k])fields[k].value=values[k]
  edit()
 }
 form.oninput=edit
 main.querySelector('#load').onclick=()=>{load();fields.dx.focus()}
 main.querySelector('#clear').onclick=()=>{form.reset();edit()}
 load()
 form.onsubmit=async e=>{
  e.preventDefault()
  const [q,label]=read(),id=++serial
  if(!Object.keys(q).length||q.drug?.min_age>q.drug?.max_age){
   out.innerHTML=card('Check criteria','Select a filter and check the age range.');reveal();return
  }
  out.innerHTML='<section>Evaluating privacy policy…</section>';reveal()
  try{
   const result=await api('query?receipt=true',q)
   if(id!==serial)return
   if(!result.released){
    out.innerHTML=card('Privacy refusal',status('Withheld','warn')+'<p>'+esc(result.reason)+'</p><a href="#firewall">View privacy policy →</a>');return
   }
   const r=result.receipt
   if(r.verification!=='verified'&&JSON.stringify(r.query)===JSON.stringify(official.query)){
    out.innerHTML=card('Pending verification','Run independent verification before displaying the official result.');return
   }
   out.innerHTML=card('Research result',status('Released','ok')+`<div class="answer">${num(result.count)} <small>patients</small></div>
    <p>${esc(label)}</p>${result.caveats.map(x=>'<p>'+esc(x)+'</p>').join('')}`+
    row('Execution',num(r.duration_ms)+' ms')+row('Independent verification',r.verification==='verified'?'Verified':'Not verified'))+
    card('Research receipt',`<div id="integrity"></div>${[['Receipt ID',r.id],['Dataset fingerprint',r.dataset],['SHA-256 checksum',r.checksum]].map(([k,v])=>'<p>'+k+'<code>'+esc(v)+'</code></p>').join('')}
    ${row('Normalization',esc(r.normalization))}${row('Privacy policy',esc(r.policy))}${row('Issued',time(r.timestamp))}
    <details><summary>Canonical query</summary><pre>${esc(JSON.stringify(r.query,null,2))}</pre></details><button disabled>Download receipt</button>`)
   const button=out.querySelector('button')
   if(await integrity(out.querySelector('#integrity'),result)){
    button.disabled=false
    button.onclick=()=>{
     const link=document.createElement('a')
     const json=result.canonical_payload.slice(0,-1)+',"checksum":'+JSON.stringify(r.checksum)+'}'
     link.href=URL.createObjectURL(new Blob([json],{type:'application/json'}))
     link.download='research-receipt.json'; link.click(); setTimeout(()=>URL.revokeObjectURL(link.href),1000)
    }
   }
  }catch(error){if(id===serial)out.innerHTML=card('Query unavailable',esc(error.message))}
 }
}
