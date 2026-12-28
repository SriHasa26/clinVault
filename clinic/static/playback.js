// The native media clock is the only source of elapsed time.
export const duration=30
export const chapters=['Arrival','Fragmentation','Discovery','Transformation','Protection','Comparison','Clarity','ClinVault']
export function cueAt(seconds,verified){
 const time=Math.max(0,Math.min(duration,seconds))
 const chapter=Math.min(7,Math.floor(time/4))
 const captions=['Every research question begins with data.','Fragmented. Inconsistent. Sensitive.',
  'Introducing ClinVault.',time<13.4?'Validate.':time<14.8?'Normalize.':'Unify.',
  'Privacy by design.',verified?'Two engines. One verified cohort.':'Two engines. Exact membership comparison.',
  'Research with confidence. Privacy by design.','']
 return {time,chapter,caption:captions[chapter],fade:Math.min(1,Math.max(0,(time-28)/1.55))}
}

export function playback(media,paint,atEnd=false){
 const events=new AbortController()
 let active=true,visible=false,wantsPlay=!atEnd,finished=atEnd,failed=false
 let state=atEnd?'completed':'loading',request=0,pending=false
 let generation=0
 const listen=(type,fn)=>media.addEventListener(type,fn,{signal:events.signal})
 function show(){
  if(active)paint(state,finished?duration:media.currentTime,wantsPlay)
 }
 function update(next){
  state=next
  show()
 }
 function stopFrames(){
  cancelAnimationFrame(request)
  request=0
 }
 function frame(){
  request=0
  if(!active||state!=='playing')return
  show()
  request=requestAnimationFrame(frame)
 }
 function pauseNative(){
  generation++
  pending=false
  stopFrames()
  media.pause()
 }
 function error(){
  if(!active||failed)return
  failed=true
  wantsPlay=false
  pauseNative()
  update('failed')
 }
 function sync(){
  if(!active||failed)return
  if(finished){pauseNative();update('completed');return}
  if(!visible||!wantsPlay){
   pauseNative()
   update(media.seeking?'seeking':'paused')
   return
  }
  if(media.seeking){stopFrames();update('seeking');return}
  if(media.readyState<2){update('loading');return}
  if(!media.paused||pending)return
  const id=++generation
  pending=true
  media.play().catch(e=>{
   if(!active||id!==generation)return
   pending=false
   if(e.name==='NotAllowedError'){wantsPlay=false;sync()}
   else if(e.name==='AbortError')sync()
   else error()
  })
 }
 function seek(value,play=wantsPlay){
  if(failed||!active)return
  pauseNative()
  const target=Math.min(duration,Math.max(0,value))
  finished=target===duration
  wantsPlay=play&&!finished
  if(finished){sync();return}
  media.currentTime=target
  update('seeking')
  sync()
 }
 listen('loadeddata',()=>{if(!finished&&!failed)update('ready');sync()})
 listen('canplay',sync)
 listen('playing',()=>{
  pending=false
  if(!wantsPlay||!visible||finished||media.seeking){sync();return}
  stopFrames()
  update('playing')
  request=requestAnimationFrame(frame)
 })
 listen('waiting',()=>{if(wantsPlay&&!failed){stopFrames();update('loading')}})
 listen('seeked',()=>{if(!media.seeking)sync()})
 listen('pause',()=>{
  if(!media.paused||finished||failed||media.seeking||pending||media.ended)return
  if(state==='playing'){wantsPlay=false;sync()}
 })
 listen('ended',()=>{if(media.ended)seek(duration,false)})
 listen('error',error)
 show()
 return {
  visibility(value){if(visible!==value){visible=value;sync()}},
  toggle(){if(finished)seek(0,true);else{wantsPlay=!wantsPlay;sync()}},
  replay(){seek(0,true)},
  skip(){seek(duration,false)},
  seek,
  dispose(){active=false;events.abort();pauseNative()}
 }
}
