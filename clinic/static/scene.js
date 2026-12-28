import * as T from './three.js'
import {group,add,ball,cyl,ring,line,plane,halo,panel,ease,laboratory} from './atelier.js'
import {researcher} from './researcher.js'

const tau=Math.PI*2
function story(scene){
 const logo=new T.TextureLoader().load('/static/logo.svg')
 logo.colorSpace=T.SRGBColorSpace
 const core=group(scene)
 const radiance=halo(core,'#9350ff',3.9,3.9,0,0,-.03)
 const light=add(core,new T.PointLight(0xb089ff,0,3),0,0,.04)
 const sphere=ball(core,new T.MeshBasicMaterial({color:0xf9ecff,transparent:true,opacity:.68,depthWrite:false}),0,0,0,.34)
 const emblem=plane(core,logo,.492,.533,0,0,.37);emblem.renderOrder=8;emblem.material.depthTest=false
 const orbits=Array.from({length:6},(_,i)=>{
  const mat=new T.MeshBasicMaterial({color:[0xffffff,0x9352ec,0xbd94ff][i%3],transparent:true,opacity:.83,depthWrite:false})
  const orbit=ring(core,mat,.41+i*.044,i%2?.009:.016,0,0,0)
  return orbit
 })
 const field=ball(core,new T.MeshBasicMaterial({color:0x9562e5,transparent:true,depthWrite:false,opacity:.13}),0,0,0,1)
 const outline=ring(core,0xa57cea,1,.013,0,0,0)
 const shield=group(core)
 const border=[[0,.86,0],[.79,.58,0],[.78,-.04,0],[.52,-.57,0],[0,-.94,0],[-.52,-.57,0],[-.78,-.04,0],[-.79,.58,0],[0,.86,0]]
 line(shield,new T.MeshBasicMaterial({color:0xfaf4ff}),.018,border)
 const ribbons=group(core)
 for(const s of [-1,1]){
  const path=Array.from({length:65},(_,i)=>{
   const a=i*.154,r=.16+.054*a
   return [s*r*Math.cos(a),.37*Math.sin(a),s*r*Math.sin(a)]
  })
  line(ribbons,new T.MeshBasicMaterial({color:s>0?0xfbdbff:0xffffff}),.012,path)
 }
 const pulse=ring(core,new T.MeshBasicMaterial({color:0xffffff,transparent:true}),1,.017,0,0,.01)
 const docs=['Patients','Conditions','Medications','Observations','Duplicate','Date conflict','Drug variants','Private ID','Unit conflict','Invalid date']
 const notes=['Identity fields','History','Prescriptions','Lab values','Repeated row','D/M   or   M/D','Brand / generic','Restricted','%   /   mmol/mol','Review']
 const panels=docs.map((title,i)=>panel(scene,title,notes[i],1.38,.79,i>3?'#a64b6b':'#674197'))
 const clean=['Tokenized','ISO dates','Generic drug','One unit','Audit log'].map((title,i)=>panel(scene,title,['Linked','YYYY-MM-DD','Ingredient','Converted','Excluded'][i],1.35,.76))
 const storage=group(scene)
 for(let j=-1;j<=1;j++){
  cyl(storage,j?0x996ddd:0xb496e4,0,j*.215,0,.395,.19)
  cyl(storage,0xfaf6ff,0,j*.215+.101,0,.399,.018)
 }
 const attack=panel(scene,'Unsafe query','Small difference',1.5,.85,'#ac4758')
 const blocked=panel(scene,'Blocked','No release',1.5,.85,'#975207')
 const paths=[panel(scene,'DuckDB SQL','Warehouse',1.65,.94),panel(scene,'Independent Python','Original CSVs',1.65,.94)]
 const node=panel(scene,'Compare','Exact membership',1.64,.93)
 const work=panel(scene,'Research','Aggregate only',1.45,.83)
 const count=440,positions=new Float32Array(count*3)
 const geo=new T.BufferGeometry()
 geo.setAttribute('position',new T.BufferAttribute(positions,3))
 const points=add(scene,new T.Points(geo,new T.PointsMaterial({size:.029,color:0x8751d6,transparent:true,depthWrite:false})))
 points.frustumCulled=false
 function show(m,x,y,z,scale,rotation=0){
  m.visible=scale>.005
  m.position.set(x,y,z);m.scale.setScalar(Math.max(.001,scale));m.rotation.z=rotation
 }
 return (t,compact)=>{
  const appear=ease(8,9.65,t),rise=ease(12,13.7,t),merge=ease(14.65,16,t)
  const protect=ease(16,17,t)-ease(19.65,20,t)
  const compare=ease(19.88,20.52,t)-ease(23.55,24,t)
  const clear=ease(24,25,t)-ease(27.6,28.4,t)
  const end=ease(27.8,29.6,t)
  const y=2.65+.12*rise+.04*Math.sin(t*2.8)-.53*merge
  const radius=appear*(1+.048*Math.sin(6*t)+rise*.32-merge*.33)*(1-ease(19.6,20,t))
  core.position.set(0,y,1.29)
  core.visible=radius>.001
  show(shield,0,0,.47,protect)
  ribbons.rotation.set(t*.51,t*.77,t*.45)
  ribbons.scale.setScalar(radius*(1-merge))
  radiance.scale.setScalar(radius*.81)
  radiance.material.opacity=.61+.14*Math.sin(5*t)
  light.intensity=radius*.98
  sphere.scale.setScalar(.34*radius)
  emblem.scale.setScalar(radius*ease(10,11,t)*(1-.42*merge))
  emblem.position.y=.53*merge
  for(const [i,o] of orbits.entries()){
   o.rotation.set(.25+i*.51+t*.6,Math.sin(t*.96+i),t*.7+i)
   o.scale.setScalar(radius*ease(8.23+i*.17,9.3+i*.18,t))
  }
  field.scale.setScalar(protect*.93);outline.scale.setScalar(.94*protect)
  const wave=t>=18.85?Math.min(1,(t-18.85)*1.45):(t*1.24)%1
  pulse.scale.setScalar(radius*( .4+wave*(t>=18.85?1.19:.61)));pulse.material.opacity=1-wave
  storage.rotation.y=t*.71
  show(storage,0,y-.08,1.67,.81*merge*(1-ease(19.6,20,t)))
  for(const [i,m] of panels.entries()){
   const s=i%2?1:-1,level=Math.floor(i/2)
   const theta=i*tau/10+t*1.25,orbit=ease(11.85,13.6,t)
   const distance=(level<2?1.57:1.24+.32*Math.sin(i*4))*(compact?.83:1)
   const fade=ease(4+i*.256,4.52+i*.256,t)*(1-ease(7.9,8.98,t)+ease(11.94,12.78,t))
   const shrink=ease(13+(i%5)*.17,14.7+(i%5)*.18,t)
   const divert=i===9?ease(12.6,14,t):0
   const cx=s*distance*(1-orbit)+Math.cos(theta)*1.77*orbit
   const cy=(level<2?3.31-level*1.03:1.64+(level-2)*.72)+.11*Math.sin(t*3+i)
   show(m,cx*(1-shrink)*(1-divert)-1.55*divert,(cy*(1-orbit)+(2.59+.98*Math.sin(theta))*orbit)*(1-divert)+1.62*divert,1.05+i*.085,
    fade*(1-shrink)*(compact?.69:1)*(1-.38*orbit),(.12+.21*level)*Math.sin(t*1.9+i)*(1-orbit))
  }
  for(const [i,m] of clean.entries()){
   const audit=i===4,k=audit?ease(15,15.9,t):merge
   const s=i%2?1:-1
   show(m,(audit?-1.55:s*1.45)*(1-k+.68*k*audit),audit?1.62:3.1-Math.floor(i/2)*1.06,1.7,
    ease(13.18+i*.21,14.2+i*.16,t)*(1-k)*(compact?.62:.84))
  }
  const bounce=ease(18,18.89,t)-ease(18.96,19.87,t)
  const x=(compact?1.96:3.55)*(1-bounce)+(compact?.87:1.49)*bounce
  show(attack,x,2.29,1.7,(compact?.6:1)*(ease(18,18.31,t)-ease(18.82,18.99,t)))
  show(blocked,x,2.29,1.7,(compact?.6:1)*(ease(18.82,18.99,t)-ease(19.76,20,t)))
  paths.forEach((m,i)=>show(m,(i?1:-1)*(compact?1.03:1.57),2.98,1.56,compare*(compact?.65:1)))
  show(node,0,2.08,1.82,ease(21.08,21.91,t)*compare)
  show(work,compact?-.94:-1.21,2.41,1.28,clear*(compact?.65:.88))
  if(t>=27.8){
   core.visible=true
   core.position.y=2.68
   emblem.scale.setScalar(end*1.57)
   emblem.position.y=0
   radiance.scale.setScalar(end)
  }
  const n=compact?150:count
  geo.setDrawRange(0,n)
  points.visible=t>=8&&t<24
  points.material.opacity=.9*(1-end)
  for(let i=0;i<n&&points.visible;i++){
   const phase=i*2.39996+t*(1+i%5*.15),u=(t*.69+i/n)%1
   const form=ease(9.3,10.65,t)-ease(11.25,12.6,t)
   const dist=(.21+.51*u+2.1*(1-ease(8,10,t)))*(1+.38*protect)
   const s=i%2?1:-1
   positions[i*3]=compare?s*(1-u)*(compact?1:1.5):dist*Math.cos(phase)
   positions[i*3+1]=compare?2.94-u*.99+.057*Math.sin(phase):y+dist*Math.sin(phase)
   positions[i*3+2]=1.56+.14*Math.sin(phase*7)
   if(form>0){
    const j=i%8,a=i/n
    positions[i*3]=positions[i*3]*(1-form)+form*.305*(border[j][0]*(1-a)+a*border[j+1][0])
    positions[i*3+1]=positions[i*3+1]*(1-form)+form*(y+.305*(border[j][1]*(1-a)+a*border[j+1][1]))
   }
  }
  geo.attributes.position.needsUpdate=true
 }
}

export function mount(canvas,gl){
 const renderer=new T.WebGLRenderer({canvas,context:gl,antialias:true})
 const camera=new T.PerspectiveCamera(36,1,.05,40),scene=new T.Scene()
 const glow=laboratory(scene),pose=researcher(scene),animate=story(scene)
 const scanBars=[-1,1].map(s=>add(scene,new T.Mesh(new T.BoxGeometry(1.43,.018,.01),new T.MeshBasicMaterial({color:0xad93dc})),1.72*s,2.45,-3.4))
 const rim=add(scene,new T.PointLight(0xc3adff,1,6),0,4,-1)
 const tokens=['Identity','Pseudonym','Day A','Day B'].map((v,i)=>panel(scene,v,['Sensitive','Linked token','+ offset','+ offset'][i],1.13,.61))
 let w=0,h=0
 function render(t){
  if(w!==canvas.clientWidth||h!==canvas.clientHeight){
   w=canvas.clientWidth;h=canvas.clientHeight
   renderer.setPixelRatio(Math.min(devicePixelRatio,1.45,Math.sqrt(1380000/(w*h))))
   renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix()
  }
  const compact=w/h<1.18
  const enter=ease(0,4,t),close=ease(7.79,11,t)-ease(11.8,13.86,t)
  const calm=ease(23.5,25.7,t),end=ease(27.8,29.78,t)
  const target=2.03+.49*enter+.17*close+.25*calm
  const x=-1.4*(1-enter)+Math.sin(.53*t)*.23-.46*calm
  const center=-1.42*(1-enter)+.29*calm
  const depth=8.33-2.19*enter-1.53*close-.93*calm-1.7*end
  camera.position.set(x,3.04+.29*Math.cos(t*.45),depth+Math.max(0,1.42/camera.aspect-1)*(3.33-2*close))
  camera.lookAt(center,target,0)
  glow.material.opacity=.16+.31*(ease(8,10,t)-ease(18,20,t))
  scanBars.forEach((m,i)=>m.position.y=2.56+.39*Math.sin(2.45*t+i))
  rim.intensity=2+1.5*Math.sin(t*1.6)
  rim.position.x=3*Math.sin(t*.72)
  tokens.forEach((m,i)=>{
   const scale=i===0?ease(15.93,16.15,t)-ease(16.35,16.58,t):i===1?ease(16.36,16.58,t)-ease(16.95,17.2,t):ease(16.9,17.16,t)-ease(17.95,18.19,t)
   m.visible=scale>.001
   m.scale.setScalar(scale*(compact?.61:1))
   m.position.set((compact?-.95:-1.62)+.28*ease(17.2,17.83,t),i===3?1.91:2.64,1.61)
  })
  pose(t);animate(t,compact)
  renderer.render(scene,camera)
 }
 function dispose(){
  scene.traverse(m=>{
   m.geometry?.dispose();m.material?.map?.dispose();m.material?.dispose()
  })
  renderer.dispose()
 }
 return {render,dispose}
}
