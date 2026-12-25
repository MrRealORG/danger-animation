// Danger Animation 2.0 | CPU core for WebAssembly SIMD.
//
// Same picture as native/dimensions.cpp, reached with far less work:
//   * every empty cell stores its distance to the nearest block, so a ray jumps
//     through open air in a few steps instead of visiting every cell
//   * 8 x 8 pixel beams find a safe start distance once for 64 rays
//   * fog, block glow and sun shafts are integrated in a coarse view grid once per
//     frame instead of 14 volume lookups per sample
//   * samples go where they matter: edges, moving actors and moving cameras
//   * boxes sit in a threaded bounding hierarchy, textures carry mip levels
#include <stdint.h>
#include <stddef.h>
#include <wasm_simd128.h>
typedef float f4 __attribute__((ext_vector_type(4)));
typedef uint32_t u4 __attribute__((ext_vector_type(4)));
#define EX(name) extern "C" __attribute__((export_name(#name)))
#define INL static inline __attribute__((always_inline))

// ------------------------------------------------------------------ scalar and vector maths
const float PI2=6.28318531f,FAR=420.f,MARCH=170.f;
INL float mn(float a,float b){return a<b?a:b;}
INL float mx(float a,float b){return a>b?a:b;}
INL int imin(int a,int b){return a<b?a:b;}
INL int imax(int a,int b){return a>b?a:b;}
INL int iclamp(int v,int a,int b){return v<a?a:v>b?b:v;}
INL float flo(float x){return __builtin_floorf(x);}
INL int fi(float x){return (int)__builtin_floorf(x);}
INL float fab(float x){return __builtin_fabsf(x);}
INL float rt(float x){return __builtin_sqrtf(x);}
INL float sat(float x){return mn(1.f,mx(0.f,x));}
INL float fract(float x){return x-flo(x);}
INL float ramp(float a,float b,float x){x=sat((x-a)/(b-a));return x*x*(3-2*x);}
INL float exp2_(float x){x=mn(126.f,mx(-126.f,x));float f=flo(x),r=x-f;union{float f;int i;}u;u.f=9.9999994e-1f+r*(6.9315308e-1f+r*(2.4015361e-1f+r*(5.5826318e-2f+r*(8.9893397e-3f+r*1.8775767e-3f))));u.i+=int(f)<<23;return u.f;}
INL float exp_(float x){return exp2_(x*1.44269504f);}
INL float log2_(float x){union{float f;int i;}u;u.f=x;int e=((u.i>>23)&255)-127;u.i=(u.i&0x7fffff)|0x3f800000;float m=u.f;return e+((((-3.4436006e-2f*m+3.1821337e-1f)*m-1.2315303f)*m+2.5988452f)*m-3.3241990f)*m*(m-1)+3.1157899f*(m-1);}
INL float pow_(float a,float b){return a<=0?0:exp2_(b*log2_(a));}
INL float sin_(float x){x*=.159154943f;x-=flo(x+.5f);float y=x*(8.f-16.f*fab(x));return y*(.775f+.225f*fab(y));}
INL float cos_(float x){return sin_(x+1.57079633f);}
static float atan2_(float y,float x){float a=fab(x),b=fab(y),q=mn(a,b)/(mx(a,b)+1e-20f),s=q*q,r=((-.0464964749f*s+.15931422f)*s-.327622764f)*s*q+q;if(b>a)r=1.57079637f-r;if(x<0)r=3.14159274f-r;return y<0?-r:r;}
INL f4 F(float x,float y,float z,float w=0){return (f4){x,y,z,w};}
INL f4 S4(float x){return (f4){x,x,x,x};}
INL f4 load3(const float*p){return F(p[0],p[1],p[2]);}
INL float dot(f4 a,f4 b){f4 m=a*b;return m.x+m.y+m.z;}
INL float len(f4 a){return rt(dot(a,a));}
INL f4 unit(f4 a){return a*(1.f/rt(dot(a,a)));}
INL f4 cross(f4 a,f4 b){return a.yzxw*b.zxyw-a.zxyw*b.yzxw;}
INL f4 mix(f4 a,f4 b,float k){return a+(b-a)*k;}
INL f4 vmin(f4 a,f4 b){return (f4)wasm_f32x4_pmin((v128_t)a,(v128_t)b);}
INL f4 vmax(f4 a,f4 b){return (f4)wasm_f32x4_pmax((v128_t)a,(v128_t)b);}
INL f4 vabs(f4 a){return (f4)wasm_f32x4_abs((v128_t)a);}
INL float luma(f4 c){return .2126f*c.x+.7152f*c.y+.0722f*c.z;}
INL float top3(f4 c){return mx(c.x,mx(c.y,c.z));}
INL float ease(float a){return a*a*(3-2*a);}
INL float ign(int x,int y){return fract(52.9829189f*fract(.06711056f*x+.00583715f*y));}
INL uint32_t mixh(uint32_t a){a=(a^(a>>13))*1274126177u;return a^(a>>16);}
INL float cell(int x,int y,int z){return (mixh(uint32_t(x)*374761393u+uint32_t(y)*668265263u+uint32_t(z)*2246822519u)&0xffffffu)*(1.f/16777215.f);}
INL f4 cell4(u4 a){a=(a^(a>>13))*1274126177u;a=(a^(a>>16))&0xffffffu;return __builtin_convertvector(a,f4)*(1.f/16777215.f);}
// Value noise on a lattice that repeats every 64 cells, the same lattice the GPU build samples from a texture.
static float vn(float x,float y,float z){
 float fx=flo(x),fy=flo(y),fz=flo(z);uint32_t i=int(fx)&63,j=int(fy)&63,k=int(fz)&63;float u=ease(x-fx),v=ease(y-fy),w=ease(z-fz);
 uint32_t X0=i*374761393u,X1=((i+1)&63)*374761393u,Y0=j*668265263u,Y1=((j+1)&63)*668265263u,Z0=k*2246822519u,Z1=((k+1)&63)*2246822519u;
 u4 b=(u4){X0+Y0,X1+Y0,X0+Y1,X1+Y1};f4 a=cell4(b+Z0),c=cell4(b+Z1);a=a+(c-a)*w;float p=a.x+(a.y-a.x)*u,q=a.z+(a.w-a.z)*u;return p+(q-p)*v;
}
static float fbm(f4 p,int n){float s=0,a=.5f;for(;n--;a*=.5f){s+=a*vn(p.x,p.y,p.z);p=p*2.03f+F(17.1f,3.7f,9.2f);}return s;}
INL void basis(f4 w,f4&u,f4&v){u=unit(cross(fab(w.y)<.99f?F(0,1,0):F(1,0,0),w));v=cross(w,u);}

// ------------------------------------------------------------------ memory
extern uint8_t __heap_base;static uint8_t*heap=nullptr,*floor_=nullptr;
EX(alloc) void*alloc(size_t n){
 if(!heap)heap=&__heap_base;uintptr_t p=((uintptr_t)heap+63)&~(uintptr_t)63;heap=(uint8_t*)(p+n);
 size_t need=((uintptr_t)heap+65535)>>16,have=__builtin_wasm_memory_size(0);if(need>have&&__builtin_wasm_memory_grow(0,need-have)==(size_t)-1)return nullptr;return (void*)p;
}
EX(mark) void mark(){alloc(0);floor_=heap;}
EX(release) void release(){if(floor_)heap=floor_;}
INL void zero(void*p,size_t n){__builtin_memset(p,0,n);}

// ------------------------------------------------------------------ world
const int S=112,D=224,H=72,HD=112,HH=36;
enum Kind:uint8_t{AIRY,CUBE,CUT,CROSS,WATERY,BOXES};
static uint8_t cells[D*D*H+D*H];             // below 128: distance to the nearest block. 128 and up: block id
static uint16_t vol[D*D*H*4];            // half floats: diffused block light, sky exposure
static f4 fogvol[HD*HD*HH];              // half resolution light and sun visibility for the air
struct Mat{f4 tint[3],glow,avg;float reflect,rough,wet,strength,lo,hi;int tile[3],frames[3],em[3],emframes[3],count;f4 a[6],b[6];};
static Mat mats[128];static uint8_t kind[256],proof[256];
const int MAXT=640,MIP=341;static f4 texel[MAXT*MIP];static float LIN[256],GAM[4097];
static int cur[128][3],cure[128][3];
INL size_t at(int X,int Z,int Y){return (size_t(X)*D+Z)*H+Y;}
INL bool inside(int X,int Y,int Z){return unsigned(X)<unsigned(D)&&unsigned(Z)<unsigned(D)&&unsigned(Y)<unsigned(H);}
INL bool solidAt(int X,int Y,int Z){if(!inside(X,Y,Z))return false;uint8_t c=cells[at(X,Z,Y)];return c>127&&proof[c];}
EX(cells_ptr) uint8_t*cells_ptr(){return cells;}
static uint8_t level[D*D*H];             // distance to the nearest block within the same horizontal layer
static uint16_t duo[D*D*H+8];            // both distances side by side: one load per step
EX(level_ptr) uint8_t*level_ptr(){return level;}
static void pairUp(){for(size_t i=0;i<size_t(D)*D*H;i+=16){v128_t a=wasm_v128_load(cells+i),b=wasm_v128_load(level+i);wasm_v128_store(duo+i,wasm_i8x16_shuffle(a,b,0,16,1,17,2,18,3,19,4,20,5,21,6,22,7,23));wasm_v128_store(duo+i+8,wasm_i8x16_shuffle(a,b,8,24,9,25,10,26,11,27,12,28,13,29,14,30,15,31));}}
// Per layer Chebyshev distance. All 72 layers of a column are contiguous, so SIMD handles sixteen layers at once.
static void buildLevel(){
 for(size_t i=0;i<size_t(D)*D*H;i+=16){v128_t v=wasm_v128_load(cells+i);wasm_v128_store(level+i,wasm_v128_andnot(wasm_i8x16_splat(127),wasm_i8x16_shr(v,7)));}
 const v128_t one=wasm_i8x16_splat(1);
 for(int pass=0;pass<2;pass++)for(int a=0;a<D;a++)for(int b=0;b<D;b++){
  const int X=pass?D-1-a:a,Z=pass?D-1-b:b,s=pass?1:-1;uint8_t*r=level+(size_t(X)*D+Z)*H;alignas(16) uint8_t m[80];for(int y=0;y<80;y+=16)wasm_v128_store(m+y,wasm_i8x16_splat(126));
  const int nb[4][2]={{s,-1},{s,0},{s,1},{0,s}};for(int k=0;k<4;k++){const int x=X+nb[k][0],z=Z+nb[k][1];if(unsigned(x)>=unsigned(D)||unsigned(z)>=unsigned(D))continue;const uint8_t*q=level+(size_t(x)*D+z)*H;for(int y=0;y<H;y+=8)wasm_v128_store64_lane(m+y,wasm_u8x16_min(wasm_v128_load64_zero(m+y),wasm_v128_load64_zero(q+y)),0);}
  for(int y=0;y<H;y+=8)wasm_v128_store64_lane(r+y,wasm_u8x16_min(wasm_v128_load64_zero(r+y),wasm_i8x16_add(wasm_v128_load64_zero(m+y),one)),0);
 }
}
EX(vol_ptr) uint16_t*vol_ptr(){return vol;}
EX(fog_ptr) f4*fog_ptr(){return fogvol;}
EX(init) void init(){
 for(int i=0;i<256;i++){float c=i/255.f;LIN[i]=c<=.04045f?c/12.92f:pow_((c+.055f)/1.055f,2.4f);}
 for(int i=0;i<=4096;i++){float c=i/4096.f;GAM[i]=c<=.0031308f?12.92f*c:1.055f*pow_(c,1/2.4f)-.055f;}
}
INL f4 linear(const uint8_t*c){return F(LIN[c[0]],LIN[c[1]],LIN[c[2]]);}
EX(material) void material(int b,const float*p){
 Mat&m=mats[b];kind[b|128]=uint8_t(p[0]);proof[b|128]=p[1]>0;kind[b]=0;proof[b]=0;m.reflect=p[2];m.rough=p[3];m.wet=p[4];m.strength=p[5];m.lo=p[6];m.hi=p[7];
 for(int i=0;i<3;i++){m.tint[i]=load3(p+8+3*i);m.tile[i]=p[23+2*i];m.frames[i]=p[24+2*i];m.em[i]=p[29+2*i];m.emframes[i]=p[30+2*i];}
 m.avg=load3(p+17);m.glow=load3(p+20);m.count=p[35];for(int i=0;i<m.count;i++){m.a[i]=load3(p+36+6*i)*(1/16.f);m.b[i]=load3(p+39+6*i)*(1/16.f);}
}
// 16 px tiles, linearised once, with alpha weighted mip levels: 256 + 64 + 16 + 4 + 1 texels.
EX(textures) void textures(const uint8_t*px,int n){
 for(int t=0;t<n&&t<MAXT;t++){
  f4*o=texel+t*MIP;for(int i=0;i<256;i++,px+=4){o[i]=linear(px);o[i].w=px[3]/255.f;}
  const f4*s=o;f4*d=o+256;for(int w=8;w;w>>=1){for(int y=0;y<w;y++)for(int x=0;x<w;x++){const f4*q=s+(y*2)*(w*2)+x*2;f4 c=S4(0);float a=0;const f4 v[4]={q[0],q[1],q[w*2],q[w*2+1]};for(int k=0;k<4;k++){float g=v[k].w+1e-3f;c+=v[k]*g;a+=g;}c*=1/a;c.w=(v[0].w+v[1].w+v[2].w+v[3].w)*.25f;d[y*w+x]=c;}s=d;d+=w*w;}
 }
}
INL f4 tex0(int t,float u,float v){return texel[t*MIP+iclamp(int(v*16),0,15)*16+iclamp(int(u*16),0,15)];}
INL f4 bilin(const f4*L,int w,float u,float v,float k){
 float x=u*w-.5f,y=v*w-.5f,fx=flo(x),fy=flo(y);int i=int(fx),j=int(fy);x=sat((x-fx-.5f)*k+.5f);y=sat((y-fy-.5f)*k+.5f);const f4*a=L+imax(j,0)*w,*b=L+imin(j+1,w-1)*w;const int p=imax(i,0),q=imin(i+1,w-1);
 if((x<=0||x>=1)&&(y<=0||y>=1))return (y<=0?a:b)[x<=0?p:q];return mix(mix(a[p],a[q],x),mix(b[p],b[q],x),y);
}
// `foot` is the pixel footprint in texels. Below one the blocky look stays, but edges are antialiased analytically.
static f4 texl(int t,float u,float v,float foot){
 const f4*L=texel+t*MIP;if(foot<1)return bilin(L,16,u,v,1/mx(foot,.01f));static const int off[5]={0,256,320,336,340};float lod=mn(log2_(foot),4.f);int l=int(lod);float k=lod-l;f4 a=bilin(L+off[l],16>>l,u,v,1);return l>=4||k<.04f?a:mix(a,bilin(L+off[l+1],8>>l,u,v,1),k);
}
// Exact Chebyshev distance transform, two passes over the 26 neighbourhood. Raw ids go in, distances come out.
EX(build_field) void build_field(){
 for(size_t i=0;i<size_t(D)*D*H;i++)cells[i]=cells[i]?cells[i]|128:127;for(size_t i=size_t(D)*D*H;i<sizeof cells;i++)cells[i]=1;
 alignas(16) uint8_t pad[H+48];
 for(int pass=0;pass<2;pass++)for(int a=0;a<D;a++)for(int b=0;b<D;b++){
  int X=pass?D-1-a:a,Z=pass?D-1-b:b,s=pass?1:-1;uint8_t*r=cells+at(X,Z,0),*t=pad+16;for(int i=0;i<H+48;i++)pad[i]=127;
  const int nb[4][2]={{s,-1},{s,0},{s,1},{0,s}};
  for(int k=0;k<4;k++){int x=X+nb[k][0],z=Z+nb[k][1];if(unsigned(x)>=unsigned(D)||unsigned(z)>=unsigned(D))continue;const uint8_t*q=cells+at(x,z,0);
   for(int y=0;y<H;y+=8){v128_t v=wasm_v128_load64_zero(q+y);v=wasm_v128_andnot(v,wasm_i8x16_shr(v,7));wasm_v128_store64_lane(t+y,wasm_u8x16_min(v,wasm_v128_load64_zero(t+y)),0);}}
  alignas(16) uint8_t dil[H+16];for(int y=0;y<H;y+=16)wasm_v128_store(dil+y,wasm_u8x16_min(wasm_v128_load(t+y),wasm_u8x16_min(wasm_v128_load(t+y-1),wasm_v128_load(t+y+1))));
  int prev=127;for(int j=0;j<H;j++){int y=pass?H-1-j:j;int c=r[y];if(c>127){prev=0;continue;}c=imin(c,imin(imin(dil[y],prev)+1,127));r[y]=c;prev=c;}
 }
 buildLevel();pairUp();
}

// ------------------------------------------------------------------ environment. Order matches FIELDS in scene.ts.
static f4 eZen,eHor,eNad,eFog,eAmb,eSkyl,eSun,eSunC,eNebA,eNebB,eAuA,eAuB,eCloud,eMoonD,ePlanD,ePlanA,ePlanB,eHoleD,eHoleC,eSea,eKeyD,eKeyC,eRimD,eRimC,eFlashC,sunU,sunV;
static float eDens,eBase,eFall,eFogSun,eSunSize,eSunGlow,eGlow,eShaft,eStars,eNeb,eAur,eClouds,eCloudY,eMoon,eMoonS,ePlan,ePlanS,eHole,eHoleS,eSeaK,eClar,eSub,eCaus,eBounce,eReach,eFlash,eTime,eSteps,eGi,eRing,sunL;
static uint32_t nebKey=0,skyKey=1;static float pixel=0;
EX(set_env) void set_env(const float*p){
 float nb[8];for(int i=0;i<7;i++)nb[i]=p[33+i];
 auto v=[&](f4&o){o=load3(p);p+=3;};auto s=[&](float&o){o=*p++;};
 v(eZen);v(eHor);v(eNad);v(eFog);s(eDens);s(eBase);s(eFall);s(eFogSun);v(eAmb);v(eSkyl);v(eSun);v(eSunC);s(eSunSize);s(eSunGlow);s(eGlow);s(eShaft);
 s(eStars);s(eNeb);v(eNebA);v(eNebB);s(eAur);v(eAuA);v(eAuB);s(eClouds);s(eCloudY);v(eCloud);s(eMoon);v(eMoonD);s(eMoonS);s(ePlan);v(ePlanD);s(ePlanS);v(ePlanA);v(ePlanB);
 s(eHole);v(eHoleD);s(eHoleS);v(eHoleC);s(eSeaK);v(eSea);s(eClar);s(eSub);s(eCaus);v(eKeyD);v(eKeyC);v(eRimD);v(eRimC);s(eBounce);s(eReach);s(eFlash);v(eFlashC);s(eTime);s(eSteps);s(eGi);s(eRing);
 basis(eSun,sunU,sunV);sunL=luma(eSunC);uint32_t k=2166136261u;for(int i=0;i<7;i++){union{float f;uint32_t u;}q;q.f=nb[i];k=(k^q.u)*16777619u;}if(k!=nebKey){nebKey=k;skyKey++;}
 for(int b=0;b<128;b++)for(int i=0;i<3;i++){const Mat&m=mats[b];auto g=[&](int t,int n){return n>1?t+int(eTime*10)%n:t;};cur[b][i]=g(m.tile[i],m.frames[i]);cure[b][i]=m.em[i]<0?-1:g(m.em[i],m.emframes[i]);}
}

// ------------------------------------------------------------------ rays against the grid
struct Hit{float t=FAR;int type=0,axis=1,sgn=1,X=0,Y=0,Z=0,b=0,slot=1,part=0;float u=0,v=0,rim=0,gloss=0;f4 n=F(0,1,0),c=S4(0),e=S4(0);};
enum{NONE,FACE,PLANT,ACTOR};
INL f4 axisn(int a,float s){return a==0?F(s,0,0):a==1?F(0,s,0):F(0,0,s);}
INL void uvOf(f4 p,int a,int s,float&u,float&v){
 float x=fract(p.x),y=fract(p.y),z=fract(p.z);if(a==1){u=x;v=z;}else if(a==2){u=s>0?x:1-x;v=1-y;}else{u=s>0?1-z:z;v=1-y;}
}
static bool plant(int b,int X,int Y,int Z,f4 o,f4 d,float a,float e,Hit&h){
 bool hit=false;float x=X-S,y=Y-16,z=Z-S;
 for(int s=-1;s<2;s+=2){
  float den=d.x+s*d.z;if(fab(den)<1e-6f)continue;float t=(x+.5f-o.x+s*(z+.5f-o.z))/den;if(t<a-1e-4f||t>e+1e-4f||t>=h.t||t<1e-3f)continue;
  float u=o.x+d.x*t-x,v=1-(o.y+d.y*t-y);if(u<0||u>=1||v<0||v>=1||tex0(cur[b][1],u,v).w<.392f)continue;
  h.t=t;h.type=PLANT;h.X=X;h.Y=Y;h.Z=Z;h.b=b;h.slot=1;h.u=u;h.v=v;h.n=F(0,1,0);h.axis=1;h.sgn=1;hit=true;
 }
 return hit;
}
static bool shapes(int b,int X,int Y,int Z,f4 o,f4 d,f4 inv,Hit&h,bool shadow){
 const Mat&m=mats[b];bool hit=false;f4 c=F(X-S,Y-16,Z-S)-o;
 for(int i=0;i<m.count;i++){
  f4 p=(c+m.a[i])*inv,q=(c+m.b[i])*inv,lo=vmin(p,q),hi=vmax(p,q);int a=lo.x>lo.y?(lo.x>lo.z?0:2):(lo.y>lo.z?1:2);float t=lo[a],e=mn(hi.x,mn(hi.y,hi.z));
  if(t>=e||t<1e-4f||t>=h.t)continue;int s=d[a]>0?-1:1;f4 n=axisn(a,s);float u,v;uvOf(o+d*t-n*1e-4f,a,s,u,v);int sl=a==1?(s>0?0:2):1;
  if(tex0(cur[b][sl],u,v).w<.392f)continue;if(shadow)return true;h.t=t;h.type=FACE;h.axis=a;h.sgn=s;h.n=n;h.X=X;h.Y=Y;h.Z=Z;h.b=b;h.slot=sl;h.u=u;h.v=v;hit=true;
 }
 return hit;
}
INL f4 inverse(f4 d){auto g=[](float v){return 1/(fab(v)<1e-9f?(v<0?-1e-9f:1e-9f):v);};return F(g(d.x),g(d.y),g(d.z));}
#ifdef STATS
static uint32_t stats[8];
EX(stats_ptr) uint32_t*stats_ptr(){return stats;}
#define COUNT(i) stats[i]++
#else
#define COUNT(i)
#endif
// Returns 0 for a miss and 1 for a hit. In `probe` mode it returns 2 as soon as a see-through block is involved.
static int walk(f4 o,f4 d,f4 inv,Hit&h,bool shadow,bool dry,float start,bool probe=false,int side=1){
 float a0=(-S-o.x)*inv.x,a1=(S-o.x)*inv.x,b0=(-16-o.y)*inv.y,b1=(H-16-o.y)*inv.y,c0=(-S-o.z)*inv.z,c1=(S-o.z)*inv.z;
 float t=start,ta=mn(a0,a1),tb=mn(b0,b1),tc=mn(c0,c1);if(ta>t){t=ta;side=0;}if(tb>t){t=tb;side=1;}if(tc>t){t=tc;side=2;}
 const float end=mn(h.t,mn(mx(a0,a1),mn(mx(b0,b1),mx(c0,c1)))-1e-3f);if(t>=end)return 0;COUNT(shadow?2:0);
 const int sx=d.x<0?-1:1,sy=d.y<0?-1:1,sz=d.z<0?-1:1;const float ox=o.x+S,oy=o.y+16,oz=o.z+S,t1=t>0?t+1e-4f:0;
 int X=iclamp(fi(ox+d.x*t1),0,D-1),Y=iclamp(fi(oy+d.y*t1),0,H-1),Z=iclamp(fi(oz+d.z*t1),0,D-1);
 const float ax=fab(inv.x),ay=fab(inv.y),az=fab(inv.z),dx=fab(d.x),dy=fab(d.y),dz=fab(d.z);
 float tx=((sx>0?X+1:X)-ox)*inv.x,ty=((sy>0?Y+1:Y)-oy)*inv.y,tz=((sz>0?Z+1:Z)-oz)*inv.z;
 for(int guard=0;guard<900;guard++){
  COUNT(shadow?3:1);const int cell2=duo[(X*D+Z)*H+Y],c=cell2&255;int rx=c-1,ry=c-1,rz=c-1;
  if(c<128){ // open air: leave the free cube, or the free square of this layer when that reaches further
   const int rl=(cell2>>8)-1;float ex=tx+rx*ax,ey=ty+ry*ay,ez=tz+rz*az;const float fx=tx+rl*ax,fz=tz+rl*az;if(mn(fx,mn(ty,fz))>mn(ex,mn(ey,ez))){rx=rz=rl;ry=0;ex=fx;ey=ty;ez=fz;}
   int nx=rx+1,ny=ry+1,nz=rz+1;
   if(ex<=ey&&ex<=ez){t=ex;side=0;ny=t>ty?imin(ry,int((t-ty)*dy)+1):0;nz=t>tz?imin(rz,int((t-tz)*dz)+1):0;}
   else if(ey<=ez){t=ey;side=1;nx=t>tx?imin(rx,int((t-tx)*dx)+1):0;nz=t>tz?imin(rz,int((t-tz)*dz)+1):0;}
   else{t=ez;side=2;nx=t>tx?imin(rx,int((t-tx)*dx)+1):0;ny=t>ty?imin(ry,int((t-ty)*dy)+1):0;}
   if(t>=end)return 0;X+=nx*sx;Y+=ny*sy;Z+=nz*sz;if(unsigned(X)>=unsigned(D)||unsigned(Y)>=unsigned(H)||unsigned(Z)>=unsigned(D))return 0;tx+=nx*ax;ty+=ny*ay;tz+=nz*az;continue;
  }
  if(c>127){
   const int k=kind[c],b=c&127;
   if(k==CUBE&&shadow)return 1;
   if(k!=WATERY||!(dry||shadow)){
    if(probe&&k!=WATERY)return 2;
    if(k==CROSS&&shadow){}
    else{
     if(k<=CUT||k==WATERY){
      int s=side==0?-sx:side==1?-sy:-sz;float u,v;uvOf(o+d*t,side,s,u,v);int sl=side==1?(s>0?0:2):1;
      if(k!=CUT||tex0(cur[b][sl],u,v).w>=.392f){if(shadow)return 1;h.t=t;h.type=FACE;h.axis=side;h.sgn=s;h.n=axisn(side,s);h.X=X;h.Y=Y;h.Z=Z;h.b=b;h.slot=sl;h.u=u;h.v=v;return 1;}
     }else if(k==CROSS){if(plant(b,X,Y,Z,o,d,t,mn(tx,mn(ty,tz)),h))return 1;}
     else if(shapes(b,X,Y,Z,o,d,inv,h,shadow))return 1;
    }
   }
  }
  if(tx<=ty&&tx<=tz){t=tx;tx+=ax;side=0;X+=sx;}else if(ty<=tz){t=ty;ty+=ay;side=1;Y+=sy;}else{t=tz;tz+=az;side=2;Z+=sz;}
  if(t>=end)return 0;
 }
 return 0;
}
// Sixteen independent rays in lockstep. A single ray spends most of its time waiting for its own previous step,
// so four SIMD groups are interleaved: while one waits, the other three compute.
const int PK=16;
struct Packet{alignas(16) float o[3][PK],d[3][PK],end[PK],t[PK],c[3][PK];alignas(16) float side[PK];uint8_t hit[PK],id[PK];int n=0;
 void add(f4 a,f4 b,float e){o[0][n]=a.x+S;o[1][n]=a.y+16;o[2][n]=a.z+S;d[0][n]=b.x;d[1][n]=b.y;d[2][n]=b.z;end[n]=e;n++;}};
INL f4 sel(v128_t m,f4 a,f4 b){return (f4)wasm_v128_bitselect((v128_t)a,(v128_t)b,m);}
INL v128_t lt4(f4 a,f4 b){return wasm_f32x4_lt((v128_t)a,(v128_t)b);}
INL v128_t le4(f4 a,f4 b){return wasm_f32x4_le((v128_t)a,(v128_t)b);}
INL f4 keep4(f4 a,v128_t m){return (f4)wasm_v128_and((v128_t)a,m);}
INL f4 floor4(f4 a){return (f4)wasm_f32x4_floor((v128_t)a);}
// hit: 0 miss, 1 full block, 2 something with holes or a shape of its own, to be finished by the scalar walk.
static void walk16(Packet&p,bool shadow){
 const int G=(p.n+3)>>2;f4 X[4],Y[4],Z[4],tx[4],ty[4],tz[4],ax[4],ay[4],az[4],sx[4],sy[4],sz[4],dx[4],dy[4],dz[4],t[4],end[4],sd[4];v128_t act[4];const f4 O=S4(0),I=S4(1);
 for(int i=p.n;i<G*4;i++){p.end[i]=-1;for(int k=0;k<3;k++)p.o[k][i]=p.d[k][i]=1;}for(int i=0;i<PK;i++)p.hit[i]=0;
 for(int g=0;g<G;g++){
  auto L=[&](const float*a){return *(const f4*)(a+g*4);};auto inv=[&](f4 v){return 1.f/sel(lt4(vabs(v),S4(1e-9f)),S4(1e-9f),v);};
  f4 ox=L(p.o[0]),oy=L(p.o[1]),oz=L(p.o[2]),ux=L(p.d[0]),uy=L(p.d[1]),uz=L(p.d[2]),ix=inv(ux),iy=inv(uy),iz=inv(uz),a0=(O-ox)*ix,a1=(S4(D)-ox)*ix,b0=(O-oy)*iy,b1=(S4(H)-oy)*iy,c0=(O-oz)*iz,c1=(S4(D)-oz)*iz;
  f4 la=vmin(a0,a1),lb=vmin(b0,b1),lc=vmin(c0,c1),tn=vmax(vmax(la,lb),vmax(lc,O)),tf=vmin(L(p.end),vmin(vmax(a0,a1),vmin(vmax(b0,b1),vmax(c0,c1)))-1e-3f);v128_t in=lt4(O,tn);
  act[g]=lt4(tn,tf);sd[g]=sel(wasm_v128_andnot(in,lt4(la,tn)),O,sel(wasm_v128_andnot(in,lt4(lc,tn)),S4(2),I));f4 t1=keep4(tn+1e-4f,in);
  sx[g]=sel(lt4(ux,O),-I,I);sy[g]=sel(lt4(uy,O),-I,I);sz[g]=sel(lt4(uz,O),-I,I);X[g]=vmin(vmax(floor4(ox+ux*t1),O),S4(D-1));Y[g]=vmin(vmax(floor4(oy+uy*t1),O),S4(H-1));Z[g]=vmin(vmax(floor4(oz+uz*t1),O),S4(D-1));
  tx[g]=(X[g]+vmax(sx[g],O)-ox)*ix;ty[g]=(Y[g]+vmax(sy[g],O)-oy)*iy;tz[g]=(Z[g]+vmax(sz[g],O)-oz)*iz;ax[g]=vabs(ix);ay[g]=vabs(iy);az[g]=vabs(iz);dx[g]=vabs(ux);dy[g]=vabs(uy);dz[g]=vabs(uz);t[g]=tn;end[g]=tf;
 }
 const v128_t top=wasm_i32x4_splat(D*D*H-1),v127=wasm_i32x4_splat(127);
 for(int guard=0;guard<500;guard++){
  bool any=false;
  for(int g=0;g<G;g++){
   v128_t A=act[g];if(!wasm_v128_any_true(A))continue;any=true;
   v128_t q=wasm_u32x4_min(wasm_i32x4_trunc_sat_f32x4((v128_t)(X[g]*float(D*H)+Z[g]*float(H)+Y[g])),top),raw=wasm_i32x4_make(duo[wasm_i32x4_extract_lane(q,0)],duo[wasm_i32x4_extract_lane(q,1)],duo[wasm_i32x4_extract_lane(q,2)],duo[wasm_i32x4_extract_lane(q,3)]),ci=wasm_v128_and(raw,wasm_i32x4_splat(255));
   int m=wasm_i32x4_bitmask(wasm_v128_and(A,wasm_i32x4_gt(ci,v127)));
   if(m){
    alignas(16) int32_t ca[4],aa[4];alignas(16) float ta[4],sa[4],xa[4],ya[4],za[4];wasm_v128_store(ca,ci);wasm_v128_store(aa,A);*(f4*)ta=t[g];*(f4*)sa=sd[g];*(f4*)xa=X[g];*(f4*)ya=Y[g];*(f4*)za=Z[g];
    for(int l=0;l<4;l++)if(m>>l&1){const int k=kind[ca[l]],i=g*4+l;if(shadow&&(k==CROSS||k==WATERY)){ca[l]=1;continue;}p.hit[i]=k==CUBE?1:2;p.id[i]=ca[l]&127;p.t[i]=ta[l];p.side[i]=sa[l];p.c[0][i]=xa[l];p.c[1][i]=ya[l];p.c[2][i]=za[l];aa[l]=0;}
    ci=wasm_v128_load(ca);A=wasm_v128_load(aa);if(!wasm_v128_any_true(A)){act[g]=A;continue;}
   }
   const f4 r=(f4)wasm_f32x4_convert_i32x4(ci)-1.f,rl=vmax((f4)wasm_f32x4_convert_i32x4(wasm_u32x4_shr(raw,8))-1.f,O);f4 ex=tx[g]+r*ax[g],ey=ty[g]+r*ay[g],ez=tz[g]+r*az[g],e=vmin(ex,vmin(ey,ez));
   const f4 fx=tx[g]+rl*ax[g],fz=tz[g]+rl*az[g],fe=vmin(fx,vmin(ty[g],fz));const v128_t flat=lt4(e,fe);const f4 rh=sel(flat,rl,r),rv=keep4(r,wasm_v128_not(flat));ex=sel(flat,fx,ex);ey=sel(flat,ty[g],ey);ez=sel(flat,fz,ez);e=vmax(e,fe);A=wasm_v128_and(A,lt4(e,end[g]));
   v128_t mx_=le4(ex,e),my_=wasm_v128_andnot(le4(ey,e),mx_),mz_=wasm_v128_not(wasm_v128_or(mx_,my_));
   auto cross=[&](f4 a,f4 b,f4 lim){return keep4(vmin(lim,floor4((e-a)*b)+1.f),lt4(a,e));};
   f4 nx=keep4(sel(mx_,rh+1.f,cross(tx[g],dx[g],rh)),A),ny=keep4(sel(my_,rv+1.f,cross(ty[g],dy[g],rv)),A),nz=keep4(sel(mz_,rh+1.f,cross(tz[g],dz[g],rh)),A);
   X[g]+=nx*sx[g];Y[g]+=ny*sy[g];Z[g]+=nz*sz[g];tx[g]+=nx*ax[g];ty[g]+=ny*ay[g];tz[g]+=nz*az[g];t[g]=sel(A,e,t[g]);sd[g]=sel(A,sel(mx_,O,sel(my_,I,S4(2))),sd[g]);act[g]=A;
  }
  if(!any)break;
 }
}
// Turns packet result i into a full hit record.
static void settle(const Packet&p,int i,f4 o,f4 d,Hit&h){
 if(!p.hit[i])return;const int a=int(p.side[i]);if(p.hit[i]==2){walk(o,d,inverse(d),h,false,false,p.t[i],false,a);return;}
 const int s=d[a]<0?1:-1;h.t=p.t[i];h.type=FACE;h.axis=a;h.sgn=s;h.n=axisn(a,s);h.X=int(p.c[0][i]);h.Y=int(p.c[1][i]);h.Z=int(p.c[2][i]);h.b=p.id[i];h.slot=a==1?(s>0?0:2):1;uvOf(o+d*h.t,a,s,h.u,h.v);
}

// How far a whole bundle of rays can travel before any of them could touch a block.
static float beam(f4 o,f4 d,float spread,float t=0){
 for(int i=0;i<40;i++){
  f4 p=o+d*t;int X=fi(p.x)+S,Y=fi(p.y)+16,Z=fi(p.z)+S;if(!inside(X,Y,Z))return t;int c=cells[at(X,Z,Y)];if(c>127)return t;
  float x=fract(p.x),y=fract(p.y),z=fract(p.z),m=c-1+mn(mn(mn(x,1-x),mn(y,1-y)),mn(z,1-z)),s=(m-t*spread)/(1+spread);if(s<.3f)return t;t+=s;
 }
 return t;
}

// ------------------------------------------------------------------ boxes that move
struct Cam{f4 o,f,r,u;float lens,ox,oy;};
struct Take{const f4*parts,*nodes;const f4*feet;const float*lamps;int nodeCount,feetCount,lampCount,partCount;Cam cam;};
static Take take[8];static const uint8_t*skins=nullptr,*glows=nullptr;
static bool boxHit(const Take&s,int id,f4 o,f4 d,Hit&h,bool shadow){
 const f4*b=s.parts+id*6;f4 X=b[2],Y=b[3],Z=cross(X,Y),c=b[0]-o;
 f4 P=F(dot(c,X),dot(c,Y),dot(c,Z)),R=F(dot(d,X),dot(d,Y),dot(d,Z)),I=inverse(R),k=vabs(I)*b[1],m=P*I,l=m-k,u=m+k;
 int a=l.x>l.y?(l.x>l.z?0:2):(l.y>l.z?1:2);float t=l[a],f=mn(u.x,mn(u.y,u.z));if(t>=f||t<1e-4f||t>=h.t)return false;
 f4 g=R*t-P;bool front=R[a]<0;f4 col,em;
 if(b[0].w<0){
  if(shadow)return true;int i0=fi(g.x*16),j0=fi(g.y*16),k0=fi(g.z*16);if(a==0)i0=front;if(a==1)j0=front;if(a==2)k0=front;
  col=b[4]*(.86f+.28f*cell(i0+int(b[5].w),j0,k0+a*17));em=col*b[4].w;
 }else{
  float x=.5f+g.x/(2*b[1].x),y=.5f-g.y/(2*b[1].y),z=.5f+g.z/(2*b[1].z);int fl=int(b[1].w),uv=int(X.w),dm=int(Y.w),U=uv&63,V=uv>>6,w=dm&31,hh=dm>>5&31,dd=dm>>10,sk=int(b[5].z),vo=int(b[5].w);bool side=front;
  auto px=[](float q,int n){return imin(n-1,imax(0,int(q*n)));};if(fl&2){x=1-x;if(a==0)side=!side;}
  if(a==2){U+=dd+(side?0:dd+w)+px(side?x:1-x,w);V+=dd+vo+px(y,hh);}
  if(a==0){U+=(side?w+dd:0)+px(side?1-z:z,dd);V+=dd+vo+px(y,hh);}
  if(a==1){U+=dd+(side?0:w)+px(x,w);V+=px(side?z:1-z,dd);}
  size_t q=4*(sk*4096+(V&63)*64+(U&63));const uint8_t*c2=skins+q,*g2=glows+q;if((fl&1)&&c2[3]<100)return false;if(shadow)return true;
  col=linear(c2)*b[4];em=col*b[4].w+linear(g2)*(g2[3]*6.f/255);
 }
 h.t=t;h.type=ACTOR;h.n=(a==0?X:a==1?Y:Z)*(front?1.f:-1.f);h.n.w=0;h.c=col;h.e=em;h.rim=b[5].x;h.gloss=b[5].y;h.part=id*8+a*2+front;return true;
}
static bool actors(const Take&s,f4 o,f4 d,f4 inv,Hit&h,bool shadow){
 bool found=false;
 for(int i=0;i<s.nodeCount;){
  f4 A=s.nodes[i*2],B=s.nodes[i*2+1],p=(A-o)*inv,q=(B-o)*inv,lo=vmin(p,q),hi=vmax(p,q);float n=mx(mx(lo.x,lo.y),mx(lo.z,0.f)),e=mn(mn(hi.x,hi.y),mn(hi.z,h.t));
  if(n>e){i=int(A.w);continue;}
  i++;if(B.w<0)continue;if(boxHit(s,int(B.w),o,d,h,shadow)){if(shadow)return true;found=true;}
 }
 return found;
}
// Two flat bins per take: which boxes can a screen tile see, and which can shade a point along the sun.
const int SG=48,BIN=60000;struct Bins{int n;int*start;uint16_t*item;};static Bins lens[8],sunb[8];static float sunLo[8][2],sunK[8][2];static int*binMem=nullptr;static uint16_t*binItems=nullptr;static int tilesX=0,tilesY=0;
template<class Fn>static void binify(Bins&b,int nx,int ny,int parts,Fn rect){
 zero(b.start,size_t(nx*ny+1)*4);int r[4];for(int pass=0;pass<2;pass++){for(int i=0;i<parts;i++){if(!rect(i,r))continue;for(int y=r[1];y<=r[3];y++)for(int x=r[0];x<=r[2];x++){int k=y*nx+x;if(!pass)b.start[k+1]++;else if(b.start[k]<BIN)b.item[b.start[k]++]=i;}}
  if(!pass){for(int k=0;k<nx*ny;k++)b.start[k+1]+=b.start[k];}else{for(int k=nx*ny;k>0;k--)b.start[k]=b.start[k-1];b.start[0]=0;}}
}
static void cull(int k,int W,int H2){
 Take&s=take[k];const Cam&c=s.cam;const int np=(s.nodeCount+1)/2;s.partCount=np;
 auto extent=[&](int i,f4 v){const f4*b=s.parts+i*6;f4 Z=cross(b[2],b[3]);return fab(dot(b[2],v))*b[1].x+fab(dot(b[3],v))*b[1].y+fab(dot(Z,v))*b[1].z+.01f;};
 binify(lens[k],tilesX,tilesY,np,[&](int i,int*r){f4 p=s.parts[i*6]-c.o;float z=dot(p,c.f),ez=extent(i,c.f);if(z+ez<.02f)return false;float n=z-ez;if(n<.08f){r[0]=r[1]=0;r[2]=tilesX-1;r[3]=tilesY-1;return true;}
  float x=dot(p,c.r),y=dot(p,c.u),ex=extent(i,c.r),ey=extent(i,c.u),f=z+ez,g=1/c.lens;auto lo=[&](float v){return v*(v<0?1/n:1/f)*g;};auto hi=[&](float v){return v*(v>0?1/n:1/f)*g;};
  float x0=W*.5f+lo(x-ex)-1.5f,x1=W*.5f+hi(x+ex)+1.5f,y0=H2*.5f-hi(y+ey)-1.5f,y1=H2*.5f-lo(y-ey)+1.5f;if(x1<0||y1<0||x0>=W||y0>=H2)return false;r[0]=imax(0,int(x0)>>3);r[2]=imin(tilesX-1,int(x1)>>3);r[1]=imax(0,int(y0)>>3);r[3]=imin(tilesY-1,int(y1)>>3);return true;});
 float lo[2]={1e9f,1e9f},hi[2]={-1e9f,-1e9f};for(int i=0;i<np;i++){f4 p=s.parts[i*6];float u=dot(p,sunU),v=dot(p,sunV),e=extent(i,sunU)+.3f,g=extent(i,sunV)+.3f;lo[0]=mn(lo[0],u-e);hi[0]=mx(hi[0],u+e);lo[1]=mn(lo[1],v-g);hi[1]=mx(hi[1],v+g);}
 for(int a=0;a<2;a++){sunLo[k][a]=lo[a];sunK[k][a]=SG/mx(1e-3f,hi[a]-lo[a]);}
 binify(sunb[k],SG,SG,np,[&](int i,int*r){f4 p=s.parts[i*6];float u=dot(p,sunU),v=dot(p,sunV),e=extent(i,sunU)+.3f,g=extent(i,sunV)+.3f;r[0]=iclamp(int((u-e-lo[0])*sunK[k][0]),0,SG-1);r[2]=iclamp(int((u+e-lo[0])*sunK[k][0]),0,SG-1);r[1]=iclamp(int((v-g-lo[1])*sunK[k][1]),0,SG-1);r[3]=iclamp(int((v+g-lo[1])*sunK[k][1]),0,SG-1);return true;});
}
static bool shaded(const Take&s,f4 o,f4 d){
 const int k=int(&s-take);float u=(dot(o,sunU)-sunLo[k][0])*sunK[k][0],v=(dot(o,sunV)-sunLo[k][1])*sunK[k][1];if(u<0||v<0||u>=SG||v>=SG)return false;
 const Bins&b=sunb[k];int q=int(v)*SG+int(u);Hit h;h.t=MARCH;for(int i=b.start[q];i<b.start[q+1];i++)if(boxHit(s,b.item[i],o,d,h,true))return true;return false;
}

// ------------------------------------------------------------------ remembered sun visibility, two bits per block face
static uint16_t faceSun[D*D*H];static f4 faceDir;
enum{UNKNOWN,LIT,DARK,MIXED};
extern "C" void clearFaces();
EX(forget) void forget(){zero(faceSun,sizeof faceSun);clearFaces();faceDir=eSun;}
EX(load_world) void load_world(){pairUp();}
static int faceState(int X,int Y,int Z,int axis,int sgn){
 size_t q=at(X,Z,Y);const int sh=(axis*2+(sgn>0))*2;int st=faceSun[q]>>sh&3;if(st)return st;const f4 inv=inverse(eSun),n=axisn(axis,sgn);int hit=0;st=0;
 for(int i=0;i<9&&!st;i++){
  float u=.04f+.46f*(i%3),v=.04f+.46f*(i/3),w=sgn>0?1.002f:-.002f;f4 p=F(X-S,Y-16,Z-S)+(axis==0?F(w,u,v):axis==1?F(u,w,v):F(u,v,w))+n*.001f;Hit k;k.t=MARCH;int r=walk(p,eSun,inv,k,true,false,0,true);
  if(r==2)st=MIXED;hit+=r==1;if(hit&&hit<i+1)st=MIXED;
 }
 if(!st)st=hit?DARK:LIT;faceSun[q]|=st<<sh;return st;
}

// ------------------------------------------------------------------ light volume
INL f4 half4(const uint16_t*p){return (f4)wasm_i32x4_shl(wasm_u32x4_load16x4(p),13)*5.192296858534828e33f;}
INL void putHalf(uint16_t*o,f4 v){v=vmin(vmax(v,S4(0)),S4(60000.f))*1.925929944387236e-34f;v128_t q=wasm_u32x4_shr(wasm_i32x4_add((v128_t)v,wasm_i32x4_splat(0x1000)),13);wasm_v128_store64_lane(o,wasm_u16x8_narrow_i32x4(q,q),0);}
EX(bake) void bake(int sweeps){
 const size_t N=size_t(D)*D*H;f4*V=(f4*)alloc(N*16);uint8_t*fl=(uint8_t*)alloc(N);zero(V,N*16);const int off[6]={1,-1,H,-H,D*H,-D*H};const bool sunny=sunL>.001f;const f4 inv=inverse(eSun);
 for(int X=0;X<D;X++)for(int Z=0;Z<D;Z++){int sky=2;for(int Y=H-1;Y>=0;Y--){size_t q=at(X,Z,Y);int o=!proof[cells[q]];if(!o)sky=0;fl[q]=o|sky;}}
 // Sun visibility: exact beside surfaces, one ray per 2 x 2 x 2 block in open air.
 if(sunny)for(int X=0;X<D;X++)for(int Z=0;Z<D;Z++)for(int Y=0;Y<H;Y++){
  size_t q=at(X,Z,Y);if(!(fl[q]&1))continue;
  if(cells[q]<128&&cells[q]>2&&((X|Y|Z)&1)){fl[q]|=fl[at(X&~1,Z&~1,Y&~1)]&4;continue;}
  Hit h;h.t=MARCH;if(!walk(F(X-S+.5f,Y-15.5f,Z-S+.5f),eSun,inv,h,true,false,0))fl[q]|=4;
 }
 const f4 dir[6]={F(0,1,0),F(0,-1,0),F(0,0,1),F(0,0,-1),F(1,0,0),F(-1,0,0)};
 uint32_t*list[2];f4*src[2];size_t n[2]={0,0};list[0]=(uint32_t*)alloc(N*2+64);list[1]=(uint32_t*)alloc(N*2+64);
 // Cells far away from everything stay dark, so only the neighbourhood of surfaces is solved.
 for(int X=1;X<D-1;X++)for(int Z=1;Z<D-1;Z++)for(int Y=1;Y<H-1;Y++){size_t q=at(X,Z,Y);if(!(fl[q]&1))continue;if(fl[q]&2)V[q].w=1;if(cells[q]<128&&cells[q]>13&&(fl[q]&2))continue;int c=(X+Z+Y)&1,shut=0;for(int j=0;j<6;j++)shut+=!(fl[q+off[j]]&1);list[c][n[c]++]=uint32_t(q)|uint32_t(shut)<<23|(fl[q]&2?0x80000000u:0);}
 src[0]=(f4*)alloc(n[0]*16);src[1]=(f4*)alloc(n[1]*16);
 for(int c=0;c<2;c++)for(size_t i=0;i<n[c];i++){
  size_t q=list[c][i]&0x7fffff;f4 s=cells[q]>127?mats[cells[q]&127].glow:S4(0);
  if((list[c][i]>>23)&7)for(int k=0;k<6;k++){int m=cells[q+off[k]];if(m<128||!proof[m])continue;s+=mats[m&127].glow;float nd=-dot(dir[k],eSun);if((fl[q]&4)&&nd>0)s+=mats[m&127].avg*eSunC*(nd*eBounce);}
  s.w=0;src[c][i]=s;
 }
 const float R=mx(1.f,eReach),kd=1-1/(6*R*R);const f4 kk=F(kd,kd,kd,.965f)*(1/6.f),wl=F(.45f,.45f,.45f,.55f);const float om=1.55f;
 for(int it=0;it<sweeps;it++)for(int c=0;c<2;c++){const uint32_t*L=list[c];const f4*sr=src[c];for(size_t i=0;i<n[c];i++){
  uint32_t e=L[i];size_t q=e&0x7fffff;f4 v=V[q],s=V[q+1]+V[q-1]+V[q+H]+V[q-H]+V[q+D*H]+V[q-D*H];s+=wl*float((e>>23)&7)*v;v+=om*(sr[i]+kk*s-v);if(e>>31)v.w=1;V[q]=v;
 }}
 for(size_t q=0;q<N;q++)putHalf(vol+q*4,V[q]);
 for(int i=0;i<HD;i++)for(int k=0;k<HD;k++)for(int j=0;j<HH;j++){f4 s=S4(0);int c=0;for(int m=0;m<8;m++){size_t q=at(i*2+(m&1),k*2+(m>>1&1),j*2+(m>>2));if(!(fl[q]&1))continue;c++;f4 v=vmax(V[q],S4(0));v.w=fl[q]&4?1:0;s+=v;}fogvol[(size_t(i)*HD+k)*HH+j]=c?s*(1.f/c):s;}
}
static f4 volume(f4 p){
 float x=p.x+S-.5f,y=p.y+15.5f,z=p.z+S-.5f;int i=iclamp(fi(x),0,D-2),j=iclamp(fi(y),0,H-2),k=iclamp(fi(z),0,D-2);x=sat(x-i);y=sat(y-j);z=sat(z-k);float W=0;f4 o=S4(0);
 for(int c=0;c<8;c++){float w=(c&1?x:1-x)*(c&2?y:1-y)*(c&4?z:1-z);if(w<1e-4f)continue;size_t q=at(i+(c&1),k+(c>>2),j+(c>>1&1));if(proof[cells[q]])continue;W+=w;o+=half4(vol+q*4)*w;}
 return W>0?o*(1/W):o;
}
// One entry per visible block face: light at a 3 x 3 grid, occlusion of the eight neighbours, remembered sun.
struct Face{uint32_t key;uint8_t sun,agree,occ,used;uint16_t light[9][4];};const int FC=1<<15;static Face faces[FC];
static const int8_t AX[3][2]={{2,1},{0,2},{0,1}}; // surface axes in the order corner shading uses them
static const Face&face(int X,int Y,int Z,int axis,int sgn,bool cube){
 const uint32_t key=(uint32_t((X*D+Z)*H+Y)*6+axis*2+(sgn>0))+1;Face&f=faces[(key*2654435761u)>>17];if(f.key==key)return f;
 f.key=key;const int a=AX[axis][0],b=AX[axis][1];int c[3]={X,Y,Z};f4 o=F(X-S,Y-16,Z-S);o[axis]+=sgn>0?1.5f:-.5f;f.occ=0;f.agree=0;
 for(int j=0;j<3;j++)for(int i=0;i<3;i++){f4 p=o;p[a]+=i*.5f;p[b]+=j*.5f;putHalf(f.light[j*3+i],volume(p));}
 const bool track=cube&&sunL>.001f;int st=track?faceState(X,Y,Z,axis,sgn):MIXED;f.sun=st==MIXED?0:st;
 for(int k=0,m=0;k<9;k++){if(k==4)continue;int n[3]={c[0],c[1],c[2]};n[a]+=k%3-1;n[b]+=k/3-1;int u[3]={n[0],n[1],n[2]};u[axis]+=sgn;const bool wall=solidAt(u[0],u[1],u[2]);if(wall)f.occ|=1<<m;
  if(f.sun&&!wall&&solidAt(n[0],n[1],n[2])&&faceState(n[0],n[1],n[2],axis,sgn)==st)f.agree|=1<<m;m++;}
 return f;
}
extern "C" void clearFaces(){zero(faces,sizeof faces);}
INL f4 faceLight(const Face&f,float u,float v){u*=2;v*=2;int i=u>=1,j=v>=1;u-=i;v-=j;const uint16_t(*l)[4]=f.light+j*3+i;return mix(mix(half4(l[0]),half4(l[1]),u),mix(half4(l[3]),half4(l[4]),u),v);}
INL float faceShade(const Face&f,float u,float v){
 const int su=u>.5f,sv=v>.5f;const float U=sat((fab(u-.5f)-.03f)*2.1f),V=sat((fab(v-.5f)-.03f)*2.1f);static const uint8_t side[2]={3,4},row[2]={1,6},diag[2][2]={{0,2},{5,7}};
 const int a=U>0&&(f.occ>>side[su]&1),e=V>0&&(f.occ>>row[sv]&1),c=!a&&!e&&U>0&&V>0&&(f.occ>>diag[sv][su]&1);return mx(.2f,1-.42f*(U*U*a+V*V*e)-.24f*U*V*c);
}
INL int faceSunAt(const Face&f,float u,float v){
 if(!f.sun)return 0;const int i=u<.3f?0:u>.7f?2:1,j=v<.3f?0:v>.7f?2:1;static const uint8_t bit[9]={0,1,2,3,255,4,5,6,7};
 if(i!=1&&!(f.agree>>bit[3+i]&1))return 0;if(j!=1&&!(f.agree>>bit[j*3+1]&1))return 0;if(i!=1&&j!=1&&!(f.agree>>bit[j*3+i]&1))return 0;return f.sun;
}
INL f4 haze(f4 p){
 float x=(p.x+S)*.5f-.5f,y=(p.y+16)*.5f-.5f,z=(p.z+S)*.5f-.5f;if(x<0||y<0||z<0||x>=HD-1||y>=HH-1||z>=HD-1)return F(0,0,0,1);
 int i=x,j=y,k=z;x-=i;y-=j;z-=k;const f4*b=fogvol+(size_t(i)*HD+k)*HH+j;const int dx=HD*HH,dz=HH;
 f4 a=mix(mix(b[0],b[1],y),mix(b[dz],b[dz+1],y),z),c=mix(mix(b[dx],b[dx+1],y),mix(b[dx+dz],b[dx+dz+1],y),z);return mix(a,c,x);
}

// ------------------------------------------------------------------ skies
static float starfield(f4 d){
 float a=fab(d.x),b=fab(d.y),c=fab(d.z),m=mx(a,mx(b,c)),sum=0;int f=m==a?(d.x>0?0:1):m==b?(d.y>0?2:3):(d.z>0?4:5);float u=(f<2?d.z:d.x)/m,v=(f==2||f==3?d.z:d.y)/m;
 static const float G[3]={210.f,120.f,46.f},T[3]={.05f,.03f,.014f},P[3]={.35f,1.1f,3.4f};
 for(int k=0;k<3;k++){float x=u*G[k],y=v*G[k];int i=fi(x),j=fi(y);if(cell(i,j,f*7+k+3)>T[k])continue;float q=cell(j,i,f*5+k+91),s=k==2?.05f+.06f*q:.14f+.2f*q,cx=.35f+.3f*cell(i,j,f+40),cy=.35f+.3f*cell(i,j,f+60);if(fab(x-i-cx)<s&&fab(y-j-cy)<s)sum+=P[k]*(.3f+q*q)*(.72f+.28f*sin_(eTime*(1+3*q)+q*40));}
 return sum;
}
static f4 nebula(f4 d){
 float w=fbm(d*2.1f+F(3,1,7),3),n=fbm(d*3.1f+F(w*1.9f,w,-w*1.5f),5),m=fbm(d*1.6f+F(9,4,2),3),a=ramp(.36f,.7f,n)*ramp(.28f,.6f,m);return mix(eNebA,eNebB,ramp(.36f,.58f,w))*(a*1.7f+.10f*ramp(.25f,.7f,m));
}
static f4 northern(f4 d,float jit){
 f4 s=S4(0);if(d.y<.03f)return s;const int n=18;
 for(int i=0;i<n;i++){float k=(i+jit)/n,h=1+k*1.05f;f4 p=d*(h/(d.y+.10f));float x=p.x*.80f+.95f*sin_(p.z*.36f+eTime*.10f)+.32f*sin_(p.z*.95f-eTime*.16f),r=vn(x+eTime*.03f,p.z*.11f,eTime*.05f),q=vn(x*.62f+9,p.z*.15f+4,eTime*.04f+7);r=1-fab(2*r-1);q=1-fab(2*q-1);if(r<.72f&&q<.78f)continue;r=pow_(r,20)+.55f*pow_(q,26);float st=.35f+.65f*vn(p.x*5.5f+eTime*.3f,p.z*2.4f,5);s+=mix(eAuA,eAuB,ramp(.1f,.9f,k))*(r*st*exp_(-k*1.9f)*ramp(0,.10f,k));}
 return s*(eAur*5.5f/n*ramp(.03f,.3f,d.y));
}
// Nebula and aurora are smooth, so they live in small octahedral maps filled on demand, 8 x 8 texels at a time.
const int NB=512,AU=384;static f4*nebMap=nullptr,*auMap=nullptr;static uint32_t nebDone[2][(NB/8)*(NB/8)],auDone[(AU/8)*(AU/8)];static uint32_t auKey=1;
template<int R,class Fn>INL f4 lazy(f4*map,uint32_t*done,uint32_t key,f4 d,Fn fn){
 float t=1/(fab(d.x)+fab(d.y)+fab(d.z)),a=((d.x+d.z)*t*.5f+.5f)*(R-1),b=((d.x-d.z)*t*.5f+.5f)*(R-1);int i=iclamp(int(a),0,R-2),j=iclamp(int(b),0,R-2);a-=i;b-=j;
 for(int k=0;k<4;k++){int x=i+(k&1),y=j+(k>>1),q=(y>>3)*(R/8)+(x>>3);if(done[q]==key)continue;done[q]=key;int X=x&~7,Y=y&~7;for(int v=0;v<8;v++)for(int u=0;u<8;u++){float m=(X+u)*(2.f/(R-1))-1,n=(Y+v)*(2.f/(R-1))-1,x2=(m+n)*.5f,z2=(m-n)*.5f,y2=mx(0.f,1-fab(x2)-fab(z2));map[(Y+v)*R+X+u]=fn(unit(F(x2,y2+1e-4f,z2)),X+u,Y+v);}}
 const f4*p=map+j*R+i;return mix(mix(p[0],p[1],a),mix(p[R],p[R+1],a),b);
}
static f4 skySmooth(f4 d){
 f4 c=S4(0);if(eNeb>0){int s=d.y<0;c+=lazy<NB>(nebMap+s*NB*NB,nebDone[s],skyKey,d,[&](f4 q,int,int){if(s)q.y=-q.y;return nebula(q);})*eNeb;}
 if(eAur>0&&d.y>.02f)c+=lazy<AU>(auMap,auDone,auKey,d,[](f4 q,int x,int y){return northern(q,.25f+.5f*((x^y)&1));});return c;
}
static void giant(f4 d,f4&c){
 f4 w=ePlanD,u,v;float cs=dot(d,w);if(cs<=.2f)return;basis(w,u,v);float R=ePlanS,a=dot(d,u)/cs/R,b=dot(d,v)/cs/R,ca=.94f,sa=.342f,x=a*ca+b*sa,y=-a*sa+b*ca,r2=x*x+y*y;if(r2>60)return;static const f4 L=unit(F(-.62f,.42f,.66f));
 float ry=y/.26f,rr=rt(x*x+ry*ry),ra=0;bool front=y<0;f4 ring=S4(0);if(eRing>0&&rr>1.32f&&rr<2.35f){float g=.45f+.55f*cell(int(rr*34),7,3);ra=eRing*g*ramp(1.32f,1.42f,rr)*(1-ramp(2.1f,2.35f,rr))*(fab(rr-1.86f)<.05f?.1f:1);ring=mix(ePlanB,S4(1),.35f)*.75f;}
 if(!front&&ra>0)c=mix(c,ring*ePlan,ra*.8f);
 if(r2<1){float z=rt(1-r2);f4 n=F(x,y,z);float lat=y*7+1.4f*fbm(F(x*2.4f,y*5,z*2.4f),4),band=.5f+.5f*sin_(lat*2.2f);f4 alb=mix(ePlanA,ePlanB,band)*(.8f+.4f*fbm(F(x*6,y*16,z*6),3));float nl=sat(dot(n,L)*1.1f+.06f);c=mix(c,alb*(nl*ePlan)+eFog*.12f,ramp(1,.985f,r2));}
 else c+=ePlanB*(.05f*ePlan*exp_(-(rt(r2)-1)*7));
 if(front&&ra>0)c=mix(c,ring*ePlan,ra*.85f);
}
static bool singularity(f4 d,f4&bent,f4&add){
 f4 w=eHoleD,u,v;float cs=dot(d,w);if(cs<=.1f)return false;basis(w,u,v);float R=eHoleS,a=dot(d,u)/cs/R,b=dot(d,v)/cs/R,ca=.966f,sa=.259f,x=a*ca+b*sa,y=-a*sa+b*ca,r=rt(x*x+y*y);if(r>9)return false;
 bent=unit(d+(u*a+v*b)*(-R*1.15f/(r*r+.25f)));float th=atan2_(y,x),beam=1-.45f*x/mx(r,.2f);
 auto swirl=[&](float an,float q){return F(cos_(an)*q,sin_(an)*q,0);};
 f4 s1=swirl(th+r*.9f-eTime*.22f,2.4f);s1.z=r*2.6f;float sw=.55f+.75f*fbm(s1,4),halo=ramp(1.03f,1.16f,r)*exp_(-(r-1.08f)*2.6f)*sw*1.5f,q=(r-1.055f)/.028f,ringl=exp_(-q*q)*2.6f;
 float ey=y/.115f,e=rt(x*x+ey*ey);f4 s2=swirl(atan2_(ey,x)-eTime*.35f,3.f);s2.z=e*3.2f;float sd=.45f+1.0f*fbm(s2,4),disc=ramp(1.25f,1.6f,e)*exp_(-(e-1.45f)*.62f)*sd*(1-ramp(4.6f,6.5f,e))*2.6f;if(y>0&&r<1.02f)disc=0;
 f4 hot=mix(F(1.5f,1.35f,1.2f),eHoleC,ramp(.0f,1.3f,mn(e,r+.4f)-1.2f));if(r<1.02f){add=hot*(disc*beam*eHole);return true;}
 add=hot*((halo+ringl+disc)*beam*eHole)+eHoleC*(.09f*eHole*exp_(-(r-1)*.75f));return false;
}
static float caustic(float x,float z,float t){
 float ix=x,iz=z,c=1;const float I=.0052f;for(int n=0;n<4;n++){float s=t*(1-3.5f/(n+1)),a=x+cos_(s-ix)+sin_(s+iz),b=z+sin_(s-iz)+cos_(s+ix);ix=a;iz=b;float p=x*I/(sin_(ix+s)+1e-6f),q=z*I/(cos_(iz+s)+1e-6f);c+=1/rt(p*p+q*q+1e-9f);}
 c=1.17f-pow_(c/4,1.4f);c=fab(c);c*=c;c*=c;return mn(2.5f,c*c);
}
static int8_t cloudMap[512*512];static float cloudKey=-1;
static f4 sky(f4 o,f4 d,float jit){
 f4 dir=d,add=S4(0);if(eHole>0&&singularity(d,dir,add))return add;
 f4 c=dir.y>0?mix(eHor,eZen,pow_(dir.y,.55f)):mix(eHor,eNad,rt(-dir.y));
 if(eSub>0&&d.y>.02f){f4 p=o+d*((44-o.y)/d.y);float w=caustic(p.x*.11f,p.z*.11f,eTime*.6f),sn=ramp(.25f,.85f,d.y),g=sat(dot(d,eSun));return c+eSea*(w*1.6f*sn*eSub)+eSunC*(.10f*sn*g*g*g*g*g);}
 if(eNeb>0||eAur>0)c+=skySmooth(dir);
 if(eStars>0)c+=F(.92f,.95f,1.08f)*(starfield(dir)*eStars*ramp(-.35f,.12f,dir.y+.3f));
 float g=sat(dot(d,eSun));
 if(eSunGlow>0&&g>0){float g2=g*g,g6=g2*g2*g2;c+=eSunC*(eSunGlow*(.045f*g6+(g>.8f?.12f*pow_(g,40)+.35f*pow_(g,420):0)));if(eMoon<=0&&g>.9f&&fab(dot(d,sunU))<g*.045f&&fab(dot(d,sunV))<g*.045f)c=eSunC*9;}
 if(ePlan>0)giant(d,c);
 if(eMoon>0){f4 u,v;basis(eMoonD,u,v);float m=dot(d,eMoonD);if(m>0){float a=dot(d,u)/mx(m,.01f)/eMoonS,b=dot(d,v)/mx(m,.01f)/eMoonS;c+=F(.55f,.68f,1)*(eMoon*.05f*pow_(sat(m),24));if(fab(a)<1&&fab(b)<1){float k=cell(fi(a*8),fi(b*8),5);c=F(.86f,.92f,1)*(eMoon*(k<.22f?.62f:k<.4f?.8f:1));}}}
 if(eClouds>0&&d.y>.012f&&o.y<eCloudY){
  float t0=(eCloudY-o.y)/d.y,t1=(eCloudY+6-o.y)/d.y;
  if(t0<1600)for(int i=0;i<6;i++){float t=t0+(t1-t0)*(i+.02f)/6;int a=fi((o.x+d.x*t+eTime*1.6f)*.125f),b=fi((o.z+d.z*t)*.125f);if(!cloudMap[((b+256)&511)*512+((a+256)&511)])continue;c=mix(c,eCloud*(i==0?.72f:.86f+.05f*i),exp_(-t*.0026f)*.94f);break;}
 }
 if(eFlash>0)c+=eFlashC*(eFlash*(.25f+.75f*fbm(d*3+F(eTime,0,0),3)));return c+add;
}

// ------------------------------------------------------------------ fog. Primary rays read a view aligned grid.
INL float thick(float y){return eDens*exp_(-mx(0.f,y-eBase)/mx(.5f,eFall));}
INL f4 airlight(float mu){float m2=mu*mu;return eFog+eSunC*(eFogSun*m2*m2*mu)+eFlashC*(eFlash*.12f);}
INL f4 airstep(f4 p,float ds,float ph,f4 in,float&a){
 a=1-exp_(-thick(p.y)*ds);f4 add=in*a;if(eGlow>0||eShaft>0){f4 g=haze(p);add+=g*(eGlow*ds);if(eShaft>0)add+=eSunC*(eShaft*g.w*ph*ds*exp_(-mx(0.f,p.y-eBase)/(eFall*3)));}return add;
}
INL f4 openair(f4 o,f4 d,f4 c,f4 in,float T,f4 s){float tau=d.y>.003f?thick(o.y+d.y*MARCH)*eFall/d.y:eDens*300,k=exp_(-mn(tau,30.f));return c*(T*k)+s+in*(T*(1-k));}
static f4 fogged(f4 o,f4 d,float t,f4 c,float jit,bool open,int steps){
 float L=mn(t,MARCH),T=1,prev=0,mu=sat(.5f+.5f*dot(d,eSun)),m2=mu*mu,ph=.18f+1.6f*m2*m2*m2*mu;f4 s=S4(0),in=airlight(mu);
 for(int i=0;i<steps;i++){float u=(i+1.f)/steps,q=L*u*(.3f+.7f*u),ds=q-prev,a;f4 add=airstep(o+d*(prev+ds*jit),ds,ph,in,a);prev=q;s+=add*T;T*=1-a;}
 return open?openair(o,d,c,in,T,s):c*T+s;
}
const int FS=30;static f4*grid=nullptr;static int gw=0,gh=0,W=0,HT=0;static const float gscale=12;
INL f4 view(const Cam&c,float x,float y){return c.f+c.r*((x-W*.5f)*c.lens)+c.u*((HT*.5f-y)*c.lens);}
static void fogGrid(const Cam&c){
 for(int y=0;y<gh;y++)for(int x=0;x<gw;x++){
  f4 d=unit(view(c,x*gscale,y*gscale)),*o=grid+(size_t(y)*gw+x)*(FS+1);float T=1,prev=0,mu=sat(.5f+.5f*dot(d,eSun)),m2=mu*mu,ph=.18f+1.6f*m2*m2*m2*mu,j=ign(x*7,y*11);f4 s=S4(0),in=airlight(mu);o[0]=F(0,0,0,1);
  for(int i=1;i<=FS;i++){float u=float(i)/FS,q=MARCH*u*(.12f+.88f*u),ds=(q-prev)*.5f,a;for(int k=0;k<2;k++){f4 add=airstep(c.o+d*(prev+ds*(k+.25f+.5f*j)),ds,ph,in,a);s+=add*T;T*=1-a;}prev=q;o[i]=s;o[i].w=T;}
 }
}
INL f4 fogAt(float px,float py,f4 o,f4 d,float t,f4 c,bool open){
 float x=px/gscale,y=py/gscale;int i=iclamp(int(x),0,gw-2),j=iclamp(int(y),0,gh-2);x-=i;y-=j;float q=mn(t,MARCH)/MARCH,u=(-.12f+rt(.0144f+3.52f*q))*(FS/1.76f);int k=iclamp(int(u),0,FS-1);u-=k;
 const f4*g=grid+(size_t(j)*gw+i)*(FS+1)+k;const int R=gw*(FS+1),N=FS+1;auto z=[&](const f4*p){return p[0]+(p[1]-p[0])*u;};f4 a=mix(mix(z(g),z(g+N),x),mix(z(g+R),z(g+R+N),x),y);float T=a.w;a.w=0;
 return open?openair(o,d,c,airlight(sat(.5f+.5f*dot(d,eSun))),T,a):c*T+a;
}

// ------------------------------------------------------------------ shading
struct Rnd{float a,b;};
static float corner(const Hit&h,f4 p){
 bool nx=h.axis==0,ny=h.axis==1;float u=fract(nx?p.z:p.x),v=fract(ny?p.z:p.y);int x=h.X+int(h.n.x),y=h.Y+int(h.n.y),z=h.Z+int(h.n.z),su=u>.5f?1:-1,sv=v>.5f?1:-1,ux=nx?0:su,uz=nx?su:0,vy=ny?0:sv,vz=ny?sv:0;
 float U=sat((fab(u-.5f)-.03f)*2.1f),V=sat((fab(v-.5f)-.03f)*2.1f);if(U<=0&&V<=0)return 1;bool a=U>0&&solidAt(x+ux,y,z+uz),e=V>0&&solidAt(x,y+vy,z+vz),f=!a&&!e&&U>0&&V>0&&solidAt(x+ux,y+vy,z+uz+vz);
 return mx(.2f,1-.42f*(U*U*a+V*V*e)-.24f*U*V*f);
}
static void surface(Hit&h,float t,float cs){
 const Mat&m=mats[h.b];float lod=t*pixel*13/rt(mx(cs,.12f));f4 c=texl(cur[h.b][h.slot],h.u,h.v,lod);h.c=c*m.tint[h.slot];h.e=S4(0);
 if(m.strength>0){int g=cure[h.b][h.slot];if(g>=0){f4 q=texl(g,h.u,h.v,lod);h.e=q*m.tint[h.slot]*(q.w*m.strength);}else h.e=h.c*(m.strength*ramp(m.lo,m.hi,top3(c)));}
}
static f4 ripple(f4 p,float k){float t=eTime,a=p.x*1.7f+t*1.1f,b=p.z*2.1f-t*.9f,x=sin_(a+.7f*sin_(b*.6f))+.5f*sin_(a*2.3f-b*1.1f+t),z=cos_(b+.8f*sin_(a*.5f))+.5f*sin_(b*2.7f+a*.9f-t*1.3f);return unit(F(x*k,1,z*k));}
struct Shot{const Take*s;f4 o,d,p,sd,ro,rd,c;Rnd r;Hit h;const Face*fc;float fu,fv,nd,Fr,lit;int sun;uint32_t key;};
static f4 radiance(const Take&s,f4 o,f4 d,int depth,Rnd r,float&dist,bool dry);
static f4 second(const Take&s,f4 o,f4 d,int depth,Rnd r,float&dist,bool dry){f4 c=radiance(s,o,d,depth,r,dist,dry);return fogged(o,d,dist,c,r.a,dist>=FAR,3);}
static f4 water(const Take&s,f4 o,f4 d,const Hit&h,int depth,Rnd r){
 f4 p=o+d*h.t;bool top=h.axis==1&&h.sgn>0;f4 n=top?ripple(p,.028f*eSeaK):h.n;float cs=mx(0.f,-dot(d,n)),q=1-cs,q2=q*q,Fr=.025f+.95f*q2*q2*q,far,tl=0;
 f4 rd=d-n*(2*dot(d,n));if(top&&rd.y<.015f)rd.y=.015f;rd=unit(rd);f4 refl=depth<1&&Fr>.04f?second(s,p+h.n*.004f,rd,depth+1,r,far,false):sky(p,rd,r.a);
 f4 body=eSea*.2f;if(depth<2)body=second(s,p-h.n*.004f,unit(d-F(n.x,0,n.z)*.3f),depth+1,r,tl,true);
 f4 l=volume(p+h.n*.5f),E=l*eGi+eAmb+eSkyl*l.w+eSunC*(.35f*haze(p+h.n*.6f).w);float a=tl*eClar,k=1-exp_(-a);
 f4 out=mix(body*F(exp_(-a*1.5f),exp_(-a*.55f),exp_(-a*.38f))+eSea*E*k,refl,Fr);
 if(!top){f4 t=tex0(cur[h.b][1],h.u,fract(h.v-eTime*1.9f));float st=cell(fi((h.axis==2?p.x:p.z)*16),fi(p.y*3+eTime*9),3);out+=F(.8f,.93f,1)*E*(t.y*.35f+.28f*st*st);}
 else if(cell(fi(p.x*16),fi(p.z*16),int(eTime*2))>.9965f)out+=E*.6f;return out;
}
INL bool isWater(const Hit&h){return h.type==FACE&&kind[h.b|128]==WATERY;}
// Stage one: material, cached face data and whether the sun has to be asked. sun: 0 dark, 1 lit, 2 needs a ray.
static void prepare(Shot&x){
 Hit&h=x.h;x.p=x.o+x.d*h.t;const bool act=h.type==ACTOR;const int kd=kind[h.b|128];x.fc=nullptr;x.sun=0;if(!act)surface(h,h.t,fab(dot(x.d,h.n)));
 if(h.type==FACE&&(kd==CUBE||kd==CUT)&&h.t*pixel<.2f){x.fc=&face(h.X,h.Y,h.Z,h.axis,h.sgn,kd==CUBE);x.fu=fract(x.p[AX[h.axis][0]]);x.fv=fract(x.p[AX[h.axis][1]]);}
 x.nd=h.type==PLANT?.65f:dot(h.n,eSun);if(x.nd<=0||sunL<=.001f)return;const int known=x.fc?faceSunAt(*x.fc,x.fu,x.fv):0;if(known==DARK)return;
 x.sd=unit(eSun+sunU*((x.r.a-.5f)*eSunSize)+sunV*((x.r.b-.5f)*eSunSize));x.sun=known==LIT?1:2;
}
INL void sunBoxes(Shot&x){if(x.sun==1&&x.s->nodeCount&&shaded(*x.s,x.p+x.h.n*.002f,x.sd))x.sun=0;}
// Stage two: everything except the mirror, which is only requested through Fr, ro and rd.
static f4 lighting(Shot&x,int depth){
 const Take&s=*x.s;Hit&h=x.h;const f4 p=x.p,d=x.d;const bool act=h.type==ACTOR,leafy=h.type==PLANT;float ao;f4 q;x.Fr=0;
 if(x.fc){ao=faceShade(*x.fc,x.fu,x.fv);q=faceLight(*x.fc,x.fu,x.fv);}else{ao=act?1:leafy?.95f:corner(h,p);q=volume(p+h.n*.5f);}
 if(!act&&h.n.y>.5f&&h.t<60)for(int i=0;i<s.feetCount;i++){f4 w=s.feet[i]-p;float k=sat(1-(w.x*w.x+w.z*w.z)*5)*sat(1-fab(w.y)*1.6f);ao*=1-.55f*k*k;}
 f4 E=(q*eGi+eAmb*(.8f+.2f*h.n.y)+eSkyl*(q.w*(.74f+.26f*h.n.y)))*ao,from=p+h.n*.002f;
 if(x.sun==1){float w=1;if(eCaus>0)w=.55f+eCaus*caustic((p.x+p.y*.4f)*.55f,(p.z+p.y*.3f)*.55f,eTime*.8f);E+=eSunC*(x.nd*w);}
 for(int j=0;j<s.lampCount;j++){
  const float*l=s.lamps+j*8;f4 dir=load3(l)-p;float d2=dot(dir,dir),R=l[3];if(d2>=R*R)continue;float dd=rt(d2);dir*=1/mx(dd,1e-4f);float nl=leafy?.6f:dot(dir,h.n);if(nl<=0)continue;float w=1-d2*d2/(R*R*R*R);w=w*w*nl/(d2+.55f);f4 L=load3(l+4)*w;const float power=luma(L);if(power<.004f)continue;
  if(depth==0&&power>.018f){Hit k;k.t=dd-.05f;f4 li=inverse(dir);if(walk(from,dir,li,k,true,false,0)||(s.nodeCount&&actors(s,from,dir,li,k,true)))continue;}E+=L;
 }
 if(h.rim>0)E+=eKeyC*(h.rim*mx(0.f,dot(h.n,eKeyD)))+eRimC*(h.rim*mx(0.f,dot(h.n,eRimD)));
 if(eFlash>0)E+=eFlashC*(eFlash*.8f*q.w*(.6f+.4f*h.n.y));
 float rf=act?h.gloss:mats[h.b].reflect;x.lit=h.type==FACE?luma(E):-1;
 if(rf>0&&depth<1&&h.t<130){
  const Mat&m=mats[act?0:h.b];f4 n=h.n;float rough=act?0:m.rough,wet=act?0:m.wet;
  if(wet>0&&n.y>.5f){float pud=ramp(.36f,.58f,vn(p.x*.33f,3,p.z*.33f)*.7f+vn(p.x*1.1f,5,p.z*1.1f)*.3f);rf*=.22f+.78f*pud;n=unit(mix(n,ripple(p*2.4f,.03f),wet*pud));}
  if(rough>0){int i=fi(p.x*16+.01f),j=fi(p.y*16+.01f),k=fi(p.z*16+.01f);n=unit(n+F(cell(i,j,k)-.5f,cell(i,j,k+77)-.5f,cell(i+31,j,k)-.5f)*rough);}
  float cs=sat(-dot(d,n)),e=1-cs,e2=e*e,Fr=rf+(1-rf)*e2*e2*e*mn(1.f,rf*4);if(Fr>.02f){f4 rd=d-n*(2*dot(d,n));float up=dot(rd,h.n);if(up<.02f)rd+=h.n*(.02f-up);x.Fr=Fr;x.ro=from+h.n*.002f;x.rd=unit(rd);}
 }
 return h.c*E+h.e;
}
// One ray from start to finish. Water bodies and anything rare go through here.
static f4 radiance(const Take&s,f4 o,f4 d,int depth,Rnd r,float&dist,bool dry){
 Shot x;x.s=&s;x.o=o;x.d=d;x.r=r;f4 inv=inverse(d);if(s.nodeCount)actors(s,o,d,inv,x.h,false);walk(o,d,inv,x.h,false,dry,0);dist=x.h.t;if(!x.h.type)return sky(o,d,r.a);if(isWater(x.h))return water(s,o,d,x.h,depth,r);
 prepare(x);if(x.sun==2){Hit k;k.t=MARCH;x.sun=!walk(x.p+x.h.n*.002f,x.sd,inverse(x.sd),k,true,false,0);}sunBoxes(x);f4 c=lighting(x,depth);if(x.Fr>0){float far;c=mix(c,second(s,x.ro,x.rd,depth+1,r,far,false),x.Fr);}return c;
}
static void sunRays(Shot**x,int n){
 Packet p;Shot*w[PK];for(int i=0;i<n;i++)if(x[i]->sun==2){w[p.n]=x[i];p.add(x[i]->p+x[i]->h.n*.002f,x[i]->sd,MARCH);}if(!p.n)return;walk16(p,true);
 for(int i=0;i<p.n;i++){bool dark=p.hit[i]==1;if(p.hit[i]==2){Hit k;k.t=MARCH;f4 o=w[i]->p+w[i]->h.n*.002f;dark=walk(o,w[i]->sd,inverse(w[i]->sd),k,true,false,p.t[i],false,int(p.side[i]));}w[i]->sun=!dark;}
}
// Up to sixteen camera samples: trace, light, mirror. Rays of one kind travel together.
static void batch(Shot*x,const int*tile,int n){
 Packet p;for(int i=0;i<n;i++){Shot&a=x[i];const Bins&b=lens[int(a.s-take)];for(int k=b.start[tile[i]];k<b.start[tile[i]+1];k++)boxHit(*a.s,b.item[k],a.o,a.d,a.h,false);p.add(a.o,a.d,a.h.t);}
 walk16(p,false);Shot*lit[PK];int m=0;
 for(int i=0;i<n;i++){
  Shot&a=x[i];settle(p,i,a.o,a.d,a.h);Hit&h=a.h;a.lit=-1;if(!h.type){a.key=0;a.c=sky(a.o,a.d,a.r.a);continue;}
  a.key=h.type==ACTOR?0x80000000u|h.part:h.type==PLANT?0x40000000u|uint32_t(at(h.X,h.Z,h.Y)):uint32_t(h.axis*2+(h.sgn>0)+1)<<20|uint32_t(h.axis==0?h.X:h.axis==1?h.Y:h.Z)<<8|uint32_t(h.b);
  if(isWater(h)){a.c=water(*a.s,a.o,a.d,h,0,a.r);continue;}prepare(a);lit[m++]=&a;
 }
 sunRays(lit,m);Shot y[PK];Shot*from[PK],*glow[PK];int r=0,g=0;Packet q;
 for(int i=0;i<m;i++){Shot&a=*lit[i];sunBoxes(a);a.c=lighting(a,0);if(a.Fr<=0)continue;Shot&b=y[r];b.s=a.s;b.o=a.ro;b.d=a.rd;b.r=a.r;b.h=Hit();if(b.s->nodeCount)actors(*b.s,b.o,b.d,inverse(b.d),b.h,false);q.add(b.o,b.d,b.h.t);from[r++]=&a;}
 if(!r)return;walk16(q,false);
 for(int i=0;i<r;i++){Shot&b=y[i];settle(q,i,b.o,b.d,b.h);b.Fr=-1;if(!b.h.type)b.c=sky(b.o,b.d,b.r.a);else if(isWater(b.h))b.c=water(*b.s,b.o,b.d,b.h,1,b.r);else{prepare(b);b.Fr=0;glow[g++]=&b;}}
 sunRays(glow,g);
 for(int i=0;i<r;i++){Shot&b=y[i],&a=*from[i];if(b.Fr==0){sunBoxes(b);b.c=lighting(b,1);}f4 c=fogged(b.o,b.d,b.h.t,b.c,b.r.a,!b.h.type,3);a.c=mix(a.c,c,a.Fr);if(a.lit>=0)a.lit+=luma(c)*a.Fr*2;}
}

// ------------------------------------------------------------------ frame
static f4*hdr=nullptr,*aux=nullptr;static uint32_t*keys=nullptr,*out=nullptr;static float*tone=nullptr,*reachT=nullptr,*shine=nullptr;static f4*scratch=nullptr;static uint8_t*flag=nullptr;
EX(resize) uint32_t*resize(int w,int h){
 release();W=w;HT=h;size_t n=size_t(w)*h;gw=w/12+2;gh=h/12+2;hdr=(f4*)alloc(n*16);aux=(f4*)alloc(n*16);scratch=(f4*)alloc(size_t(w/2+1)*h*16);keys=(uint32_t*)alloc(n*4);tone=(float*)alloc(n*4);shine=(float*)alloc(n*4);tilesX=(w+7)/8;tilesY=(h+7)/8;for(int k=0;k<8;k++)lens[k].start=(int*)alloc(size_t(tilesX*tilesY+1)*4);flag=(uint8_t*)alloc(n);reachT=(float*)alloc(size_t(w/8+2)*(h/8+2)*4);out=(uint32_t*)alloc(n*4);grid=(f4*)alloc(size_t(gw)*gh*(FS+1)*16);return out;
}
EX(sky_maps) void sky_maps(){for(int k=0;k<8;k++){sunb[k].start=(int*)alloc((SG*SG+1)*4);sunb[k].item=(uint16_t*)alloc(BIN*2);lens[k].item=(uint16_t*)alloc(BIN*2);}nebMap=(f4*)alloc(size_t(NB)*NB*2*16);auMap=(f4*)alloc(size_t(AU)*AU*16);}
EX(set_skins) void set_skins(const uint8_t*a,const uint8_t*b){skins=a;glows=b;}
EX(set_take) void set_take(int k,const f4*parts,const f4*nodes,int nn,const f4*feet,int nf,const float*lamps,int nl,const float*c){
 Take&t=take[k];t.parts=parts;t.nodes=nodes;t.nodeCount=nn;t.feet=feet;t.feetCount=nf;t.lamps=lamps;t.lampCount=nl;
 Cam&e=t.cam;e.o=load3(c);e.f=unit(load3(c+3)-e.o);f4 r=unit(cross(e.f,F(0,1,0))),u=cross(r,e.f);float k2=c[7]*.0174532925f,cs=cos_(k2),sn=sin_(k2);e.r=r*cs+u*sn;e.u=u*cs-r*sn;float h=c[6]*.00872664626f;e.lens=2*(sin_(h)/cos_(h))/HT;e.ox=c[8];e.oy=c[9];
}
INL void aim(Shot&x,int&tile,int k,int px,int py,int jit){
 const Take&s=take[k];const Cam&c=s.cam;float ox=c.ox,oy=c.oy;if(jit){ox=fract(.5f+jit*.7548776662f);oy=fract(.5f+jit*.569840291f);k=jit;}x.s=&s;x.o=c.o;x.r=Rnd{fract(ign(px,py)+k*.61803399f),fract(ign(px+37,py+91)+k*.75487767f)};x.d=unit(view(c,px+ox,py+oy));x.h=Hit();tile=(py>>3)*tilesX+(px>>3);
}
INL f4 develop(const Shot&x,float px,float py,float&depth){f4 v=fogAt(px+.5f,py+.5f,x.o,x.d,x.h.t,x.c,!x.h.type);depth=x.h.t*dot(x.d,x.s->cam.f);float m=top3(v);if(m>40)v*=40/m;if(!(m>=0))v=S4(0);v.w=0;return v;}
// n takes: the first is the shutter centre and is traced everywhere, the rest only where the picture needs them.
EX(render) int render(int n,int full){
 pixel=take[0].cam.lens;if(dot(faceDir-eSun,faceDir-eSun)>1e-10f)forget();
 if(eClouds>0&&eClouds!=cloudKey){cloudKey=eClouds;for(int b=0;b<512;b++)for(int a=0;a<512;a++){float x=a-256,z=b-256;cloudMap[b*512+a]=vn(x*.27f,2,z*.27f)*.7f+vn(x*.61f,8,z*.61f)*.3f>=1-eClouds;}}
 auKey++;for(int k=0;k<n;k++)cull(k,W,HT);fogGrid(take[0].cam);const Cam&c=take[0].cam;
 Shot shots[PK];int tiles[PK],where[PK];
 for(int ty=0;ty<HT;ty+=4)for(int tx=0;tx<W;tx+=4){
  int c2=0;for(int y=ty;y<imin(HT,ty+4);y++)for(int x=tx;x<imin(W,tx+4);x++){where[c2]=y*W+x;aim(shots[c2],tiles[c2],0,x,y,0);c2++;}batch(shots,tiles,c2);
  for(int i=0;i<c2;i++){const int q=where[i];float z;f4 v=develop(shots[i],q%W,q/W,z);float l=luma(v);keys[q]=shots[i].key;tone[q]=l/(1+l);shine[q]=shots[i].lit<0?tone[q]:shots[i].lit/(1+shots[i].lit);v.w=z;hdr[q]=v;}
 }
 if(n<2)return 0;
 const size_t N=size_t(W)*HT;zero(flag,N);if(full)for(size_t q=0;q<N;q++)flag[q]=1;
 else for(int y=0;y<HT;y++)for(int x=0;x<W;x++){size_t q=size_t(y)*W+x;auto cmp=[&](size_t p){const bool other=keys[q]!=keys[p];float a=other?tone[q]:shine[q],b=other?tone[p]:shine[p],e=fab(a-b),m=mx(a,b);if(e>(other?.026f+.11f*m:.05f+.2f*m)){flag[q]=1;flag[p]=1;}};if(x+1<W)cmp(q+1);if(y+1<HT)cmp(q+W);}
 // Boxes that move across the picture during the shutter are resolved with real sub-frames.
 const Take&A=take[n-1],&B=take[n>2?n-2:0];const Cam&a=A.cam,&b=B.cam;
 auto proj=[&](const Cam&k,f4 p,float&u,float&v){f4 r=p-k.o;float z=mx(.05f,dot(r,k.f)),i=1/(z*k.lens);u=dot(r,k.r)*i;v=dot(r,k.u)*i;};
 if(A.nodeCount==B.nodeCount){int np=(A.nodeCount+1)/2;for(int i=0;i<np;i++){
  const f4*pa=A.parts+i*6,*pb=B.parts+i*6;f4 h=pa[1],e=vabs(pa[2])*h.x+vabs(pa[3])*h.y+vabs(cross(pa[2],pa[3]))*h.z;float z=dot(pa[0]-c.o,c.f);if(z<.1f)continue;float u0,v0,u1,v1,rad=len(e)/(mx(.3f,z)*c.lens);proj(a,pa[0],u0,v0);proj(b,pb[0],u1,v1);
  float mv=fab(u0-u1)+fab(v0-v1),tw2=len(pa[2]-pb[2])+len(pa[3]-pb[3]);const float calm=HT*(2.f/720);if(mv<calm&&tw2*rad<calm*1.2f)continue;float R=rad+mv*.5f+1.5f,cx=(u0+u1)*.5f+W*.5f,cy=HT*.5f-(v0+v1)*.5f;int x0=iclamp(int(cx-R),0,W),x1=iclamp(int(cx+R)+1,0,W),y0=iclamp(int(cy-R),0,HT),y1=iclamp(int(cy+R)+1,0,HT);for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++)flag[size_t(y)*W+x]=2;
 }}
 int extra=0,held=0,round=1;const float inv=1.f/n;
 // Still edges stop after two samples when both landed on the same thing.
 auto flush=[&]{if(!held)return;batch(shots,tiles,held);for(int i=0;i<held;i++){const int q=where[i];float z;f4 v=develop(shots[i],q%W,q/W,z);hdr[q]+=v;if(round==1&&flag[q]==1){const float l=luma(v),t=l/(1+l);if(fab(t-tone[q])<.02f+.05f*mx(t,tone[q]))flag[q]=3;}}held=0;};
 for(int ty=0;ty<HT;ty+=8)for(int tx=0;tx<W;tx+=8){
  const int y1=imin(HT,ty+8),x1=imin(W,tx+8);int e=0;for(int y=ty;y<y1;y++)for(int x=tx;x<x1;x++)e+=flag[size_t(y)*W+x]>0;if(!e)continue;extra+=e;
  for(int k=1;k<n;k++){round=k;for(int y=ty;y<y1;y++)for(int x=tx;x<x1;x++){const int q=y*W+x,f=flag[q];if(!f||(f==3&&k>1))continue;where[held]=q;aim(shots[held],tiles[held],f==2?k:0,x,y,f==2?0:k);if(++held==PK)flush();}flush();}
 }
 for(size_t q=0;q<N;q++)if(flag[q]){float z=hdr[q].w;hdr[q]*=flag[q]==3?.5f:inv;hdr[q].w=z;if(flag[q]==3)flag[q]=1;}
 // Camera motion: gather along the path each pixel travels while the shutter is open. Boxes were handled above.
 const f4 dm=a.o-b.o,df=a.f-b.f,dr=a.r-b.r;const float gap=n>2?float(n)/(n-1):2;
 if(dot(dm,dm)>1e-7f||dot(df,df)>1e-8f||dot(dr,dr)>1e-8f||fab(a.lens-b.lens)>1e-8f){
  __builtin_memcpy(aux,hdr,N*16);
  for(int ty=0;ty<HT;ty+=4)for(int tx=0;tx<W;tx+=4){
   const int y1=imin(HT,ty+4),x1=imin(W,tx+4);const size_t m=size_t(imin(HT-1,ty+2))*W+imin(W-1,tx+2);f4 p=c.o+view(c,tx+2,ty+2)*mn(aux[m].w,300.f);float u0,v0,u1,v1;proj(a,p,u0,v0);proj(b,p,u1,v1);float U=(u0-u1)*gap,V=(v1-v0)*gap,L=rt(U*U+V*V);if(L<.8f)continue;int k=imin(14,int(L)+2);
   for(int y=ty;y<y1;y++)for(int x=tx;x<x1;x++){size_t q=size_t(y)*W+x;if(flag[q]>1||keys[q]>>31)continue;f4 s=aux[q];float z=s.w,t=1,j=ign(x,y)-.5f;for(int i=0;i<k;i++){float g=(i+.5f+j*.9f)/k-.5f;int X=iclamp(int(x+.5f+U*g),0,W-1),Y=iclamp(int(y+.5f+V*g),0,HT-1);size_t r=size_t(Y)*W+X;if(keys[r]>>31)continue;s+=aux[r];t+=1;}s*=1/t;s.w=z;hdr[q]=s;}
  }
 }
 return extra;
}

// ------------------------------------------------------------------ particles
const int PROW=18,CELL=32;static f4*spr=nullptr;static float stat[96][5];
EX(sprites) void sprites(const uint8_t*px,const float*st,int n){spr=(f4*)alloc(size_t(n)*CELL*CELL*16);for(int i=0;i<n*CELL*CELL;i++,px+=4){spr[i]=linear(px);spr[i].w=px[3]/255.f;}for(int i=0;i<n;i++)for(int k=0;k<5;k++)stat[i][k]=st[i*5+k];}
EX(splat) void splat(const float*P,int n,float focus,float aperture){
 const Cam&e=take[0].cam;float focal=1/e.lens;const int w=W,h=HT;
 for(int i=0;i<n;i++,P+=PROW){
  if(P[10]<=.002f||P[6]<=0)continue;f4 a=load3(P),b=load3(P+3),ra=a-e.o,rb=b-e.o;float za=dot(ra,e.f),zb=dot(rb,e.f);if(za<.12f&&zb<.12f)continue;
  if(za<.12f){ra=mix(ra,rb,(.12f-za)/(zb-za));za=.12f;}if(zb<.12f){rb=mix(rb,ra,(.12f-zb)/(za-zb));zb=.12f;}
  float xa=w*.5f+focal*dot(ra,e.r)/za,ya=h*.5f-focal*dot(ra,e.u)/za,xb=w*.5f+focal*dot(rb,e.r)/zb,yb=h*.5f-focal*dot(rb,e.u)/zb,z=.5f*(za+zb),X=.5f*(xa+xb),Y=.5f*(ya+yb),A=P[10],soft=mx(.02f,P[15]);int sp=int(P[11]);bool add=P[13]>0;f4 col=load3(P+7);
  float hw=P[6]*.5f*focal/z,dx=xb-xa,dy=yb-ya,L=rt(dx*dx+dy*dy),hl,c,s;
  if(L>mx(1.5f,hw*.7f)){hl=L*.5f+hw;c=dx/L;s=dy/L;if(!P[16])sp=0;}else{hl=hw*mx(.05f,P[17]);c=cos_(P[12]);s=sin_(P[12]);}
  if(aperture>0){float coc=mn(h*.05f,aperture*h*fab(1-focus/z));if(coc>.5f){float s0=mx(hw,.6f);A*=mx(.03f,(s0*s0)/((s0+coc)*(s0+coc))*1.8f);hl+=coc;hw+=coc;}}
  if(hw<.62f){A*=mx(.15f,hw/.62f);hw=.62f;}hl=mx(hl,hw*.6f);A=mn(A,1.f)*sat((z-.12f)*2.2f)*exp_(-thick(.5f*(a.y+b.y))*z*.55f);if(A<.002f)continue;
  float bx=fab(c)*hl+fab(s)*hw+1,by=fab(s)*hl+fab(c)*hw+1;int x0=imax(0,int(X-bx)),x1=imin(w-1,int(X+bx)),y0=imax(0,int(Y-by)),y1=imin(h-1,int(Y+by));if(X+bx<0||Y+by<0||x0>x1||y0>y1)continue;
  if(P[14]>0){f4 v=volume(a),E=v*eGi+eAmb+eSkyl*v.w+eSunC*(.75f*haze(a).w);col*=mix(S4(1),E,mn(1.f,P[14]));}
  const float*st=stat[sp];const f4*img=spr+size_t(sp)*CELL*CELL;const bool smooth=st[4]>0,tiny=hw<2.6f;const float ihl=.5f/hl,ihw=.5f/hw,is=1/soft;static float beamLut[65];if(beamLut[0]==0)for(int k=0;k<=64;k++){float q=k/64.f*2.1f;beamLut[k]=exp_(-q*q*2);}
  for(int y=y0;y<=y1;y++){
   const float py=y+.5f-Y;float lo=x0+.5f-X,hi=x1+.5f-X;auto clip=[&](float k,float m,float e){if(fab(k)<1e-4f){if(fab(m)>e)hi=lo-1;return;}float p=(-e-m)/k,q=(e-m)/k;lo=mx(lo,mn(p,q));hi=mn(hi,mx(p,q));};clip(c,py*s,hl+.5f);clip(-s,py*c,hw+.5f);if(lo>hi)continue;
  for(int x=imax(x0,int(lo+X)),xe=imin(x1,int(hi+X)+1);x<=xe;x++){
   float px=x+.5f-X,u=px*c+py*s,v=-px*s+py*c,au=fab(u),av=fab(v);if(au>hl+.5f||av>hw+.5f)continue;f4&o=hdr[size_t(y)*w+x];float zz=za+(zb-za)*sat(.5f+u*ihl),dp=o.w;if(zz>dp)continue;
   float al=A*sat((dp-zz)*is)*sat(hl+.5f-au)*sat(hw+.5f-av);f4 k=col;float su=(u*ihl+.5f)*CELL,sv=(v*ihw+.5f)*CELL;
   if(sp==0){al*=beamLut[int(mn(av*ihw*2,1.f)*64)]*sat((1-au*ihl*2)*7);}
   else if(tiny&&!smooth){al*=mn(1.f,st[3]*1.5f);k*=F(st[0],st[1],st[2]);}
   else if(!smooth){f4 t=img[iclamp(int(sv),0,CELL-1)*CELL+iclamp(int(su),0,CELL-1)];al*=t.w;k*=t;}
   else{su=mn(mx(su-.5f,0.f),CELL-1.001f);sv=mn(mx(sv-.5f,0.f),CELL-1.001f);int i=su,j=sv;const f4*t=img+j*CELL+i;f4 q=mix(mix(t[0],t[1],su-i),mix(t[CELL],t[CELL+1],su-i),sv-j);al*=q.w;k*=q;}
   if(al<=.001f)continue;f4 r=o*(add?1.f:1-al)+k*al;r.w=dp;o=r;
  }}
 }
}
EX(rects) void rects(const float*r,int n){for(int i=0;i<n;i++,r+=8){int x0=iclamp(int(r[0]*W+.5f),0,W),x1=iclamp(int(r[2]*W+.5f),0,W),y0=iclamp(int(r[1]*HT+.5f),0,HT),y1=iclamp(int(r[3]*HT+.5f),0,HT);f4 c=load3(r+4)*r[7];for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){f4&o=hdr[size_t(y)*W+x];float z=o.w;o=o*(1-r[7])+c;o.w=z;}}}

// ------------------------------------------------------------------ lens and post
EX(bokeh) void bokeh(float focus,float ap,float limit){
 const int w=W,h=HT;const float R=limit*h;auto coc=[&](float z){return mn(R,fab(1-focus/mx(z,.05f))*ap*h);};const int T=16,tw=(w+T-1)/T,th=(h+T-1)/T;float*big=(float*)aux;
 for(int i=0;i<tw*th;i++)big[i]=0;for(int y=0;y<h;y++)for(int x=0;x<w;x++){float&b=big[(y/T)*tw+x/T];b=mx(b,coc(hdr[size_t(y)*w+x].w));}
 const int rad=int(R/T)+1;static float reach[160*90*4];if(tw*th>160*90*4)return;for(int y=0;y<th;y++)for(int x=0;x<tw;x++){float m=0;for(int j=imax(0,y-rad);j<=imin(th-1,y+rad);j++)for(int i=imax(0,x-rad);i<=imin(tw-1,x+rad);i++)m=mx(m,big[j*tw+i]);reach[y*tw+x]=m;}
 for(size_t q=0;q<size_t(w)*h;q++)aux[q]=hdr[q];const float step=mx(.6f,R/14);
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  float far=reach[(y/T)*tw+x/T];if(far<.5f)continue;f4 p=aux[size_t(y)*w+x],col=p;float z=p.w,c0=coc(z),tot=1,rd=step,a=ign(x,y)*PI2,cs=cos_(a),sn=sin_(a);const float ca=-.73736888f,sa=.67549029f;
  for(;rd<far+.5f;){int i=iclamp(int(x+cs*rd+.5f),0,w-1),j=iclamp(int(y+sn*rd+.5f),0,h-1);f4 q=aux[size_t(j)*w+i];float c=coc(q.w);if(q.w>z)c=mn(c,c0*2);float m=ramp(rd-.5f,rd+.5f,c);col+=mix(col*(1/tot),q,m);tot+=1;rd+=step*step/rd;float k=cs*ca-sn*sa;sn=cs*sa+sn*ca;cs=k;}
  col*=1/tot;col.w=z;hdr[size_t(y)*w+x]=col;
 }
}
struct Post{float exposure,bloom,knee,vignette,aberration,grain,saturation,contrast,lift[3],gamma[3],gain[3],flash,flashColor[3],fade,swirl,glitch,shimmer,waveX,waveY,waveR,waveW,waveS,streak,bars,time,zoom;};
struct Pic{int w,h;f4*p;};
static void shrink(const Pic&a,Pic&b,bool first,float knee,f4*tmp){
 // Row pass into tmp (weight travels in w), then the column pass.
 for(int y=0;y<a.h;y++){const f4*r=a.p+size_t(y)*a.w;f4*o=tmp+size_t(y)*b.w;f4 win[4];auto src=[&](int x){f4 c=r[iclamp(x,0,a.w-1)];float k=1;if(first){float l=top3(c);if(l<=knee){return F(0,0,0,1);}c*=(l-knee)/l;k=1/(1+.25f*luma(c));c*=k;}c.w=k;return c;};
  win[2]=src(-1);win[3]=src(0);for(int x=0;x<b.w;x++){win[0]=win[2];win[1]=win[3];win[2]=src(2*x+1);win[3]=src(2*x+2);o[x]=(win[0]+win[3])*.125f+(win[1]+win[2])*.375f;}}
 for(int y=0;y<b.h;y++){const f4*r[4];for(int k=0;k<4;k++)r[k]=tmp+size_t(iclamp(2*y-1+k,0,a.h-1))*b.w;f4*o=b.p+size_t(y)*b.w;for(int x=0;x<b.w;x++){f4 c=(r[0][x]+r[3][x])*.125f+(r[1][x]+r[2][x])*.375f;o[x]=c*(1/c.w);}}
}
INL f4 tap(const Pic&a,float x,float y){x=mn(mx(x-.5f,0.f),a.w-1.001f);y=mn(mx(y-.5f,0.f),a.h-1.001f);int i=x,j=y;x-=i;y-=j;const f4*p=a.p+size_t(j)*a.w+i,*q=j+1<a.h?p+a.w:p;int e=i+1<a.w;return mix(mix(p[0],p[e],x),mix(q[0],q[e],x),y);}
EX(finish) void finish(const float*params){
 Post g;__builtin_memcpy(&g,params,sizeof g);const int w=W,h=HT;Pic full{w,h,hdr};
 if(g.bloom>0){
  Pic m[7];int n=0;f4*mem=aux;auto next=[&](const Pic&a){Pic b{imax(1,a.w/2),imax(1,a.h/2),mem};mem+=size_t(b.w)*b.h;return b;};
  f4*tmp=(f4*)scratch;m[0]=next(full);shrink(full,m[0],true,g.knee,tmp);n=1;while(n<7&&imin(m[n-1].w,m[n-1].h)>8){m[n]=next(m[n-1]);shrink(m[n-1],m[n],false,0,tmp);n++;}
  if(g.streak>0&&n>2){Pic a=m[1];const float k=1-6.f/a.w;const f4 tint=F(.45f,.7f,1.3f)*g.streak;f4*b=mem;for(int y=0;y<a.h;y++){f4*r=a.p+size_t(y)*a.w,c=S4(0);for(int x=0;x<a.w;x++){c=c*k+r[x]*(1-k);b[x]=c;}c=S4(0);for(int x=a.w-1;x>=0;x--){c=c*k+r[x]*(1-k);b[x]+=c;}for(int x=0;x<a.w;x++)r[x]+=b[x]*tint;}}
  for(int i=n-2;i>=0;i--){Pic&a=m[i];const Pic&b=m[i+1];for(int y=0;y<a.h;y++)for(int x=0;x<a.w;x++){float X=(x+.5f)*b.w/a.w,Y=(y+.5f)*b.h/a.h;f4 s=tap(b,X,Y)*.4f+(tap(b,X-.8f,Y)+tap(b,X+.8f,Y)+tap(b,X,Y-.8f)+tap(b,X,Y+.8f))*.15f;f4&o=a.p[size_t(y)*a.w+x];o=o*.45f+s*.75f;}}
  for(int y=0;y<h;y++)for(int x=0;x<w;x++){f4&o=hdr[size_t(y)*w+x];float z=o.w;o+=tap(m[0],(x+.5f)*m[0].w/w,(y+.5f)*m[0].h/h)*g.bloom;o.w=z;}
 }
 const float asp=float(w)/h;const int band=g.bars>0?imax(0,int((h-w/g.bars)*.5f)):0,tick=int(g.time*24);const bool warp=g.shimmer>0||g.waveS>0||g.swirl>0||g.glitch>0||g.zoom>0;const f4 gain=load3(g.gain),lift=load3(g.lift),fl=load3(g.flashColor);const bool gam=g.gamma[0]!=1||g.gamma[1]!=1||g.gamma[2]!=1;
 const float vig0=1/(.62f-.06f);
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  uint32_t&o=out[size_t(y)*w+x];if(y<band||y>=h-band){o=0xff000000u;continue;}
  float u=(x+.5f)/w-.5f,v=(y+.5f)/h-.5f,r2=u*u*1.35f+v*v,ab=g.aberration;f4 c;
  if(warp){
   if(g.shimmer>0){float far=sat((hdr[size_t(y)*w+x].w-6)/30);if(far>0){v+=g.shimmer*far*.0032f*sin_(u*46+g.time*5.2f+3*sin_(v*38-g.time*4.1f));u+=g.shimmer*far*.0026f*sin_(v*64-g.time*7.3f);}}
   if(g.waveS>0){float dx=(u-g.waveX)*asp,dy=v-g.waveY,r=rt(dx*dx+dy*dy),k=(r-g.waveR)/g.waveW;if(fab(k)<1){float b=1-k*k;b*=b*g.waveS;u-=dx/mx(r,.01f)*b/asp;v-=dy/mx(r,.01f)*b;ab+=b*.25f;}}
   if(g.swirl>0){float r=rt(u*u*asp*asp+v*v),a=g.swirl*6*exp_(-r*2.6f),c2=cos_(a),s=sin_(a),x0=u*asp,k=1-.45f*g.swirl*exp_(-r*2);u=(x0*c2-v*s)/asp*k;v=(x0*s+v*c2)*k;ab+=.02f*g.swirl;}
   if(g.glitch>0){int b=int((v+.5f)*26+7*cell(tick,3,1));if(cell(b,tick,9)<g.glitch*.55f)u+=(cell(b,tick,4)-.5f)*.16f*g.glitch;ab+=.012f*g.glitch;}
  }
  auto get=[&](float k){float a=u*(1+k),b=v*(1+k);if(g.zoom<=0)return tap(full,(.5f+a)*w,(.5f+b)*h);f4 s=S4(0);for(int i=0;i<9;i++){float z=1-g.zoom*.16f*i/9;s+=tap(full,(.5f+a*z)*w,(.5f+b*z)*h);}return s*(1/9.f);};
  c=warp?get(0):hdr[size_t(y)*w+x];if(ab>1e-5f){float k=ab*(.4f+3*r2);if(warp||k*mx(fab(u)*w,fab(v)*h)>.3f){c.x=get(k).x;c.z=get(-k).z;}}
  float vg=sat((r2-.06f)*vig0);vg=vg*vg*(3-2*vg);c*=g.exposure*(1-g.vignette*vg);if(g.flash>0)c+=fl*(g.flash*(1.2f-r2));c*=1-g.fade;
  f4 a=F(.59719f,.07600f,.02840f)*c.x+F(.35458f,.90834f,.13383f)*c.y+F(.04823f,.01566f,.83777f)*c.z;a=(a*(a+.0245786f)-.000090537f)/(a*(a*.983729f+.4329510f)+.238081f);
  c=F(1.60475f,-.10208f,-.00327f)*a.x+F(-.53108f,1.10813f,-.07276f)*a.y+F(-.07367f,-.00605f,1.07602f)*a.z;c=vmin(vmax(c,S4(0)),S4(1))*4096.f;c=F(GAM[int(c.x)],GAM[int(c.y)],GAM[int(c.z)]);
  c=c*gain+lift*(1.f-c);c=vmin(vmax(c,S4(0)),S4(1));if(gam)c=F(pow_(c.x,1/g.gamma[0]),pow_(c.y,1/g.gamma[1]),pow_(c.z,1/g.gamma[2]));
  float l=luma(c);c=l+(c-l)*g.saturation;c=vmin(vmax(c,S4(0)),S4(1));c=c+(c*c*(3.f-2.f*c)-c)*g.contrast;
  float gr=(cell(x,y,tick*13+5)+cell(x,y,tick*17+11)-1)*(g.grain*(1.1f-l)+.5f/255);c=vmin(vmax((c+gr)*255.f+.5f,S4(0)),S4(255));o=uint32_t(c.x)|uint32_t(c.y)<<8|uint32_t(c.z)<<16|0xff000000u;
 }
}
// Averages finished stills from several workers, so a paused frame can use every core.
EX(hdr_ptr) f4*hdr_ptr(){return hdr;}
