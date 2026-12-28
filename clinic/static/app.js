import {api,icon,status,esc} from './ui.js'
import {confirmed,overview,quality,firewall,lab,verify} from './pages.js'
import {stage,timeline} from './timeline.js'
import {discover} from './discover.js'
import {copilot} from './copilot.js'
import {studio} from './studio.js'

const pages={overview:['Overview',overview],studio:['Research Studio',studio],quality:['Data Quality',quality],copilot:['AI Research Copilot',copilot],
 firewall:['Privacy Firewall',firewall],lab:['Defense Lab',lab],verify:['Verification',verify]}
const $=id=>document.getElementById(id)
const mobile=matchMedia('(max-width: 820px)')
const main=$('main')
const nav=document.querySelector('nav')
nav.innerHTML=Object.entries(pages).map(([key,[title]],i)=>
 (i===0?'<small>Research</small>':i===3?'<small>AI Intelligence</small>':i===4?'<small>Trust & safety</small>':'')+
 `<a href="#${key}" aria-label="${title}" title="${title}">${icon(key)}<span>${title}</span></a>`).join('')
$('toggle').innerHTML=icon('menu')
$('refresh').innerHTML=icon('refresh')
function menu(open){
 document.body.classList.toggle('closed',!open)
 $('toggle').setAttribute('aria-expanded',open)
 $('sidebar').inert=mobile.matches&&!open
}
menu(!mobile.matches)
mobile.onchange=()=>menu(!mobile.matches)
$('toggle').onclick=()=>{
 menu(document.body.classList.contains('closed'))
 if(mobile.matches&&!$('sidebar').inert) nav.querySelector('[aria-current]').focus()
}
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&mobile.matches&&!document.body.classList.contains('presentation')){menu(false);$('toggle').focus()}
})
main.onclick=()=>{if(mobile.matches)menu(false)}
document.querySelector('.skip').onclick=e=>{e.preventDefault();main.focus()}
nav.onclick=()=>{if(mobile.matches)menu(false)}
let sequence=0,dispose
async function render(){
 dispose?.();dispose=null
 const id=++sequence
 if(mobile.matches)menu(false)
 const route=location.hash.slice(1)
 const name=Object.hasOwn(pages,route)?route:route==='discover'?'discover':'home'
 const presentation=!Object.hasOwn(pages,name)
 document.body.classList.toggle('presentation',presentation)
 if(presentation){
  document.title=name==='home'?'ClinVault':'Discover · ClinVault'
  window.scrollTo(0,0)
  main.focus({preventScroll:true})
  main.innerHTML=name==='home'?stage():'<p role="status">Loading evidence…</p>'
  const [summary,q,official]=await Promise.all(['summary','quality','research-question?receipt=true'].map(async path=>{
   try{return await api(path)}catch(e){
    if(path.startsWith('research-question'))return {result:{released:false},verification:{status:e.message.startsWith('Verification failed')?'failed':'not_run'}}
    return null
   }
  }))
  if(id!==sequence)return
  const verified=!!q&&confirmed(q,official)
  if(name==='home')dispose=timeline(main,official,verified,q?.date_shift.applied)
  else if(summary&&q)dispose=discover(main,summary,q,official,verified)
  else main.innerHTML='<section role="alert">Evidence unavailable. <a href="#home">Return to Introduction</a></section>'
  return
 }
 const [label,view]=pages[name]
 document.title=label+' · ClinVault'
 $('title').textContent=label
 for(const a of nav.querySelectorAll('a')){
  a.removeAttribute('aria-current')
  if(a.hash==='#'+name)a.setAttribute('aria-current','page')
 }
 window.scrollTo(0,0)
 main.focus({preventScroll:true})
 main.innerHTML='<p role="status">Loading evidence…</p>'
 $('ready').textContent='Checking…'
 let connected=false
 try{
  await api('health')
  connected=true
  const ready=await api('ready')
  if(id!==sequence)return
  $('ready').innerHTML=status(ready.ready?'Dataset ready':'Unavailable',ready.ready?'ok':'warn')
  const routes={overview:['summary','quality','research-question?receipt=true'],studio:['summary','research-question?receipt=true'],
   quality:['summary','quality'],copilot:['summary','copilot/official'],lab:['defenses'],firewall:['quality'],verify:['verification','quality']}[name]
  const data=await Promise.all(routes.map(path=>api(path)))
  if(name==='verify'&&data[0].status!=='failed') data.push(await api('research-question?receipt=true'))
  if(id!==sequence)return
  dispose=view(main,...data)
 }catch(e){
  if(id!==sequence)return
  if(!$('ready').children.length)$('ready').textContent='Unavailable'
  main.innerHTML=`<section role="alert"><h1>${connected?'Evidence unavailable':'Local API offline'}</h1>
   <p>${connected?esc(e.message):'Start the local server with python -m clinic serve.'}</p>
   <p>Check the published dataset and verification status, then refresh.</p><button class="primary">Retry</button></section>`
  main.querySelector('button').onclick=render
 }finally{
  if(id===sequence)$('connection').innerHTML=status(connected?'Local API connected':'Local API offline',connected?'ok':'bad')
 }
}
$('refresh').onclick=render
history.scrollRestoration='manual'
window.onhashchange=()=>{
 if(document.startViewTransition&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
  document.startViewTransition(render)
 else render()
}
render()
