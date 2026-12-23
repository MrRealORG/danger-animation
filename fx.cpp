// Danger Animation 0.3 effects. Particles, beams, ribbons, sigils, debris and post shaders.
// Everything here is a pure function of scene time, so seeking and resuming stay exact.
#include <cmath>
#include <cstdint>
#include <cstring>
#include <algorithm>
#include <vector>
using namespace std;
extern "C" int solid_at(int x,int y,int z);
namespace fx{
struct V{float x,y,z;
 V operator+(V q)const{return {x+q.x,y+q.y,z+q.z};} V operator-(V q)const{return {x-q.x,y-q.y,z-q.z};}
 V operator*(float f)const{return {x*f,y*f,z*f};} V operator*(V q)const{return {x*q.x,y*q.y,z*q.z};}
 float dot(V q)const{return x*q.x+y*q.y+z*q.z;} float len()const{return sqrtf(dot(*this));}
 V unit()const{return *this*(1/max(len(),1e-9f));} V cross(V q)const{return {y*q.z-z*q.y,z*q.x-x*q.z,x*q.y-y*q.x};}
};
static inline V rd(const float*p){return {p[0],p[1],p[2]};}
static inline float sat(float x){return x<0?0:x>1?1:x;}
static inline float lerp(float a,float b,float k){return a+(b-a)*k;}
static inline V mix(V a,V b,float k){return a+(b-a)*k;}
static inline float sst(float a,float b,float x){float t=sat((x-a)/(b-a));return t*t*(3-2*t);}
static inline float fract(float x){return x-floorf(x);}
static inline uint32_t h32(uint32_t a){a^=a>>16;a*=0x7feb352du;a^=a>>15;a*=0x846ca68bu;return a^(a>>16);}
struct Rng{uint32_t s;Rng(uint32_t a,uint32_t b):s(h32(a*2654435761u^h32(b+0x9e3779b9u))){} float u(){s=h32(s+0x9e3779b9u);return (s>>8)*(1.f/16777216.f);} float n(){return u()*2-1;}};
static inline float vn(int x,int y,int z){return (h32(uint32_t(x)*374761393u^uint32_t(y)*668265263u^uint32_t(z)*2147483647u)>>8)*(1.f/16777216.f);}
static float noise2(float x,float y,int k){
 int i=floorf(x),j=floorf(y);float u=x-i,v=y-j;u=u*u*(3-2*u);v=v*v*(3-2*v);
 return lerp(lerp(vn(i,j,k),vn(i+1,j,k),u),lerp(vn(i,j+1,k),vn(i+1,j+1,k),u),v);
}
static float fbm(float x,float y,int k,int o=3){float s=0,a=.55f;for(int i=0;i<o;i++){s+=a*noise2(x,y,k+i);x*=2.1f;y*=2.1f;a*=.5f;}return s;}
struct View{V eye,f,r,u;float lens;int W,H;
 View(const float*c,int w,int h):eye(rd(c)),f(rd(c+3)),r(rd(c+6)),u(rd(c+9)),lens(c[12]),W(w),H(h){}
 bool project(V p,float&x,float&y,float&z)const{V q=p-eye;z=q.dot(f);if(z<.08f)return false;x=W*.5f+lens*q.dot(r)/z;y=H*.5f-lens*q.dot(u)/z;return true;}
 V dir(float x,float y)const{return f+r*((x-W*.5f)/lens)+u*((H*.5f-y)/lens);}
};

// ---- particles -----------------------------------------------------------
struct Emitter{ // Mirrored by particles.FIELDS
 float kind,add,seed,start,duration,rate,count,life,lifeVar,shape,sx,sy,sz,dx,dy,dz,spread,speed,speedVar,radial,
  gravity,drag,wx,wy,wz,turb,turbFreq,swirl,size0,size1,size2,sizeVar,stretch,spin,pixel,collide,bounce,fadeIn,fadeOut,alpha,
  soft,c[12],wrap,flicker,path,pathCount,pathStart,pathStep,lit,vary,face,floorY;
};
struct Draw{float z,x,y,sx,sy,ca,sa,a;V c;int kind,seed;float add,pixel,soft,k;};
static const uint8_t GLYPH[8][8]={
 {0x00,0x66,0xff,0xff,0xff,0x7e,0x3c,0x18},{0x3c,0x7e,0xdb,0xdb,0xff,0x66,0x7e,0x5a},
 {0x0e,0x0f,0x09,0x08,0x08,0x78,0xf8,0x70},{0x3c,0x7e,0xe7,0xc3,0xc3,0xe7,0x7e,0x3c},
 {0x18,0x18,0x18,0xff,0x7e,0x3c,0x7e,0xc3},{0x0c,0x18,0x30,0x7e,0x0c,0x18,0x30,0x20},
 {0x18,0x18,0x18,0xff,0xff,0x18,0x18,0x18},{0x81,0xc3,0x66,0x3c,0x3c,0x66,0xc3,0x81}};
static V stop(const float*c,float k){k=sat(k)*3;int i=min(2,int(k));return mix(rd(c+3*i),rd(c+3*i+3),k-i);}
static V turbulence(V p,float t,float f,float s){
 p=p*f;return {sinf(p.y*1.7f+t*1.3f+s)+.5f*sinf(p.z*3.1f-t*2.1f+s*2),.6f*sinf(p.z*1.9f+t*.9f+s*3)+.4f*sinf(p.x*2.7f+t*1.7f),sinf(p.x*1.6f-t*1.1f+s*1.7f)+.5f*sinf(p.y*2.9f+t*1.9f+s)};
}
static V pathAt(const Emitter&e,const float*paths,float t){
 int n=max(1,int(e.pathCount));float k=e.pathStep>0?(t-e.pathStart)/e.pathStep:0;k=min(max(k,0.f),float(n-1));
 int i=min(max(n-2,0),int(k));const float*p=paths+3*int(e.path);
 return n==1?rd(p):mix(rd(p+3*i),rd(p+3*i+3),k-i);
}
static void emit(const Emitter&e,const float*paths,const View&v,float t,V ambient,vector<Draw>&out){
 if(t<e.start)return;
 bool burst=e.duration<=0;int total=int(e.count);if(total<1)return;
 float maxLife=e.life*(1+e.lifeVar);int lo=0,hi=total;
 if(!burst){
  hi=min(hi,int(floorf((t-e.start)*e.rate))+1);hi=min(hi,int(ceilf(e.duration*e.rate)));
  lo=max(0,int(floorf((t-e.start-maxLife)*e.rate)));
 }
 for(int i=lo;i<hi;i++){
  Rng r(uint32_t(e.seed),uint32_t(i));
  float born=burst?e.start+r.u()*max(0.f,-e.duration):e.start+(i+r.u()*.9f)/e.rate;
  float life=e.life*(1+e.lifeVar*r.n()),a=t-born;
  if(a<0||a>=life)continue;
  float k=a/life;V base=pathAt(e,paths,e.wrap>0?t:born),off{};
  float ang=r.u()*6.2831853f,cz=r.n(),rr=r.u();
  switch(int(e.shape)){
   case 1:{float q=cbrtf(rr),s=sqrtf(1-cz*cz);off={s*cosf(ang)*q*e.sx,cz*q*e.sy,s*sinf(ang)*q*e.sz};break;}
   case 2:off={cosf(ang)*e.sx,r.n()*e.sy,sinf(ang)*e.sz};break;
   case 3:off={r.n()*e.sx,r.n()*e.sy,r.n()*e.sz};break;
   case 4:{float q=sqrtf(rr);off={cosf(ang)*q*e.sx,r.n()*e.sy,sinf(ang)*q*e.sz};break;}
   case 5:{float s=sqrtf(1-cz*cz);off={s*cosf(ang)*e.sx,cz*e.sy,s*sinf(ang)*e.sz};break;}
   default:r.u();
  }
  V dir=V{e.dx,e.dy,e.dz}+V{r.n(),r.n(),r.n()}*e.spread;V outw=off.len()>1e-4f?off.unit():V{r.n(),r.n(),r.n()}.unit();
  V vel=dir*(e.speed*(1+e.speedVar*r.n()))+outw*(e.radial*(1+e.speedVar*r.n()));
  V p=base+off,cur=vel;float phase=r.u()*6.28f;bool rest=false;
  if(e.collide>0){
   // Sparks, rubble and rain test the voxel world, so they bounce off real blocks.
   const float dt=1/60.f;int n=min(720,int(a/dt));float damp=expf(-e.drag*dt);
   for(int s=0;s<=n;s++){
    float h=s==n?a-n*dt:dt;cur=(cur+V{e.wx*.5f,-e.gravity,e.wz*.5f}*h)*(s==n?1:damp);
    V q=p+cur*h;
    if(solid_at(floorf(q.x),floorf(q.y),floorf(q.z))){
     bool X=solid_at(floorf(q.x),floorf(p.y),floorf(p.z)),Y=solid_at(floorf(p.x),floorf(q.y),floorf(p.z)),Z=solid_at(floorf(p.x),floorf(p.y),floorf(q.z));
     if(!X&&!Y&&!Z)Y=true;
     if(X)cur.x*=-e.bounce;if(Y){cur.y*=-e.bounce;cur.x*=.72f;cur.z*=.72f;}if(Z)cur.z*=-e.bounce;
     if(cur.len()<.35f){rest=true;break;}
    }else p=q;
   }
   if(rest)cur={0,0,0};
  }else{
   float q=e.drag>1e-3f?(1-expf(-e.drag*a))/e.drag:a;
   p=p+vel*q+V{e.wx,e.wy,e.wz}*a+V{0,-.5f*e.gravity*a*a*(e.drag>1e-3f?1/(1+e.drag*a*.6f):1),0};
   cur=vel*expf(-e.drag*a)+V{e.wx,e.wy-e.gravity*a,e.wz};
  }
  if(e.swirl!=0){V q=p-base;float s=e.swirl*a,c=cosf(s),d=sinf(s);p=base+V{q.x*c-q.z*d,q.y,q.x*d+q.z*c};cur=V{cur.x*c-cur.z*d-e.swirl*q.z,cur.y,cur.x*d+cur.z*c+e.swirl*q.x};}
  if(e.turb>0)p=p+turbulence(base+off,t,e.turbFreq,phase)*(e.turb*min(a,1.6f));
  if(e.wrap>0){ // Weather: an endless field that follows the camera.
   V q=p-base;q={(fract(q.x/(2*e.sx)+.5f)-.5f)*2*e.sx,(fract(q.y/(2*e.sy)+.5f)-.5f)*2*e.sy,(fract(q.z/(2*e.sz)+.5f)-.5f)*2*e.sz};
   p=base+q;if(solid_at(floorf(p.x),floorf(p.y),floorf(p.z)))continue;
  }
  if(p.y<e.floorY)continue;
  float x,y,z;if(!v.project(p,x,y,z)||z<.25f)continue;
  float size=(k<.5f?lerp(e.size0,e.size1,k*2):lerp(e.size1,e.size2,k*2-1))*(1+e.sizeVar*r.n());
  float px=v.lens*size/z;if(px<.02f)continue;
  Draw d;d.z=z;d.x=x;d.y=y;d.sx=d.sy=px;float th=e.spin*a*(r.u()<.5f?-1:1)+(e.spin!=0?phase:0);
  if(e.stretch>0){
   V q=cur-v.f*cur.dot(v.f);float vx=q.dot(v.r),vy=-q.dot(v.u),m=sqrtf(vx*vx+vy*vy);
   if(m>1e-4f)th=atan2f(vy,vx);d.sx=px*(1+e.stretch*m);
   d.sx=min(d.sx,v.H*.6f);
  }
  float al=e.alpha;if(e.fadeIn>0)al*=sat(k/e.fadeIn);if(e.fadeOut>0)al*=sat((1-k)/e.fadeOut);
  if(e.flicker>0)al*=1-e.flicker*(.5f+.5f*sinf(t*(11+7*rr)+phase*5));
  al*=e.wrap>0?sat((z-.7f)*.9f):sat((z-.25f)*2.5f);
  // Sub-pixel sprites keep a minimum footprint and trade it for opacity.
  if(d.sy<.75f){al*=d.sy/.75f;d.sy=.75f;d.sx=max(d.sx,.75f);}
  if(al<.003f)continue;
  V c=stop(e.c,k);if(e.vary>0){float q=e.vary;c=c*V{1+q*(vn(i,1,7)-.5f)*2,1+q*(vn(i,2,7)-.5f)*2,1+q*(vn(i,3,7)-.5f)*2};c={max(c.x,0.f),max(c.y,0.f),max(c.z,0.f)};}
  if(e.lit>0)c=mix(c,c*ambient,e.lit);
  d.ca=cosf(th);d.sa=sinf(th);d.a=al;d.c=c;d.kind=int(e.kind);d.add=e.add;d.pixel=e.pixel;d.soft=max(e.soft,.001f);d.k=k;d.seed=int(h32(i*31+int(e.seed)))&0xffff;
  if(d.kind==8||d.kind==14)d.sy*=.25f+.75f*abs(cosf(a*(3+4*rr)+phase)); // tumbling
  out.push_back(d);
 }
}
// Returns opacity and may push the colour towards white for hot cores.
static inline float sprite(const Draw&d,float u,float v,float&hot){
 float r2=u*u+v*v,r=sqrtf(r2);hot=0;
 switch(d.kind){
  case 0:{float a=sat(1-r);hot=sst(.35f,0,r)*.6f;return expf(-4.2f*r2)*sst(0,.25f,a);}
  case 1:return 1;
  case 2:{float n=fbm(u*1.6f+d.seed*.13f,v*1.6f-d.k*1.7f,d.seed&255);return sst(1.f,.25f,r+.95f*(n-.5f));}
  case 3:{float w=v*.5f+.5f,n=fbm(u*2.2f+d.seed*.7f,v*1.7f+d.k*4.f,d.seed&255);float b=abs(u)/(.12f+.82f*sqrtf(sat(w))*sst(1.02f,.62f,w));float a=sst(1.05f,.35f,b+.75f*(n-.45f))*sst(-1.f,-.5f,v+n*.6f);hot=a*sst(.75f,.1f,b)*sst(.1f,.8f,w)*.75f;return a;}
  case 4:{float a=powf(sat(1-abs(u)),1.4f)*expf(-v*v*7);hot=a*sst(.45f,0,abs(v));return a;}
  case 5:{float q=(r-.80f)/.09f;hot=expf(-q*q*4)*.5f;return expf(-q*q)*sst(1,.9f,r);}
  case 6:{float s=powf(sat(1-abs(u)),3)*expf(-abs(v)*16)+powf(sat(1-abs(v)),3)*expf(-abs(u)*16)+.7f*expf(-r2*22);hot=sst(.25f,0,r);return min(1.f,s);}
  case 7:{float th=atan2f(v,u),f=abs(fract(th*.95493f)-.5f);float arm=expf(-f*r*26)*sst(1,.7f,r),br=expf(-abs(r-.55f)*16)*sst(.34f,.5f,f);return min(1.f,arm+br*.8f+expf(-r2*26));}
  case 8:{float w=.62f*(1-u*u)*(1+.35f*u);hot=0;return abs(v)<w?.94f:0;}
  case 9:return r<1?.95f*(1-.25f*sat(r)):0;
  case 10:{float rim=sst(.72f,.96f,r)*sst(1,.96f,r),hl=expf(-((u+.4f)*(u+.4f)+(v+.42f)*(v+.42f))*30);hot=hl;return min(1.f,rim*.75f+hl+.06f*(r<.96f));}
  case 11:{int x=int((u*.5f+.5f)*5),y=int((v*.5f+.5f)*5);x=x>2?4-x:x;return x>=0&&y>=0&&y<5&&(h32(d.seed*77+y*3+x)&3)?1:0;}
  case 12:return 1;
  case 13:{float a=abs(u)+abs(v)*(.7f+.3f*vn(d.seed,1,1))+.25f*u*v;hot=a<.45f?.35f:0;return a<.85f?.95f:0;}
  case 14:return 1;
  default:{int g=d.kind-20;if(g<0||g>7)return 0;int x=min(7,max(0,int((u*.5f+.5f)*8))),y=min(7,max(0,int((v*.5f+.5f)*8)));return GLYPH[g][y]>>(7-x)&1;}
 }
}
static void raster(vector<Draw>&ds,int W,int H,float*out,const float*depth,float expo){
 stable_sort(ds.begin(),ds.end(),[](const Draw&a,const Draw&b){return a.z>b.z;});
 const int band=24,nb=(H+band-1)/band;vector<vector<int>> bins(nb);
 for(int i=0;i<int(ds.size());i++){
  const Draw&d=ds[i];float ey=abs(d.sa)*d.sx+abs(d.ca)*d.sy+1;int a=int(floorf((d.y-ey)/band)),b=int(floorf((d.y+ey)/band));
  for(int j=max(0,a);j<=min(nb-1,b);j++)bins[j].push_back(i);
 }
 const float K=255*expo;
 #pragma omp parallel for schedule(dynamic,1)
 for(int q=0;q<nb;q++)for(int i:bins[q]){
  const Draw&d=ds[i];float ex=abs(d.ca)*d.sx+abs(d.sa)*d.sy+1,ey=abs(d.sa)*d.sx+abs(d.ca)*d.sy+1;
  int x0=max(0,int(d.x-ex)),x1=min(W-1,int(d.x+ex)),y0=max(q*band,int(d.y-ey)),y1=min(min(H,(q+1)*band)-1,int(d.y+ey));
  bool crisp=d.kind==1||d.kind==12||d.kind==14||d.kind==8||d.kind==9||d.kind==11||d.kind==13||d.kind>=20;
  float ix=1/d.sx,iy=1/d.sy;V col=d.c*K;col=col*col;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
   float z=depth?depth[y*W+x]:1e9f;if(z<=d.z)continue;
   float px=x+.5f-d.x,py=y+.5f-d.y,u=(px*d.ca+py*d.sa)*ix,v=(-px*d.sa+py*d.ca)*iy;
   float cover=1;
   if(abs(u)>1||abs(v)>1){if(!crisp)continue;cover=sat((1-abs(u))*d.sx+.5f)*sat((1-abs(v))*d.sy+.5f);if(cover<=0)continue;u=min(max(u,-.999f),.999f);v=min(max(v,-.999f),.999f);}
   else if(crisp)cover=sat((1-abs(u))*d.sx+.5f)*sat((1-abs(v))*d.sy+.5f);
   if(d.pixel>0){float n=d.pixel;u=(floorf((u*.5f+.5f)*n)+.5f)/n*2-1;v=(floorf((v*.5f+.5f)*n)+.5f)/n*2-1;}
   float hot,a=sprite(d,u,v,hot)*d.a*cover*sat((z-d.z)/d.soft);if(a<.002f)continue;
   float*o=out+3*(y*W+x);V c=col;
   if(hot>0){float w=max(col.x,max(col.y,col.z));c=mix(col,mix(V{w,w,w},col,.35f),hot*(d.add>0?.7f:.2f));}
   if(d.kind==2){float s=.72f+.42f*sat(.5f-v*.5f);c=c*s;}
   float keep=1-a*(1-d.add);
   o[0]=o[0]*keep+c.x*a;o[1]=o[1]*keep+c.y*a;o[2]=o[2]*keep+c.z*a;
  }
 }
}

// ---- lightning and lasers ------------------------------------------------
struct Beam{float a[3],b[3],width,jitter,segments,rate,branches,c[3],power,seed,kind,taper;};
static void strand(const View&v,const vector<V>&pts,float width,V c,float power,float taper,float*out,const float*depth,float expo){
 int n=pts.size();vector<float> X(n),Y(n),Z(n);vector<char> ok(n);float mx=1e9,my=1e9,Mx=-1e9,My=-1e9,near=1e9;
 for(int i=0;i<n;i++){ok[i]=v.project(pts[i],X[i],Y[i],Z[i]);if(!ok[i])continue;float r=v.lens*width/Z[i]*7+3;mx=min(mx,X[i]-r);Mx=max(Mx,X[i]+r);my=min(my,Y[i]-r);My=max(My,Y[i]+r);near=min(near,Z[i]);}
 int x0=max(0.f,mx),x1=min(v.W-1.f,Mx),y0=max(0.f,my),y1=min(v.H-1.f,My);if(x1<x0||y1<y0)return;
 int w=x1-x0+1,h=y1-y0+1;vector<float> best(size_t(w)*h,0.f);
 for(int i=0;i+1<n;i++){
  if(!ok[i]||!ok[i+1])continue;
  float dx=X[i+1]-X[i],dy=Y[i+1]-Y[i],l2=max(dx*dx+dy*dy,1e-6f),r=v.lens*width/min(Z[i],Z[i+1])*7+3;
  int a0=max(x0,int(min(X[i],X[i+1])-r)),a1=min(x1,int(max(X[i],X[i+1])+r)),b0=max(y0,int(min(Y[i],Y[i+1])-r)),b1=min(y1,int(max(Y[i],Y[i+1])+r));
  #pragma omp parallel for if((a1-a0)*(b1-b0)>40000)
  for(int y=b0;y<=b1;y++)for(int x=a0;x<=a1;x++){
   float s=sat(((x+.5f-X[i])*dx+(y+.5f-Y[i])*dy)/l2),z=lerp(Z[i],Z[i+1],s);if(depth&&depth[y*v.W+x]<z-.02f)continue;
   float ux=x+.5f-X[i]-s*dx,uy=y+.5f-Y[i]-s*dy,q=(i+s)/(n-1),wd=max(.7f,v.lens*width/z*(1-taper*q)),d=sqrtf(ux*ux+uy*uy)/wd;
   float g=(expf(-d*d*1.6f)*1.7f+.30f/(1+d*d*.9f)*sst(7,3,d))*(1-taper*q*.6f);float&b=best[size_t(y-y0)*w+x-x0];b=max(b,g);
  }
 }
 V col=c*(255*expo);col=col*col;float w0=max(col.x,max(col.y,col.z));
 #pragma omp parallel for
 for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float g=best[size_t(y-y0)*w+x-x0]*power;if(g<=.001f)continue;V k=mix(col,V{w0,w0,w0},sat(g/power-.55f)*.85f);float*o=out+3*(y*v.W+x);o[0]+=k.x*g;o[1]+=k.y*g;o[2]+=k.z*g;}
}
static void bolt(const View&v,const Beam&b,float t,float*out,const float*depth,float expo){
 V A=rd(b.a),B=rd(b.b),d=B-A;float len=d.len();if(len<1e-4f||b.power<=0)return;
 V n=d.unit(),r=abs(n.y)<.9f?n.cross({0,1,0}).unit():n.cross({1,0,0}).unit(),u=r.cross(n);
 int seg=max(1,int(b.segments)),tick=int(floorf(t*max(b.rate,.01f)));vector<V> pts;
 for(int i=0;i<=seg;i++){
  float s=float(i)/seg,env=b.jitter*min(1.f,min(s,1-s)*6),x=0,y=0;
  if(b.kind==0)for(int o=1;o<=4;o++){float f=float(1<<o),g=1.f/o;x+=(noise2(s*f*1.7f,o*3.1f,int(b.seed)+tick*17)-.5f)*g*2;y+=(noise2(s*f*1.7f+9,o*5.3f,int(b.seed)+tick*17+5)-.5f)*g*2;}
  pts.push_back(A+d*s+(r*x+u*y)*(env*len*.22f));
 }
 float flick=b.kind==0?.72f+.5f*vn(tick,int(b.seed),3):1;
 strand(v,pts,b.width,rd(b.c),b.power*flick,b.taper,out,depth,expo);
 for(int k=0;k<int(b.branches);k++){
  Rng q(uint32_t(b.seed)+k*91,tick);int i=1+int(q.u()*(seg-2));if(i>=seg)i=seg-1;V p=pts[i];V w=(n*(.5f+q.u())+r*q.n()*1.3f+u*q.n()*1.3f).unit();float L=len*(.12f+.22f*q.u());vector<V> s;
  for(int j=0;j<=6;j++){float z=j/6.f;s.push_back(p+w*(L*z)+(r*q.n()+u*q.n())*(L*.12f*(j>0)));}
  strand(v,s,b.width*.55f,rd(b.c),b.power*flick*.55f,1,out,depth,expo);
 }
}

// ---- weapon trails -------------------------------------------------------
static void ribbon(const View&v,const float*pts,int n,V c,float power,int style,float t,float*out,const float*depth,float expo){
 V col=c*(255*expo);col=col*col;float w0=max(col.x,max(col.y,col.z));
 auto tri=[&](const float*a,const float*b,const float*d){ // x,y,z,s,v
  float area=(b[0]-a[0])*(d[1]-a[1])-(b[1]-a[1])*(d[0]-a[0]);if(abs(area)<1e-4f)return;
  int x0=max(0.f,floorf(min(a[0],min(b[0],d[0])))),x1=min(v.W-1.f,ceilf(max(a[0],max(b[0],d[0])))),y0=max(0.f,floorf(min(a[1],min(b[1],d[1])))),y1=min(v.H-1.f,ceilf(max(a[1],max(b[1],d[1]))));
  #pragma omp parallel for if((x1-x0)*(y1-y0)>60000)
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
   float X=x+.5f,Y=y+.5f,w1=((X-a[0])*(d[1]-a[1])-(Y-a[1])*(d[0]-a[0]))/area,w2=((b[0]-a[0])*(Y-a[1])-(b[1]-a[1])*(X-a[0]))/area,wa=1-w1-w2;
   if(wa<0||w1<0||w2<=0)continue;float z=wa*a[2]+w1*b[2]+w2*d[2];float dz=depth?depth[y*v.W+x]:1e9f;if(dz<z)continue;
   float s=wa*a[3]+w1*b[3]+w2*d[3],k=wa*a[4]+w1*b[4]+w2*d[4];
   float edge=expf(-(1-k)*(1-k)*60),body=powf(sat(k),1.6f)*.55f,g=powf(sat(1-s),1.7f);
   if(style==1)body*=.4f+1.1f*fbm(s*9-t*4,k*4,11);
   if(style==2)body*=fract(s*14-t*3)<.5f?1.2f:.25f;
   g*=(edge*1.7f+body)*power*sat((dz-z)*6);V q=mix(col,V{w0,w0,w0},sat(edge*g));float*o=out+3*(y*v.W+x);o[0]+=q.x*g;o[1]+=q.y*g;o[2]+=q.z*g;
  }
 };
 for(int i=0;i+1<n;i++){
  float q[4][5];bool ok=true;for(int j=0;j<4;j++){const float*p=pts+6*(i+(j&1))+3*(j>>1);ok&=v.project(rd(p),q[j][0],q[j][1],q[j][2]);q[j][3]=float(i+(j&1))/(n-1);q[j][4]=j>>1;}
  if(!ok)continue;tri(q[0],q[1],q[2]);tri(q[1],q[3],q[2]);
 }
}

// ---- sigils, portals, shockwaves and shields -----------------------------
struct Sigil{float p[3],u[3],v[3],kind,rot,c[3],c2[3],power,reveal,seed;};
static inline float line(float d,float w){d=abs(d)/w;return expf(-d*d)+.20f/(1+d*d*.35f);}
static float seg2(float x,float y,float ax,float ay,float bx,float by){float dx=bx-ax,dy=by-ay,s=sat(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy));dx=x-ax-s*dx;dy=y-ay-s*dy;return sqrtf(dx*dx+dy*dy);}
static float poly(float x,float y,int n,int skip,float R,float rot){float m=9;for(int i=0;i<n;i++){float a=rot+6.2831853f*i/n,b=rot+6.2831853f*(i+skip)/n;m=min(m,seg2(x,y,cosf(a)*R,sinf(a)*R,cosf(b)*R,sinf(b)*R));}return m;}
static void sigil(const View&vw,const Sigil&s,float t,float*out,const float*depth,float expo){
 V P=rd(s.p),U=rd(s.u),W=rd(s.v);float R=U.len(),R2=W.len();if(R<1e-4f||s.power<=0)return;V u=U.unit(),w=W.unit(),n=u.cross(w).unit();
 float mx=1e9,my=1e9,Mx=-1e9,My=-1e9;bool clip=false;bool ball=int(s.kind)==20;
 for(int i=0;i<16;i++){float a=i*.3926991f,x,y,z;V q=P+U*(cosf(a)*1.2f)+W*(sinf(a)*1.2f);for(int j=0;j<(ball?3:1);j++){if(!vw.project(q+n*(ball?(j-1)*R*1.1f:0),x,y,z)){clip=true;continue;}mx=min(mx,x);Mx=max(Mx,x);my=min(my,y);My=max(My,y);}}
 if(clip){mx=my=0;Mx=vw.W;My=vw.H;}
 int x0=max(0.f,mx),x1=min(vw.W-1.f,Mx),y0=max(0.f,my),y1=min(vw.H-1.f,My);
 V a=rd(s.c)*(255*expo),b=rd(s.c2)*(255*expo);a=a*a;b=b*b;int kind=int(s.kind);
 #pragma omp parallel for schedule(dynamic,8)
 for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
  V d=vw.dir(x+.5f,y+.5f);float z,g=0,k=0,dark=0;const float dz=depth?depth[y*vw.W+x]:1e9f;
  if(ball){
   V o=vw.eye-P;float A=d.dot(d),B=o.dot(d),C=o.dot(o)-R*R,D=B*B-A*C;if(D<0)continue;D=sqrtf(D);
   for(int side=0;side<2;side++){
    z=(side?-B+D:-B-D)/A;if(z<.05f||z>dz)continue;V q=(o+d*z)*(1/R);float fres=powf(1-abs(q.dot(d.unit())),2.4f);
    float la=atan2f(q.z,q.x)*4.2f,lb=asinf(sat(q.y*.5f+.5f)*2-1)*4.2f;float hx=la+(int(floorf(lb*1.1547f))&1)*.5f,hy=lb*1.1547f;float e=min(abs(fract(hx)-.5f),abs(fract(hy)-.5f));
    float wave=.5f+.5f*sinf(q.y*9-t*5);g+=(fres*1.1f+sst(.10f,.02f,e)*(.10f+.30f*wave))*sat((dz-z)*3)*sat(s.reveal*2.4f-q.y-1.f);k+=fres*.5f;
   }
   if(g<=0)continue;
  }else{
   float den=d.dot(n);if(abs(den)<1e-5f)continue;z=(P-vw.eye).dot(n)/den;if(z<.05f||z>dz+.045f)continue;
   V q=vw.eye+d*z-P;float px=q.dot(u)/R,py=q.dot(w)/R2,r=sqrtf(px*px+py*py);if(r>1.2f)continue;
   float th=atan2f(py,px),wd=max(.0065f,1.1f*z/(vw.lens*R));float c=cosf(s.rot),e=sinf(s.rot),rx=px*c-py*e,ry=px*e+py*c;
   if(kind<10){
    float th2=th+s.rot,show=sst(r-.12f,r+.02f,s.reveal*1.15f);
    g=line(r-.97f,wd)+line(r-.84f,wd)+.6f*line(r-.30f,wd);
    if(kind==0){g+=line(poly(rx,ry,6,2,.84f,0),wd)+.7f*line(poly(rx,ry,3,1,.30f,-2*s.rot),wd);}
    if(kind==1){g+=line(poly(rx,ry,4,1,.84f,0),wd)+line(poly(rx,ry,4,1,.84f,.7853982f),wd)+.8f*line(r-.52f,wd);}
    if(kind==2){g+=line(poly(rx,ry,5,2,.84f,-1.5708f),wd)+.7f*line(r-.56f,wd);}
    if(kind==3){g+=.8f*line(poly(rx,ry,7,3,.84f,0),wd)+.7f*line(poly(rx,ry,7,2,.84f,0),wd);}
    if(r>.85f&&r<.96f){float f=(th2+6.2831853f*2)*5.7296f;int cell=int(floorf(f));int gx=int(fract(f)*6)-1,gy=int((r-.86f)/.09f*5);if(gx>=0&&gx<4&&gy>=0&&gy<5&&(h32(cell%36*131+(gx>1?3-gx:gx)*7+gy+int(s.seed))&1))g+=.9f;}
    g+=.10f*expf(-r*r*2)+.5f*line(fract(th2*5.7296f)-.5f,.06f)*expf(-abs(r-.78f)*40);
    g*=show;k=sat(r);g*=.86f+.14f*sinf(t*7+r*12);
   }else if(kind==10){ // portal
    float sw=th*3+r*7-t*3.2f,n1=fbm(cosf(th+t*.7f)*r*3+t*.5f,sinf(th+t*.7f)*r*3-t*.4f,21,4),edge=1+.05f*sinf(th*9+t*6);if(r>edge+.18f)continue;
    float rim=expf(-powf((r-.93f*edge)/.06f,2));dark=sst(edge*.99f,edge*.90f,r)*.93f;
    g=(powf(sat(.5f+.5f*sinf(sw+n1*6)),3)*.42f+n1*n1*.7f)*sst(edge,.55f*edge,r)+rim*1.9f;k=sat(rim+n1*.4f);g*=sst(r-.05f,r+.05f,s.reveal*1.2f);dark*=sst(r-.05f,r+.05f,s.reveal*1.2f);
   }else if(kind==11){ // shockwave
    float R0=s.reveal,q2=(r-R0)/(.05f+.09f*R0);float n1=fbm(th*3,r*5-t*2,33);g=expf(-q2*q2)*(.6f+n1)+(r<R0?.22f*expf((r-R0)*7)*n1:0);g*=powf(sat(1-R0),1.1f);k=n1;
   }else if(kind==12){ // cracked glowing ground
    float m=9;int I=floorf(px*5+20),J=floorf(py*5+20);float fx=px*5+20,fy=py*5+20,m2=9;for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){float qx=I+i+vn(I+i,J+j,1)-fx,qy=J+j+vn(I+i,J+j,2)-fy,dd=sqrtf(qx*qx+qy*qy);if(dd<m){m2=m;m=dd;}else m2=min(m2,dd);}
    float cr=line(m2-m,.05f+.07f*sat(1-r));g=cr*sst(1.f,.2f,r)*sst(r-.1f,r+.1f,s.reveal*1.2f);k=1-r;dark=0;
   }else{ // radar scan / hologram grid
    float gx=abs(fract(px*8)-.5f),gy=abs(fract(py*8)-.5f);g=sst(.44f,.5f,max(gx,gy))*.5f+line(r-.97f,wd)+1.2f*sat(1-fract((th-t*2)/6.2831853f)*3)*.4f;if(r>1.02f)continue;g*=sst(r-.05f,r,s.reveal);k=r;
   }
  }
  float*o=out+3*(y*vw.W+x);V c=mix(b,a,sat(k));float G=g*s.power;V hot={max(c.x,max(c.y,c.z)),0,0};hot={hot.x,hot.x,hot.x};c=mix(c,hot,sat(g-.9f)*.6f);
  o[0]=o[0]*(1-dark)+c.x*G;o[1]=o[1]*(1-dark)+c.y*G;o[2]=o[2]*(1-dark)+c.z*G;
 }
}

// ---- image helpers -------------------------------------------------------
struct Img{int w,h;vector<float> d;Img(int a=0,int b=0):w(a),h(b),d(size_t(a)*b*3){} float*at(int x,int y){return &d[3*(size_t(y)*w+x)];}const float*at(int x,int y)const{return &d[3*(size_t(y)*w+x)];}};
static inline void bil(const float*d,int W,int H,float x,float y,float*o){
 x=min(max(x-.5f,0.f),W-1.001f);y=min(max(y-.5f,0.f),H-1.001f);int i=x,j=y;float u=x-i,v=y-j;const float*a=d+3*(size_t(j)*W+i),*b=a+3*(i+1<W),*c=a+3*W*(j+1<H),*e=c+3*(i+1<W);
 for(int k=0;k<3;k++)o[k]=(a[k]*(1-u)+b[k]*u)*(1-v)+(c[k]*(1-u)+e[k]*u)*v;
}
static Img half(const float*s,int W,int H){
 Img o(max(1,W/2),max(1,H/2));
 #pragma omp parallel for
 for(int y=0;y<o.h;y++)for(int x=0;x<o.w;x++){const float*a=s+3*(size_t(min(2*y,H-1))*W+min(2*x,W-1)),*b=a+3*(2*x+1<W),*c=a+3*W*(2*y+1<H),*e=c+3*(2*x+1<W);float*q=o.at(x,y);for(int k=0;k<3;k++)q[k]=.25f*(a[k]+b[k]+c[k]+e[k]);}
 return o;
}
static void blur5(Img&a){ // small binomial kernel, both axes
 Img t(a.w,a.h);const float w[3]={.375f,.25f,.0625f};
 #pragma omp parallel for
 for(int y=0;y<a.h;y++)for(int x=0;x<a.w;x++){float*o=t.at(x,y);for(int k=0;k<3;k++)o[k]=0;for(int i=-2;i<=2;i++){const float*s=a.at(min(max(x+i,0),a.w-1),y);for(int k=0;k<3;k++)o[k]+=s[k]*w[abs(i)];}}
 #pragma omp parallel for
 for(int y=0;y<a.h;y++)for(int x=0;x<a.w;x++){float*o=a.at(x,y);for(int k=0;k<3;k++)o[k]=0;for(int i=-2;i<=2;i++){const float*s=t.at(x,min(max(y+i,0),a.h-1));for(int k=0;k<3;k++)o[k]+=s[k]*w[abs(i)];}}
}

// ---- post stack ----------------------------------------------------------
struct Post{ // Mirrored by shaders.FIELDS
 float exposure,bloom,bloomThreshold,bloomRadius,bloomR,bloomG,bloomB,streak,streakR,streakG,streakB,rays,raysX,raysY,raysR,raysG,raysB,
  aperture,focus,outline,aberration,distort,heat,heatLine,glitch,pixelate,tonemap,contrast,saturation,vibrance,temperature,tint,hue,
  shadowR,shadowG,shadowB,highR,highG,highB,lift,gamma,vignette,grain,scanlines,halftone,posterize,speedlines,speedX,speedY,
  flash,flashR,flashG,flashB,impact,impactInvert,fade,letterbox,sharpen,time,mist,
  wave[4][5],rain;
};
static inline float aces(float x){return sat(x*(2.51f*x+.03f)/(x*(2.43f*x+.59f)+.14f));}
static void depthOfField(vector<float>&img,const float*depth,int W,int H,const Post&p){
 Img s=half(img.data(),W,H);int w=s.w,h=s.h;vector<float> coc(size_t(w)*h),zz(size_t(w)*h);float R=p.aperture*H/720.f*.5f,F=max(p.focus,.05f);float peak=0;
 auto conf=[&](float z){return min(1.f,abs(1-F/max(z,.05f))*(z<F?1.35f:1.f)*1.25f-.045f);};
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){float z=depth[min(2*y,H-1)*W+min(2*x,W-1)];zz[y*w+x]=z;coc[y*w+x]=max(0.f,conf(z))*R;peak=max(peak,coc[y*w+x]);}
 if(peak<.4f)return;
 const int N=min(56,max(14,int(peak*peak*.55f)));vector<float> ox(N),oy(N),od(N);for(int i=0;i<N;i++){float r=sqrtf((i+.6f)/N),a=i*2.3999632f;ox[i]=r*cosf(a);oy[i]=r*sinf(a);od[i]=r;}
 Img b(w,h);
 #pragma omp parallel for schedule(dynamic,8)
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  float c0=coc[y*w+x],z0=zz[y*w+x],rad=c0;
  // Let bright, defocused foreground spill over a sharp background.
  for(int i=2;i<N;i+=5){int X=min(max(int(x+ox[i]*peak),0),w-1),Y=min(max(int(y+oy[i]*peak),0),h-1);if(zz[Y*w+X]<z0-.15f)rad=max(rad,min(coc[Y*w+X],peak));}
  const float*c=s.at(x,y);float sum[3]={c[0],c[1],c[2]},tw=1;
  if(rad>.5f)for(int i=0;i<N;i++){int X=min(max(int(x+.5f+ox[i]*rad),0),w-1),Y=min(max(int(y+.5f+oy[i]*rad),0),h-1);float cs=coc[Y*w+X],lim=zz[Y*w+X]>z0+.1f?min(cs,c0):cs;float q=sat(lim-od[i]*rad+1);const float*e=s.at(X,Y);float lum=1+min(3.f,.8f*(e[0]+e[1]+e[2]));q*=lum;for(int k=0;k<3;k++)sum[k]+=e[k]*q;tw+=q;}
  float*o=b.at(x,y);for(int k=0;k<3;k++)o[k]=sum[k]/tw;
 }
 #pragma omp parallel for
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){float a=max(0.f,conf(depth[y*W+x]))*R;int X=min(x/2,w-1),Y=min(y/2,h-1);float sp=0;if(coc[Y*w+X]>a)sp=sat(coc[Y*w+X]-a);a=sat(max(a,sp)*1.1f-.25f);if(a<=0)continue;float q[3];bil(b.d.data(),w,h,(x+.5f)*.5f,(y+.5f)*.5f,q);float*o=&img[3*(size_t(y)*W+x)];for(int k=0;k<3;k++)o[k]+=(q[k]-o[k])*a;}
}
static void post(float*src,const float*depth,int W,int H,const Post&p,uint8_t*out){
 const size_t N=size_t(W)*H;vector<float> img(N*3);const float inv=1/65025.f*p.exposure;
 #pragma omp parallel for
 for(size_t i=0;i<N*3;i++)img[i]=min(src[i]*inv,40.f);
 if(depth&&p.outline>0){
  #pragma omp parallel for
  for(int y=1;y<H-1;y++)for(int x=1;x<W-1;x++){int s=1;float z=depth[y*W+x],a=depth[y*W+x-s],b=depth[y*W+x+s],c=depth[(y-s)*W+x],e=depth[(y+s)*W+x];float g=(max(0.f,a+b-2*z)+max(0.f,c+e-2*z))/max(z,.3f);float k=1-p.outline*sst(.025f,.10f,g);float*o=&img[3*(size_t(y)*W+x)];for(int j=0;j<3;j++)o[j]*=k;}
 }
 if(depth&&p.aperture>0)depthOfField(img,depth,W,H,p);
 // Geometry warps and per-channel offsets share one resample.
 bool warp=p.distort!=0||p.heat>0||p.glitch>0||p.aberration>0||p.pixelate>1||p.rain>0;for(auto&w:p.wave)warp|=w[4]!=0;
 if(warp){
  vector<float> dst(N*3);float asp=float(W)/H;int gt=int(p.time*14);
  #pragma omp parallel for schedule(dynamic,8)
  for(int y=0;y<H;y++){
   float shift=0,split=0;
   if(p.glitch>0){int row=int(y*42.f/H);float n=vn(row,gt,5);if(n>1-.42f*p.glitch){shift=(vn(row,gt,6)-.5f)*W*.16f*p.glitch;split=W*.010f*p.glitch;}split+=W*.0025f*p.glitch;}
   for(int x=0;x<W;x++){
    float X=x+.5f,Y=y+.5f;
    if(p.pixelate>1){float q=p.pixelate*H/720.f;X=(floorf(X/q)+.5f)*q;Y=(floorf(Y/q)+.5f)*q;}
    float nx=(X/W-.5f)*asp,ny=Y/H-.5f,dx=0,dy=0,r2=nx*nx+ny*ny;
    if(p.distort!=0){float k=p.distort*(r2-.2f);dx+=nx*k;dy+=ny*k;}
    for(auto&w:p.wave)if(w[4]!=0){float a=nx-w[0],b=ny-w[1],r=sqrtf(a*a+b*b)+1e-5f,q=(r-w[2])/max(w[3],.01f);float m=w[4]*expf(-q*q)*q*-1.2f;dx+=a/r*m;dy+=b/r*m;}
    if(p.heat>0){float m=p.heat*sst(p.heatLine-.12f,p.heatLine+.5f,Y/H);dx+=m*.010f*(noise2(nx*16,ny*22+p.time*5,3)-.5f);dy+=m*.007f*(noise2(nx*18+9,ny*20+p.time*6,4)-.5f);}
    if(p.rain>0){float gx=nx*9,gy=ny*6-p.time*.35f*(1+vn(int(floorf(gx)),3,3));int I=floorf(gx),J=floorf(gy);float fx=fract(gx)-.5f-(vn(I,J,8)-.5f)*.6f,fy=fract(gy)-.5f;float dd=sqrtf(fx*fx*1.3f+fy*fy*.8f),q=vn(I,J,9)>.62f?sst(.16f,.02f,dd):0;dx+=fx*q*p.rain*.55f;dy+=fy*q*p.rain*.55f;}
    float sx=X+dx*H+shift,sy=Y+dy*H;float*o=&dst[3*(size_t(y)*W+x)];
    float ca=p.aberration*(H/720.f)*2.4f*r2*2+split;
    if(ca>.05f){float l=sqrtf(r2)+1e-4f,ux=split>0?1:nx/l,uy=split>0?0:ny/l,q[3];bil(img.data(),W,H,sx+ux*ca,sy+uy*ca,q);o[0]=q[0];bil(img.data(),W,H,sx,sy,q);o[1]=q[1];bil(img.data(),W,H,sx-ux*ca,sy-uy*ca,q);o[2]=q[2];}
    else bil(img.data(),W,H,sx,sy,o);
   }
  }
  img.swap(dst);
 }
 // Bloom pyramid. Highlights are extracted once and reused by flares and rays.
 if(p.bloom>0||p.streak>0||p.rays>0||p.mist>0){
  Img b=half(img.data(),W,H);Img soft=b;float th=p.bloomThreshold;
  #pragma omp parallel for
  for(int y=0;y<b.h;y++)for(int x=0;x<b.w;x++){float*o=b.at(x,y);float m=max(o[0],max(o[1],o[2])),q=max(0.f,m-th);q=q*q/(q+.35f)/max(m,1e-4f);for(int k=0;k<3;k++)o[k]=min(o[k]*q,12.f);}
  vector<Img> py;py.push_back(half(b.d.data(),b.w,b.h));int lev=max(3,min(7,int(log2f(H))-3));
  for(int i=1;i<lev;i++){blur5(py.back());py.push_back(half(py.back().d.data(),py.back().w,py.back().h));}
  Img quarter=py[0];
  for(int i=int(py.size())-2;i>=0;i--){Img&a=py[i];const Img&c=py[i+1];float g=p.bloomRadius;
   #pragma omp parallel for
   for(int y=0;y<a.h;y++)for(int x=0;x<a.w;x++){float q[3];bil(c.d.data(),c.w,c.h,(x+.5f)*c.w/a.w,(y+.5f)*c.h/a.h,q);float*o=a.at(x,y);for(int k=0;k<3;k++)o[k]=o[k]*(1-g*.5f)+q[k]*g;}
   if(i<3)blur5(a);
  }
  Img st;if(p.streak>0){st=quarter;float dec=expf(-1/(st.w*.085f));
   #pragma omp parallel for
   for(int y=0;y<st.h;y++){float a[3]={0,0,0};vector<float> f(st.w*3);for(int x=0;x<st.w;x++)for(int k=0;k<3;k++){a[k]=a[k]*dec+quarter.at(x,y)[k]*(1-dec);f[3*x+k]=a[k];}a[0]=a[1]=a[2]=0;for(int x=st.w-1;x>=0;x--)for(int k=0;k<3;k++){a[k]=a[k]*dec+quarter.at(x,y)[k]*(1-dec);st.at(x,y)[k]=a[k]+f[3*x+k];}}
  }
  Img gr;if(p.rays>0){gr=Img(quarter.w,quarter.h);Img q0=half(soft.d.data(),soft.w,soft.h);float cx=p.raysX*gr.w,cy=p.raysY*gr.h;
   #pragma omp parallel for
   for(int y=0;y<gr.h;y++)for(int x=0;x<gr.w;x++){float s[3]={0,0,0},w=1,tw=0;float jit=vn(x,y,1);for(int i=0;i<36;i++){float t=(i+jit)/36*.94f;int X=x+(cx-x)*t,Y=y+(cy-y)*t;if(X<0||Y<0||X>=gr.w||Y>=gr.h){tw+=w;w*=.955f;continue;}const float*e=q0.at(X,Y);bool open=!depth||depth[min(Y*4,H-1)*W+min(X*4,W-1)]>70;if(open)for(int k=0;k<3;k++)s[k]+=min(e[k],3.f)*w;tw+=w;w*=.955f;}for(int k=0;k<3;k++)gr.at(x,y)[k]=s[k]/tw;}
   blur5(gr);
  }
  Img ms;if(p.mist>0){ms=half(soft.d.data(),soft.w,soft.h);blur5(ms);ms=half(ms.d.data(),ms.w,ms.h);blur5(ms);blur5(ms);}
  const Img&a=py[0];const float bt[3]={p.bloomR,p.bloomG,p.bloomB},sc[3]={p.streakR,p.streakG,p.streakB},rc[3]={p.raysR,p.raysG,p.raysB};
  #pragma omp parallel for
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){float*o=&img[3*(size_t(y)*W+x)],q[3];float u=(x+.5f)/W,v=(y+.5f)/H;
   if(p.mist>0){bil(ms.d.data(),ms.w,ms.h,u*ms.w,v*ms.h,q);for(int k=0;k<3;k++)o[k]+=(q[k]-o[k])*p.mist;}
   if(p.bloom>0){bil(a.d.data(),a.w,a.h,u*a.w,v*a.h,q);for(int k=0;k<3;k++)o[k]+=q[k]*p.bloom*bt[k];}
   if(p.streak>0){bil(st.d.data(),st.w,st.h,u*st.w,v*st.h,q);float m=max(q[0],max(q[1],q[2]));for(int k=0;k<3;k++)o[k]+=lerp(q[k],m,.6f)*p.streak*sc[k];}
   if(p.rays>0){bil(gr.d.data(),gr.w,gr.h,u*gr.w,v*gr.h,q);for(int k=0;k<3;k++)o[k]+=q[k]*p.rays*rc[k];}
  }
 }
 vector<float> sharp;if(p.sharpen>0)sharp=img;
 float asp=float(W)/H,ch=cosf(p.hue),sh=sinf(p.hue);int bar=p.letterbox>0?int(max(0.f,(H-W/p.letterbox)*.5f)):0;
 #pragma omp parallel for schedule(static)
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){
  float*s=&img[3*(size_t(y)*W+x)];V c={s[0],s[1],s[2]};float nx=(x+.5f)/W-.5f,ny=(y+.5f)/H-.5f;
  if(p.sharpen>0&&x&&y&&x<W-1&&y<H-1){const float*q=&sharp[3*(size_t(y)*W+x)];V m=(rd(q-3)+rd(q+3)+rd(q-3*W)+rd(q+3*W))*.25f;c=c+(c-m)*p.sharpen;c={max(0.f,c.x),max(0.f,c.y),max(0.f,c.z)};}
  c=c*V{1+.22f*p.temperature+.08f*p.tint,1-.14f*p.tint,1-.28f*p.temperature+.08f*p.tint};
  if(p.speedlines>0){float a=nx*asp-p.speedX,b=ny-p.speedY,r=sqrtf(a*a+b*b),th=atan2f(b,a);int k=int(floorf(th*46));float n=vn(k,int(p.time*16),2);float l=n>.60f?sst(.30f+.45f*vn(k,int(p.time*16),4),.95f,r)*sst(.5f,.15f,abs(fract(th*46)-.5f)):0;c=mix(c,V{1.6f,1.6f,1.6f},l*p.speedlines);}
  if(p.flash>0)c=c*(1+p.flash*2.6f)+V{p.flashR,p.flashG,p.flashB}*(p.flash*p.flash*1.5f);
  if(p.tonemap>0){V q={aces(c.x*.82f),aces(c.y*.82f),aces(c.z*.82f)};c=mix(V{min(c.x,1.f),min(c.y,1.f),min(c.z,1.f)},q,p.tonemap);}
  c={sqrtf(max(c.x,0.f)),sqrtf(max(c.y,0.f)),sqrtf(max(c.z,0.f))}; // to display space
  float l=c.x*.299f+c.y*.587f+c.z*.114f;
  if(p.hue!=0){V k={.57735f,.57735f,.57735f};c=c*ch+k.cross(c)*sh+k*(k.dot(c)*(1-ch));}
  float mxc=max(c.x,max(c.y,c.z)),mnc=min(c.x,min(c.y,c.z)),sa=p.saturation+p.vibrance*(1-sat(mxc-mnc));V g={l,l,l};c=g+(c-g)*sa;
  c=c+V{p.shadowR,p.shadowG,p.shadowB}*((1-sat(l*1.7f))*(1-sat(l*1.7f)))+V{p.highR,p.highG,p.highB}*(sat(l*1.5f-.5f));
  c={(c.x-.5f)*p.contrast+.5f+p.lift,(c.y-.5f)*p.contrast+.5f+p.lift,(c.z-.5f)*p.contrast+.5f+p.lift};
  c={sat(c.x),sat(c.y),sat(c.z)};if(p.gamma!=1)c={powf(c.x,p.gamma),powf(c.y,p.gamma),powf(c.z,p.gamma)};
  if(p.posterize>1){float n=p.posterize;c={roundf(c.x*n)/n,roundf(c.y*n)/n,roundf(c.z*n)/n};}
  if(p.halftone>0){float q=H/150.f,a=(x*.7071f+y*.7071f)/q,b=(x*-.7071f+y*.7071f)/q;float d=sqrtf(powf(fract(a)-.5f,2)+powf(fract(b)-.5f,2)),lu=c.x*.3f+c.y*.59f+c.z*.11f;float k=sst(.05f,-.05f,d-(1-lu)*.62f);c=mix(c,c*.35f,k*p.halftone*(1-lu));}
  if(p.impact>0){float lu=c.x*.35f+c.y*.5f+c.z*.15f,k=sst(.34f,.40f,lu);if(p.impactInvert>0)k=1-k;c=mix(c,mix(V{.03f,.02f,.05f},V{1,.98f,.95f},k),p.impact);}
  if(p.vignette>0){float r=(nx*nx*1.3f+ny*ny*1.5f);float k=1-p.vignette*sst(.10f,.78f,r);c=c*k;}
  if(p.scanlines>0){float k=1-p.scanlines*.30f*(.5f+.5f*sinf(y*6.2831853f/max(2.f,H/300.f)));c=c*k;int m=x%3;c=c*V{1-(m!=0)*p.scanlines*.10f,1-(m!=1)*p.scanlines*.10f,1-(m!=2)*p.scanlines*.10f};}
  float nse=vn(x,y,int(p.time*24)+7)-.5f;c=c+V{nse,nse,nse}*(p.grain*.13f*(1.15f-l)+.004f);
  if(p.fade>0)c=c*(1-sat(p.fade));
  if(y<bar||y>=H-bar)c={0,0,0};
  uint8_t*o=out+3*(size_t(y)*W+x);o[0]=uint8_t(sat(c.x)*255+.5f);o[1]=uint8_t(sat(c.y)*255+.5f);o[2]=uint8_t(sat(c.z)*255+.5f);
 }
}
}
using namespace fx;
extern "C" int emitter_size(){return sizeof(Emitter)/4;}
extern "C" int beam_size(){return sizeof(Beam)/4;}
extern "C" int sigil_size(){return sizeof(Sigil)/4;}
extern "C" int post_size(){return sizeof(Post)/4;}
extern "C" int fx_particles(const float*em,int n,const float*paths,const float*cam,float t,int W,int H,const float*ambient,float*out,const float*depth,float expo){
 View v(cam,W,H);vector<Draw> d;d.reserve(8192);for(int i=0;i<n;i++){Emitter e;memcpy(&e,em+i*emitter_size(),sizeof e);emit(e,paths,v,t,rd(ambient),d);}
 raster(d,W,H,out,depth,expo);return d.size();
}
extern "C" void fx_beams(const float*b,int n,const float*cam,float t,int W,int H,float*out,const float*depth,float expo){View v(cam,W,H);for(int i=0;i<n;i++){Beam q;memcpy(&q,b+i*beam_size(),sizeof q);bolt(v,q,t,out,depth,expo);}}
extern "C" void fx_ribbon(const float*p,int n,const float*c,float power,int style,const float*cam,float t,int W,int H,float*out,const float*depth,float expo){View v(cam,W,H);ribbon(v,p,n,rd(c),power,style,t,out,depth,expo);}
extern "C" void fx_sigils(const float*s,int n,const float*cam,float t,int W,int H,float*out,const float*depth,float expo){View v(cam,W,H);for(int i=0;i<n;i++){Sigil q;memcpy(&q,s+i*sigil_size(),sizeof q);sigil(v,q,t,out,depth,expo);}}
extern "C" void fx_post(float*img,const float*depth,int W,int H,const float*p,uint8_t*out){Post q;memcpy(&q,p,sizeof q);post(img,depth,W,H,q,out);}
// Rigid rubble. Each row returns position, 3x3 rotation, half size and age fraction (14 floats).
extern "C" int fx_debris(const float*at,int count,int seed,float age,float speed,float up,float gravity,float life,float size,float bounce,const float*push,float spread,float*rows){
 int n=0;if(age<0)return 0;
 for(int i=0;i<count;i++){
  Rng r(seed,i);float L=life*(.7f+.6f*r.u());V p=rd(at)+V{r.n(),r.n(),r.n()}*(.42f*spread),v=V{r.n(),r.u()*.6f,r.n()}*speed+V{0,up*(.5f+r.u()),0}+rd(push)*(.4f+r.u());V ax=V{r.n(),r.n(),r.n()}.unit();float w=r.n()*14,th=0,s=size*(.45f+.9f*r.u());if(age>=L)continue;
  const float dt=1/60.f;int m=min(900,int(age/dt));
  for(int k=0;k<=m;k++){float h=k==m?age-m*dt:dt;v.y-=gravity*h;V q=p+v*h;
   auto hit=[&](float x,float y,float z){return solid_at(floorf(x),floorf(y),floorf(z));};
   if(hit(q.x,q.y-s,q.z)&&v.y<0){v.y*=-bounce;v.x*=.70f;v.z*=.70f;w*=.62f;if(abs(v.y)<.7f)v.y=0;q.y=p.y;}
   else if(hit(q.x,q.y,q.z)){if(hit(q.x,p.y,p.z)){v.x*=-bounce;q.x=p.x;}if(hit(p.x,p.y,q.z)){v.z*=-bounce;q.z=p.z;}if(hit(p.x,q.y,p.z)){v.y*=-bounce;q.y=p.y;}}
   p=q;th+=w*h;}
  float c=cosf(th),d=sinf(th),o=1-c,k=age/L;float*q=rows+14*n++;s*=sat((1-k)*5);
  float R[9]={c+ax.x*ax.x*o,ax.x*ax.y*o+ax.z*d,ax.x*ax.z*o-ax.y*d,ax.x*ax.y*o-ax.z*d,c+ax.y*ax.y*o,ax.y*ax.z*o+ax.x*d,ax.x*ax.z*o+ax.y*d,ax.y*ax.z*o-ax.x*d,c+ax.z*ax.z*o};
  q[0]=p.x;q[1]=p.y;q[2]=p.z;memcpy(q+3,R,sizeof R);q[12]=max(s,.002f);q[13]=k;
 }
 return n;
}
// The 0.2 look (soft bloom, simple defocus) without a round trip through Pillow.
static void gauss(vector<float>&a,int w,int h,float sigma){
 int r=max(1,int(ceilf(sigma*2.6f)));vector<float> k(r+1);float s=0;for(int i=0;i<=r;i++){k[i]=expf(-.5f*i*i/(sigma*sigma));s+=i?2*k[i]:k[i];}for(auto&v:k)v/=s;vector<float> t(a.size());
 #pragma omp parallel for
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){float q[3]={0,0,0};for(int i=-r;i<=r;i++){const float*p=&a[3*(size_t(y)*w+min(max(x+i,0),w-1))];float g=k[abs(i)];q[0]+=p[0]*g;q[1]+=p[1]*g;q[2]+=p[2]*g;}memcpy(&t[3*(size_t(y)*w+x)],q,12);}
 #pragma omp parallel for
 for(int y=0;y<h;y++){float*o=&a[3*size_t(y)*w];memset(o,0,12*size_t(w));for(int i=-r;i<=r;i++){const float*p=&t[3*size_t(min(max(y+i,0),h-1))*w];float g=k[abs(i)];for(int x=0;x<3*w;x++)o[x]+=p[x]*g;}}
}
extern "C" void fx_classic(float*o,const float*depth,int W,int H,float inv,float defocus,float focus,float bloom,float bloomSigma){
 const size_t N=size_t(W)*H*3;
 #pragma omp parallel for simd
 for(size_t i=0;i<N;i++)o[i]=sqrtf(o[i]*inv);
 if(defocus>0&&depth){
  int q=defocus>3?2:1,w=W/q,h=H/q;vector<float> b(size_t(w)*h*3);
  #pragma omp parallel for
  for(int y=0;y<h;y++)for(int x=0;x<w;x++)for(int k=0;k<3;k++){float s=0;for(int j=0;j<q;j++)for(int i=0;i<q;i++)s+=min(255.f,o[3*(size_t(y*q+j)*W+x*q+i)+k]);b[3*(size_t(y)*w+x)+k]=s/(q*q);}
  gauss(b,w,h,defocus/q);
  #pragma omp parallel for
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){float a=sat((abs(1-focus/max(depth[size_t(y)*W+x],.01f))-.12f)*1.6f);if(a<=0)continue;float c[3];bil(b.data(),w,h,(x+.5f)/q,(y+.5f)/q,c);float*p=o+3*(size_t(y)*W+x);for(int k=0;k<3;k++)p[k]+=a*(c[k]-p[k]);}
 }
 if(bloom>0){
  int w=W/4,h=H/4;vector<float> b(size_t(w)*h*3);
  #pragma omp parallel for
  for(int y=0;y<h;y++)for(int x=0;x<w;x++)for(int k=0;k<3;k++){float s=0;for(int j=0;j<4;j++)for(int i=0;i<4;i++)s+=min(255.f,max(0.f,(o[3*(size_t(y*4+j)*W+x*4+i)+k]-191)*2));b[3*(size_t(y)*w+x)+k]=s/16;}
  gauss(b,w,h,bloomSigma);
  #pragma omp parallel for
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){float c[3];bil(b.data(),w,h,(x+.5f)*w/W,(y+.5f)*h/H,c);float*p=o+3*(size_t(y)*W+x);for(int k=0;k<3;k++)p[k]+=bloom*c[k];}
 }
}
extern "C" void fx_bytes(const float*in,int n,uint8_t*out){
 #pragma omp parallel for simd
 for(int i=0;i<n;i++)out[i]=uint8_t(min(255.f,max(0.f,in[i]+.5f)));
}
