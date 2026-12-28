import {icon,num} from './ui.js'
import {chapters,cueAt,playback} from './playback.js'

let visited=false
export const aura='<div class="aura" aria-hidden="true"><i></i><i></i><i></i>'+
 Array.from({length:24},(_,i)=>'<b style="--a:'+i*137+'deg;--r:'+(32+i%5*7)+'%;--delay:-'+i*.43+'s"></b>').join('')+'</div>'

export function stage(){
 return `<section class="film" aria-label="ClinVault introduction">
  <div class="frame">
   <canvas class="ambient" aria-hidden="true" width="64" height="48"></canvas>
   <video muted playsinline preload="auto" poster="/static/poster.jpg" aria-hidden="true"></video>
   <div class="reveal">${aura}<img src="/static/logo.svg" alt=""><h1>ClinVault</h1>
    <p>From fragmented records to trusted intelligence.</p></div>
   <div class="slate"><button data-skip>Skip intro →</button></div>
   <div class="cue" aria-live="polite"></div>
   <div class="caption" aria-live="polite"></div>
  </div>
  <div class="transport">
   <button data-play aria-label="Play film" title="Play film"></button>
   <button data-replay aria-label="Replay film" title="Replay film"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4v7h7M4 11a8 8 0 1 1 2 7"/></svg></button>
   <time>0:00</time><input type="range" aria-label="Film time in seconds" min="0" max="30" step="0.1" value="0"><time>0:30</time>
   <span class="chapter"></span>
  </div>
  <div class="actions" hidden><a class="primary" href="#studio">Launch Research Studio ${icon('arrow')}</a>
   <a href="#discover" data-learn>Discover How It Works</a></div></section>`
}

export function timeline(main,official,verified,shifted){
 const el=main.querySelector('.film'),find=s=>el.querySelector(s)
 const frame=find('.frame'),video=find('video'),play=find('[data-play]'),slider=find('input')
 const ambient=find('.ambient').getContext('2d')
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const ready=verified&&official.result.released
 const evidence=ready?'Verified':official.verification.stale?'Stale evidence':official.verification.status==='failed'?'Verification failed':'Verification unavailable'
 const cue=find('.cue'),caption=find('.caption'),reveal=find('.reveal')
 const chapter=find('.chapter'),timer=find('time'),skip=find('[data-skip]'),replay=find('[data-replay]')
 let lastKey='',lastSecond=-1,lastButton='',lastProgress=-1
 const atEnd=visited||reduced.matches
 visited=true
 function paint(state,seconds,intent){
  const {time,chapter:i,caption:text,fade}=cueAt(seconds,ready)
  const failed=state==='failed',done=state==='completed'
  const label=intent?'Pause film':'Play film'
  if(lastButton!==label){
   lastButton=label
   play.title=label;play.setAttribute('aria-label',label)
   play.innerHTML='<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="'+(intent?'M6 5h3v14H6zM15 5h3v14h-3z':'M6 4v16l14-8z')+'"/></svg>'
  }
  const second=Math.floor(time)
  if(second!==lastSecond){
   timer.textContent='0:'+String(second).padStart(2,'0')
   lastSecond=second
  }
  const progress=Math.floor(time*10)
  if(progress!==lastProgress||state==='paused'){
   lastProgress=progress
   slider.value=progress/10
   // Extend the frame palette into the margins on unusually shaped screens.
   if(ambient&&video.readyState>=2&&!video.seeking&&!done&&!failed)
    ambient.drawImage(video,0,0,64,48)
  }
  if(fade||lastKey.includes('ClinVault')){
   reveal.style.opacity=fade
   reveal.style.transform='scale('+( .77+.23*fade)+')'
   video.style.opacity=1-fade
  }
  const key=[state,chapters[i],text,i===4?second:0].join('|')
  if(key===lastKey)return
  lastKey=key
  el.dataset.state=state
  el.classList.toggle('complete',done)
  skip.hidden=done||failed
 find('.actions').hidden=!done&&!failed
 reveal.setAttribute('aria-hidden',!done)
 el.classList.toggle('failed',failed)
  chapter.textContent=failed?'Unavailable':state==='loading'?'Loading film…':'0'+(i+1)+' / '+chapters[i]
  cue.className='cue scene'+i
  cue.replaceChildren()
  if(failed){
   video.hidden=true
   frame.classList.add('poster')
   play.disabled=replay.disabled=slider.disabled=true
   caption.textContent='Film unavailable. You can still explore the pipeline or launch Research Studio.'
   return
  }
  caption.textContent=text
  if(i===4)cue.textContent=time<17?'HMAC pseudonymization':time<18?(shifted?'Date shifting':'Dates unshifted'):'Stateful privacy firewall'
  if(i===5)cue.textContent=evidence
  if(i===6){
   if(ready)cue.innerHTML='<strong>'+num(official.result.count)+' patients</strong>Verified · Released<br>Research receipt available'
   else cue.textContent=official.result.released?evidence:'No released result'
  }
 }
 const player=playback(video,paint,atEnd)
 const portable=frame.clientWidth/frame.clientHeight<1.15
 frame.classList.toggle('portrait',portable)
 video.muted=true
 video.preload=atEnd?'metadata':'auto'
 video.src=portable?'/static/story-mobile.mp4':'/static/story.mp4'
 let idle
 function awake(){
  el.classList.remove('idle')
  clearTimeout(idle)
  idle=setTimeout(()=>el.classList.add('idle'),2400)
 }
 el.onpointermove=el.onkeydown=el.onpointerdown=awake
 awake()
 play.onclick=player.toggle
 skip.onclick=player.skip
 replay.onclick=player.replay
 slider.oninput=()=>player.seek(Number(slider.value))
 function visibility(){
  const rect=frame.getBoundingClientRect()
  const shown=!document.hidden&&rect.bottom>0&&rect.top<innerHeight&&rect.right>0&&rect.left<innerWidth
  el.classList.toggle('stopped',!shown)
  player.visibility(shown)
 }
 const motion=()=>{if(reduced.matches)player.skip()}
 reduced.addEventListener('change',motion)
 // Recheck actual bounds, including after a background tab resumes.
 const observer='IntersectionObserver' in window?new IntersectionObserver(visibility):null
 observer?.observe(frame)
 document.addEventListener('visibilitychange',visibility)
 window.addEventListener('pageshow',visibility)
 window.addEventListener('resize',visibility)
 visibility()
 return ()=>{
  clearTimeout(idle);observer?.disconnect()
  document.removeEventListener('visibilitychange',visibility)
  window.removeEventListener('pageshow',visibility)
  window.removeEventListener('resize',visibility)
  reduced.removeEventListener('change',motion)
  player.dispose()
  video.removeAttribute('src')
  video.load()
 }
}
