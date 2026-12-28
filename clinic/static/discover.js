import {icon,num,esc,status} from './ui.js'
import {stages,bindJourney} from './journey.js'
import {total,distribution} from './pages.js'
import {aura} from './timeline.js'

const logo='<img alt="" src="/static/logo.svg">'
const launch='<a class="primary" href="#studio">Launch Research Studio '+icon('arrow')+'</a>'
const counter=n=>typeof n==='number'?'<strong data-count="'+n+'">'+num(n)+'</strong>':'<strong>Withheld</strong>'
const lines=(paths)=>'<svg class="paths" aria-hidden="true" viewBox="0 0 400 200" preserveAspectRatio="none">'+
 paths.map(d=>'<path d="'+d+'"/><path class="trail" d="'+d+'"/>').join('')+'</svg>'

export function discover(main,s,q,official,verified){
 const steps=stages(s,q,official,verified)
 const state=steps[8][4]
 const sources=['Patients','Conditions','Medications','Observations']
 const nodes=steps.map(([glyph,name],i)=>`<button data-step="${i}" aria-pressed="${!i}" aria-controls="detail" style="--i:${i}">
  <i>${icon(glyph)}</i><span>${i===8?'':i+1+' · '}${name}</span></button>`)
 const metrics=[['Source records',total(q,'source')],['Patients',s.patients],['Retained records',total(q,'kept')]]
 main.innerHTML=`<div class="tourbar"><a href="#home">${logo}ClinVault</a>${launch}</div>
 <section class="scene challenge"><div class="spread">
 <div><small>01　 /　 Clinical data</small><h1>Data is everywhere. <em>Trust is not.</em></h1>
 <p>Four files describe the same people. Dates conflict, prescriptions repeat and lab units differ. Follow one record from source to release.</p>
 <span class="scrollhint">↓　Scroll to explore</span></div>
 <div class="constellation">${aura}${logo}
 ${sources.map((title,i)=>`<div class="sheet" style="--x:${i%2?1:-1};--y:${i<2?-1:1};--i:${i}"><div class="glass">
 ${icon(['people','file','studio','pulse'][i])}<b>${title}</b>${counter(q.accounting?.[title.toLowerCase()+'.csv']?.source)}<div class="barcode"></div></div></div>`).join('')}
 ${Array.from({length:8},(_,i)=>`<span style="--i:${i}">${icon('file')}</span>`).join('')}</div></div></section>
 <section class="scene pipeline"><div class="wrap"><small>02　 /　 Conceptual animation · No live processing</small>
 <h2>Inside the clinical pipeline</h2><p>Select a stage to inspect its role and the current evidence.</p>
 <div class="machine"><div><div class="circuit">${lines(['M50 50 H350 Q388 50 388 100 T350 150 H50'])}${nodes.slice(0,8).join('')}</div>
 <div class="spur">${nodes[8]}<span>Separate branch from the original CSVs<br>Official research cohort only</span></div></div>
 <div id="detail" class="glass" aria-live="polite">${steps.map(([,title,text,tech,fact],i)=>`<div ${i?'hidden':''}><small>${i===8?'Independent check':'Stage 0'+(i+1)}</small>
 <h3>${title}</h3><p>${text}</p><dl><dt>Technology</dt><dd>${tech}</dd><dt>Evidence</dt><dd>${fact}</dd></dl></div>`).join('')}</div>
 </div></div></section>
 <section class="scene privacy"><div class="spread"><div class="field" aria-hidden="true">${aura}
 <div class="guard">${icon('firewall')}${icon('db')}</div>
 <div class="token glass">${icon('people')}<b>#A7F</b></div><div class="days glass"><span>07　14　21</span><span>10　17　24</span></div>
 <div class="attempt"><i></i><b></b></div></div>
 <div><small>03　 /　 Privacy firewall</small><h2>What can safely leave?</h2>
 <p>Keyed pseudonyms preserve links without guaranteeing anonymity. When enabled, dates move together for each patient. The firewall checks every proposed release against earlier answers.</p>
 <div class="glass experiment"><label>Educational simulator · Hypothetical nested cohorts<input id="simulate" type="range" min="0" max="50" value="23"></label>
 <output id="decision" for="simulate"></output><p>Try 23, then 35. A group, its complement or a change of 1–9 people can reveal too much.</p></div></div></div></section>
 <section class="scene comparison"><div class="wrap"><small>04　 /　 Independent verification</small><h2>Same count. Same people?</h2>
 <p>Two cohorts can have equal totals and different members. For the official question, we compare exact membership across both implementations.</p>
 <div class="pathsbox">${lines(['M52 40 C52 145 170 44 200 112','M348 40 C348 145 230 44 200 112'])}
 <b>DuckDB SQL</b><b>Independent Python</b><div class="compare">${aura}<strong>${verified?'=':'?'}</strong></div></div>
 ${status(state,verified?'ok':'warn')}<p>${verified?'Membership also agrees after date shifting.':'Exact agreement has not been confirmed for the current release.'}</p></div></section>
 <section class="scene intelligence"><div class="wrap"><small>05　 /　 Research intelligence</small><h2>From source to evidence</h2>
 <div class="figures">${metrics.map(([label,n])=>`<div>${counter(n)}${label}</div>`).join('')}</div>
 <div class="proof"><div class="glass"><h3>Source distribution</h3>${distribution(q)}${status(q.row_accounting_reconciles?'Row accounting balanced':'Reconciliation needs review',q.row_accounting_reconciles?'ok':'warn')}</div>
 <div class="glass"><small>Official research question</small><h3>${verified?num(official.result.count)+' patients':'No verified release'}</h3><p>${esc(official.question||'Research evidence unavailable.')}</p>
 <hr><small>Defense Lab</small><p id="checks">Checking evidence…</p></div></div></div></section>
 <section class="scene invitation"><div class="wrap">${aura}${logo}<h2>Your next research question starts here.</h2>
 <div class="invite">${launch}<a href="#home">Return to Introduction</a></div></div></section>`
 bindJourney(main)
 return animate(main)
}

function animate(main){
 const motion=matchMedia('(prefers-reduced-motion: reduce)')
 const scenes=main.querySelectorAll('.scene'),first=scenes[0]
 const events=new AbortController(),options={signal:events.signal,passive:true}
 const active=new Set()
 let raf=0
 function tick(now){
  raf=0
  if(document.hidden||motion.matches)return
  if(first.classList.contains('live')){
   const rect=first.getBoundingClientRect()
   first.style.setProperty('--merge',Math.max(0,Math.min(1,-rect.top/rect.height*1.6)))
  }
  for(const el of active){
   if(!el.closest('.live'))continue
   const f=Math.max(0,Math.min(1,(now-Number(el.dataset.start))/1250))
   el.textContent=num(Math.round(Number(el.dataset.count)*(1-(1-f)**3)))
   if(f===1)active.delete(el)
   else schedule()
  }
 }
 function schedule(){if(!raf)raf=requestAnimationFrame(tick)}
 function update(section,visible){
  section.classList.toggle('live',visible&&!document.hidden)
  if(!visible)return
  section.classList.add('seen')
  for(const el of section.querySelectorAll('[data-count]')){
   if(motion.matches){el.textContent=num(Number(el.dataset.count));active.delete(el)}
   else if(!el.dataset.start){el.dataset.start=performance.now();active.add(el)}
  }
  schedule()
 }
 const observer='IntersectionObserver' in window?new IntersectionObserver(entries=>{
  for(const e of entries)update(e.target,e.isIntersecting)
 }):null
 function reset(){
  scenes.forEach(section=>{
   const box=section.getBoundingClientRect()
   update(section,box.top<innerHeight&&box.bottom>0||!observer)
  })
 }
 scenes.forEach(section=>observer?.observe(section))
 reset()
 document.addEventListener('visibilitychange',reset,options)
 motion.addEventListener('change',reset,options)
 window.addEventListener('scroll',schedule,options)
 first.addEventListener('pointermove',e=>{
  if(motion.matches||e.pointerType!=='mouse')return
  first.style.setProperty('--dx',(e.clientX/innerWidth-.5)*28+'px')
  first.style.setProperty('--dy',(e.clientY/innerHeight-.5)*24+'px')
 },options)
 return ()=>{observer?.disconnect();events.abort();cancelAnimationFrame(raf)}
}
