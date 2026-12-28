/* Optional developer tool. Run from the project root with ClinVault serving locally. */
const {chromium}=require('playwright')
const fs=require('node:fs'),assert=require('node:assert/strict')
const url='http://127.0.0.1:8000/'
const {spawn}=require('child_process')
const {once}=require('events')
;(async()=>{
const b=await chromium.launch({channel:'msedge',headless:true,args:['--enable-unsafe-swiftshader']})
try{
for(const [w,h,name] of [[1280,720,'story'],[576,800,'story-mobile']]){
 const p=await b.newPage({viewport:{width:w,height:h}})
 p.on('console',m=>console.log(m.text().slice(0,130)))
 await p.route(url+'bake',r=>r.fulfill({contentType:'text/html',body:'<!doctype html><style>body{margin:0}</style><canvas style="width:100vw;height:100vh"></canvas>'}))
 await p.goto(url+'bake')
 await p.evaluate(async()=>{
 const canvas=document.querySelector('canvas')
 const gl=canvas.getContext('webgl2',{preserveDrawingBuffer:true,antialias:true})
 const {mount}=await import('/static/scene.js')
 const model=mount(canvas,gl)
 window.frame=t=>{model.render(t);return canvas.toDataURL('image/jpeg',.95).split(',')[1]}
 })
 await p.waitForLoadState('networkidle')
 const ff=spawn(process.env.FFMPEG||'ffmpeg',['-loglevel','error','-y','-f','image2pipe','-framerate','24','-vcodec','mjpeg','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','17','-threads','3','-pix_fmt','yuv420p','-g','12','-movflags','+faststart','clinic/static/'+name+'.mp4'],{stdio:['pipe','inherit','inherit'],windowsHide:true})
 const done=once(ff,'close')
 for(let i=0;i<720;i++){
 const img=Buffer.from(await p.evaluate(i=>window.frame(i/24),i),'base64')
 if(!i&&name==='story')fs.writeFileSync('clinic/static/poster.jpg',img)
 if(i%96===0)console.log(name,i)
 if(!ff.stdin.write(img))await once(ff.stdin,'drain')
 }
 ff.stdin.end()
 assert.equal((await done)[0],0)
 await p.close()
}
}finally{await b.close()}
})()
