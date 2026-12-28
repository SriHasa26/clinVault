import * as T from './three.js'
export const V=(...args)=>new T.Vector3(...args)
export function add(parent,node,x=0,y=0,z=0){
 parent.add(node);node.position.set(x,y,z);return node
}
export const group=(p,...at)=>add(p,new T.Group(),...at)
export function mesh(p,shape,color,...at){
 const mat=color.isMaterial?color:new T.MeshLambertMaterial({color})
 return add(p,new T.Mesh(shape,mat),...at)
}
export const ball=(p,c,x,y,z,w,h=w,d=w)=>{const m=mesh(p,new T.SphereGeometry(1,20,14),c,x,y,z);m.scale.set(w,h,d);return m}
export const box=(p,c,x,y,z,w,h,d)=>mesh(p,new T.BoxGeometry(w,h,d),c,x,y,z)
export const cyl=(p,c,x,y,z,r,h,b=r)=>mesh(p,new T.CylinderGeometry(r,b,h,18),c,x,y,z)
export const ring=(p,c,r,w,...at)=>mesh(p,new T.TorusGeometry(r,w,8,64),c,...at)
export const line=(p,c,r,points)=>mesh(p,new T.TubeGeometry(new T.CatmullRomCurve3(points.map(a=>V(...a))),24,r,8),c)
export function span(m,a,b){
 m.position.lerpVectors(a,b,.5);m.scale.y=a.distanceTo(b)
 m.quaternion.setFromUnitVectors(V(0,1,0),b.clone().sub(a).normalize())
}
export function surface(w,h,paint){
 const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h
 paint(canvas.getContext('2d'))
 const texture=new T.CanvasTexture(canvas)
 texture.colorSpace=T.SRGBColorSpace
 return texture
}
export function plane(p,map,w,h,...at){
 return mesh(p,new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map,transparent:true,depthWrite:false}),...at)
}
export function halo(p,color,w,h,...at){
 return plane(p,surface(128,128,c=>{
  const fill=c.createRadialGradient(64,64,0,64,64,64)
  fill.addColorStop(0,color);fill.addColorStop(1,color+'00')
  c.fillStyle=fill;c.fillRect(0,0,128,128)
 }),w,h,...at)
}
export function ease(a,b,x){
 const t=T.MathUtils.clamp((x-a)/(b-a),0,1)
 return t*t*(3-2*t)
}
export function panel(p,title,sub,w=1.45,h=.83,tint='#7351b5'){
 const map=surface(560,320,c=>{
  c.beginPath();c.roundRect(5,5,550,310,30);c.fillStyle='#faf9ffef';c.fill()
  c.lineWidth=7;c.strokeStyle='#b59bea';c.stroke()
  c.fillStyle=tint;c.font='600 50px Segoe UI, sans-serif';c.fillText(title,36,83,485)
  c.font='500 39px Segoe UI, sans-serif';c.fillText(sub,36,150,480)
  for(let i=0;i<3;i++){c.fillStyle=i?'#d1c0f0':tint;c.fillRect(39,196+i*30,210-i*37,12)}
  for(let i=0;i<9;i++){const height=24+60*Math.abs(Math.sin(i*2.4))
   c.fillStyle=i%2?'#b596e1':tint;c.fillRect(291+i*25,272-height,16,height)}
 })
 return plane(p,map,w,h)
}

export function laboratory(scene){
 const white=0xfaf8ff,metal=0xa6a1bf,trim=0x857da0
 const light=new T.MeshBasicMaterial({color:0xfffeff})
 scene.background=new T.Color(0xebe6fa);scene.fog=new T.FogExp2(0xede9ff,.034)
 scene.add(new T.HemisphereLight(0xfff9ff,0xe5dfff,1.6))
 add(scene,new T.DirectionalLight(0xfff0dc,2.02),-4,7,4)
 add(scene,new T.DirectionalLight(0xb79aff,2.6),3,4,-4)
 box(scene,0xcac6e0,0,-.08,0,20,.15,20)
 for(let i=-6;i<=6;i++){
  box(scene,0xc1bed5,i*1.55,0,0,.012,.005,18)
  box(scene,0xc1bed5,0,0,i*1.55,18,.005,.012)
 }
 box(scene,white,0,6.1,0,20,.2,20)
 for(let i=-3;i<=3;i++){
  box(scene,metal,i*2.8,5.93,-1,1.5,.12,6)
  box(scene,light,i*2.8,5.84,-1,1.38,.06,5.85)
  box(scene,white,i*2.8,3,-5,2.76,6,.25)
  if(i===0)continue
  box(scene,metal,i*2.8,3.42,-4.82,2.51,3.87,.1)
  box(scene,light,i*2.8,3.42,-4.75,2.43,3.8,.08)
  for(let k=0;k<3;k++)box(scene,white,i*2.8-.65+k*.65,3.42,-4.68,.055,3.8,.1)
  box(scene,white,i*2.8,2.47,-4.6,2.49,.1,.1)
  for(let j=0;j<7;j++)box(scene,0xe4def7,i*2.8,4.9-j*.11,-4.59,2.5,.04,.15)
 }
 for(let side of [-1,1]){
  const wall=group(scene,side*5.1,0,-2.4);wall.rotation.y=-side*.83
  for(let i=-2;i<=2;i++){
   box(wall,white,i*1.18,3,0,1.16,6,.24)
   box(wall,0xd2cae8,i*1.18,3.75,.15,1.09,1.62,.2)
   box(wall,trim,i*1.18,3.18,.27,.38,.045,.04)
  }
  box(wall,light,0,2.83,.2,5.85,.07,.25)
  for(let j=0;j<6;j++){
   const x=side*(1.24+j*.97)
   box(scene,white,x,.75,-3.65,.95,1.5,1.4)
   for(let n=1;n<=3;n++)box(scene,metal,x,n*.46,-2.93,.52,.04,.05)
  }
  box(scene,trim,side*3.7,1.55,-3.65,6.1,.12,1.6)
  box(scene,white,side*3.7,1.65,-3.65,6.15,.11,1.65)
  for(let j=0;j<7;j++){
   const x=side*(2.65+j*.22),h=.37+(j%3)*.12
   cyl(scene,0xece4fc,x,1.7+h/2,-3.42,.088,h)
   cyl(scene,j%2?0xbda8ec:trim,x,1.73+h,-3.42,.09,.1)
   cyl(scene,white,x,1.88,-3.42,.09,.14)
  }
  box(scene,metal,side*1.72,2,-3.5,.13,.6,.1)
  box(scene,trim,side*1.72,2.59,-3.54,1.72,1.06,.15)
  panel(scene,side===1?'Lab analytics':'Clinical research','',1.67,1).position.set(side*1.72,2.59,-3.45)
  const desk=group(scene,side*3.14,0,1.06);desk.rotation.y=-side*.23
  box(desk,white,0,1.36,0,3.34,.18,1.45)
  box(desk,0xc6bbdf,0,.61,0,3,.99,1.24)
  box(desk,trim,0,1.19,0,2.98,.16,1.24)
  for(let j=0;j<6;j++){
   const x=side*(-.36+j*.14)
   cyl(desk,0xe5def7,x,1.7,0,.05,.46)
   cyl(desk,j%3?0x9975ce:0x60baa9,x,1.59,0,.051,.24)
   cyl(desk,white,x,1.95,0,.057,.06)
  }
  for(let y of [1.5,1.73])box(desk,trim,0,y,0,1,.05,.27)
  const bloom=halo(scene,'#fffaff',6,7,side*3.5,3.6,-2.83)
  bloom.material.opacity=.57
 }
 const screen=group(scene,1.89,2,1.05)
 box(screen,metal,0,-.32,0,.09,.56,.1)
 const tablet=group(screen)
 tablet.rotation.set(-.34,-.36,0)
 box(tablet,trim,0,0,0,1.13,.7,.07)
 panel(tablet,'Workspace','',1.09,.66).position.z=.04
 const glow=halo(scene,'#a276ef',4,2,0,.015,.7);glow.rotation.x=-Math.PI/2
 return glow
}
