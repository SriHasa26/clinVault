const paths = {
 overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 studio:'M9 3h6M10 3v6L4 19q-1 2 2 2h12q3 0 2-2L14 9V3M7 14h10',
 quality:'M3 20h18M6 16v-5m6 5V6m6 10V3',
 firewall:'M12 2l9 4v6q0 6-9 10-9-4-9-10V6zM8 12l3 3 5-6',
 lab:'M12 2v4m0 12v4M2 12h4m12 0h4M12 4a8 8 0 1 0 .01 0M12 10a2 2 0 1 0 .01 0',
 verify:'M12 2l3 2 4 1 1 4 2 3-2 3-1 4-4 1-3 2-3-2-4-1-1-4-2-3 2-3 1-4 4-1zM8 12l3 3 5-6',
 menu:'M2 4h20v16H2zM9 4v16', refresh:'M20 5v6h-6M4 19v-6h6M20 10a8 8 0 0 0-15-3M4 14a8 8 0 0 0 15 3',
 db:'M3 6a9 3 0 1 0 18 0 9 3 0 1 0-18 0v12a9 3 0 0 0 18 0V6M3 12a9 3 0 0 0 18 0',
 people:'M9 4a4 4 0 1 0 .01 0M2 21v-2q0-4 7-4t7 4v2M16 4q6 4 0 8m2 3q4 1 4 6',
 file:'M5 2h9l5 5v15H5zM14 2v6h5M9 13h6m-6 4h6',
 arrow:'M4 12h16m-6-6 6 6-6 6', check:'M4 12l5 5L20 6',
 clock:'M12 2a10 10 0 1 0 .01 0M12 7v5l4 2',
 lock:'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m-4 4v3',
 pulse:'M2 12h5l3-9 4 18 3-9h5'
}
export const icon=k=>`<svg aria-hidden="true" viewBox="0 0 24 24" class="icon"><path d="${paths[k]}"/></svg>`
export const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
export const num=x=>typeof x==='number'?x.toLocaleString('en-US'):esc(x??'Withheld')
export const status=(text,cls='')=>`<span class="status ${cls}">${esc(text)}</span>`
export const heading=(title,sub)=>`<h1>${title}</h1><p class="sub">${sub}</p>`
export const row=(key,value)=>`<div class="row"><span>${key}</span><strong>${value}</strong></div>`
export const card=(title,body,cls='')=>`<section class="${cls}"><h2>${title}</h2>${body}</section>`
export const time=x=>x?new Date(x).toLocaleString():'Unavailable'
export async function api(path,query){
 const response=await fetch('/'+path,{cache:'no-store',signal:AbortSignal.timeout(20000),...(query?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(query)}:{})})
 if(!response.ok) throw new Error(({422:'Invalid criteria. Check the codes, units and age range.',409:'Verification failed. Answers are withheld.',503:'Dataset or privacy history unavailable.'})[response.status]||'Unable to retrieve evidence.')
 return response.json()
}

// Two interlaced, tapered ribbons of sample points, entirely local artwork.
export function helix(){
 let marks=''
 for(let i=0;i<120;i++){
  const x=i*4.6, t=i*.095, y=175-i*1.45, a=Math.cos(t)*55
  if(i%3===0) marks+=`<path d="M${x} ${y+a}l16 ${-2*a}" stroke="#9671d0" opacity=".48"/>`
  for(const s of [-1,1])for(let j=-4;j<=4;j++){
   const z=t+j*.065
   marks+=`<circle cx="${x+(s===1?0:16)+j*1.4}" cy="${y+s*Math.cos(z)*55+j*1.7}" r="${1.65+s*Math.sin(z)*.7}" opacity="${.56+s*Math.sin(z)*.33}" />`
  }
 }
 return `<svg class="helix" viewBox="0 0 550 175" aria-hidden="true" fill="#7955b5">${marks}</svg>`
}
