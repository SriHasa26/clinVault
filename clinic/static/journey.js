import {api,esc,num} from './ui.js'

export function stages(s,q,official,verified){
 const evidence=verified?'Exact membership confirmed':official.verification.stale?'Stale evidence':official.verification.status==='failed'?'Verification failed':'Verification unavailable'
 const shift=q.date_shift.applied
 return [
  ['db','Clinical CSVs','Read each file as text and count logical records separately. Keeping original formatting prevents premature type inference.','DuckDB + Python csv',q.sources.length+' source files'],
  ['verify','Validation','Check field counts, calendar days and patient links. Flag or reject bad data with a private reason per row.','Python + DuckDB SQL',q.row_accounting_reconciles?'Row accounting balanced':'Review required'],
  ['quality','Normalization','Resolve drug ingredients and units. Keep unrounded HbA1c for threshold comparisons. Inferred unit repairs remain provisional.','Clinical rules v'+esc(q.rule_version),num(q.rows_affected_per_rule['obs.unit_inferred'])+' inferred unit events'],
  ['lock','Pseudonyms & dates','Remove direct identifiers. Use stable keyed links and compute age before any per-person date shift.','HMAC-SHA256',shift?'Date shifting applied':'Date shifting disabled'],
  ['db','Warehouse','Publish a complete local release after reconciliation and scanning. Researchers cannot browse its rows.','DuckDB',q.leak_scan_passed?'Leak scan passed':'Scan not confirmed'],
  ['studio','Research engine','Compile validated filters using bound parameters. Count each qualifying patient only once.','FastAPI + DuckDB',num(s.patients)+' · population'],
  ['firewall','Privacy firewall','Compare both directional differences against public totals and earlier releases in one transaction. Storage failure withholds the answer.','SQLite',esc(official.result.receipt?.policy||'No released receipt')],
  ['file','Aggregate output','Only a permitted aggregate receives a receipt. Its checksum detects edits and does not authenticate the issuer.','FastAPI + SHA-256',verified?'Verified receipt available':'No verified receipt'],
  ['verify','Independent Python','A second implementation reads the original CSVs and compares exact membership with the official SQL cohort. Custom queries do not inherit verification.','Python standard library',evidence]
 ]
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
  const field=main.querySelector('.field')
  field.classList.toggle('blocked',!!reason)
  const pulse=field.querySelector('.attempt')
  pulse.replaceWith(pulse.cloneNode(true))
  main.querySelector('#decision').textContent='Population 50 · Prior 20 · Proposed '+n+' — '+(reason?'Refused · '+reason:'Eligible in this example')
 }
 slider.oninput()
 bindEvidence(main)
}
export function bindEvidence(main){
 const target=main.querySelector('#checks')
 api('defenses').then(d=>{
  if(!target.isConnected)return
  target.textContent=d.state==='current'?d.checks.filter(Boolean).length+' / '+d.checks.length+' checks passed · Timing variant '+(d.refused?'refused':'released'):'Lab evidence '+d.state
 }).catch(()=>target.textContent='Lab evidence unavailable')
}
