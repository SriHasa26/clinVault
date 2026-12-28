import {icon,esc,num} from './ui.js'
let visited=false
const sections=['Arrival','Fragmentation','Discovery','Transformation','Protection','Comparison','Clarity','ClinVault']
const captions=['Every research question begins with data.','Fragmented. Inconsistent. Sensitive.',
 'Introducing ClinVault.','Validate','Privacy by design.','Two engines. One verified cohort.',
 'Research with confidence. Privacy by design.','From fragmented records to trusted intelligence.']
export function stage(){
 return `<section class="film" aria-label="ClinVault introduction">
  <div class="frame">
   <canvas aria-hidden="true"></canvas>
   <div class="reveal"><img src="/static/logo.svg" alt=""><h1>ClinVault</h1>
    <p>${captions[7]}</p></div>
   <div class="slate"><span>CLINVAULT　 /　 CONCEPT FILM</span><button data-skip>Skip intro →</button></div>
   <div class="cue" aria-live="polite"></div>
   <div class="caption" aria-live="polite"></div>
  </div>
  <div class="transport">
   <button data-play aria-label="Pause film" title="Pause film"></button>
   <button data-replay aria-label="Replay film" title="Replay film"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4v7h7M4 11a8 8 0 1 1 2 7"/></svg></button>
   <time>0:00</time><input type="range" aria-label="Film time in seconds" min="0" max="30" step="0.1" value="0"><time>0:30</time>
   <span class="chapter"></span>
  </div>
  <div class="actions"><a class="primary" href="#studio">Launch Research Studio ${icon('arrow')}</a>
   <button data-learn>Discover How It Works</button></div></section>`
}

export function timeline(main,official,verified,shifted){
 const el=main.querySelector('.film'),find=s=>el.querySelector(s),frame=find('.frame')
 const canvas=find('canvas'),play=find('[data-play]'),slider=find('input'),learn=find('[data-learn]')
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const ready=verified&&official.result.released
 const evidence=ready?'Verified':official.verification.stale?'Stale evidence':official.verification.status==='failed'?'Verification failed':'Verification unavailable'
 let time=visited||reduced.matches?30:0,playing=time===0,alive=true,visible=false,loaded=false
 let engine,raf,last,prev='',unavailable=false
 visited=true
 learn.onclick=()=>{
  const target=main.querySelector('#engine')
  target.focus({preventScroll:true})
  target.scrollIntoView({behavior:reduced.matches?'instant':'smooth'})
 }
 function control(){
  const title=playing?'Pause film':'Play film'
  play.title=title;play.setAttribute('aria-label',title)
  play.innerHTML='<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="'+(playing?'M6 5h3v14H6zM15 5h3v14h-3z':'M6 4v16l14-8z')+'"/></svg>'
 }
 function draw(){
  const i=Math.min(7,Math.floor(time/4)),ending=time>=28
  const fade=Math.min(1,Math.max(0,(time-28)/1.55))
  find('.reveal').style.opacity=fade
  find('.reveal').style.transform='scale('+( .77+.23*fade)+')'
  canvas.style.opacity=1-fade
  slider.value=time
  find('time').textContent='0:'+String(Math.floor(time)).padStart(2,'0')
  const key=i+'.'+Math.floor(time)+(i===3?Math.floor((time-12)/1.4):'')+(time===30?'end':'')
  if(prev!==key){
   prev=key
   const caption=i===3?(time<13.4?'Validate':time<14.8?'Normalize':'Unify'):
    i===5&&!ready?'Two engines. Exact membership comparison.':captions[i]
   find('.caption').textContent=ending?'':caption
   const cue=find('.cue')
   cue.className='cue scene'+i
   cue.replaceChildren()
   if(i===4){
    const labels=['HMAC pseudonymization',shifted?'Date shifting':'Dates unshifted','Stateful privacy firewall']
    cue.innerHTML='<div class="identity">'+(time<17?'Identity → Token':time<18&&shifted?'<div class="privacy-tokens"><span>Day A + Δ</span><span>Day B + Δ</span></div>':'Query → Shield')+'</div>'+labels[Math.min(2,Math.floor(time-16))]
   }
   if(i===5)cue.textContent=evidence
   if(i===6)cue.innerHTML=ready?`<strong>${num(official.result.count)} patients</strong>${esc(evidence)} · Released<br>Research receipt available`:
    esc(official.result.released?evidence:'No released result')
   find('.chapter').textContent=unavailable?'Illustrated introduction':('0'+(i+1)+' / '+sections[i])
   learn.textContent=ending?'Explore the Clinical Pipeline':'Discover How It Works'
   find('[data-skip]').hidden=time>=30
   el.classList.toggle('complete',time>=30)
  }
  if(engine&&time<30)engine.render(time)
 }
 function fail(){
  unavailable=true;engine?.dispose();engine=null
  el.classList.add('poster')
  prev='';draw()
 }
 function tick(now){
  raf=0
  if(!alive||!visible||document.hidden||!playing)return
  if(last!==undefined)time=Math.min(30,time+(now-last)/1000)
  last=now
  try{draw()}catch{fail()}
  if(time>=30){playing=false;control();return}
  raf=requestAnimationFrame(tick)
 }
 async function load(){
  loaded=true
  try{
   const gl=canvas.getContext('webgl2',{antialias:true,alpha:false})
   if(!gl)return fail()
   const {mount}=await import('./scene.js')
   if(!alive)return
   engine=mount(canvas,gl);draw()
  }catch{fail()}
  finally{if(alive){frame.classList.add('loaded');schedule()}}
 }
 function schedule(){
  cancelAnimationFrame(raf);last=undefined
  const shown=visible&&!document.hidden
  el.classList.toggle('stopped',!shown||!playing&&time<30)
  if(!shown||time>=30)return
  if(!loaded){load();return}
  if(playing&&(engine||unavailable))raf=requestAnimationFrame(tick)
 }
 function set(t,p){
  time=t;playing=p&&t<30;draw();control();schedule()
 }
 play.onclick=()=>set(time>=30?0:time,!playing)
 find('[data-skip]').onclick=()=>set(30,false)
 find('[data-replay]').onclick=()=>set(0,true)
 slider.oninput=()=>set(Number(slider.value),false)
 const motion=()=>{if(reduced.matches)set(30,false)}
 reduced.addEventListener('change',motion)
 const observer=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;schedule()})
 observer.observe(frame)
 const resize=new ResizeObserver(()=>{if(alive&&visible&&engine&&time<30)draw()})
 resize.observe(canvas)
 canvas.addEventListener('webglcontextlost',fail)
 document.addEventListener('visibilitychange',schedule)
 draw();control()
 return ()=>{
  alive=false;cancelAnimationFrame(raf);observer.disconnect();resize.disconnect()
  document.removeEventListener('visibilitychange',schedule)
  reduced.removeEventListener('change',motion)
  canvas.removeEventListener('webglcontextlost',fail)
  engine?.dispose()
  engine=null
 }
}
