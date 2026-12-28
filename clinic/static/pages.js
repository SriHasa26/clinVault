import {icon,esc,num,heading,status,card,row,time,helix} from './ui.js'
import {integrity} from './studio.js'

const total=(q,key)=>q.accounting?Object.values(q.accounting).reduce((sum,r)=>sum+r[key],0):null
const link=(page,label)=>`<a class="go" href="#${page}">${label} ${icon('arrow')}</a>`
const kpi=(glyph,label,value)=>`<section class="metric"><i>${icon(glyph)}</i><div>${label}<strong>${num(value)}</strong></div></section>`
const verification=v=>v.stale?'Stale':({verified:'Verified',failed:'Failed',not_run:'Not run'})[v.status]||'Unavailable'
function distribution(q){
 if(!q.accounting)return '<p>File totals withheld for this release.</p>'
 const entries=Object.entries(q.accounting).sort((a,b)=>b[1].source-a[1].source)
 let offset=0
 const colors=['#7955B5','#B39ADB','#D4C4EE','#59427d']
 const arcs=entries.map(([,r],i)=>{
  const n=r.source/total(q,'source')*100
  const arc=`<circle cx="60" cy="60" r="49" stroke="${colors[i]}" stroke-width="16" fill="none" pathLength="100" stroke-dasharray="${n} 100" stroke-dashoffset="${-offset}"/>`
  offset+=n;return arc
 })
 return `<div class="dist"><div class="ring"><svg aria-hidden="true" viewBox="0 0 120 120">${arcs.join('')}</svg>
 <div><strong>${num(entries.length)}</strong>CSV files</div></div><div>${entries.map(([file,r],i)=>row(
 `<b style="background:${colors[i]}"></b>${esc(file.split('.')[0])}`,num(r.source))).join('')}</div></div>`
}
export function overview(main,s,q,official){
 const v=official.verification,r=official.result
 const verified=v.status==='verified'&&r.receipt?.verification==='verified'
 const stages=[['file','Source CSVs'],['verify','Validation'],['quality','Normalization'],['lock','Pseudonymization'],
 ['clock',q.date_shift.applied?'Date shifting':'Dates unshifted'],['studio','Research engine'],['firewall','Privacy firewall']]
 main.innerHTML=`<section class="hero">${helix()}<div><h1>Research overview</h1>
 <p>Research with confidence. Privacy by design.</p>
 <a class="primary" href="#studio">Open Research Studio ${icon('arrow')}</a></div></section>
 <div class="metrics">${kpi('db','Source records',total(q,'source'))}${kpi('people','Patients',s.patients)}
 ${kpi('file','Retained records',total(q,'kept'))}${kpi('verify','Reconciliation',q.row_accounting_reconciles?'Balanced':'Review')}</div>
 <div class="split overview">
 ${card('Source distribution'+link('quality','Data quality'),distribution(q))}
 ${card('Official research question',`<p class="question">${esc(official.question)}</p>
 <div class="resultline"><div class="answer">${verified?num(r.count)+' <small>patients</small>':r.released?'Pending verification':'Withheld'}</div>
 ${status(verification(v),verified?'ok':'warn')}</div>${link('verify','View verification')}`)}
 </div>`+card('Processing pipeline'+`<small>Rules v${esc(q.rule_version)}</small>`,
 `<div class="flow">${stages.map(([key,label])=>`<div><i>${icon(key)}</i>${label}</div>`).join('')}</div>
 <div class="bottom">${status(q.leak_scan_passed?'Leak scan passed':'Scan failed',q.leak_scan_passed?'ok':'bad')}
 <span>Aggregate results only · Minimum cohort of 10</span>${link('firewall','Privacy policy')}</div>`)
}

export function quality(main,s,q){
 const rules=q.rows_affected_per_rule
 const groups=[
 ['Record handling',{'row.duplicate':'Duplicates removed','event.stop_before_start':'Early stop dates cleared','event.stop_invalid':'Invalid stops cleared','event.after_death':'After-death flags'}],
 ['Laboratory units',{'obs.unit_relabelled':'Equivalent labels','obs.unit_converted':'Declared-unit conversions','obs.unit_inferred':'Inferred corrections','obs.unsupported_unit':'Unsupported units'}],
 ['Text protection',{'obs.opaque_value_redacted':'Opaque values blanked','obs.rare_text_redacted':'Rare values blanked','obs.identifier_text_redacted':'Identifiers blanked'}]]
 const keys=['source','kept','removed','rejected']
 main.innerHTML=heading('Data quality',`Release as of ${esc(s.as_of)} · Normalization v${esc(q.rule_version)}`)+
 card('Source reconciliation '+status(q.row_accounting_reconciles?'Balanced':'Review',q.row_accounting_reconciles?'ok':'warn'),
 q.accounting?`<div class="scroll" tabindex="0"><table><thead><tr><th>File</th><th>Source</th><th>Retained</th><th>Removed</th><th>Rejected</th></tr></thead><tbody>
 ${Object.entries(q.accounting).map(([file,r])=>`<tr><td>${esc(file)}<meter aria-label="Fraction retained" value="${r.kept}" max="${r.source}"></meter></td>${keys.map(k=>'<td>'+num(r[k])+'</td>').join('')}</tr>`).join('')}
 <tr><th>Total</th>${keys.map(k=>'<th>'+num(total(q,k))+'</th>').join('')}</tr></tbody></table></div>`:'Exact row totals withheld for this release.')+
 '<h2>Rule events</h2><p>One record can trigger several rules. These counts overlap. Inferred units are provisional.</p><div class="split">'+
 groups.map(([name,items])=>card(name,Object.entries(items).map(([k,title])=>row(title,num(rules[k]))).join(''))).join('')+
 card('Identifier scan',status(q.leak_scan_passed?'Passed':'Failed',q.leak_scan_passed?'ok':'bad')+'<p>The publication scan checks for known identifiers. It cannot rule out linkage through event patterns.</p>')+'</div>'
}

export function firewall(main,q){
 main.innerHTML=heading('Privacy firewall','Every count is evaluated against shared release history.')+
 card('Query decision',`<div class="flow"><div><i>${icon('file')}</i>Validate criteria</div><div><i>${icon('people')}</i>Compute cohort</div><div><i>${icon('lock')}</i>Check SQLite ledger</div><div>${status('Release','ok')} or ${status('Refuse','warn')}</div></div>`)+
 '<div class="split">'+[
 ['Minimum cohort · 10','Only aggregate counts can leave the engine. Counts below ten, including zero, are withheld.'],
 ['Complement protection','The population and safely publishable official cohort are reserved. A small remainder also blocks release.'],
 ['One-sided differences','Both directions are compared with every released cohort. A difference of one through nine on either side blocks the answer.'],
 ['Persistent decisions','An atomic SQLite transaction checks and records the decision. Concurrent queries serialize and history survives restarts for the same release settings.'],
 ['Identity and time', 'Keyed pseudonyms replace patient IDs. '+(q.date_shift.applied?'Each patient’s dates move together, preserving intervals.':'Dates are unshifted in this dataset.')+' Pseudonymization does not guarantee anonymity.'],
 ['Limits','Multiple queries, outside knowledge and refusals can enable inference. This local service has no login. Keep it on loopback.']
 ].map(([t,p])=>card(t,'<p>'+p+'</p>')).join('')+'</div>'+link('lab','Explore Defense Lab')
}

const tests=[
 ['Privacy','Request a small cohort','Refuse count'],['Privacy','Subtract from population','Refuse complement'],
 ['Privacy','Compare near-identical groups','Refuse difference'],['Concurrency','Race conflicting requests','Release exactly one'],
 ['Persistence','Retry after restart','Retain refusal'],['Consistency','Reorder criteria','Repeat safe answer'],
 ['Storage','Corrupt the ledger','Withhold answer'],['Input','Inject SQL text','Reject query'],
 ['Input','Supply invalid operator','Reject query'],['Identity','Plant an identifier','Redact and pass scan'],
 ['Ingestion','Reference unknown patient','Reject event'],['Ingestion','Use impossible date','Reject event'],
 ['Laboratory','Supply unsupported unit','Reject result'],['Laboratory','Malformed numeric value','Reject result'],
 ['Ingestion','Repeat observation','Remove duplicate']]
export function lab(main,d){
 const live=d.state==='current',checks=live?d.checks:[]
 main.innerHTML=heading('Defense Lab','Recorded adversarial checks · Isolated synthetic data and temporary privacy ledger.')+
 `<section class="feature"><div><b>${live?'Synthetic checks passed':'Evidence '+esc(d.state)}</b>
 <div class="answer">${live?checks.filter(Boolean).length+' / '+checks.length:'Not available'}</div>
 ${live?time(d.executed)+' · '+num(d.seconds)+' s':'Run <code>python -m clinic demo</code> then refresh.'}</div>
 <div><b>Case study · Remove the timing rule</b><p>Allow HbA1c at any time instead of after first metformin use. This can isolate a small difference.</p>
 ${live?status(d.refused?'Variant refused':'Variant released',d.refused?'ok':'warn'):'No current evidence'}</div></section>
 <section><h2>Attack matrix</h2><div class="scroll" tabindex="0"><table class="matrix"><thead><tr><th>Category</th><th>Objective</th><th>Expected defense</th><th>Observed</th></tr></thead><tbody>
 ${tests.map(([cat,obj,expected],i)=>`<tr><td>${cat}</td><td>${obj}</td><td>${expected}</td><td>${!live?status(d.state==='missing'?'Not executed':'Unavailable'):checks[i]?status('Passed · matched','ok'):status('Failed · mismatch','bad')}</td></tr>`).join('')}</tbody></table></div>
 <p>Each check records a Boolean match, without response bodies. Evidence expires after 24 hours or a dataset change. These checks do not cover all inference attacks.</p></section>`
}

export function verify(main,v,q,official){
 const r=official?.result,ok=v.status==='verified'&&r?.receipt?.verification==='verified'
 main.innerHTML=heading('Verification center','Independent calculations for the official question only. Custom cohorts require separate evidence.')+
 `<section class="feature"><div><b>Official research question</b><p>${esc(official?.question||'Answers withheld after failed verification.')}</p></div>${status(verification(v),ok?'ok':v.status==='failed'?'bad':'warn')}</section>
 <div class="split">${[['DuckDB SQL','Normalized warehouse','sql_engine'],['Independent Python','Original CSV files','reference_engine']].map(([name,src,key])=>card(name,`<p>${src}</p><div class="answer">${ok?num(r.count)+' <small>patients</small>':'No verified count'}</div>`+row('Execution',v.seconds?num(v.seconds[key])+' s':'Unavailable'))).join('')}</div>`+
 card('Verification evidence',row('Exact membership',v.engines_agree?'Agreement':'Unconfirmed')+row('Date shifting',v.shift_invariant?'Membership unchanged':'Unconfirmed')+row('Checked',time(v.checked_at))+row('Receipt integrity','<span id="hash">Unavailable</span>')+
 `<p>Dataset fingerprint<code>${esc(q.dataset)}</code></p><p>Equal counts can represent different people. The verifier compares both membership differences before confirming agreement. A checksum detects edits but cannot authenticate the issuer.</p>`+link('studio','Open Research Studio'))
 if(r?.receipt)integrity(main.querySelector('#hash'),r)
}
