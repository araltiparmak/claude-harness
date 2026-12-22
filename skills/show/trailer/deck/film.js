// Runs the deck: one slide on screen at a time, a live scene behind it, and the camera that moves between shots.
{
const $=id=>document.getElementById(id),root=document.documentElement,slides=[...document.querySelectorAll('.slide')],last=slides.at(-1);
const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
let at=0,cut=0;

const LIB=`precision highp float;
uniform vec2 R,M;uniform vec4 C;uniform float T,B;
float h1(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1.,0.)),f.x),mix(h1(i+vec2(0.,1.)),h1(i+1.),f.x),f.y);}
float fbm(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*n2(p);p=p*2.03+vec2(17.1,9.2);a*=.5;}return s*1.067;}
`,END=`
void main(){vec2 p=(gl_FragCoord.xy-.5*R)/R.y;vec3 c=film(p);
c+=(h1(gl_FragCoord.xy*.731+fract(T)*61.)-.5)*.028;gl_FragColor=vec4(clamp(c,0.,1.),1.);}`;

const cv=$('scene'),gl=cv.getContext('webgl',{antialias:false,alpha:false,preserveDrawingBuffer:still});
let prog,u,film,cam,scale=1,slow=0,mouse=[0,0],aim=[0,0];
const shot=()=>{const s=place(),k=slides[at].dataset.mood;return k?[s[0],s[1],s[2],+k]:s};
const place=()=>{
  const s=SCENES[film].shots[slides[at].dataset.shot]||SCENES[film].shots.numbers,[x,y,z,k]=s;
  if(innerWidth>=innerHeight)return s;
  const own=SCENES[film].phone?.[slides[at].dataset.shot];
  if(own)return own;
  // Upright phone: the subject moves to the middle, and up on the title.
  return slides[at].dataset.shot==='title'?[.04,y*.5+.23,z*.62,k]:[x*.45,y,z*.8,k];
};
const load=()=>{
  film=root.dataset.film;cam=[...shot()];
  if(!gl)return;
  const p=gl.createProgram();
  for(const [t,s] of [[gl.VERTEX_SHADER,'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}'],[gl.FRAGMENT_SHADER,LIB+SCENES[film].code+END]]){
    const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);gl.attachShader(p,o);
    if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))console.error(film,gl.getShaderInfoLog(o));
  }
  gl.linkProgram(p);
  // Without a scene the slides still read well on the flat theme colour.
  if(!gl.getProgramParameter(p,gl.LINK_STATUS)){prog=null;cv.hidden=true;return}
  cv.hidden=false;prog=p;gl.useProgram(p);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
  const a=gl.getAttribLocation(p,'a');gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,0,0);
  u=Object.fromEntries(['R','M','C','T','B'].map(n=>[n,gl.getUniformLocation(p,n)]));
};
const draw=t=>{
  if(!prog)return;
  const f=Math.min(devicePixelRatio,1600/Math.max(innerWidth,innerHeight))*scale,w=Math.round(innerWidth*f),h=Math.round(innerHeight*f);
  if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h;gl.viewport(0,0,w,h)}
  gl.uniform2f(u.R,w,h);gl.uniform2f(u.M,...mouse);gl.uniform4f(u.C,...cam);gl.uniform1f(u.T,t);gl.uniform1f(u.B,cut);
  gl.drawArrays(gl.TRIANGLES,0,3);
};
let before=0;
const frame=now=>{
  requestAnimationFrame(frame);
  const dt=(now-before)/1000;
  if(dt<.03)return;                       // about 30 frames a second is enough for slow scenes
  before=now;
  if(dt>.055&&dt<.5){if(++slow>20&&scale>.4){scale*=.8;slow=0}}else slow=Math.max(0,slow-1);   // a weak GPU gets a smaller picture
  const e=1-Math.exp(-Math.min(dt,.1)*2.4),to=shot();
  cam=cam.map((v,i)=>v+(to[i]-v)*e);mouse=mouse.map((v,i)=>v+(aim[i]-v)*e);cut*=Math.exp(-dt*3.2);
  draw(now/1000+20);
};
const redraw=()=>{if(still){cam=[...shot()];draw(24)}};

// The roll starts at the bottom edge and ends above the top, at a steady reading speed (px per second).
const SPEED=45;
const roll=()=>{
  last.classList.remove('rolling');
  if(at!==slides.length-1)return;
  const c=last.querySelector('.in'),from=last.clientHeight-c.offsetTop-90,up=c.offsetTop+c.offsetHeight;
  last.style.setProperty('--from',from+'px');last.style.setProperty('--to',`-${up}px`);last.style.setProperty('--dur',(from+up)/SPEED/.82+'s');
  last.classList.add('rolling');
};
const go=i=>{
  i=Math.max(0,Math.min(slides.length-1,i));
  if(i!==at){at=i;cut=still?0:1}
  slides.forEach((s,j)=>s.classList.toggle('live',j===at));
  root.dataset.on=slides[at].dataset.shot;
  $('cnt').textContent=`${at+1} / ${slides.length}`;
  roll();redraw();
};
last.addEventListener('click',e=>{if(!e.target.closest('a'))last.classList.remove('rolling')});
$('prev').onclick=()=>go(at-1);
$('next').onclick=()=>go(at+1);
addEventListener('keydown',e=>{
  const to={ArrowRight:at+1,PageDown:at+1,' ':at+1,ArrowLeft:at-1,PageUp:at-1,Home:0,End:slides.length-1}[e.key];
  if(to===undefined||(e.key===' '&&e.target.closest('a,button')))return;
  e.preventDefault();go(to);
});
let sx,sy;
addEventListener('touchstart',e=>{sx=e.touches[0].clientX;sy=e.touches[0].clientY},{passive:true});
addEventListener('touchend',e=>{
  const dx=e.changedTouches[0].clientX-sx,dy=e.changedTouches[0].clientY-sy;
  if(Math.abs(dx)>50&&Math.abs(dx)>Math.abs(dy)*1.5)go(at-Math.sign(dx));
},{passive:true});
addEventListener('pointermove',e=>{aim=[e.clientX/innerWidth-.5,.5-e.clientY/innerHeight]},{passive:true});
addEventListener('resize',redraw);
new MutationObserver(()=>{load();redraw()}).observe(root,{attributeFilter:['data-film']});

// #slide-3 opens slide 3.
const start=/^#slide-(\d+)$/.exec(location.hash);
at=start?Math.min(slides.length,start[1])-1:0;
load();go(at);
if(!still)requestAnimationFrame(frame);
}
