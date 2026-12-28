import * as T from './three.js'
import {V,group,mesh,ball,box,cyl,ring,line,span,halo,ease} from './atelier.js'

export function researcher(scene){
 const skin=0xb56d51, hair=0x321e2b, coat=0xfbfaff, cloth=0x786099, ink=0x39233a
 const root=group(scene),body=group(root),head=group(body,0,3.44,.04)
 const shadow=halo(root,'#43325f',2.25,1.1,0,.02,0)
 shadow.rotation.x=-Math.PI/2;shadow.material.opacity=.45
 // Tailored silhouette from hem to neck
 const profile=[[.51,1.19],[.53,1.24],[.45,1.7],[.367,2.03],[.36,2.19],[.43,2.54],[.45,2.76],[.42,2.86],[.24,2.96],[.14,2.99]]
 const jacket=mesh(body,new T.LatheGeometry(profile.map(a=>new T.Vector2(...a)),36),coat)
 jacket.scale.z=.72
 cyl(body,skin,0,3.03,.03,.154,.47,.172)
 const bib=ball(body,cloth,0,2.67,.248,.212,.292,.099)
 bib.rotation.x=-.17
 for(let s of [-1,1]){
  const points=[[.19,2.98,.18],[.34,2.8,.255],[.245,2.75,.3],[.33,2.68,.27],[.025,2.2,.29]]
  const shape=new T.BufferGeometry().setFromPoints(points.map(([x,y,z])=>V(s*x,y,z)))
  shape.setIndex([0,1,2,2,3,4,0,2,4]);shape.computeVertexNormals()
  mesh(body,shape,new T.MeshStandardMaterial({color:0xe3deef,side:T.DoubleSide}))
  line(body,0xd6cde2,.01,[[s*.2,2.98,.18],[s*.15,2.72,.321],[s*.02,2.2,.3]])

 }
 for(let j=0;j<4;j++)ball(body,0xc5b9d8,.018,2.13-j*.24,.266+j*j*.009,.031,.031,.014)
 const badge=group(body,.263,2.41,.264)
 badge.rotation.set(.04,.42,-.06)
 box(badge,0x9e90bd,0,0,0,.215,.265,.018)
 box(badge,coat,0,-.02,.012,.2,.21,.012)
 box(badge,cloth,0,.117,.02,.046,.092,.023)
 for(let w of [.085,.025])box(badge,cloth,0,.025,.024,w,.11-w,.01)
 for(let w of [0,1])box(badge,0xbcaadc,0,-.06-w*.032,.025,.133,.013,.009)
 // Head, layered hair, ears and fine wire glasses
 ball(head,skin,0,.015,0,.37,.44,.36)
 ball(head,skin,0,-.125,.061,.328,.309,.317)
 ball(head,hair,0,.115,-.082,.415,.453,.387)
 ball(head,hair,.012,.464,-.269,.229,.236,.244)
 ring(head,cloth,.198,.025,.012,.397,-.269).rotation.x=1.16
 for(let s of [-1,1]){
  ball(head,skin,.358*s,-.065,0,.074,.111,.063)
  ball(head,0xffdfad,.381*s,-.15,.053,.03)
  const fringe=ball(head,hair,s*.196,.305,.171,.236,.15,.189)
  fringe.rotation.z=s*-.65
  for(let j=0;j<4;j++)line(head,0x51313a,.006,[[s*.021,.454-j*.014,.221],[s*.208,.41-j*.024,.301],[s*.35,.237-j*.026,.279],[s*.367,.07,.125]])
  line(head,hair,.03,[[s*.31,.2,.23],[s*.351,.074,.153],[s*.345,-.109,.15]])
  line(head,ink,.012,[[s*.295,-.012,.359],[s*.37,.005,.2],[s*.383,.012,.015]])
 }
 ball(head,skin,0,-.116,.359,.046,.046,.046)
 line(head,ink,.012,[[-.036,-.032,.407],[0,-.017,.413],[.036,-.032,.407]])
 const eyes=[-1,1].map(s=>{
  const eye=group(head,s*.15,-.043,.343)
  eye.rotation.y=s*.27
  const blink=group(eye)
  ball(head,0xa65243,s*.145,-.167,.31,.045,.014,.009)
  ball(blink,0xfffaf1,0,0,0,.076,.046,.026)
  const pupil=group(blink)
  ball(pupil,0x523038,0,0,.023,.036,.041,.014)
  ball(pupil,0x281927,0,0,.035,.024,.03,.008)
  ball(pupil,0xffffff,-.01,.013,.044,.009)
  line(blink,hair,.008,[[-.078,0,.013],[-.031,.043,.02],[.033,.043,.02],[.078,.008,.013]])
  ring(eye,ink,.133,.012,0,0,.055).scale.y=.83
  const brow=line(eye,hair,.012,[[-.082,0,0],[.008,.026,.011],[.09,0,-.01]])
  brow.position.set(0,.128,-.018)
  return {s,blink,pupil,brow}
 })
 const mouth=group(head,0,-.222,.358)
 line(mouth,0x72343f,.012,[[-.082,.018,-.012],[0,0,.004],[.082,.018,-.012]])
 const limbs=[-1,1].map(s=>{
  const thigh=cyl(root,0x615379,0,0,0,.14,1,.173)
  const calf=cyl(root,0x514765,0,0,0,.11,1,.14)
  const kneecap=ball(root,0x615379,0,0,0,.143)
  const shoe=ball(root,0x463a5b,0,0,0,.155,.12,.271)
  const cap=ball(body,coat,s*.43,2.74,0,.17,.175,.174)
  const upper=cyl(body,coat,0,0,0,.135,1,.169)
  const lower=cyl(body,coat,0,0,0,.102,1,.14)
  const elbow=ball(body,coat,0,0,0,.141)
  const wrist=group(body)
  ball(wrist,skin,0,0,0,.073,.092,.054)
  ball(wrist,skin,0,.102,0,.097,.165,.063)
  for(let j=0;j<4;j++){
   const finger=group(wrist,(j-1.5)*.044,.205,0)
   finger.rotation.z=-(j-1.5)*.073
   ball(finger,skin,0,.055,0,.024,.094-Math.abs(j-1)*.013,.025)
   ball(finger,skin,0,.139,-.015,.022,.056-Math.abs(j-1)*.012,.021).rotation.x=-.33
  }
  ball(wrist,skin,-s*.107,.132,.023,.04,.096,.038).rotation.z=s*.54
  return {s,thigh,calf,kneecap,shoe,cap,upper,lower,elbow,wrist}
 })
 return t=>{
  const step=ease(0,3.1,t),walk=1-ease(2.3,3.1,t),phase=t*7
  const worry=ease(4,6,t)-ease(8,10,t),lift=ease(7.8,10,t)-ease(13,16,t)
  const reach=ease(2.2,3.6,t)-ease(4.5,5.6,t),smile=ease(21,25,t)
  root.position.set(-5.15*(1-step),0,-1.12*(1-step)-.35*worry)
  root.rotation.y=walk*.91+reach*.48
  body.position.y=.04*Math.abs(Math.cos(phase))*walk+.008*Math.sin(3*t)
  const scan=ease(12,13,t)-ease(23,24,t)
  const tap=ease(24,25.6,t)-ease(26.2,27.7,t)
  body.rotation.y=.092*walk*Math.sin(phase)+.14*worry*Math.sin(2.7*t)-.17*tap
  body.rotation.z=.022*walk*Math.cos(phase)+.05*worry*Math.sin(2.4*t)
  head.rotation.set(.14+reach*.26+lift*.19-.11*smile+.13*smile*Math.sin(4*t),reach*.32+Math.sin(t*3)*worry*.59+.05*Math.sin(t*1.8)+smile*.25+.37*scan*Math.sin(2*t)-.68*tap,.08*worry*Math.cos(2*t)-.06*smile)
  mouth.scale.y=1-2*worry+.55*smile
  for(const {s,blink,pupil,brow} of eyes){
   blink.scale.y=1-.96*Math.pow(Math.max(0,Math.cos(t*2.55)),160)
   pupil.position.x=.02*Math.sin(t*3)*worry+.012*scan*Math.sin(2*t)+.009*smile
   pupil.position.y=-.012*lift
   brow.rotation.z=-s*worry*.34
   brow.position.y=.125+.037*worry
  }
  for(const {s,thigh,calf,kneecap,shoe,cap,upper,lower,elbow,wrist} of limbs){
   const stride=s*Math.sin(phase)*walk
   const foot=V(s*.208,.14+.173*Math.max(0,s*Math.cos(phase))*walk,.414*stride)
   const knee=V(s*.21,.83,.24*stride+foot.y*.86)
   kneecap.position.copy(knee);shoe.position.copy(foot);shoe.position.z+=.08
   span(thigh,knee,V(s*.21,1.59,0));span(calf,foot,knee)
   const touch=s>0?reach:0
   const hand=V(s*.61,1.54,-.39*stride+.08)
   hand.lerp(V(.89,2.04,.97),touch).lerp(V(s*.99,2.55,.51),worry)
    .lerp(V(s*(.55+.052*Math.sin(t*3)),2.38+.035*Math.cos(t*3),.99),lift)
    .lerp(V(s*.38,2.04,.7),smile)
   if(s<0)hand.lerp(V(-.86,2.31,1.03+.08*Math.sin(10*t)),tap)
   const shoulder=V(s*.43,2.74+.085*worry+.04*lift+s*.04*walk*Math.cos(phase),0),delta=hand.clone().sub(shoulder)
   cap.position.copy(shoulder)
   const bend=V(s*.22,-1,-.19).projectOnPlane(delta.clone().normalize()).normalize()
   const joint=shoulder.clone().lerp(hand,.51).addScaledVector(bend,Math.sqrt(Math.max(.004,.67**2-delta.lengthSq()/4)))
   elbow.position.copy(joint);span(upper,joint,shoulder);span(lower,hand,joint)
   wrist.position.copy(hand)
   wrist.rotation.set(2.93-2.7*lift-2.44*worry-1.63*touch-1.65*smile,-s*(1.31*lift+.35*worry),s*(.36*lift+.41*smile))
  }
 }
}
