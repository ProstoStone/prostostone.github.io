// An unobtrusive collection of stars in the margin of the semantic map.
(() => {
'use strict'
const portal = document.createElement('button')
portal.id = 'stardust'
portal.type = 'button'
portal.setAttribute('aria-haspopup','dialog')
portal.hidden = true
graph.after(portal)

// Two small static textures twinkle independently, even when the map is at rest.
let salt = 913
const random = () => (salt = (salt * 1664525 + 1013904223) >>> 0) / 4294967296
for (let layer = 0; layer < 2; layer++) {
 const dust = document.createElement('canvas')
 portal.append(dust)
 dust.width = dust.height = 192
 const c = dust.getContext('2d')
 c.scale(2,2)
 c.translate(48,48)
 c.rotate(-.43)
 c.globalCompositeOperation = 'lighter'
 const halo = c.createRadialGradient(0,0,0,0,0,39)
 halo.addColorStop(0,'#89dfff28')
 halo.addColorStop(.58,'#7797ff0e')
 halo.addColorStop(1,'#7896ff00')
 c.fillStyle = halo
 c.scale(1,.72)
 c.fillRect(-42,-42,84,84)
 c.scale(1,1/.72)
 for(let i=0;i<136;i++){
  const t=random()*6.283, r=random()**.69
  const x=Math.cos(t)*r*38,y=Math.sin(t)*r*22+Math.sin(x*.14)*3
  const size=i<5?1.27:.29+random()**2*.72
  c.globalAlpha=(.44+random()*.56)*(1-r*.38)
  c.fillStyle=['#7efde9','#92b7ff','#b3dcff','#eee2ff','#ffd397'][i%5]
  c.shadowBlur=i<8?9:2
  c.shadowColor=c.fillStyle
  c.beginPath();c.arc(x,y,size,0,6.283);c.fill()
  if(i<2){
   c.fillRect(x-3.4,y-.32,6.8,.64);c.fillRect(x-.32,y-3.4,.64,6.8)
  }
 }
}

const dialog = document.createElement('dialog')
dialog.id = 'starlight'
dialog.setAttribute('aria-labelledby','sd-goal')
document.body.append(dialog)
let enter

// Never put the secret over a node or its caption. Re-evaluate only on map redraws.
const legend = byId('legend')
placeStardust = () => {
 const compact = width < 610 || height < 460
 const r = compact ? 25 : 33
 const top = localView ? 50 : legend.offsetTop + legend.offsetHeight
 const inset = compact ? 13 : 20
 const cx = Math.round(clamp(width*.5 - base*450, r+inset, width*.31))
 const cy = Math.round(Math.max(top+r+inset, height*.49 - base*stretch*287))
 const spaceAt = (x,y) =>
  y+r<height-62 && !points.some(p=>Math.hypot(p.x-x,p.y-y)<r+p.radius+8) &&
  !labels.some(b=>x+r+2>b.x && x-r-2<b.x+b.w && y+r+2>b.y && y-r-2<b.y+b.h)
 let x=cx, y=cy
 // Very narrow viewports can put the first arc just below the legend.
 if(!spaceAt(x,y)){
  x=r+5; y=top+r+4
  if(!spaceAt(x,y)){y=height-80-r}
 }
 const hide = !!((small.matches&&selectedPanel()) || localView || !spaceAt(x,y))
 if(portal.hidden!==hide)portal.hidden=hide
 if(hide)return
 const xy = x+'px '+y+'px'
 if(portal.dataset.xy!==xy){
  portal.style.left=x+'px'
  portal.style.top=y+'px'
  portal.dataset.xy=xy
 }
 portal.classList.toggle('sd-small',compact)
 const label = tr('Рассмотреть скопление звёзд','Explore the star cluster')
 if(portal.getAttribute('aria-label')!==label)portal.setAttribute('aria-label',label)
}
portal.addEventListener('pointerenter',()=>{if(!dragging)clearHover()})
portal.addEventListener('wheel',e=>{
 e.preventDefault()
 const p=point(e)
 zoomAt(Math.exp(-clamp(e.deltaY*(e.deltaMode===1?18:e.deltaMode===2?height:1),-200,200)*.00155),p.x,p.y)
},{passive:false})
let originPoint, swept=false
portal.onpointerdown=e=>{
 if(!e.isPrimary || e.button!==0)return
 originPoint=point(e)
 swept=false
 portal.setPointerCapture(e.pointerId)
}
portal.onpointermove=e=>{
 if(!originPoint || !portal.hasPointerCapture(e.pointerId))return
 const p=point(e),dx=p.x-originPoint.x,dy=p.y-originPoint.y
 if(!swept&&Math.hypot(dx,dy)<6)return
 if(!swept){anim=null;stopSpin()}
 swept=true;originPoint=p
 rotate(dx,dy)
}
portal.onlostpointercapture=()=>{originPoint=null}
portal.onclick=e=>{
 if((e.detail&&swept)||dialog.open)return
 clearHover()
 if(!enter)enter=makeScene(dialog)
 enter()
}
invalidate()

function makeScene(root) {
root.innerHTML = `
 <div class="sd-shell">
  <canvas id="sd-sky" aria-hidden="true"></canvas>
  <div class="sd-top">
   <div id="sd-round"></div>
   <div class="sd-line">
    <button class="square" id="sd-sound"><svg viewBox="0 0 24 24"><path d="M3 9H7L12 5V19L7 15H3Z"/><path id="sd-waves"/></svg></button>
    <button class="square" id="sd-help" aria-expanded="false" aria-controls="sd-info">${icon("help")}</button>
    <button class="square" id="sd-close" autofocus>${icon("x")}</button>
   </div>
  </div>
  <div class="sd-heading">
   <h2 id="sd-goal" aria-live="polite"></h2>
   <div class="sd-line" id="sd-targets">
    <button id="sd-first"></button><button id="sd-second"></button>
    <select id="sd-left"></select><select id="sd-right"></select>
   </div>
  </div>
  <div class="sd-field">
   <canvas id="sd-space" tabindex="0"></canvas>
  </div>
  <div class="sd-bottom">
   <div id="sd-tip" aria-live="polite"></div>
   <div class="sd-line" id="sd-meter">
    <span id="sd-focus"></span><div class="sd-track"><div id="sd-bar"></div></div>
    <button id="sd-hint"></button>
   </div>
   <div id="sd-actions" class="sd-line">
    <button id="sd-compare"></button>
    <button id="sd-reset"></button>
    <button class="sd-primary" id="sd-next"></button>
   </div>
  </div>
  <div id="sd-info" hidden>
   <h2 id="sd-about"></h2>
   <p id="sd-rules"></p>
   <p id="sd-concept"></p>
   <details><summary id="sd-model"></summary><ol id="sd-theses"></ol></details>
   <div class="sd-line"><button id="sd-restart"></button><button class="sd-primary" id="sd-resume"></button></div>
  </div>
 </div>`

const $ = id => byId('sd-'+id)
const space=$('space'),g=space.getContext('2d')
const reduced=reduce.matches
const rounds=[
 {ids:[0,1], tilt:0, angle:0, target:[-156,-78,91]},
 {ids:[2,3], tilt:-23, angle:32, target:[-81,-82,172]},
 {ids:[4,5], tilt:34, angle:55, target:[69,-11,134]},
 {ids:[6,7], tilt:-34, angle:-38, target:[-154,-103,-60]},
 {ids:[8,9], tilt:39, angle:132, target:[-34,-78,-25]},
 {ids:[10,11],tilt:-45,angle:-128,target:[-10,104,37]}
]
const final=()=>level===rounds.length
const studio=()=>level>rounds.length
const names=()=>tr(
 ['Бабочка','Сердце','Парусник','Кит','Глаз','Сатурн','Кошка','Месяц','Горы','Корона','Дерево','Медуза','Ваза','Два лица'],
 ['Butterfly','Heart','Sailboat','Whale','Eye','Saturn','Cat','Crescent','Mountains','Crown','Tree','Jellyfish','Vase','Two faces']
)
const parts=()=>tr(
 ['на крыле бабочки','в сердце','на парусе','на хвосте кита','на радужке глаза','на кольце Сатурна','на ухе кошки','на серпе месяца','на склоне горы','на зубце короны','на стволе дерева','на щупальце медузы'],
 ['a butterfly wing','part of the heart','a sail','the whale’s tail','the iris','a ring of Saturn','a cat’s ear','part of the crescent','a mountain slope','a point of the crown','the trunk','a tentacle','the edge of the vase','a facial profile']
)
let level=0,pair,az,tilt,seen,star,muted=true,audio,drag,move,guide=false
let view=-1, lastStatus, raf=0, last=-1000, pressed=false


function mask(id){
 const box=document.createElement('canvas')
 box.width=500;box.height=340
 const q=box.getContext('2d',{willReadFrequently:true})
 function ink(s,cut=false,w=0){
  q.globalCompositeOperation=cut?'destination-out':'source-over'
  const p=new Path2D(s)
  if(w){q.lineWidth=w;q.stroke(p)}else q.fill(p,'evenodd')
 }
 if(id===0){
  for(let i=0;i<2;i++){
   ink('M247 159 Q185 55 42 13 Q-3 1 17 61 C30 101 31 156 108 175 Q48 198 88 261 Q110 313 139 288 L122 328 Q155 316 179 277 Q219 273 246 193Z')
   ink('M237 166 Q158 59 42 30 Q137 77 218 162 Q91 69 36 53 Q109 90 205 165 Q93 112 46 99 Q108 133 189 169 L69 142 Q108 180 230 180Z',true)
   ink('M231 189 Q116 172 95 212 Q138 190 205 189 Q137 205 101 252 Q153 212 211 193 Q152 238 145 277 Q201 218 231 189Z',true)
   ink('M247 152 Q241 70 197 37',false,2.4)
   ink('M202 40 Q182 39 191 29 Q196 25 202 40')
   q.translate(500,0);q.scale(-1,1)
  }
  ink('M250 115 Q235 124 243 144 Q231 184 250 251 Q269 184 257 144 Q265 124 250 115')
 }
 if(id===1)ink('M250 330 C215 299 34 191 78 79 C106 8 198 -12 250 74 C302 -12 394 8 422 79 C466 191 285 299 250 330')
 if(id===2){
  ink('M42 235 Q265 263 462 216 L398 283 Q268 324 110 300Z M245 25 L249 243 L232 244Z M226 55 Q117 114 75 225 Q154 205 224 235Z M257 46 Q386 118 417 209 Q307 201 259 231Z M246 15 L331 31 L246 43Z')
  ink('M112 260 Q254 284 416 241 Q326 283 130 271Z',true)
 }
 if(id===3){
  ink('M34 192 C80 91 215 107 282 166 C337 208 390 176 427 101 Q373 93 367 25 Q419 35 438 77 Q449 30 493 15 Q497 91 448 108 C389 330 129 331 35 237 Q8 219 34 192 M88 194 a10 10 0 1 0 20 0 a10 10 0 1 0 -20 0 M32 217 Q73 243 136 220 Q92 252 32 217')
  ink('M159 224 Q196 320 277 317 Q265 270 200 227')
  ink('M186 221 Q223 220 266 278 Q216 236 186 239Z',true)
 }
 if(id===4){
  ink('M4 165 Q245 -83 496 165 Q245 419 4 165 M29 165 Q250 -27 471 165 Q250 362 29 165')
  ink('M155 165a95 95 0 1 0 190 0a95 95 0 1 0 -190 0 M201 165a49 49 0 1 0 98 0a49 49 0 1 0 -98 0')
  ink('M192 124a20 20 0 1 0 40 0a20 20 0 1 0 -40 0')
  ink('M102 164h32M118 146v36M358 165h32M374 149v32',false,5)
 }
 if(id===5){
  q.translate(250,170);q.rotate(-.43)
  ink('M-110 0a110 110 0 1 0 220 0a110 110 0 1 0 -220 0')
  ink('M-116 5 Q0 54 116 5 L116 35 Q0 80 -116 35Z',true)
  ink('M-101 -39 C-341 -19 -253 23 0 24 C253 23 341 -19 101 -39 L102 -31 C286 -10 252 8 0 8 C-252 8 -286 -10 -102 -31Z')
 }
 // Cat
 if(id===6){
  ink('M86 134 Q61 60 78 12 Q135 31 182 74 Q250 52 318 74 Q365 31 422 12 Q439 60 414 134 C518 386 -18 386 86 134Z')
  for(let i=0;i<2;i++){
   ink('M101 104L93 36Q127 56 160 85Z M125 160 Q157 220 213 193 Q194 149 125 160Z',true)
   ink('M165 160Q156 184 173 199Q183 175 165 160')
   ink('M250 239Q227 272 199 246 M147 218L10 204 M147 232L15 245 M150 244L40 285',false,4)
   ink('M250 239Q227 272 199 246 M144 218L55 208 M147 232L55 241 M150 244L73 272',true,6)
   q.translate(500,0);q.scale(-1,1)
  }
  ink('M228 219 Q250 210 272 219 L250 242Z',true)
 }
 // Crescent and a four-point star
 if(id===7){
  ink('M302 9 A162 162 0 1 0 394 265 A141 141 0 0 1 302 9')
  ink('M350 47Q356 112 411 119Q356 128 350 189Q342 128 289 119Q342 112 350 47Z')
 }
 // Mountain range
 if(id===8){
  ink('M4 292 L121 120 L158 168 L246 22 L319 147 L355 102 L496 292 Z')
  ink('M193 137L246 41L293 136L265 118L248 153L227 112Z M85 198L121 142L150 188L118 173Z M322 186L355 124L395 188L349 161Z',true)
  ink('M70 293L158 168L164 179L93 293Z M319 147L397 293L367 293Z M232 292L264 224L248 221L260 190L220 233L240 239L193 292Z',true)
 }
 // Crown
 if(id===9){
  ink('M39 78 L161 176 L250 39 L339 176 L461 78 L406 267 Q250 243 94 267 Z')
  ink('M96 280 Q250 256 404 280 L396 309 Q250 285 104 309Z')
  for(const [x,y] of [[37,65],[250,29],[463,65]]){
   q.beginPath();q.arc(x,y,18,0,tau);q.fill()
  }
  ink('M250 128L281 180L250 232L219 180Z M142 194L163 215L142 236L121 215Z M358 194L379 215L358 236L337 215Z',true)
 }
 // Oak
 if(id===10){
  ink('M221 303L232 210L138 143L231 182L211 93L252 167L298 87L268 180L370 104L271 211L281 299L355 323L148 323Z')
  ink('M108 196C41 222 2 149 57 124C20 89 85 51 115 76C110 42 160 20 191 46C221 -12 309 11 312 51C358 20 393 58 392 82C451 63 480 120 446 145C482 193 403 230 365 195C334 229 302 211 274 194L229 192C188 226 127 221 108 196Z')
  ink('M249 204L240 125L253 167L281 113L263 190L352 135L269 215L260 285Z M232 196L129 127L190 184L121 157L199 202Z M302 187Q350 188 408 146Q360 191 302 202Z',true)
 }
 // Jellyfish
 if(id===11){
  ink('M64 160C79 -39 423 -39 436 160Q388 192 344 160Q294 195 250 160Q196 195 154 160Q110 192 64 160Z')
  ink('M94 133Q124 47 217 36Q135 70 94 133Z M168 144Q193 49 243 36Q204 83 168 144Z M404 133Q371 45 284 36Q363 72 404 133Z',true)
  for(let i=0;i<7;i++){
   const x=103+i*48,y=[272,307,280,326,308,318,264][i]
   ink('M'+x+' 166 c-45 47 55 55 0 '+(y-166),false,i%2?13:7)
  }
 }

 const a=q.getImageData(0,0,500,340).data,rows=[]
 for(let y=0;y<340;y++){
  let xs=[]
  for(let x=0;x<500;x++)if(a[(y*500+x)*4+3]>100)xs.push(x-250)
  if(xs.length)rows.push(xs)
 }
 return rows
}

let pts=[],seed=175
function rnd(){seed=(seed*1664525+1013904223)>>>0;return seed/4294967296}
const col=[['#68e5f8','#799ffa','#ce98ff'],['#ffb066','#ff8073','#fa5096'],['#fff9b7','#ffcf80','#ff865e'],['#84f7fc','#42cbfb','#8b8bff'],['#9b95ff','#d0b1ff','#5fe3eb'],['#ffebc1','#ffbc75','#ff7866'],
 ['#ffdaaf','#f29d62','#fa81a4'],['#b2d8ff','#9891fd','#dd94ff'],
 ['#deedff','#78c2ef','#7679cd'],['#fff2bc','#ffcb6b','#ff9566'],
 ['#ceffa4','#44d1ae','#68eedd'],['#ffb5ea','#c093ff','#72d9ff']
]
function build(){
 pts=[];seed=175
 const a=mask(pair[0]),b=mask(pair[1]),H=Math.round((a.length+b.length)/2)
 for(let j=0;j<H;j++){
  const t=(j+.5)/H,A=a[Math.floor(t*a.length)],B=b[Math.floor(t*b.length)]
  const pick=r=>r[rnd()*r.length|0]+rnd()
  for(let k=0;k<3+(A.length+B.length)*.079;k++){
   let x=pick(A),z=pick(B),y=j+rnd()-H/2
   let size=rnd()**3*1.6+.7
   pts.push({x,y,z,size,c:Math.min(2,Math.max(0,Math.floor(t*2.7+.55*Math.sin(x/47)+rnd()*.85-.2))),v:rnd()*6.28})
  }
 }
 const [X,Y,Z]=rounds[level]?.target??[-143,-70,127]
 const dist=p=>(p.x-X)**2+(p.y-Y)**2+(p.z-Z)**2
 star=pts.reduce((a,b)=>dist(a)<dist(b)?a:b)
}
const tau=2*Math.PI,rad=Math.PI/180
function shade(c,h,t){
 let s='#'
 for(let i=1;i<6;i+=2)s+=Math.round(parseInt(c.slice(i,i+2),16)*(1-t)+parseInt(h.slice(i,i+2),16)*t).toString(16).padStart(2,'0')
 return s
}
const halo=document.createElement('canvas')
halo.width=halo.height=40
const ctx=halo.getContext('2d'),light=ctx.createRadialGradient(20,20,0,20,20,20)
light.addColorStop(0,'#e1faff75');light.addColorStop(.3,'#94cfff28');light.addColorStop(1,'#6fa4ff00')
ctx.fillStyle=light;ctx.fillRect(0,0,40,40)
function draw(t){
 const W=space.clientWidth,H=space.clientHeight,d=Math.min(devicePixelRatio,2)
 if(!W||!H)return
 if(space.width!==Math.round(W*d)||space.height!==Math.round(H*d)){
  space.width=Math.round(W*d);space.height=Math.round(H*d)
 }
 const r=Math.min(W*.46,H*.48,352)
 g.setTransform(d,0,0,d,space.width/2,space.height/2)
 g.clearRect(-W/2-1,-H/2-1,W+2,H+2)
 const a=az*rad,b=tilt*rad,C=Math.cos(a),S=Math.sin(a),U=Math.cos(b),V=Math.sin(b)
 const pal=final()?col[0]:col[pair[0]].map((c,i)=>shade(c,col[pair[1]][i],S*S))
 const glow=g.createRadialGradient(0,0,0,0,0,r*1.11)
 glow.addColorStop(0,pal[1]+'1c');glow.addColorStop(.58,pal[0]+'0d');glow.addColorStop(1,'#080c1700')
 g.fillStyle=glow;g.fillRect(-W/2,-H/2,W,H)
 g.strokeStyle='#9dcfff38';g.lineWidth=.85
 g.beginPath();g.arc(0,0,r*.98,0,tau);g.stroke()
 for(let i=0;i<120;i++){
  const h=tau*i/120
  const x=Math.sin(h)*r,y=Math.cos(h)*r
  g.beginPath();g.moveTo(x,y);let k=i%10===0?1.032:1.009;g.lineTo(k*x,k*y);g.stroke()
 }
 for(let i=0;i<4;i++){
  g.save();g.rotate(i*tau/4+a);g.translate(0,-r*.98);g.rotate(tau/8);g.fillStyle=i%2?'#eec18f':'#a1f2fd';g.fillRect(-2.6,-2.6,5.2,5.2);g.restore()
 }
 if(final())return drawProfile(t,r)
 let sc=r/270
 g.globalCompositeOperation='lighter'
 for(let i=0;i<pts.length;i++){
  const p=pts[i],Z=p.z*C-p.x*S
  let x=(p.x*C+p.z*S)*sc,y=(p.y*U-Z*V)*sc
  p.u=x;p.w=y
  const depth=(Z*U+p.y*V)/590+.49
  const flick=Math.sin(t*.0016+p.v*3)
  let size=(.78+depth*.45+flick*.17)*p.size*(.33+.8*sc)
  g.fillStyle=i%8?pal[p.c]:'#faffff'
  g.globalAlpha=Math.min(.99,.4+depth*.44+flick*.16)
  g.fillRect(x,y,size,size)
  if(i%9===0&&size>1){let l=size*5;g.drawImage(halo,x-l,y-l,2*l,2*l)}
  if(i%87===0&&flick>.45){
   let u=size*3.7*flick
   g.fillStyle='#fffbec';g.fillRect(x-u,y,2*u,.8);g.fillRect(x,y-u,.8,2*u)
  }
 }
 g.globalAlpha=1;g.globalCompositeOperation='source-over'
 if(seen && (level || seen===3))marker(star.u,star.w,t)
}

// The last round uses a single, stationary boundary for both readings.
const edge = new Path2D('M0 -169 H-146 Q-151 -155 -126 -151 Q-95 -145 -89 -118 C-86 -105 -78 -100 -83 -92 Q-94 -84 -86 -73 L-54 -34 Q-49 -26 -62 -23 L-75 -21 Q-79 -17 -70 -9 Q-62 -3 -72 2 Q-62 7 -70 12 Q-78 16 -72 26 C-59 51 -97 47 -110 51 Q-142 57 -144 129 L-155 141 Q-170 146 -167 157 H0')
const vessel = new Path2D()
vessel.addPath(edge)
vessel.addPath(edge, new DOMMatrix([-1,0,0,1,0,0]))
const stencil=document.createElement('canvas').getContext('2d')
let field, focal=-1, shift=0
function makeProfile(){
 seed=41
 field=[]
 for(let i=0;i<11800;i++){
  const x=rnd()*444-222,y=rnd()*326-169
  field.push({x,y,inside:stencil.isPointInPath(vessel,x,y),s:.5+rnd()**3*1.6,v:rnd()})
 }
 focal=-1
}
function drawProfile(t,r){
 const scale=r/276
 g.save()
 g.scale(scale,scale)
 g.globalCompositeOperation='lighter'
 for(const dot of field){
  const on=focal<0?0:(focal===0)===dot.inside?1:-1
  const factor=Math.min(1,(t-shift)/440)
  const k=reduced?1:Math.max(0,factor)
  g.fillStyle=on===1?(focal?'#d1b3ff':'#76ede4'):'#b7d3ff'
  g.globalAlpha=(.16+.12*dot.v)*(on===1?1+2.35*k:1+on*.78*k)
  const d=dot.s*(.65+.5/scale)
  g.fillRect(dot.x,dot.y,d,d)
  if(on===1&&dot.v>.9&&d>1.3)g.drawImage(halo,dot.x-d*4,dot.y-d*4,d*8,d*8)
 }
 g.globalAlpha=1
 g.lineJoin='round'
 g.strokeStyle='#d2f3ff'
 g.shadowColor='#69dfff'
 g.shadowBlur=10
 g.lineWidth=1.6/scale
 g.stroke(vessel)
 g.restore()
 marker(-54*scale,-29*scale,t)
}
function selectSide(j){
 if(!final())return
 if(focal===j && seen===3)j=-1
 focal=j
 if(j>=0){
  seen|=1<<j
  ring(j)
 }
 shift=performance.now()
 ui()
}
function marker(x,y,t){
 g.save();g.translate(x,y)
 g.fillStyle='#211a14e8'
 g.strokeStyle='#ffda78'
 g.lineWidth=1.25
 g.beginPath();g.arc(0,0,9+Math.sin(t*.004),0,tau);g.fill();g.stroke()
 g.fillStyle='#ffdc79'
 g.fill(new Path2D('M0 -6L1.7 -1.7L6 0L1.7 1.7L0 6L-1.7 1.7L-6 0L-1.7 -1.7Z'))
 g.restore()
}


function sky(){
 const el=$('sky'),c=el.getContext('2d')
 const W=el.width=root.clientWidth,H=el.height=root.clientHeight
 seed=842
 for(let i=0;i<W*H/1120;i++){
  const x=rnd()*W,y=rnd()*H,u=rnd()**5
  c.globalAlpha=.12+u*.48
  c.fillStyle=i%6?'#9ac7ff':'#ffe6b4'
  c.beginPath();c.arc(x,y,.43+u*.83,0,tau);c.fill()
  if(u>.84&&i%3===0){c.fillRect(x-3,y,6,.7);c.fillRect(x,y-3,.7,6)}
 }
}
function ring(i){
 if(muted)return
 try{
  audio=audio||new (window.AudioContext||window.webkitAudioContext)()
  audio.resume()
  ;[0,7,12].forEach((n,j)=>{
   const a=audio,o=a.createOscillator(),v=a.createGain(),t=a.currentTime+j*.11
   o.frequency.value=293.66*2**((n+3*i)/12)
   v.gain.setValueAtTime(0,t);v.gain.linearRampToValueAtTime(.055,t+.025);v.gain.exponentialRampToValueAtTime(.0001,t+1.6)
   o.connect(v);v.connect(a.destination);o.start(t);o.stop(t+1.7)
  })
 }catch{muted=true;$('sound').hidden=true}
}

function start(l){
 level=l
 const rot=rounds[l]
 pair=rot ? rot.ids : final()?[12,13]:[0,5]
 az=rot?.angle??0
 tilt=rot?.tilt??0
 seen=studio()?3:l?0:1
 guide=false
 drag=move=null
 if(final())makeProfile()
 else build()
 ui()
}
function ui(){
 const done=seen===3,free=studio(),n=names(),i=pair[seen===1?1:0]
 const still=final()
 const label=(id,value)=>$(id).setAttribute('aria-label',value)
 label('sound',muted?tr('Включить звук','Turn on sound'):tr('Выключить звук','Mute'))
 $('waves').setAttribute('d',muted?'M16 10L21 15M21 10L16 15':'M16 8Q20 12 16 16M19 5Q25 12 19 19')
 label('help',tr('Как играть','How to play'))
 label('close',tr('Вернуться к карте','Return to the map'))
 label('space',still?tr('Выберите фигуру или фон','Choose figure or background'):tr('Вращайте фигуру стрелками','Rotate the figure with arrow keys'))
 $('space').classList.toggle('sd-still',still)
 $('about').textContent=tr('Как играть','How to play')
 $('rules').textContent=tr(
  'Вращай фигуру пальцем, мышью или стрелками. Шкала фокуса показывает, насколько близок нужный ракурс. Со второго раунда доступен наклон вверх и вниз. Чтобы вернуться к найденному образу, нажми на его название.',
  'Drag or use the arrow keys to rotate. The focus bar fills as you approach a hidden view. From round two, you can also tilt up and down. Select a found shape to see it again.'
 )
 $('concept').textContent=tr(
  'Проследи за золотой точкой. В одном ракурсе она на парусе, в другом — на хвосте кита. В последнем раунде можно увидеть, как меняется статус одного и того же контура. Что здесь становится фигурой, а что фоном?',
  'Follow the gold star. The same point is part of one shape in one view and part of another in the next. In the last round, notice how the role of a single outline changes. What stands out as the figure, and what becomes the background?'
 )
 $('model').textContent=tr('Модель явления · Роман Дудников','Model of the Phenomenon · Roman Dudnikov')
 $('theses').replaceChildren(...theses.map(t=>{
  const li=document.createElement('li')
  li.textContent=t
  return li
 }))
 $('restart').textContent=$('reset').textContent=tr('Сначала','Restart')
 $('resume').textContent=tr('Продолжить','Continue')
 $('round').textContent=free?tr('Мастерская','Studio'):
  String(level+1).padStart(2,'0')+' / '+String(rounds.length+1).padStart(2,'0')
 let title
 if(free)title=tr('Собери свою <em>пару</em>','Pick a <em>pair</em>')
 else if(still)title=done?tr('Один <em>контур</em>','One <em>outline</em>'):
  seen?tr('Где был <em>фон</em>?','What was the <em>background</em>?'):tr('Что ты <em>видишь</em>?','What do you <em>see</em>?')
 else if(done)title=tr('Пара <em>найдена</em>','Pair <em>found</em>')
 else if(!seen)title=tr('Найди <em>оба образа</em>','Find <em>both shapes</em>')
 else{
  const noun=['бабочку','сердце','парусник','кита','глаз','Сатурн','кошку','месяц','горы','корону','дерево','медузу'][i]
  title=tr('Найди <em>'+noun,i===5?'Find <em>Saturn':'Find the <em>'+n[i].toLowerCase())+'</em>'
 }
 $('goal').innerHTML=title
 for(let j=0;j<2;j++){
  const btn=$(j?'second':'first'),sel=$(j?'right':'left')
  btn.hidden=free
  btn.dataset.found=String(!!(seen&(1<<j)))
  btn.disabled=!still&&!(seen&(1<<j))
  btn.textContent=n[pair[j]]
  sel.hidden=!free
  if(free){
   sel.setAttribute('aria-label',tr('Образ ','Shape ')+(j+1))
   sel.replaceChildren(...n.slice(0,12).map((text,k)=>{
    const option=new Option(text,String(k))
    option.disabled=k===pair[1-j]
    return option
   }))
   sel.value=pair[j]
  }
 }
 $('meter').hidden=done||still
 $('actions').hidden=!done
 $('reset').hidden=!free
 $('compare').hidden=free
 $('compare').textContent=still?tr('Сменить фокус','Switch focus'):tr('Сравнить','Compare')
 $('next').textContent=free?tr('Повернуть ↻','Rotate ↻'):still?tr('Мастерская ✧','Studio ✧'):tr('Дальше →','Next →')
 $('hint').textContent=guide?tr('Показать','Reveal'):tr('Подсказка','Hint')
 $('tip').className=guide?'sd-guide':''
 lastStatus=null
 meter()
}
const wrap=x=>((x+90)%180+180)%180-90
function aim(){
 const dx=wrap(90-az),x=wrap(-az)
 const j=seen===1||(!seen&&Math.abs(dx)<Math.abs(x))?1:0
 return {j,h:j?dx:x,d:Math.hypot(j?dx:x,tilt)}
}
function status(text){
 if(text!==lastStatus){
  $('tip').textContent=text
  lastStatus=text
 }
}
function meter(){
 const still=final()
 const here=still?focal:Math.abs(tilt)>7?-1:Math.abs(wrap(az))<7?0:Math.abs(wrap(az-90))<7?1:-1
 if(view!==here||lastStatus===null){
  view=here
  $('first').setAttribute('aria-pressed',String(here===0))
  $('second').setAttribute('aria-pressed',String(here===1))
 }
 if(studio())return status(tr('Коснись любой звезды и поверни фигуру.','Pick a star and rotate the figure.'))
 if(still){
  if(!seen)return status(tr('Коснись фигуры или выбери её название.','Tap the figure or choose its name.'))
  if(seen!==3)return status(tr('Теперь коснись фона.','Now tap the background.'))
  if(here===-1)return status(tr('Край вазы или профиль лица?','The edge of a vase or a facial profile?'))
  return status(here===0?tr('Край вазы. Два лица стали фоном.','The edge of the vase. The faces are now the background.'):
   tr('Профиль лица. Ваза стала фоном.','A facial profile. The vase is now the background.'))
 }
 if(seen===3){
  if(here===-1)return status(tr('Золотая точка остаётся в той же фигуре.','The gold star stays in the same figure.'))
  const role=parts()[pair[here]]
  return status(tr('Золотая точка '+role+'.','The gold star marks '+role+'.'))
 }
 const {h,d}=aim()
 const v=clamp(Math.round(100*(1-d/(level?106:90))),0,99)
 $('focus').textContent=tr('Фокус ','Focus ')+v+'%'
 $('bar').style.width=v+'%'
 if(guide)return status(tr('Веди ','Drag ')+(Math.abs(h)>Math.abs(tilt)?h>0?tr('вправо →','right →'):tr('влево ←','left ←'):tilt>0?tr('вверх ↑','up ↑'):tr('вниз ↓','down ↓')))
 if(level && seen && here>=0){
  const role=parts()[pair[here]]
  return status(tr('Звезда '+role+'. Поверни фигуру.','The star marks '+role+'. Turn the figure.'))
 }
 status(level?tr('Вращай влево, вправо, вверх и вниз','Drag sideways and up or down'):
  tr('↔  Потяни фигуру влево или вправо','↔  Drag the figure left or right'))
}
function reveal(j){
 seen|=1<<j;guide=false;drag=null
 pressed=true
 ring(level+j)
 ui()
 if(!reduced&&space.animate)space.animate([{filter:'brightness(1.6)'},{filter:'brightness(1)'}],{duration:680})
}
function turn(j){
 if(final())return selectSide(j)
 const h=wrap(j*90-az)
 move={t:performance.now(),a:az,b:tilt,h,j}
}
function rotate(x,y){
 move=null
 let N=Math.max(1,Math.ceil(Math.hypot(x,y)/3))
 for(let i=0;i<N;i++){
  az+=x/N
  if(level)tilt=clamp(tilt+y/N,-55,55)
  if(seen!==3){
   const {j,h,d}=aim()
   if(d<[6,6,5.5,5,4.7,4.3][level]){az+=h;tilt=0;reveal(j);return}
  }
 }
 meter()
}
let tap
space.onpointerup=e=>{
 if(!e.isPrimary)return
 if((studio()||final())&&tap&&Math.hypot(e.clientX-tap[0],e.clientY-tap[1])<10){
  const r=space.getBoundingClientRect(),x=e.clientX-r.left-r.width/2,y=e.clientY-r.top-r.height/2
  if(final()){
   const scale=Math.min(r.width*.46,r.height*.48,352)/276
   if(Math.abs(x)<232*scale && Math.abs(y)<177*scale)selectSide(stencil.isPointInPath(vessel,x/scale,y/scale)?0:1)
  }else{
   const dist=p=>(x-p.u)**2+(y-p.w)**2
   const p=pts.reduce((a,b)=>dist(a)<dist(b)?a:b)
   if(dist(p)<500){star=p;ring(0)}
  }
 }
 tap=drag=null
}
space.onpointerdown=e=>{
 if(!e.isPrimary||e.button!==0)return
 space.setPointerCapture(e.pointerId)
 move=null
 tap=drag=[e.clientX,e.clientY]
}
space.onpointermove=e=>{
 if(!drag||!e.isPrimary||final())return
 const [x,y]=drag
 drag=[e.clientX,e.clientY]
 rotate((e.clientX-x)*180/Math.min(560,space.clientWidth),(e.clientY-y)*115/Math.min(530,space.clientHeight))
}
space.onlostpointercapture=space.onpointercancel=()=>{tap=drag=null}
root.addEventListener('keydown',e=>{
 if(!$('info').hidden || e.target.tagName==='SELECT' || !e.key.startsWith('Arrow'))return
 e.preventDefault()
 if(pressed&&e.repeat)return
 pressed=false
 const left=e.key==='ArrowLeft',right=e.key==='ArrowRight',down=e.key==='ArrowDown'
 if(final())return selectSide(left||down?0:1)
 rotate(right?5:left?-5:0,down?5:e.key==='ArrowUp'?-5:0)
})
function help(open){
 $('info').hidden=!open
 $('help').setAttribute('aria-expanded',String(open))
 for (const selector of ['.sd-field','.sd-heading','.sd-bottom'])root.querySelector(selector).inert=open
 if(root.open)(open?$('resume'):space).focus({preventScroll:true})
}
$('help').onclick=()=>help($('info').hidden)
$('resume').onclick=()=>help(false)
$('close').onclick=()=>root.close()
root.oncancel=e=>{if(!$('info').hidden){e.preventDefault();help(false)}}
root.onclick=e=>{if(e.target===root)root.close()}
$('sound').onclick=()=>{muted=!muted;ring(0);ui()}
$('first').onclick=()=>turn(0)
$('second').onclick=()=>turn(1)
function compare(){
 turn(final()?(focal===0?1:0):Math.abs(wrap(az))<45?1:0)
}
$('compare').onclick=compare
$('next').onclick=()=>{if(studio())compare();else start(level+1)}
$('restart').onclick=$('reset').onclick=()=>{help(false);start(0)}
$('hint').onclick=()=>{if(guide)turn(aim().j);else{guide=true;ui()}}
for(let i=0;i<2;i++)$(i?'right':'left').onchange=e=>{
 pair[i]=Number(e.target.value);build();ui();turn(i)
}
function tick(t){
 if(!root.open)return
 raf=requestAnimationFrame(tick)
 if(!$('info').hidden||document.hidden)return
 if(!move&&!drag&&t-last<(reduced?150:40))return
 last=t
 if(move){
  const {a,b,h,j}=move,u=reduced?1:clamp((t-move.t)/950,0,1),k=.5-.5*Math.cos(Math.PI*u)
  az=a+h*k;tilt=b*(1-k);meter()
  if(u===1){move=null;if(!(seen&(1<<j)))reveal(j)}
 }
 draw(reduced?1300:t)
}
root.onclose=()=>{
 cancelAnimationFrame(raf)
 drag=tap=move=null
 if(audio){audio.close().catch(()=>{});audio=null}
 portal.focus({preventScroll:true})
}
new ResizeObserver(()=>{if(root.open)sky()}).observe(root)
return ()=>{
 help(false)
 root.showModal()
 if(!pair)start(0)
 else ui()
 sky()
 draw(reduced?1300:performance.now())
 cancelAnimationFrame(raf)
 raf=requestAnimationFrame(tick)
}
}
})()

