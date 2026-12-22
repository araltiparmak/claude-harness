// The five film sets. Each one is a fragment shader, film(p), and a camera position for each slide type.
// phone: camera positions for an upright screen, where the usual ones do not fit.
// p: screen position, height 1, centre 0. C: camera (x, y, zoom, mood). T: seconds. M: pointer. B: 1 at a cut, then falls to 0.
// Mood by film: machine 1 dims the light behind centred words. noir 0 street, 1 office wall. western 0 sunset, 1 night. dojo 1 brush circle. chisel 0 raw block, 1 first cut, 2 rough form, 3 finished.
// data-mood on a slide replaces the mood of its slide type.
const SCENES={
machine:{
shots:{title:[.42,0,.43,0],card:[0,0,1.25,1],numbers:[.98,-.1,.72,0],versus:[.55,.5,.5,0],cards:[0,.98,.9,0],shot:[.95,.2,.7,0],list:[.9,-.42,.72,0],credits:[0,0,.5,1]},
code:`
vec3 film(vec2 p){
  vec2 q=(p-C.xy)/C.z,g=M*.10+vec2(-.05,.015)*(1.-C.w)*(.6+.4*sin(T*.35));
  float r=length(q),a=atan(q.y,q.x),px=1.5/(R.y*C.z);
  vec3 lit=vec3(.55,.88,.70),c=vec3(.030,.042,.048)*(1.+.5*fbm(p*vec2(2.,60.)))+lit*.09*exp(-max(r-1.,0.)*3.2);
  c*=1.-.6*smoothstep(1.12,1.,r);
  // steel housing: light runs round the ring in two broad reflections
  float metal=.05+.46*pow(.5+.5*cos(a-2.1),7.)+.20*pow(.5+.5*cos(a+.7),12.)+.06*pow(.5+.5*cos(3.*a),4.);
  metal*=.86+.28*n2(vec2(r*260.,a*1.5));
  vec3 steel=metal*vec3(.80,.93,.95);
  float knurl=smoothstep(-.35,.35,sin(a*150.));
  vec3 h=mix(steel,steel*(.35+.75*knurl),step(.90,r));
  h*=.75+.25*smoothstep(.0,.03,abs(r-.90))*smoothstep(.0,.02,abs(r-.735));
  float ta=abs(fract(a/6.28318*72.)-.5)*6.28318/72.*r,big=step(.5,1.-step(.5,mod(floor(a/6.28318*72.+.5),6.)));
  float tick=smoothstep(.0045,.002,abs(ta-6.28318/144.*r))*step(.80-.03*big,r)*step(r,.84);
  h=mix(h,vec3(.75,.92,.84),tick*.75);
  h+=vec3(.7,.85,.85)*.55*smoothstep(.006,.0,abs(r-.992))*pow(.5+.5*cos(a-2.1),2.);
  c=mix(c,h,smoothstep(1.+px,1.-px,r));
  // barrel: rings that step back into the dark and shift with the gaze
  for(int i=0;i<4;i++){
    float f=float(i),rr=.72-.052*f;vec2 s=q-g*(.25+.22*f);float d=length(s),b=atan(s.y,s.x);
    vec3 w=vec3(.02,.028,.032)+vec3(.5,.7,.68)*(.035+.17*pow(.5+.5*cos(b+1.0),5.))*smoothstep(rr-.055,rr,d)+lit*.10*smoothstep(rr-.02,rr,d)*(1.-f*.2);
    c=mix(c,w,smoothstep(rr+px,rr-px,d));
  }
  // aperture blades
  vec2 s=q-g*1.15;float d=length(s),b=atan(s.y,s.x),ap=mix(.27+.012*sin(T*.7),.015,B),n=6.28318/9.;
  float u=b+(d-ap)*2.1+ap*2.,k=floor(u/n),v=fract(u/n);
  vec3 bl=vec3(.055,.072,.078)*(.55+1.5*v)+vec3(.35,.5,.48)*.35*smoothstep(.93,1.,v)+lit*.20*exp(-(d-ap)*13.);
  c=mix(c,bl,smoothstep(.512+px,.512-px,d));
  float hole=smoothstep(ap+.004,ap-.004,d*cos((v-.5)*n));
  // the light inside
  float fib=fbm(vec2(b*5.,d*7.-T*.05))*.6+n2(vec2(b*26.,d*3.))*.4;
  vec3 eye=lit*(.10+1.05*fib*smoothstep(.04,.22,d))*smoothstep(.36,.12,d)+vec3(.86,1.,.93)*(exp(-d*d*420.)*1.5+exp(-d*17.)*.75);
  eye*=(.92+.08*sin(T*1.7))*(1.-.72*C.w);
  c=mix(c,eye,hole);
  c+=lit*.20*exp(-d*5.)*(1.-B)*(1.-.6*C.w);
  // reflections on the front glass
  float in1=smoothstep(.70,.66,r);
  float arc=smoothstep(.40,.43,r)*smoothstep(.60,.57,r)*smoothstep(1.75,1.80,a)*smoothstep(2.62,2.57,a);
  c+=in1*arc*vec3(.75,.95,.95)*(.05+.22*smoothstep(.40,.60,r))*(1.-.75*smoothstep(.02,.0,abs(a-2.18)));
  c+=in1*.05*smoothstep(.03,.0,abs(length(q-vec2(.10,-.12))-.42))*vec3(.6,.8,1.)*smoothstep(.0,-.4,q.y);
  c+=lit*.34*exp(-abs(p.y-C.y-g.y*C.z)*70.)*exp(-abs(q.x)*1.5)*(1.-B);
  return c;
}`},
noir:{
shots:{title:[.40,-.02,1,0],card:[-.07,-.43,2,0],numbers:[.3,0,1,1],versus:[.44,.18,.8,0],cards:[-.1,0,1,1],shot:[.35,0,1,1],list:[.5,0,1,1],credits:[-.68,-.02,1,0]},
phone:{card:[-.17,-.43,2,0],credits:[-.05,-.43,2,0]},
code:`
float box(vec2 p,vec2 b,float r){vec2 d=abs(p)-b+r;return length(max(d,0.))+min(max(d.x,d.y),0.)-r;}
vec3 street(vec2 q,float px){
  float fog=fbm(q*vec2(2.2,3.4)+vec2(T*.03,0.));
  vec3 c=mix(vec3(.115,.118,.125),vec3(.02,.021,.024),smoothstep(-.25,.6,q.y))*(.75+.6*fog);
  for(int i=0;i<3;i++){
    float f=float(i),w=.17+.05*f,x=q.x+f*3.7+M.x*.01*f,id=floor(x/w),lx=fract(x/w);
    float hh=-.05+.36*h1(vec2(id,f+2.))-.03*f+.05*step(.55,h1(vec2(id,f+8.)))*step(.3,lx)*step(lx,.62);
    float m=smoothstep(px,-px,q.y-hh);
    vec3 b=mix(vec3(.082,.084,.09),vec3(.026,.027,.03),f*.5)*(.8+.5*fog*(1.-smoothstep(-.28,.1,q.y)));
    vec2 wc=vec2(lx*9.,q.y*30.),wi=floor(wc),wf=fract(wc);
    float on=step(.962,h1(wi+id*7.+f*31.))*step(.30,wf.x)*step(wf.x,.66)*step(.22,wf.y)*step(wf.y,.78)*smoothstep(.10,.34,abs(q.x-.05))*step(q.y,hh-.03);
    b+=on*vec3(.42,.38,.30)*(.30+.2*f);
    c=mix(c,b,m);
  }
  // the lamp and its cone of wet air
  vec2 L=vec2(.10,.345);float dy=L.y-q.y,ax=abs(q.x-L.x+dy*.10)/max(dy,.001);
  float cone=smoothstep(.50,.10,ax)*step(0.,dy)*(.30+.75*exp(-dy*2.6));
  float flick=1.-.55*B*step(.4,h1(vec2(floor(T*14.),3.)));
  c+=vec3(.90,.87,.78)*cone*(.42+.42*fbm(q*vec2(5.,4.)-vec2(T*.05,-T*.09)))*flick;
  c+=vec3(1.,.96,.86)*(.055/(length(q-L)+.045)-.05)*flick*.85;
  // rain, brightest inside the cone
  for(int i=0;i<3;i++){
    float f=float(i),s=60.+38.*f;vec2 u=vec2((q.x+q.y*.07)*s,q.y*(2.6+f*.8)+T*(4.6+f));
    float col=floor(u.x);u.y+=h1(vec2(col,f))*17.;
    float drop=step(.72,h1(vec2(col,floor(u.y))))*smoothstep(.0,.6,fract(u.y))*step(fract(u.y),.62)*smoothstep(.5,.1,abs(fract(u.x)-.5));
    c+=drop*(.035+.42*cone*flick)*vec3(.95,.95,.92);
  }
  // post and lamp head
  float post=min(box(q-vec2(.265,.05),vec2(.0055,.345),.002),box(q-vec2(.185,.392),vec2(.084,.0045),.002));
  post=min(post,min(box(q-vec2(.265,-.25),vec2(.012,.05),.003),box(q-vec2(.10,.376),vec2(.004,.018),.002)));
  float hd=max(length((q-vec2(.10,.348))/vec2(1.,.62))-.038,-(q.y-.348));
  c=mix(c,vec3(.008),smoothstep(px,-px,min(post,hd)));
  c=mix(c,vec3(1.,.97,.88)*flick,smoothstep(px,-px,box(q-vec2(.10,.346),vec2(.027,.0035),.003)));
  // the figure
  vec2 f=q-vec2(.035,-.283);float t=clamp(f.y/.25,0.,1.);
  float body=max(abs(f.x+.002)-mix(.046,.027,smoothstep(.22,.92,t))-.004*sin(f.y*40.+f.x*30.)*(1.-t),max(.075-f.y,f.y-.225));
  body=min(body,box(f-vec2(0.,.208),vec2(.036,.024),.02));
  body=min(body,min(box(f-vec2(-.017,.04),vec2(.0105,.046),.004),box(f-vec2(.017,.04),vec2(.0105,.046),.004)));
  body=min(body,min(box(f-vec2(-.022,.004),vec2(.017,.006),.004),box(f-vec2(.022,.004),vec2(.017,.006),.004)));
  body=min(body,length((f-vec2(0.,.252))/vec2(.88,1.))-.0215);
  body=min(body,max(length((f-vec2(0.,.262))/vec2(1.9,.36))-.022,-1.));
  body=min(body,box(f-vec2(0.,.279),vec2(.0205,.0155),.007));
  body=min(body,box(f-vec2(.037,.17),vec2(.0095,.042),.008));
  c=mix(c,vec3(.009,.009,.011)+vec3(.30,.29,.26)*smoothstep(-.007,.0,body)*smoothstep(.10,.26,f.y)*.55,smoothstep(px,-px,body));
  c=mix(c,vec3(.012),smoothstep(px,-px,box(f-vec2(.034,.265),vec2(.0016,.085),.001)));
  // the one red thing
  vec2 e=(f-vec2(.018,.302))/vec2(.150,.098);float ex=clamp(e.x,-1.,1.);
  float rib=abs(sin((asin(ex)/3.14159+.5)*3.14159*4.));
  float um=max((length(e)-1.)*.098,(.085*rib*(1.-.4*abs(ex))-e.y)*.098);
  float top=clamp(e.y,0.,1.);
  vec3 red=vec3(.80,.075,.085)*(.24+.95*top*top+.25*top)*(.80+.2*rib)+vec3(1.,.72,.62)*.42*pow(top,7.)*smoothstep(.75,.0,abs(ex-.32));
  c=mix(c,red*(.5+.5*flick),smoothstep(px,-px,um));
  c=mix(c,vec3(.012),smoothstep(px,-px,box(f-vec2(.018,.407),vec2(.0018,.010),.001)));
  return c;
}
vec3 film(vec2 p){
  vec3 c=vec3(0.);
  if(C.w<.99){
    vec2 q=(p-C.xy)/C.z;float px=1.2/(R.y*C.z),G=-.285;
    if(q.y>G)c=street(q,px);
    else{
      // wet asphalt: the street again, upside down and broken up by ripples
      float d=G-q.y,rp=(fbm(vec2(q.x*9.,q.y*70.))-.5);
      vec2 m=vec2(q.x+rp*.10*(d+.06),G+d*1.35+rp*.05);
      c=street(m,px*3.)*(.62*exp(-d*2.6))*vec3(.92,.95,1.);
      c+=vec3(.85,.82,.74)*.24*smoothstep(1.,.0,length((q-vec2(.05,G-.035))/vec2(.27,.060)))*(.5+fbm(q*vec2(30.,90.)));
      float sp=h1(floor(q*vec2(90.,170.))+floor(T*9.));c+=step(.992,sp)*.16*exp(-abs(q.x-.05)*4.);
      c+=.012*fbm(q*vec2(12.,80.));
    }
  }
  if(C.w>.01){
    // office wall at night: street light through a blind
    vec2 q=p-vec2(C.x+.10+.05*sin(T*.07),.03);q.y+=q.x*.20;q.x+=q.y*.12;
    float slat=smoothstep(-.25,.35,sin(q.y*62.)),soft=.012+.02*abs(q.x);
    float win=smoothstep(.40+soft,.40-soft,abs(q.x))*smoothstep(.41+soft,.41-soft,abs(q.y));
    win*=1.-.85*smoothstep(.016+soft*.4,.010,abs(q.x+.02));
    win*=1.-.6*smoothstep(.006,.002,abs(q.x-.26))-.6*smoothstep(.006,.002,abs(q.x+.29));
    float w=fbm(p*5.);
    vec3 o=vec3(.040,.041,.045)*(.7+.6*w)*(1.1-.5*length(p));
    o+=vec3(.86,.83,.74)*win*slat*(.20+.10*w)*(1.-.6*B);
    c=mix(c,o,smoothstep(0.,1.,C.w));
  }
  return c;
}`},
western:{
shots:{title:[.36,-.20,1,0],card:[0,-.34,1.15,.36],numbers:[.72,-.36,.9,.42],versus:[.46,.16,.8,.2],cards:[-.62,-.40,.9,.62],shot:[.7,-.34,.9,.7],list:[.68,-.38,.85,.8],credits:[0,-.34,1,1]},
code:`
float mesa(float x,float f,float s){float n=n2(vec2(x*f+s,s));
  return smoothstep(.50,.545,n)*.62+smoothstep(.62,.65,n)*.22+smoothstep(.18,.52,n)*.30+(fbm(vec2(x*f*9.,s))-.5)*.09;}
vec3 film(vec2 p){
  float k=C.w,hy=C.y,y=p.y-hy;
  vec2 S=vec2(C.x,hy+(.165-.36*k)*C.z);float sr=.150*C.z,sd=length(p-S);
  vec3 lo=mix(vec3(1.,.64,.36),vec3(.40,.15,.21),k),mi=mix(vec3(.80,.27,.21),vec3(.16,.075,.15),k),hi=mix(vec3(.23,.07,.13),vec3(.045,.028,.065),k);
  float v=clamp(y/.85,0.,1.);
  vec3 sky=mix(lo,mi,smoothstep(0.,.36,v));sky=mix(sky,hi,smoothstep(.22,.95,v));
  // long clouds, lit from below
  float cl=fbm(vec2(p.x*1.3+T*.006,y*8.)+fbm(p*2.)*.7),cm=smoothstep(.50,.78,cl)*smoothstep(.02,.16,y)*smoothstep(.85,.35,y);
  float under=fbm(vec2(p.x*1.3+T*.006,(y-.018)*8.)+fbm(p*2.)*.7);
  sky=mix(sky,mix(mi*.55,lo*1.08,clamp((cl-under)*5.+.42,0.,1.)),cm*(.72-.3*k));
  sky+=vec3(1.,.50,.24)*(.42*exp(-sd*4.2)+.20*exp(-sd*1.6))*(1.-k);
  vec2 g=p*46.,gi=floor(g);float h=h1(gi);
  sky+=k*k*step(.86,h)*pow(fract(h*77.),4.)*smoothstep(.12,.0,length(fract(g)-.5-(vec2(h1(gi+2.),h1(gi+5.))-.5)*.6))*vec3(1.,.93,.86)*smoothstep(.1,.4,y)*1.5;
  float sun=smoothstep(sr+.0022,sr-.0022,sd);
  vec3 disc=mix(vec3(1.,.55,.25),vec3(1.,.90,.62),smoothstep(-sr,sr,p.y-S.y));
  sky=mix(sky,disc,sun*(1.-.35*cm));
  vec3 c=sky;
  // three rows of table mountains, paler with distance
  for(int i=0;i<3;i++){
    float f=float(i),x=p.x+M.x*.006*f-C.x*(.35+.25*f)+f*2.35+.55,sc=(.17+.055*f)*C.z,fr=2.4-.45*f;
    float gap=mix(.16,1.,smoothstep(.10,.46,abs(p.x-C.x)/C.z));
    float m=mesa(x,fr,f*5.3+1.7)*sc*mix(1.,gap,step(.5,f)),dx=mesa(x+.012,fr,f*5.3+1.7)*sc-mesa(x-.012,fr,f*5.3+1.7)*sc;
    vec3 far=mix(mi,lo,.34),near=mix(vec3(.30,.09,.12),vec3(.07,.035,.07),k);
    vec3 b=mix(far,near,.30+.32*f);
    float face=clamp(-dx*sign(p.x-C.x)*-16.,-.6,1.);
    float st=n2(vec2(x*2.,y*150./C.z))*.6+n2(vec2(x*30.,y*22.))*.4;
    b*=.84+.30*st;b+=lo*face*.17*(1.-.6*k)*step(.01,y);
    b=mix(b,mix(lo,mi,.45),exp(-y*26.)*(.52-.14*f));
    c=mix(c,b,smoothstep(.0016,-.0016,y-m));
  }
  // the plain, with the line running to the sun
  if(y<0.){
    float z=.34/(-y+.0008),X=(p.x-C.x)*z/.34/2.6,e=z*.0016;
    vec3 sand=mix(mix(vec3(.62,.24,.17),vec3(.20,.085,.12),k),mix(vec3(.17,.055,.09),vec3(.045,.024,.05),k),smoothstep(.0,.42,-y));
    float sc=fbm(vec2(X*5.,z*2.2)),bush=smoothstep(.60,.70,fbm(vec2(X*2.3+9.,z*1.3)))*smoothstep(.55,.9,abs(X));
    c=sand*(.72+.55*sc);c=mix(c,sand*.35,bush*.75);
    c+=vec3(1.,.48,.22)*.42*(1.-k)*exp(y*7.)*exp(-abs(p.x-C.x)*3.2);
    float bed=smoothstep(.40,.30,abs(X)+.05*(sc-.5));c=mix(c,sand*.55,bed*.7);
    float tie=smoothstep(.30-e*8.,.36+e*8.,abs(fract(z*3.2)-.5));tie=mix(tie,.5,smoothstep(3.,8.,z));
    c=mix(c,vec3(.085,.032,.05)*(1.-.4*k),(1.-tie)*step(abs(X),.255)*.9);
    float rl=smoothstep(.013+e,.006,abs(abs(X)-.17));
    c=mix(c,mix(vec3(1.,.66,.40),vec3(.42,.27,.32),k)*(.45+.65*exp(y*5.)),rl);
  }
  // telegraph poles on the right of the line
  float ink=0.;vec2 o=p-vec2(C.x,hy);
  for(int j=0;j<9;j++){
    float z=.46+float(j)*.62,s=1./z;vec2 b=o-vec2(.36*s,-.34*s*.34/.34*.36);
    float hgt=.40*s,w=.0052*s+.0006;
    float a=max(abs(b.x)-w*(1.-.25*b.y/hgt),max(-b.y,b.y-hgt));
    a=min(a,max(abs(b.x)-.052*s,abs(b.y-hgt*.90)-.0036*s));a=min(a,max(abs(b.x)-.040*s,abs(b.y-hgt*.80)-.0030*s));
    ink=max(ink,smoothstep(.0012,-.0008,a)*(1.-.07*float(j)));
  }
  if(o.x>.055){float z=.36/o.x,f=fract((z-.46)/.62);
    for(int w=0;w<2;w++){float yy=(-.1224+.40*(.915-.10*float(w))-.05*(1.-(2.*f-1.)*(2.*f-1.)))/z;ink=max(ink,smoothstep(.0021,.0004,abs(o.y-yy))*.8*step(.3,z));}}
  c=mix(c,mix(vec3(.12,.035,.065),vec3(.03,.016,.035),k),ink);
  // dust in the wind; a cut kicks up more
  c=mix(c,lo,smoothstep(.45,.9,fbm(vec2(p.x*1.7-T*.10,p.y*5.+T*.01)))*exp(-abs(y+.05)*8.)*(.16+.4*B)*(1.-.55*k));
  return c;
}`},
dojo:{
shots:{title:[.40,.10,1,0],card:[0,.9,.8,1],numbers:[.74,.30,.62,0],versus:[.52,.33,.42,0],cards:[-.70,.40,.5,0],shot:[.75,.35,.5,0],list:[.78,.24,.8,0],credits:[0,.12,1.15,0]},
phone:{card:[0,.9,.46,1]},
code:`
float ridge(float x,float s){return fbm(vec2(x*1.5+s,s*3.1))*.62+.24*(1.-abs(2.*n2(vec2(x*2.3+s*2.,s))-1.))+.05*fbm(vec2(x*16.,s));}
vec3 film(vec2 p){
  float fib=fbm(p*vec2(9.,60.))*.5+fbm(p.yx*vec2(14.,90.)+7.)*.5,blot=fbm(p*3.1+2.);
  vec3 paper=vec3(.958,.956,.940)-.040*fib-.022*blot,ink=vec3(.075,.080,.092);
  vec3 c=paper;
  // the sun: one press of red pigment
  float sr=.235*C.z,sd=length(p-C.xy)+(fbm(p*26.)-.5)*.006;
  vec3 red=vec3(.800,.115,.090)*(.93+.16*fbm(p*7.))+.10*smoothstep(.62,.8,fbm(p*vec2(60.,50.)));
  c=mix(c,c*red/.93,smoothstep(sr+.0025,sr-.0025,sd)*(1.-smoothstep(.0,.5,C.w)));
  // ink mountains: dark at the ridge, washed out into mist below
  float low=1.-.9*smoothstep(0.,1.,C.w);
  for(int i=0;i<4;i++){
    float f=float(i),x=p.x+M.x*.008*f-C.x*(.10+.13*f);
    float side=.10+.26*exp(-pow((p.x-C.x-.12+.22*f)*(1.7+.2*f),2.));
    float h=-.47-.055*f+(ridge(x,f*4.7+2.3)*(.62-.07*f)+.09)*(.42+side*2.1)*(.35+.65*low);
    float d=h-p.y+(fbm(p*vec2(40.,24.)+f)-.5)*.010;
    float wash=.30+.70*exp(-d*(7.-f*.9)),grain=.62+.62*fbm(vec2(x*7.+d*9.,d*5.+f*3.));
    float edge=smoothstep(-.0016,.0030+.004*f,d);
    float dens=edge*wash*grain*(.20+.215*f);
    float mist=smoothstep(.10,.34,d+.10*(fbm(vec2(x*2.6+T*.018,f))-.5));
    c=mix(c,paper*.985,edge*(.55+.35*mist)*(1.-.12*f));
    c=mix(c,ink,clamp(dens*(1.-.80*mist),0.,.93));
  }
  // one pine on the near ridge
  vec2 b=(p-vec2(C.x-.215,-.262+.02*C.y))/.92;
  if(C.w<.5&&C.z>.9&&C.x>.1){
    float tx=.028*sin(b.y*17.+.5)+.10*b.y,w=.0105*(1.-b.y*2.1)+.002*fbm(b*70.);
    float tr=smoothstep(.0015,-.0015,max(abs(b.x-tx)-w,max(-.16-b.y,b.y-.300)))*smoothstep(-.13,.02,b.y);
    float br=smoothstep(.0014,-.0012,max(abs(b.y-.135-.30*(b.x-tx)*step(tx,b.x)+.10*(b.x-tx)*step(b.x,tx))-.0042,max(-.105-b.x,b.x-.155)));
    float lf=0.;
    for(int j=0;j<6;j++){float f=float(j);
      vec2 o=j==0?vec2(.050,.315):j==1?vec2(-.040,.262):j==2?vec2(.130,.232):j==3?vec2(-.100,.162):j==4?vec2(.165,.172):vec2(.030,.212);
      vec2 s=j==0?vec2(.084,.032):j==1?vec2(.074,.027):j==2?vec2(.074,.027):j==3?vec2(.070,.024):j==4?vec2(.052,.016):vec2(.052,.016);
      vec2 e=(b-o-vec2(.0015*sin(T*.8+f),0.))/s;e.y=e.y<0.?e.y*2.0:e.y;
      float q=length(e)+(fbm(b*vec2(60.,85.)+f)-.5)*.85;
      lf=max(lf,smoothstep(1.02,.86,q)*(.80+.25*fbm(b*110.)));}
    c=mix(c,ink,clamp(max(max(tr,br)*.93,lf),0.,.96));
  }
  // three birds
  for(int j=0;j<3;j++){float f=float(j);vec2 o=p-vec2(C.x-.36+.052*f+.006*T*.2,.315+.026*sin(f*2.2))-vec2(0.,.0);float s=.016+.005*f;
    float w=abs(o.x)/s,yy=(1.0+.25*sin(T*2.+f*2.))*s*(sqrt(max(w,0.))-.62*w);
    c=mix(c,ink,smoothstep(.0021,.0006,abs(o.y-yy))*step(w,1.)*.85*(1.-C.w)*step(.1,C.x)*step(.9,C.z));}
  // the brush circle paints itself
  if(C.w>.01){
    vec2 q=(p-vec2(0.,.005))*.8/C.z;float a=fract((atan(q.x,q.y)+2.55)/6.28318),r=length(q*vec2(.80,1.));
    float R0=.338+.012*sin(a*9.)+.010*a,w=.027*(1.15-.62*a)*smoothstep(0.,.03,a)*(1.+.25*fbm(vec2(a*20.,3.)));
    float d=(r-R0)/w,hair=n2(vec2(d*9.+30.,a*7.))*.6+n2(vec2(d*15.,a*11.))*.4;
    float dry=smoothstep(.12,.95,a),s=smoothstep(1.,.86,abs(d)+(fbm(p*50.)-.5)*.25)*smoothstep(dry*.62-.10,dry*.62+.12,hair);
    c=mix(c,ink,s*step(a,C.w*.965)*(.95-.12*dry));
    float sp=smoothstep(.0045,.003,length(q-vec2(-.40,-.35)))+smoothstep(.003,.0018,length(q-vec2(-.425,-.31)));
    c=mix(c,ink,min(sp,1.)*.85*step(.9,C.w));
  }
  return c;
}`},
chisel:{
shots:{title:[.44,.0,.29,0],card:[.46,.0,.31,1],numbers:[.72,-.18,.27,3],versus:[.60,.29,.13,2],cards:[.62,.33,.11,0],shot:[.80,.1,.27,3],list:[.62,.31,.14,3],credits:[-.66,.0,.24,3]},
phone:{title:[0,.17,.17,0],card:[0,-.20,.17,1],versus:[.08,.36,.075,2],cards:[.12,.40,.05,0],list:[.08,.36,.075,3],credits:[0,.36,.07,3]},
code:`
// One stone, cut by flat planes. Mood 0 raw block, 1 first big cut, 2 rough form, 3 finished.
vec2 e1,e2;vec3 nn;float id;
void plane(vec3 o,vec3 d,vec3 n,float h,float k){
  float v=dot(n,d),t=(h-dot(n,o))/v;
  if(v<0.){if(t>e1.x){e1.y=e1.x;e1.x=t;nn=n;id=k;}else e1.y=max(e1.y,t);}else e2.x=min(e2.x,t);
}
void block(vec3 o,vec3 d){
  e1=vec2(-99.);e2=vec2(99.);float s=mix(.86,1.1,smoothstep(2.,3.,C.w));
  plane(o,d,vec3(1.,0.,0.),s,0.);plane(o,d,vec3(-1.,0.,0.),s,0.);plane(o,d,vec3(0.,1.,0.),s,0.);
  plane(o,d,vec3(0.,-1.,0.),s,0.);plane(o,d,vec3(0.,0.,1.),s,0.);plane(o,d,vec3(0.,0.,-1.),s,0.);
}
vec3 stone(vec3 o,vec3 d,float m){
  vec3 q=o+d*e1.x;float cutf=step(.5,id),fine=smoothstep(2.,3.,m)*cutf;
  vec3 a=abs(nn);vec2 uv=a.x>.6?q.yz:a.y>.6?q.xz:q.xy;
  float g=fbm(uv*3.4+7.),g2=fbm(uv*15.+3.),rough=mix(1.,.30,cutf)*(1.-.8*fine);
  vec3 n=normalize(nn+(vec3(g,g2,fbm(uv*9.+20.))-.5)*rough*1.1);
  float key=max(dot(n,normalize(vec3(-.55,.75,-.6))),0.),fill=max(dot(n,normalize(vec3(.9,-.1,-.3))),0.);
  vec3 c=mix(vec3(.30,.34,.38),vec3(.74,.78,.80),cutf)*(.07+.95*key+.16*fill)*(1.-rough*.75*(1.-g2)*(.4+g));
  float spec=pow(max(dot(reflect(d,n),normalize(vec3(-.45,.8,-.5))),0.),mix(8.,50.,fine));
  c+=vec3(.9,.95,1.)*spec*(.10+.8*fine)*mix(.3,1.,cutf);
  // the part that matters glows through every fresh face
  float r=length(cross(-o,d));
  vec3 hot=mix(vec3(1.,.30,.10),vec3(1.,.74,.42),exp(-r*r*16.));
  c=mix(c,hot,cutf*(.90*exp(-r*r*mix(6.5,3.6,fine)))*(.86+.14*sin(T*1.3)));
  c+=mix(vec3(.5,.58,.62),vec3(1.,.72,.5),cutf)*.40*smoothstep(.05,.0,(e1.x-e1.y)*.55);
  return c;
}
vec3 film(vec2 p){
  float m=C.w;vec2 q=(p-C.xy)/C.z;q+=vec2(sin(T*70.),cos(T*83.))*.05*B*B;
  float l=length(q);
  vec3 c=vec3(.050,.082,.106)*(1.15-.55*length(p-vec2(-.2,.15)))+vec3(.10,.17,.21)*exp(-l*l*.32)*.75;
  c+=vec3(1.,.34,.12)*.13*smoothstep(.4,1.,m)*exp(-l*1.0);
  float y=.55+.30*sin(T*.22)+M.x*.5,x=.42-M.y*.3,cy=cos(y),sy=sin(y),cx=cos(x),sx=sin(x);
  mat3 rot=mat3(cy,0.,-sy,0.,1.,0.,sy,0.,cy)*mat3(1.,0.,0.,0.,cx,sx,0.,-sx,cx);
  vec3 o=rot*vec3(0.,0.,-7.),d=rot*normalize(vec3(q,7.));
  float a1=smoothstep(.15,.9,m),a2=smoothstep(1.1,2.,m),a3=smoothstep(2.,3.,m);
  vec3 big=normalize(vec3(.55,.62,-.56));float bd=mix(mix(.42,.62,a2),.80,a3);
  // the piece that was cut off slides away, then is gone
  float gone=smoothstep(1.15,1.6,m);
  if(a1>.0&&gone<1.){
    vec3 s=o-big*(.50*a1+2.*gone);block(s,d);plane(s,d,-big,-.42,1.);
    float hit=step(e1.x,e2.x);
    if(hit>.5){vec3 k=stone(s,d,0.);id=0.;c=mix(c,mix(k,stone(s,d,0.),.75)*.62,(1.-gone)*a1);}
  }
  block(o,d);plane(o,d,big,mix(1.6,bd,step(.001,a1)),1.);
  for(int i=0;i<26;i++){
    float f=float(i),z=1.-(f+.5)/13.,w=f*2.39996,r=sqrt(1.-z*z),k=mod(f*7.,26.);
    vec3 n=vec3(cos(w)*r,z,sin(w)*r);
    float h=mix(1.6,.74+.20*h1(vec2(f,3.)),k<9.?a2:0.);
    plane(o,d,n,mix(h,.80,a3),2.+f);
  }
  if(e1.x<e2.x)c=stone(o,d,m);
  // chips fly at every strike
  for(int i=0;i<16;i++){
    float f=float(i),w=h1(vec2(f,1.))*6.283,v=.7+2.2*h1(vec2(f,2.)),t=1.-B;
    vec2 at=vec2(cos(w),sin(w))*(.7+v*t)-vec2(0.,1.5*t*t),k=q-at;
    float s=w+t*9.;k=mat2(cos(s),-sin(s),sin(s),cos(s))*k;
    float sz=.022+.05*h1(vec2(f,4.));
    c=mix(c,mix(vec3(.75,.8,.82),vec3(1.,.45,.18),step(.6,h1(vec2(f,5.)))),smoothstep(sz,sz*.7,abs(k.x)+abs(k.y)*1.7)*smoothstep(.02,.3,B));
  }
  return c;
}`}
};
