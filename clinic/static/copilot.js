import {api,icon,esc,num,status,row} from './ui.js'
import {integrity} from './studio.js'
import {aura} from './timeline.js'

const suggestionsFor=official=>[
 ['Official cohort',official.question],
 ['Medication history','How many patients with type 2 diabetes were prescribed metformin?'],
 ['Before treatment','How many patients had HbA1c at least 6% before their first metformin date?']
]
const comparisons={gt:'Above (>)',ge:'At least (≥)',eq:'Equal to (=)',lt:'Below (<)',le:'At most (≤)'}
const timings={after_first_use:'After first use',before_first_use:'Before first use',on_or_after_first_use:'On or after first use',any_time:'At any time'}
const options=(items,value)=>Object.entries(items).map(([k,v])=>
 `<option value="${esc(k)}" ${String(value)===k?'selected':''}>${esc(v)}</option>`).join('')
const field=(label,name,choices,value)=>`<label>${label}<select name="${name}">${options(choices,value)}</select></label>`
const age=(label,name,value)=>`<label>${label}<input type="number" min="0" max="90" name="${name}" value="${value??''}" placeholder="Any"></label>`

export function copilot(main,s,official){
 const suggestions=suggestionsFor(official)
 main.innerHTML=`<div class="pilot">
 <div class="introAI"><div class="orb" aria-hidden="true">${aura}${icon('copilot')}</div>
 <h1>Ask ClinVault</h1><p>Your intelligence companion for privacy-aware clinical research.</p></div>
 <form id="ask"><textarea aria-label="Research question" maxlength="480" required rows="3" placeholder="How many patients with type 2 diabetes started metformin?"></textarea>
 <div class="askline"><span>${icon('lock')} Aggregate questions only. Leave out identifying details.</span>
 <button class="primary">${icon('copilot')} Interpret question</button></div></form>
 <div id="proposal" aria-live="polite" tabindex="-1"></div>
 <div id="ideas"><h2>Try a research question</h2><div class="suggestions">${suggestions.map(([label,text],i)=>`<button data-idea="${i}"><strong>${label} ${icon('arrow')}</strong>${text}</button>`).join('')}</div>
 <p>Review and edit every criterion before running a query. Only approved aggregates can be released.</p></div></div>`
 const find=selector=>main.querySelector(selector)
 const ask=find('#ask'),input=find('textarea'),out=find('#proposal'),ideas=find('#ideas'),root=find('.pilot')
 let serial=0
 function reset(){
  serial++
  out.replaceChildren()
  ideas.hidden=false
  root.classList.remove('busy')
  ask.querySelector('button').disabled=false
 }
 input.oninput=reset
 for(const btn of main.querySelectorAll('[data-idea]'))btn.onclick=()=>{
  reset();input.value=suggestions[btn.dataset.idea][1];input.focus()
 }
 function notice(title,text){
  out.innerHTML='<section><h2>'+esc(title)+'</h2><p>'+esc(text)+'</p></section>'
 }
 ask.onsubmit=async event=>{
  event.preventDefault()
  reset()
  const id=serial,question=input.value.trim()
  if(!question){notice('Clarification needed','Enter an aggregate research question.');return}
  root.classList.add('busy')
  ask.querySelector('button').disabled=true
  ideas.hidden=true
  out.innerHTML='<p class="thinking">Interpreting clinical criteria…</p>'
  try{
   const result=await api('copilot/interpret',{question})
   if(id!==serial)return
   if(result.status!=='review'){
    notice(result.status==='clarify'?'Clarification needed':'Unsupported request',result.message)
    ideas.hidden=false
   }else review(result)
  }catch{
   if(id===serial){notice('Interpretation unavailable','Check the local service and try again.');ideas.hidden=false}
  }finally{
   if(id===serial){
    root.classList.remove('busy')
    ask.querySelector('button').disabled=false
    out.focus({preventScroll:true});out.scrollIntoView({block:'start'})
   }
  }
 }
 function review({query:q,mode}){
  const dx=q.diagnoses[0],drug=q.drug,lab=q.labs[0]
  const diagnoses={'':'Any diagnosis'}
  for(const d of s.diagnoses)diagnoses[d.code]=(d.description||'Diagnosis')+' · '+d.code
  diagnoses[official.query.diagnoses[0]]='Type 2 diabetes · '+official.query.diagnoses[0]
  if(dx&&!diagnoses[dx])diagnoses[dx]=dx
  const meds={'':'Any medication'}
  for(const name of s.drug_ingredients)meds[name]=name
  if(drug)meds[drug.ingredient]=drug.ingredient
  const labs=[...s.lab_tests]
  if(lab&&!labs.some(l=>l.code===lab.code&&l.unit===lab.unit))labs.unshift(lab)
  const tests={'':'Any laboratory test'}
  labs.forEach((l,i)=>tests[i]=(l.code===official.query.labs[0].code?'HbA1c':l.description||'Lab')+' · '+l.code+' ('+l.unit+')')
  const selected=labs.findIndex(l=>l.code===lab?.code&&l.unit===lab.unit)
  out.innerHTML=`<div class="reviewline"><h2>Review criteria</h2>${status(mode==='llm'?'LLM interpretation · locally validated':'Offline · rule-based NLP')}
  <button type="button" id="new">New question</button></div>
  <form id="criteria"><div class="criteriaGrid">
  <section><h2>${icon('file')} Diagnosis</h2>${field('SNOMED condition','dx',diagnoses,dx)}
  <p>Diagnosis can occur on any date. All selected criteria must hold.</p></section>
  <section><h2>${icon('studio')} Medication</h2>${field('Generic ingredient','drug',meds,drug?.ingredient)}
  <div class="two">${age('Min age','min',drug?.min_age)}${age('Max age','max',drug?.max_age)}</div><p>Age at first use, inclusive.</p></section>
  <section><h2>${icon('pulse')} Laboratory</h2>${field('Measurement','lab',tests,selected)}
  <div class="two">${field('Comparison','operator',comparisons,lab?.operator)}
  <label>Threshold<input type="number" name="value" step="any" value="${lab?.value??''}"></label></div>
  ${field('Relative to medication','timing',timings,lab?.timing||'any_time')}</section></div>
  <div class="confirmline"><label><input type="checkbox" name="confirm" required> I confirm these criteria for an aggregate query.</label>
  <button class="primary" disabled>Run confirmed query ${icon('arrow')}</button></div></form>
  <div id="result" aria-live="polite" tabindex="-1"></div>`
  const form=find('#criteria'),f=form.elements,run=form.querySelector('button'),box=find('#result')
  find('#new').onclick=()=>{reset();input.value='';input.focus()}
  function edit(event){
   if(event?.target!==f.confirm){
    if(event)serial++
    box.replaceChildren()
    f.confirm.checked=false
    if(!f.drug.value){f.min.value=f.max.value='';f.timing.value='any_time'}
    if(!f.lab.value){f.value.value='';f.timing.value='any_time'}
    if(event?.target===f.lab)f.value.value=''
    f.min.disabled=f.max.disabled=!f.drug.value
    f.operator.disabled=f.value.disabled=!f.lab.value
    f.value.required=!!f.lab.value
    f.timing.disabled=!f.drug.value||!f.lab.value
    f.max.setCustomValidity(f.min.value&&f.max.value&&+f.min.value>+f.max.value?'Check the age range.':'')
   }
   run.disabled=!f.confirm.checked||!(f.dx.value||f.drug.value||f.lab.value)
  }
  form.oninput=edit
  edit()
  form.onsubmit=async event=>{
   event.preventDefault()
   if(run.disabled||!f.confirm.checked)return
   const criteria={},test=labs[f.lab.value],id=++serial
   if(f.dx.value)criteria.diagnoses=[f.dx.value]
   if(f.drug.value){
    criteria.drug={ingredient:f.drug.value}
    for(const key of ['min','max'])if(f[key].value)criteria.drug[key+'_age']=Number(f[key].value)
   }
   if(test)criteria.labs=[{code:test.code,unit:test.unit,operator:f.operator.value,value:+f.value.value,timing:f.timing.value}]
   f.confirm.checked=false
   run.disabled=f.confirm.disabled=true
   box.innerHTML='<p>Checking release policy…</p>'
   try{
    const result=await api('query?receipt=true',criteria)
    if(id!==serial)return
    if(!result.released){
     box.innerHTML=`<section><h2>Privacy refusal ${status('Withheld','warn')}</h2><p>${esc(result.reason)}</p><a href="#firewall">Review privacy policy →</a></section>`
     return
    }
    const r=result.receipt
    const verified=r.verification==='verified'
    if(!verified&&JSON.stringify(r.query)===JSON.stringify(official.query)){
     box.innerHTML='<section>Independent verification is pending for the official question.</section>'
     return
    }
    box.innerHTML=`<section class="pilotResult"><div>${status('Privacy policy · Released','ok')}
    <div class="answer">${num(result.count)} <small>patients</small></div>
    <p>Distinct patients meeting all confirmed criteria in this release.</p>
    ${result.caveats.map(c=>'<p>'+esc(c)+'</p>').join('')}</div>
    <div>${row('Independent verification',verified?'Verified':'Not verified')}<div id="integrity"></div>
    <button disabled>Download receipt</button></div></section>`
    const button=box.querySelector('button')
    if(await integrity(find('#integrity'),result)){
     button.disabled=false
     button.onclick=()=>{
      const a=document.createElement('a')
      const json=result.canonical_payload.slice(0,-1)+',"checksum":'+JSON.stringify(r.checksum)+'}'
      a.href=URL.createObjectURL(new Blob([json],{type:'application/json'}))
      a.download='research-receipt.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
     }
    }
   }catch(error){if(id===serial)box.textContent=error.message}
   finally{
    f.confirm.disabled=false
    if(id===serial){box.focus({preventScroll:true});box.scrollIntoView({block:'nearest'})}
   }
  }
 }
 return ()=>{serial++}
}
