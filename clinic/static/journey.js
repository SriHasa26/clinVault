import {api,esc,num,icon,status,row,card} from './ui.js'

export function journey(s,q,official,verified){
 const files=['Patients','Conditions','Medications','Observations']
 const descriptors=['Link people across files','Place diagnoses in context','Find the first prescription','Compare values in one unit']
 const icons=['people','file','studio','pulse']
 const evidence=verified?'Exact membership confirmed':official.verification.stale?'Stale evidence':official.verification.status==='failed'?'Verification failed':'No verified release'
 const shift=q.date_shift.applied
 const steps=[
  ['db','Clinical CSVs','Read each file as text and count logical records separately. Keeping original formatting prevents premature type inference.','DuckDB + Python csv',q.sources.length+' source files'],
  ['verify','Validation','Check field counts, calendar days and patient links. Flag or reject bad data with a private reason per row.','Python + DuckDB SQL',q.row_accounting_reconciles?'Row accounting balanced':'Review required'],
  ['quality','Normalization','Resolve drug ingredients and units. Keep unrounded HbA1c for threshold comparisons. Inferred unit repairs remain provisional.','Clinical rules v'+esc(q.rule_version),num(q.rows_affected_per_rule['obs.unit_inferred'])+' inferred unit events'],
  ['lock','Identity & dates','Remove direct identifiers. Use stable keyed links and compute age before any per-person date shift.','HMAC-SHA256',shift?'Date shifting applied':'Date shifting disabled'],
  ['db','Warehouse','Publish a complete local release after reconciliation and scanning. Researchers cannot browse its rows.','DuckDB',q.leak_scan_passed?'Leak scan passed':'Scan not confirmed'],
  ['studio','Research engine','Compile validated filters using bound parameters. Count each qualifying patient only once.','FastAPI + DuckDB',num(s.patients)+' · population'],
  ['firewall','Privacy firewall','Compare both directional differences against public totals and earlier releases in one transaction. Storage failure withholds the answer.','SQLite',esc(official.result.receipt?.policy||'No released receipt')],
  ['file','Aggregate output','Only a permitted aggregate receives a receipt. Its checksum detects edits and does not authenticate the issuer.','FastAPI + SHA-256',verified?'Verified receipt available':'No verified receipt'],
  ['verify','Independent branch','A second implementation reads the original CSVs and compares exact membership with the official SQL cohort. Custom queries do not inherit verification.','Python standard library',evidence]
 ]
 const step=(a,i)=>`<button data-step="${i}" aria-pressed="${!i}" aria-controls="detail">${icon(a[0])}${a[1]}</button>`
 const streams=`<div class="streams"><div>DuckDB SQL</div><div>Independent Python</div><strong>Exact membership</strong></div>`
 return `<section class="journey"><small>01　/　The clinical data challenge</small><h2>Four sources, one research question</h2>
 <p>Separate records can disagree on dates, labels and units. The first task is to connect them without losing their history.</p>
 <div class="sources">${files.map((name,i)=>`<div>${icon(icons[i])}<b>${name}</b><strong>${num(q.accounting?.[name.toLowerCase()+'.csv']?.source)}</strong>${descriptors[i]}</div>`).join('')}</div></section>
 <section class="journey" tabindex="-1" id="engine"><small>02　/　Inside the ClinVault engine</small><h2>Follow the data</h2>
 <div class="steps">${steps.slice(0,8).map(step).join('')}</div><div class="branch">${step(steps[8],8)}<span>Original files ↔ Official SQL cohort only</span></div>
 <div id="detail" aria-live="polite">${steps.map(([,title,text,tech,fact],i)=>`<div ${i?'hidden':''}><b>${title}</b><p>${text}</p>${row(tech,fact)}</div>`).join('')}</div></section>
 <div class="split">${card('Privacy engineering',`<div class="protected"><img alt="" src="/static/logo.svg"></div>
 <p>HMAC pseudonyms preserve links. A patient-specific shift preserves intervals when enabled. Neither guarantees anonymity.</p>
 <p>Only aggregates of ten or more can qualify. The firewall checks complements and differences with all prior answers. Atomic ledger updates prevent simultaneous bypass. If storage fails, no answer leaves.</p>
 <label>Hypothetical nested cohorts · Educational only<input id="simulate" type="range" min="0" max="50" value="23"></label>
 <output id="decision" for="simulate"></output><p><a href="#firewall">Review privacy limits →</a></p>`,'journey')}
 ${card('Independent verification',streams+'<p>Matching totals can hide different patients. We check who entered or left the official cohort, including after shifting dates.</p>'+
 row('Comparison',status(evidence,verified?'ok':'warn'))+row('Date shifting',official.verification.shift_invariant?'Unchanged membership':'Unconfirmed')+
 '<p><a href="#verify">Inspect verification →</a></p>','journey')}</div>
 <h2>Research evidence</h2>`
}

export function bindJourney(main){
 const steps=main.querySelectorAll('[data-step]')
 for(const button of steps)button.onclick=()=>{
  steps.forEach(b=>b.setAttribute('aria-pressed',b===button))
  Array.from(main.querySelector('#detail').children).forEach((node,i)=>node.hidden=i!==Number(button.dataset.step))
 }
 const slider=main.querySelector('#simulate')
 slider.oninput=()=>{
  const n=Number(slider.value),diff=Math.abs(n-20)
  const reason=n<10?'below minimum':n<50&&50-n<10?'small complement':diff>0&&diff<10?'small difference':''
  main.querySelector('#decision').textContent='Population 50 · Prior 20 · Proposed '+n+' — '+(reason?'Refused for '+reason:'Eligible in this example')
 }
 slider.oninput()
 const target=main.querySelector('#checks')
 api('defenses').then(d=>{
  if(!target.isConnected)return
  target.textContent=d.state==='current'?d.checks.filter(Boolean).length+' / '+d.checks.length+' checks passed · Timing variant '+(d.refused?'refused':'released'):'Lab evidence '+d.state
 }).catch(()=>target.textContent='Lab evidence unavailable')
}
