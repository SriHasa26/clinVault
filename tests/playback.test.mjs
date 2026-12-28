import {test} from 'node:test'
import assert from 'node:assert/strict'
import {cueAt,playback} from '../clinic/static/playback.js'

test('scene boundaries and evidence gates',()=>{
 const captions=['Every research question begins with data.','Fragmented. Inconsistent. Sensitive.',
  'Introducing ClinVault.','Validate.','Privacy by design.','Two engines. One verified cohort.',
  'Research with confidence. Privacy by design.','']
 captions.forEach((caption,i)=>{
  assert.equal(cueAt(i*4,true).caption,caption)
  if(i)assert.equal(cueAt(i*4-.001,true).chapter,i-1)
 })
 assert.equal(cueAt(13.4).caption,'Normalize.')
 assert.equal(cueAt(14.8).caption,'Unify.')
 assert.doesNotMatch(cueAt(22,false).caption,/verified/)
 assert.equal(cueAt(28).fade,0)
 assert.equal(cueAt(30).fade,1)
})

function fixture(end=false){
 const frames=new Map()
 let id=0
 globalThis.requestAnimationFrame=fn=>{frames.set(++id,fn);return id}
 globalThis.cancelAnimationFrame=n=>frames.delete(n)
 const media=Object.assign(new EventTarget(),{
  currentTime:0,paused:true,readyState:0,
  pause(){this.paused=true},
  async play(){this.paused=false;emit('playing')}
 })
 const emit=name=>media.dispatchEvent(new Event(name))
 const renders=[]
 const player=playback(media,(state,t)=>renders.push([state,t]),end)
 player.visibility(true)
 media.readyState=4
 emit('loadeddata')
 return {player,media,frames,emit,renders,check:(s,t)=>assert.deepEqual(renders.at(-1),[s,t])}
}

test('pause freezes the clock and resume uses native time',()=>{
 const {player,media,check,frames,renders}=fixture()
 assert.ok(renders.some(([s])=>s==='ready'))
 media.currentTime=5.15
 player.toggle()
 check('paused',5.15)
 assert.equal(frames.size,0)
 player.toggle()
 check('playing',5.15)
 player.dispose()
})

test('seeks retain play intent, including a delayed seek',()=>{
 const {player,media,emit,check}=fixture()
 media.seeking=true
 player.seek(18)
 check('seeking',18)
 media.seeking=false
 emit('seeked')
 check('playing',18)
 player.seek(3)
 check('playing',3)
 player.toggle()
 player.seek(7)
 check('paused',7)
 player.dispose()
})

test('completion, replay, skip and reduced motion',()=>{
 const {player,media,emit,check,frames}=fixture(true)
 check('completed',30)
 player.replay()
 check('playing',0)
 media.currentTime=30
 media.ended=true
 emit('ended')
 check('completed',30)
 assert.equal(frames.size,0)
 player.toggle()
 check('playing',0)
 player.skip()
 check('completed',30)
 player.dispose()
})

test('visibility and disposal never duplicate a loop',()=>{
 const {player,emit,frames,check}=fixture()
 emit('playing')
 assert.equal(frames.size,1)
 player.visibility(false)
 check('paused',0)
 player.visibility(true)
 assert.equal(frames.size,1)
 player.dispose()
 emit('playing')
 assert.equal(frames.size,0)
})

test('decoder failure stops rendering',()=>{
 const {emit,player,frames,check}=fixture()
 emit('error')
 player.replay()
 check('failed',0)
 assert.equal(frames.size,0)
 player.dispose()
})
