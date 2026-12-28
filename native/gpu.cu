// Danger Animation | CUDA path for the HDR renderer.
// Includes the CPU renderer for compatibility.
// CUDA supports tracing, light baking, particle splats, finishing and optional T4 lens resolve.
// Build: nvcc -O3 -std=c++17 -use_fast_math --expt-relaxed-constexpr -shared -Xcompiler -fPIC,-fopenmp gpu.cu
#include <cuda_runtime.h>
#include <cstdio>
#include <unordered_map>

// The state setters are wrapped so the device copy knows when it is stale.
#define put_tile put_tile_host
#define generate generate_host
#define patch patch_host
#define reset_grid reset_grid_host
#define material material_host
#define emission emission_host
#define load_grid load_grid_host
#define edit edit_host
#define bake bake_host
#define finish finish_host
#define splat splat_host
#include "dimensions.cpp"
#undef put_tile
#undef generate
#undef patch
#undef reset_grid
#undef material
#undef emission
#undef load_grid
#undef edit
#undef bake
#undef finish
#undef splat

static int genGrid=1,genTiles=1,genLight=1;
namespace gpu{bool splat(const float*P,int n,const uint8_t*atlas,const float*stats,const float*cam,int w,int h,float*out,const float*depth,float focus,float aperture);bool bake(int sweeps,int warm);bool finish(const float*hdr,const float*depth,int w,int h,const float*params,uint8_t*out);void lightSynced();}
extern "C" void put_tile(int b,int slot,int size,int frames,const uint8_t*p){put_tile_host(b,slot,size,frames,p);genTiles++;}
extern "C" void generate(unsigned s){generate_host(s);genGrid++;genTiles++;}
extern "C" void patch(int*e,int n){patch_host(e,n);genGrid++;}
extern "C" void reset_grid(int m){reset_grid_host(m);genGrid++;}
extern "C" void material(int b,const float*p){hd::material_host(b,p);genTiles++;}
extern "C" void emission(int b,int slot,int size,int frames,const uint8_t*p){hd::emission_host(b,slot,size,frames,p);genTiles++;}
extern "C" void load_grid(const uint16_t*src){hd::load_grid_host(src);genGrid++;}
extern "C" void edit(int*e,int n){hd::edit_host(e,n);genGrid++;}
extern "C" void bake(int sweeps,int warm){if(gpu::bake(sweeps,warm)){genLight++;gpu::lightSynced();}else{hd::bake_host(sweeps,warm);genLight++;}}
extern "C" void splat(const float*P,int n,const uint8_t*atlas,const float*stats,const float*cam,int w,int h,float*out,const float*depth,float focus,float aperture){if(!gpu::splat(P,n,atlas,stats,cam,w,h,out,depth,focus,aperture))hd::splat_host(P,n,atlas,stats,cam,w,h,out,depth,focus,aperture);}
extern "C" void finish(const float*hdr,const float*depth,int w,int h,const float*params,uint8_t*out){if(!gpu::finish(hdr,depth,w,h,params,out))hd::finish_host(hdr,depth,w,h,params,out);}

namespace dg{
const int S=::S,H=::H,D=::D;
const float FAR=hd::FAR,MARCH=hd::MARCH;
enum Kind:uint8_t{AIRY,CUBE,CUT,CROSS,WATERY,BOXES};
enum{GRASS_=1,DIRT_=2,ROCK_=3,LOG_=4,LEAF_=5,WATER_=6,SAND_=7,TRAIL_=8,SNOW_=9,BIRCH_=10,BUSH_=11,GOLD_=14,PLANK_=15,GLASS_=16,BRICK_=17,LAMP_=18};
#define DFN __device__ inline
DFN float min(float a,float b){return fminf(a,b);}
DFN float max(float a,float b){return fmaxf(a,b);}
DFN int min(int a,int b){return a<b?a:b;}
DFN int max(int a,int b){return a>b?a:b;}
DFN int clamp(int v,int a,int b){return v<a?a:v>b?b:v;}
DFN float clamp(float v,float a,float b){return fminf(fmaxf(v,a),b);}
DFN void swap(float&a,float&b){float t=a;a=b;b=t;}
DFN int iabs(int a){return a<0?-a:a;}
struct V{
 float x,y,z;
 __host__ __device__ float dot(V q)const{return x*q.x+y*q.y+z*q.z;}
 __host__ __device__ V operator*(float f)const{return {x*f,y*f,z*f};}
 __host__ __device__ V operator*(V q)const{return {x*q.x,y*q.y,z*q.z};}
 __host__ __device__ V operator+(V q)const{return {x+q.x,y+q.y,z+q.z};}
 __host__ __device__ V operator-(V q)const{return {x-q.x,y-q.y,z-q.z};}
 __host__ __device__ V cross(V q)const{return {y*q.z-z*q.y,z*q.x-x*q.z,x*q.y-y*q.x};}
 __device__ V unit()const{return *this*(1/sqrtf(fmaxf(dot(*this),1e-15f)));}
 __host__ __device__ float at(int i)const{return i==0?x:i==1?y:z;}
};
static_assert(sizeof(V)==sizeof(::V),"V layout");
DFN V read(const float*p){return {p[0],p[1],p[2]};}
DFN float sat(float f){return fminf(1.f,fmaxf(0.f,f));}
DFN V mix(V a,V b,float k){return a*(1-k)+b*k;}
DFN float fract(float v){return v-floorf(v);}
DFN float ease(float a){return a*a*(3-2*a);}

// ------------------------------------------------------------------ device state
struct Tile{const uint8_t*pixels;int size,frames;};
struct Box{V a,b;};
struct Mat{bool light;float reflect,rough,wet,strength,lo,hi;V tint[3],avg,glow;Tile emap[3];int count;Box box[6];};
struct Surface{int w,h;const uint8_t*p;const float*uv;};
struct Env{
 V zenith,horizon,nadir,fog;float density,base,falloff,fogSun;
 V ambient,skylight,sunDir,sunColor;float sunSize,sunGlow,glow,shafts;
 float stars,nebula;V nebA,nebB;float aurora;V auA,auB;
 float clouds,cloudY;V cloudColor;float moon;V moonDir;float moonSize;
 float planet;V planetDir;float planetSize;V planetA,planetB;
 float hole;V holeDir;float holeSize;V holeColor;
 float sea;V seaTint;float seaClarity,submerged,caustics;
 V keyDir,keyColor,rimDir,rimColor;
 float bounce,reach,flash;V flashColor;float time,steps,gi;
 float mistDensity,mistHeight,volAniso,rainStreak;
};
static_assert(sizeof(Env)==sizeof(hd::Env),"Env layout");
typedef uint16_t Column[D][H];typedef uint8_t BrickColumn[D/8][H/8];typedef Tile TileSet[4];
__constant__ Env env;__device__ float LIN[256];__constant__ float tileTime;__constant__ uint32_t seed;
__device__ Column*field;__device__ BrickColumn*brick;__device__ TileSet*tiles;__device__ Mat*mats;__device__ uint8_t*kinds;__device__ bool*lightproof;
__device__ float*vol,*halfvol;__device__ uint8_t*openv,*sunv;__device__ Surface*maps;__device__ float*lamps;__device__ int numLights;

// ------------------------------------------------------------------ helpers (world02.cpp)
DFN uint32_t hash3(int x,int y,int z){uint32_t a=uint32_t(x)*374761393u+uint32_t(y)*668265263u+uint32_t(z)*198491317u+seed;a=(a^(a>>13))*1274126177u;return a^(a>>16);}
DFN float noise(int x,int y,int z){return (hash3(x,y,z)&65535)/65535.f;}
DFN bool inside(int x,int y,int z){return unsigned(x+S)<unsigned(D)&&unsigned(z+S)<unsigned(D)&&unsigned(y+16)<unsigned(H);}
DFN int get(int x,int y,int z){return inside(x,y,z)?field[x+S][z+S][y+16]:0;}
DFN bool opaque(int b){return b&&b!=WATER_&&(b<BUSH_||b>GOLD_);}
DFN float hills(float x,float z,int k){
 int i=floorf(x),j=floorf(z);float u=ease(x-i),v=ease(z-j);
 return ((1-u)*noise(i,j,k)+u*noise(i+1,j,k))*(1-v)+((1-u)*noise(i,j+1,k)+u*noise(i+1,j+1,k))*v;
}
DFN const uint8_t*sampleTile(const Tile&t,float u,float v){
 int i=clamp(int(u*t.size),0,t.size-1),j=clamp(int(v*t.size),0,t.size-1);
 int n=t.frames==1?0:int(tileTime*10)%t.frames;
 return t.pixels+4*((n*t.size+j)*t.size+i);
}
DFN V texRGB(const uint8_t*c){return {float(c[0]),float(c[1]),float(c[2])};}
DFN int slot(V n){return n.y>0?0:n.y<0?2:1;}
DFN V uv(V p,V n){
 float x=p.x-floorf(p.x),y=p.y-floorf(p.y),z=p.z-floorf(p.z);
 return n.y?V{x,z,0}:n.z?V{n.z>0?x:1-x,1-y,0}:V{n.x>0?1-z:z,1-y,0};
}
DFN V normal(int axis,float sign){return axis==0?V{sign,0,0}:axis==1?V{0,sign,0}:V{0,0,sign};}
DFN bool slab(V a,V r,V h,float limit,float&t,int&axis){
 float end=limit;t=0;
 for(int k=0;k<3;k++){
  float f=r.at(k),q=a.at(k),d=h.at(k);
  if(fabsf(f)<1e-7f){if(fabsf(q)>d)return false;continue;}
  float b=q/f,delta=d/fabsf(f);
  if(b-delta>t){t=b-delta;axis=k;}
  end=fminf(end,b+delta);if(t>=end)return false;
 }
 return true;
}
struct Hit{float t;V n;int x,y,z,b;V c;};
DFN V terrain(Hit&h,V p,float&ao){
 if(h.b<0||(h.b>=BUSH_&&h.b<=GOLD_))return h.c;
 int b=h.b;V n=h.n;float u=fract(n.x?p.z:p.x),v=fract(n.y?p.z:p.y);int i=u*16,j=v*16;
 float grain=noise(i,j,31),coarse=noise(i/2,j/2,19),local=noise(h.x,h.y,h.z);float tone=.78f+.24f*grain+.16f*coarse+.059f*local;V c;
 if(b==GRASS_&&!n.y&&j<12+int(3*noise(i,0,0)))b=DIRT_;
 if(b==GRASS_&&n.y<0)b=DIRT_;
 switch(b){
  case GRASS_:c={112,169,58};c=c*(.91f+.138f*hills(p.x*.14f,p.z*.14f,14));break;
  case TRAIL_:c={191,149,87};if(grain<.07f)c=c*.74f;break;
  case DIRT_:c={140,99,68};if(grain<.056f)c={124,115,100};break;
  case LEAF_:c=V{65,134,42}*(.57f+.5f*grain+.3f*coarse);break;
  case ROCK_:c={124,124,128};break;
  case GLASS_:c={160,205,214};break;
  case LAMP_:c=V{255,189,91}*(.82f+.33f*grain);break;
  case PLANK_:c=V{166,112,61}*(j%4==0?.69f:.93f+.19f*noise(i/6,j,1));break;
  case BRICK_:c=j%5==0||(i+4*(j/5))%8==0?V{179,162,142}:V{164,74,53};break;
  case BIRCH_:case LOG_:
   if(n.y)c=V{177,140,82}*(max(iabs(i-8),iabs(j-8))%3==1?.76f:1.f);
   else if(b==BIRCH_)c=noise(i/4,j,2)<.125f?V{55,52,46}:V{218,217,205};
   else c=V{108,77,46}*(.61f+.39f*noise(i,2,1)+.3f*noise(i,j/5,1));
   break;
  case SAND_:c={224,208,150};break;
  case SNOW_:c={237,248,255};break;
  default:c={151,183,201};
 }
 int x=h.x+int(n.x),y=h.y+int(n.y),z=h.z+int(n.z);int su=u>.5f?1:-1,sv=v>.5f?1:-1;
 int ux=n.x?0:su,uz=n.x?su:0,vy=n.y?0:sv,vz=n.y?sv:0;
 float U=sat((fabsf(u-.5f)-.08f)*2.38f),W=sat((fabsf(v-.5f)-.08f)*2.38f);
 bool a=opaque(get(x+ux,y,z+uz)),e=opaque(get(x,y+vy,z+vz)),f=opaque(get(x+ux,y+vy,z+uz+vz));
 ao*=1-.3f*(U*a+W*e)-.18f*U*W*f;
 const Tile&tile=tiles[h.b][slot(n)];
 if(tile.pixels){
  V coord=uv(p,n);V tex=texRGB(sampleTile(tile,coord.x,coord.y));
  if((h.b==GRASS_&&n.y>0)||h.b==LEAF_)tex=tex*V{.53f,.78f,.29f};
  if(h.b==GRASS_&&!n.y&&tiles[GRASS_][3].pixels){const uint8_t*o=sampleTile(tiles[GRASS_][3],coord.x,coord.y);tex=mix(tex,texRGB(o)*V{.53f,.78f,.29f},o[3]/255.f);}
  return tex;
 }
 return c*tone;
}

// ------------------------------------------------------------------ colour and noise (dimensions.cpp)
DFN V linear(const uint8_t*c){return {LIN[c[0]],LIN[c[1]],LIN[c[2]]};}
DFN float luma(V c){return .2126f*c.x+.7152f*c.y+.0722f*c.z;}
DFN float ramp(float a,float b,float x){x=sat((x-a)/(b-a));return x*x*(3-2*x);}
DFN float cell(int x,int y,int z){uint32_t a=uint32_t(x)*374761393u+uint32_t(y)*668265263u+uint32_t(z)*2246822519u;a=(a^(a>>13))*1274126177u;return ((a^(a>>16))&0xffffffu)/16777215.f;}
DFN float vn(V p){
 int i=floorf(p.x),j=floorf(p.y),k=floorf(p.z);float u=ease(p.x-i),v=ease(p.y-j),w=ease(p.z-k);
 auto q=[&](int a,int b){return cell(i,j+a,k+b)*(1-u)+cell(i+1,j+a,k+b)*u;};
 return (q(0,0)*(1-v)+q(1,0)*v)*(1-w)+(q(0,1)*(1-v)+q(1,1)*v)*w;
}
DFN float fbm(V p,int octaves){float s=0,a=.5f;for(;octaves--;a*=.5f){s+=a*vn(p);p=p*2.03f+V{17.1f,3.7f,9.2f};}return s;}
DFN void basis(V w,V&u,V&v){u=(fabsf(w.y)<.99f?V{0,1,0}:V{1,0,0}).cross(w).unit();v=w.cross(u);}
DFN float ign(int x,int y){return fract(52.9829189f*fract(.06711056f*x+.00583715f*y));}

// ------------------------------------------------------------------ ray against voxels
struct Hit3{float t=FAR;V n{0,1,0};int x=0,y=0,z=0,b=0,slot=1;float u=0,v=0;V c{},e{};bool actor=false,leafy=false;float rim=0,gloss=0;V geom{};float sheen=0;};
DFN void put_hit(Hit3&h,float t,V n,int x,int y,int z,int b,int sl,float u,float v){h.t=t;h.n=n;h.x=x;h.y=y;h.z=z;h.b=b;h.slot=sl;h.u=u;h.v=v;h.actor=false;h.leafy=false;h.rim=h.gloss=0;}
DFN bool plant(int b,int x,int y,int z,V o,V d,float near,float far,Hit3&h){
 bool hit=false;const Tile&k=tiles[b][1];if(!k.pixels)return false;
 for(int s=-1;s<=1;s+=2){
  float den=d.x+s*d.z;if(fabsf(den)<1e-6f)continue;
  float t=(x+.5f-o.x+s*(z+.5f-o.z))/den;if(t<near-1e-4f||t>far+1e-4f||t>=h.t||t<1e-3f)continue;
  V p=o+d*t;float u=p.x-x,v=1-(p.y-y);if(u<0||u>=1||v<0||v>=1||sampleTile(k,u,v)[3]<100)continue;
  put_hit(h,t,{0,1,0},x,y,z,b,1,u,v);h.leafy=true;hit=true;
 }
 return hit;
}
DFN bool shapes(int b,int x,int y,int z,V o,V d,Hit3&h,bool shadow){
 const Mat&m=mats[b];bool hit=false;V at{float(x),float(y),float(z)};
 for(int i=0;i<m.count;i++){
  V c=(m.box[i].a+m.box[i].b)*.5f+at,half=(m.box[i].b-m.box[i].a)*.5f;float t;int a=-1;
  if(!slab(c-o,d,half,h.t,t,a)||a<0||t<1e-4f)continue;
  V n=normal(a,d.at(a)>0?-1:1);V q=uv(o+d*t-n*1e-4f,n);int sl=slot(n);const Tile&k=tiles[b][sl];
  if(k.pixels&&sampleTile(k,q.x,q.y)[3]<100)continue;
  if(shadow)return true;
  put_hit(h,t,n,x,y,z,b,sl,q.x,q.y);hit=true;
 }
 return hit;
}
__device__ bool hasVoxels;
__device__ bool walk(V o,V d,Hit3&h,bool shadow,bool dry=false){
 if(!hasVoxels)return false;
 const float lo[3]={-S,-16,-S},hi[3]={S,H-16,S};float t0=0,t1=h.t;int side=1;
 for(int k=0;k<3;k++){
  float f=d.at(k),q=o.at(k);
  if(fabsf(f)<1e-9f){if(q<=lo[k]||q>=hi[k])return false;continue;}
  float a=(lo[k]-q)/f,b=(hi[k]-q)/f;if(a>b)swap(a,b);
  if(a>t0){t0=a;side=k;}t1=min(t1,b);
 }
 if(t0>=t1)return false;
 int sx=d.x<0?-1:1,sy=d.y<0?-1:1,sz=d.z<0?-1:1;
 float ix=1/(fabsf(d.x)<1e-9f?1e-9f*sx:d.x),iy=1/(fabsf(d.y)<1e-9f?1e-9f*sy:d.y),iz=1/(fabsf(d.z)<1e-9f?1e-9f*sz:d.z);
 V p=o+d*(t0>0?t0+1e-4f:0);float t=t0,tx,ty,tz;
 int x=clamp(int(floorf(p.x)),-S,S-1),y=clamp(int(floorf(p.y)),-16,H-17),z=clamp(int(floorf(p.z)),-S,S-1);
 auto setup=[&]{tx=((sx>0?x+1:x)-o.x)*ix;ty=((sy>0?y+1:y)-o.y)*iy;tz=((sz>0?z+1:z)-o.z)*iz;};setup();
 const float ax=fabsf(ix),ay=fabsf(iy),az=fabsf(iz);
 while(t<t1){
  unsigned X=x+S,Y=y+16,Z=z+S;if(X>=unsigned(D)||Z>=unsigned(D)||Y>=unsigned(H))return false;
  if(!brick[X>>3][Z>>3][Y>>3]){
   int bx=int(X>>3)*8-S,by=int(Y>>3)*8-16,bz=int(Z>>3)*8-S;
   float ex=((sx>0?bx+8:bx)-o.x)*ix,ey=((sy>0?by+8:by)-o.y)*iy,ez=((sz>0?bz+8:bz)-o.z)*iz;
   if(ex<=ey&&ex<=ez){t=ex;side=0;}else if(ey<=ez){t=ey;side=1;}else{t=ez;side=2;}
   if(t>=t1)return false;V q=o+d*t;
   x=side==0?(sx>0?bx+8:bx-1):clamp(int(floorf(q.x)),bx,bx+7);
   y=side==1?(sy>0?by+8:by-1):clamp(int(floorf(q.y)),by,by+7);
   z=side==2?(sz>0?bz+8:bz-1):clamp(int(floorf(q.z)),bz,bz+7);
   setup();continue;
  }
  int b=field[X][Z][Y];
  if(b)switch(kinds[b]){
   case CUBE:case CUT:case WATERY:{
    if(kinds[b]==WATERY&&(dry||shadow))break;
    V n=normal(side,side==0?-sx:side==1?-sy:-sz);
    if(shadow&&kinds[b]==CUBE)return true;
    V q=uv(o+d*t,n);int sl=slot(n);
    if(kinds[b]==CUT){const Tile&k=tiles[b][sl];if(k.pixels&&sampleTile(k,q.x,q.y)[3]<100)break;if(shadow)return true;}
    put_hit(h,t,n,x,y,z,b,sl,q.x,q.y);return true;
   }
   case CROSS:if(!shadow&&plant(b,x,y,z,o,d,t,min(tx,min(ty,tz)),h))return true;break;
   case BOXES:if(shapes(b,x,y,z,o,d,h,shadow))return true;break;
   default:break;
  }
  if(tx<ty&&tx<tz){x+=sx;t=tx;tx+=ax;side=0;}else if(ty<tz){y+=sy;t=ty;ty+=ay;side=1;}else{z+=sz;t=tz;tz+=az;side=2;}
 }
 return false;
}

// ------------------------------------------------------------------ actors
struct Part{V pos,h,ax[3];int u,v,w,l,d,layer,face,tex,mirror,voff,skin,foot;float emit,rim,gloss;V tint;float bevel,sheen;};
struct Group{V c,h;int a,b,next;};
#define CAST_INLINE __device__ inline
#include "cast_trace.inl"
#undef CAST_INLINE
struct CastView{const CastTri* tri;const CastNode* tree;int count;const CastImage* art;};
struct Scene{const Part*parts;int np;const Group*groups;int ng;const int*order;const uint8_t*skins,*glow;V c,h;const V*feet;int nf;CastView cast;};
__device__ bool actors(const Scene&s,V o,V d,Hit3&h,bool shadow){
 float t;int a=-1;const auto &m=s.cast;
 bool found=m.count && intersect_cast(m.tri,m.tree,m.count,m.art,o,d,h,shadow);
 if((found&&shadow)||!s.np||!slab(s.c-o,d,s.h,h.t,t,a))return found;
 auto px=[](float x,int k){return min(k-1,max(0,int(x*k)));};
 // Stackless traversal through the CPU-built tree. A miss skips a subtree.
 int best=found?-1:0x7fffffff;
 for(int gi=0;gi<s.ng;){
  const Group&g=s.groups[gi];
  if(!slab(g.c-o,d,g.h,h.t*(1+2.e-6f),t,a)){gi=g.next;continue;}
  ++gi;
  for(int qidx=g.a;qidx<g.b;qidx++){
   int i=s.order[qidx];
   const Part&b=s.parts[i];V c=b.pos-o;
   V p={c.dot(b.ax[0]),c.dot(b.ax[1]),c.dot(b.ax[2])},r={d.dot(b.ax[0]),d.dot(b.ax[1]),d.dot(b.ax[2])};
   a=-1;if(!slab(p,r,b.h,h.t*(1+1.e-6f),t,a)||a<0||t<1e-4f||t>h.t||(t==h.t&&i>=best))continue;
   V m=r*t-p;float x=.5f+m.x/(2*b.h.x),y=.5f-m.y/(2*b.h.y),z=.5f+m.z/(2*b.h.z);
   bool front=r.at(a)<0;V col,em{};
   if(b.tex<0){
    if(shadow)return true;
    int i0=floorf(m.x*16),j0=floorf(m.y*16),k0=floorf(m.z*16);if(a==0)i0=front;if(a==1)j0=front;if(a==2)k0=front;
    col=b.u==7?b.tint:b.tint*(.86f+.28f*cell(i0+i*31,j0,k0+a*17));em=col*b.emit;
   }else if(b.tex>=64){
    const Surface&k=maps[b.tex];if(!k.uv)continue;const float*q=k.uv+4*(2*a+front);if(q[2]==q[0]||q[3]==q[1])continue;
    float e=a==0?(front?1-z:z):a==2&&!front?1-x:x,f=a==1?(front?z:1-z):y;
    const uint8_t*c=k.p+4*(px(q[0]+e*(q[2]-q[0]),k.w)+k.w*px(q[1]+f*(q[3]-q[1]),k.h));
    if(c[3]<100)continue;if(shadow)return true;col=linear(c)*b.tint;em=col*b.emit;
   }else{
    bool side=front;if(b.mirror){x=1-x;if(a==0)side=!side;}
    int u=b.u,v=b.v;
    if(a==2){u+=b.d+(side?0:b.d+b.w)+px(side?x:1-x,b.w);v+=b.d+b.voff+px(y,b.l);}
    if(a==0){u+=(side?b.w+b.d:0)+px(side?1-z:z,b.d);v+=b.d+b.voff+px(y,b.l);}
    if(a==1){u+=b.d+(side?0:b.w)+px(x,b.w);v+=px(side?z:1-z,b.d);}
    const Surface&k=maps[b.skin];
    const uint8_t*c=b.face&&a==2&&side&&k.p?k.p+4*(px(x,k.w)+k.w*px(y,k.h)):s.skins+4*(b.skin*4096+v*64+u);
    if(b.layer&&c[3]<100)continue;if(shadow)return true;col=linear(c)*b.tint;em=col*b.emit;
    if(s.glow){const uint8_t*g=s.glow+4*(b.skin*4096+v*64+u);em=em+linear(g)*(g[3]*6.f/255);}
   }
   best=i;h.t=t;h.n=b.ax[a]*(front?1.f:-1.f);
   h.geom=h.n;h.sheen=b.sheen;
   if(b.bevel>0)h.n=edgeNormal(b,m,a,h.geom,d);
   h.c=col;h.e=em;h.actor=true;h.leafy=false;h.b=-1;h.rim=b.rim;h.gloss=b.gloss;found=true;
  }
 }
 return found;
}

// ------------------------------------------------------------------ light volume lookups
DFN size_t at(int X,int Z,int Y){return (size_t(X)*D+Z)*H+Y;}
const int HD=D/2,HH=H/2;
__device__ void volume(V p,float*o){
 float x=p.x+S-.5f,y=p.y+15.5f,z=p.z+S-.5f;int i=clamp(int(floorf(x)),0,D-2),j=clamp(int(floorf(y)),0,H-2),k=clamp(int(floorf(z)),0,D-2);
 x=sat(x-i);y=sat(y-j);z=sat(z-k);float W=0;o[0]=o[1]=o[2]=o[3]=0;if(!vol)return;
 for(int c=0;c<8;c++){
  float w=(c&1?x:1-x)*(c&2?y:1-y)*(c&4?z:1-z);if(w<1e-4f)continue;
  size_t q=at(i+(c&1),k+(c>>2),j+(c>>1&1));if(!openv[q])continue;W+=w;for(int n=0;n<4;n++)o[n]+=w*vol[q*4+n];
 }
 if(W>0)for(int n=0;n<4;n++)o[n]/=W;
}
DFN void haze(V p,float*o){
 float x=(p.x+S)*.5f-.5f,y=(p.y+16)*.5f-.5f,z=(p.z+S)*.5f-.5f;o[0]=o[1]=o[2]=0;o[3]=1;
 if(x<0||y<0||z<0||x>=HD-1||y>=HH-1||z>=HD-1||!halfvol)return;
 int i=x,j=y,k=z;x-=i;y-=j;z-=k;const float*b=&halfvol[((size_t(i)*HD+k)*HH+j)*4];
 const int dx=HD*HH*4,dz=HH*4;o[3]=0;
 for(int n=0;n<4;n++){
  float a=(b[n]*(1-y)+b[4+n]*y)*(1-z)+(b[dz+n]*(1-y)+b[dz+4+n]*y)*z,c=(b[dx+n]*(1-y)+b[dx+4+n]*y)*(1-z)+(b[dx+dz+n]*(1-y)+b[dx+dz+4+n]*y)*z;
  o[n]=a*(1-x)+c*x;
 }
}

// ------------------------------------------------------------------ skies
__device__ float starfield(V d){
 float a=fabsf(d.x),b=fabsf(d.y),c=fabsf(d.z),m=max(a,max(b,c)),sum=0;int f=m==a?(d.x>0?0:1):m==b?(d.y>0?2:3):(d.z>0?4:5);
 float u=(f<2?d.z:d.x)/m,v=(f==2||f==3?d.z:d.y)/m;
 for(int k=0;k<3;k++){
  float G=k==0?210.f:k==1?120.f:46.f,x=u*G,y=v*G;int i=floorf(x),j=floorf(y);
  if(cell(i,j,f*7+k+3)>(k==0?.05f:k==1?.03f:.014f))continue;
  float q=cell(j,i,f*5+k+91),s=k==2?.05f+.06f*q:.14f+.2f*q,cx=.35f+.3f*cell(i,j,f+40),cy=.35f+.3f*cell(i,j,f+60);
  if(fabsf(x-i-cx)<s&&fabsf(y-j-cy)<s)sum+=(k==0?.35f:k==1?1.1f:3.4f)*(.3f+q*q)*(.72f+.28f*sinf(env.time*(1+3*q)+q*40));
 }
 return sum;
}
__device__ V nebula(V d){
 float w=fbm(d*2.1f+V{3,1,7},3),n=fbm(d*3.1f+V{w*1.9f,w,-w*1.5f},5),m=fbm(d*1.6f+V{9,4,2},3);
 float a=ramp(.36f,.7f,n)*ramp(.28f,.6f,m);
 return mix(env.nebA,env.nebB,ramp(.36f,.58f,w))*(a*1.7f+.10f*ramp(.25f,.7f,m));
}
__device__ V northern(V d,float jit){
 V s{};if(d.y<.03f)return s;const int n=18;
 for(int i=0;i<n;i++){
  float k=(i+jit)/n,h=1+k*1.05f;V p=d*(h/(d.y+.10f));
  float x=p.x*.80f+.95f*sinf(p.z*.36f+env.time*.10f)+.32f*sinf(p.z*.95f-env.time*.16f),r=vn({x+env.time*.03f,p.z*.11f,env.time*.05f}),q=vn({x*.62f+9,p.z*.15f+4,env.time*.04f+7});
  r=1-fabsf(2*r-1);q=1-fabsf(2*q-1);r=powf(r,20)+.55f*powf(q,26);float st=.35f+.65f*vn({p.x*5.5f+env.time*.3f,p.z*2.4f,5});
  s=s+mix(env.auA,env.auB,ramp(.1f,.9f,k))*(r*st*expf(-k*1.9f)*ramp(0,.10f,k));
 }
 return s*(env.aurora*5.5f/n*ramp(.03f,.3f,d.y));
}
__device__ void giant(V d,V&c){
 V w=env.planetDir,u,v;basis(w,u,v);float cs=d.dot(w);if(cs<=.2f)return;
 float R=env.planetSize,a=d.dot(u)/cs/R,b=d.dot(v)/cs/R,ca=.94f,sa=.342f,x=a*ca+b*sa,y=-a*sa+b*ca,r2=x*x+y*y;
 V L=V{-.62f,.42f,.66f}.unit();
 float ry=y/.26f,rr=sqrtf(x*x+ry*ry);bool front=y<0;V ring{};float ra=0;
 if(rr>1.32f&&rr<2.35f){float g=.45f+.55f*cell(int(rr*34),7,3);ra=g*ramp(1.32f,1.42f,rr)*(1-ramp(2.1f,2.35f,rr))*(fabsf(rr-1.86f)<.05f?.1f:1);ring=mix(env.planetB,{1,1,1},.35f)*.75f;}
 if(!front&&ra>0)c=mix(c,ring*env.planet,ra*.8f);
 if(r2<1){
  float z=sqrtf(1-r2);V n{x,y,z};float lat=y*7+1.4f*fbm({x*2.4f,y*5,z*2.4f},4),band=.5f+.5f*sinf(lat*2.2f);
  V alb=mix(env.planetA,env.planetB,band)*(.8f+.4f*fbm({x*6,y*16,z*6},3));float nl=sat(n.dot(L)*1.1f+.06f);
  c=mix(c,alb*(nl*env.planet)+env.fog*.12f,ramp(1,.985f,r2));
 }else c=c+env.planetB*(.05f*env.planet*expf(-(sqrtf(r2)-1)*7));
 if(front&&ra>0)c=mix(c,ring*env.planet,ra*.85f);
}
__device__ bool singularity(V d,V&bent,V&add){
 V w=env.holeDir,u,v;basis(w,u,v);float cs=d.dot(w);if(cs<=.1f)return false;
 float R=env.holeSize,a=d.dot(u)/cs/R,b=d.dot(v)/cs/R,ca=.966f,sa=.259f,x=a*ca+b*sa,y=-a*sa+b*ca,r=sqrtf(x*x+y*y);
 if(r>9)return false;
 bent=(d+(u*a+v*b)*(-R*1.15f/(r*r+.25f))).unit();
 float th=atan2f(y,x),beam=1-.45f*x/max(r,.2f);
 float sw=.55f+.75f*fbm({cosf(th+r*.9f-env.time*.22f)*2.4f,sinf(th+r*.9f-env.time*.22f)*2.4f,r*2.6f},4);
 float halo=ramp(1.03f,1.16f,r)*expf(-(r-1.08f)*2.6f)*sw*1.5f,ringl=expf(-powf((r-1.055f)/.028f,2))*2.6f;
 float ey=y/.115f,e=sqrtf(x*x+ey*ey),sd=.45f+1.0f*fbm({cosf(atan2f(ey,x)-env.time*.35f)*3.f,sinf(atan2f(ey,x)-env.time*.35f)*3.f,e*3.2f},4);
 float disc=ramp(1.25f,1.6f,e)*expf(-(e-1.45f)*.62f)*sd*(1-ramp(4.6f,6.5f,e))*2.6f;if(y>0&&r<1.02f)disc=0;
 V hot=mix({1.5f,1.35f,1.2f},env.holeColor,ramp(.0f,1.3f,min(e,r+.4f)-1.2f));
 add=hot*((halo+ringl+disc)*beam*env.hole)+env.holeColor*(.09f*env.hole*expf(-(r-1)*.75f));
 if(r<1.02f){add=hot*(disc*beam*env.hole);return true;}
 return false;
}
__device__ float caustic(float x,float z,float t){
 float ix=x,iz=z,c=1;const float I=.0052f;
 for(int n=0;n<4;n++){float s=t*(1-3.5f/(n+1));float a=x+cosf(s-ix)+sinf(s+iz),b=z+sinf(s-iz)+cosf(s+ix);ix=a;iz=b;float p=x/(sinf(ix+s)/I),q=z/(cosf(iz+s)/I);c+=1/sqrtf(p*p+q*q+1e-9f);}
 c=1.17f-powf(c/4,1.4f);return min(2.5f,powf(fabsf(c),8.f));
}
__device__ V sky3(V o,V d,float jit){
 const Env&e=env;V dir=d,add{};
 if(e.hole>0&&singularity(d,dir,add))return add;
 V c=dir.y>0?mix(e.horizon,e.zenith,powf(dir.y,.55f)):mix(e.horizon,e.nadir,powf(-dir.y,.5f));
 if(e.submerged>0&&d.y>.02f){
  V p=o+d*((44-o.y)/d.y);float w=caustic(p.x*.11f,p.z*.11f,e.time*.6f),snell=ramp(.25f,.85f,d.y);
  c=c+e.seaTint*(w*1.6f*snell*e.submerged)+e.sunColor*(.10f*snell*powf(sat(d.dot(e.sunDir)),5));return c;
 }
 if(e.nebula>0)c=c+nebula(dir)*e.nebula;
 if(e.stars>0)c=c+V{.92f,.95f,1.08f}*(starfield(dir)*e.stars*ramp(-.35f,.12f,dir.y+.3f));
 if(e.aurora>0)c=c+northern(dir,jit);
 float g=sat(d.dot(e.sunDir));
 if(e.sunGlow>0){
  c=c+e.sunColor*(e.sunGlow*(.045f*powf(g,6)+.12f*powf(g,40)+.35f*powf(g,420)));
  V u,v;basis(e.sunDir,u,v);if(e.moon<=0&&g>.9f&&fabsf(d.dot(u))<g*.045f&&fabsf(d.dot(v))<g*.045f)c=e.sunColor*9;
 }
 if(e.planet>0)giant(d,c);
 if(e.moon>0){
  V u,v;basis(e.moonDir,u,v);float m=d.dot(e.moonDir),a=d.dot(u)/max(m,.01f)/e.moonSize,b=d.dot(v)/max(m,.01f)/e.moonSize;
  if(m>0){
   c=c+V{.55f,.68f,1}*(e.moon*.05f*powf(sat(m),24));
   if(fabsf(a)<1&&fabsf(b)<1){int i=floorf(a*8),j=floorf(b*8);float k=cell(i,j,5);c=V{.86f,.92f,1}*(e.moon*(k<.22f?.62f:k<.4f?.8f:1));}
  }
 }
 if(e.clouds>0&&d.y>.012f&&o.y<e.cloudY){
  float t0=(e.cloudY-o.y)/d.y,t1=(e.cloudY+6-o.y)/d.y;
  for(int i=0;i<6;i++){
   float t=t0+(t1-t0)*(i+.02f)/6;V p=o+d*t;int a=floorf((p.x+e.time*1.6f)/8),b=floorf(p.z/8);
   if(vn({a*.27f,2,b*.27f})*.7f+vn({a*.61f,8,b*.61f})*.3f<1-e.clouds)continue;
   float sh=i==0?.72f:.86f+.05f*i;c=mix(c,e.cloudColor*sh,expf(-t*.0026f)*.94f);break;
  }
 }
 if(e.flash>0)c=c+e.flashColor*(e.flash*(.25f+.75f*fbm(d*3+V{e.time,0,0},3)));
 return c+add;
}

// ------------------------------------------------------------------ fog
DFN float thick(float y){return env.density*expf(-max(0.f,y-env.base)/max(.5f,env.falloff));}
__device__ float mistAt(V p){
 if(env.mistDensity<=0)return 0;
 float h=max(.25f,env.mistHeight>0?env.mistHeight:4.5f);
 float band=expf(-max(0.f,p.y-env.base)/h);
 if(band<.01f)return 0;
 float drift=vn({p.x*.18f+env.time*.32f,p.y*.22f,p.z*.18f-env.time*.21f});
 return env.mistDensity*band*(.45f+.95f*drift);
}
__device__ V fogged(V o,V d,float t,V c,float jit,bool open,int steps){
 float L=min(t,MARCH),T=1,prev=0,cs=d.dot(env.sunDir),mu=sat(.5f+.5f*cs);
 float gAn=clamp(env.volAniso,0.f,.88f);
 float hg=gAn>1e-4f?((1-gAn*gAn)/powf(max(.08f,1+gAn*gAn-2*gAn*cs),1.5f)*.32f):(.18f+1.6f*powf(mu,7));
 V s{},in=env.fog+env.sunColor*(env.fogSun*powf(mu,5))+env.flashColor*(env.flash*.12f);
 bool lit=env.glow>0||env.shafts>0||env.rainStreak>0;
 for(int i=0;i<steps;i++){
  float u=(i+1.f)/steps,q=L*u*(.3f+.7f*u),ds=q-prev,m=prev+ds*jit;prev=q;V p=o+d*m;
  float a=1-expf(-(thick(p.y)+mistAt(p))*ds);V add{};
  if(lit){
   float g[4];haze(p,g);
   if(env.glow>0)add=add+V{g[0],g[1],g[2]}*(env.glow*ds);
   if(env.shafts>0)add=add+env.sunColor*(env.shafts*g[3]*hg*ds*expf(-max(0.f,p.y-env.base)/(env.falloff*3)));
   if(env.rainStreak>0&&m>1.2f&&m<28.f){
    float rx=floorf(p.x*5.5f),rz=floorf(p.z*5.5f),ry=floorf((p.y+env.time*24.f)*1.15f);
    if(cell(int(rx),int(ry),int(rz)+41)>.965f){
     float gl=(.25f+g[3]*.75f+luma(V{g[0],g[1],g[2]})*.6f)*env.rainStreak*(1-m/28.f);
     add=add+(env.skylight+env.sunColor*.35f+V{g[0],g[1],g[2]}*.7f)*(gl*.24f);
    }
   }
  }
  s=s+(in*a+add)*T;T*=1-a;
 }
 if(open){float tau=d.y>.003f?thick(o.y+d.y*MARCH)*env.falloff/d.y:env.density*300,k=expf(-min(tau,30.f));s=s+in*(T*(1-k));T*=k;}
 return c*T+s;
}

// ------------------------------------------------------------------ shading
DFN bool dark(int x,int y,int z){return inside(x,y,z)&&lightproof[field[x+S][z+S][y+16]];}
__device__ float corner(const Hit3&h,V p){
 V n=h.n;float u=fract(n.x?p.z:p.x),v=fract(n.y?p.z:p.y);int x=h.x+int(n.x),y=h.y+int(n.y),z=h.z+int(n.z),su=u>.5f?1:-1,sv=v>.5f?1:-1;
 int ux=n.x?0:su,uz=n.x?su:0,vy=n.y?0:sv,vz=n.y?sv:0;float U=sat((fabsf(u-.5f)-.03f)*2.1f),W=sat((fabsf(v-.5f)-.03f)*2.1f);
 bool a=dark(x+ux,y,z+uz),e=dark(x,y+vy,z+vz),f=dark(x+ux,y+vy,z+uz+vz);
 return max(.2f,1-.42f*(U*U*a+W*W*e)-.24f*U*W*(f&&!a&&!e));
}
__device__ void surface3(Hit3&h,V p){
 if(h.actor)return;const Mat&m=mats[h.b];const Tile&k=tiles[h.b][h.slot];
 if(!k.pixels){Hit g{};g.n=h.n;g.x=h.x;g.y=h.y;g.z=h.z;g.b=h.b;float ao=1;V c=terrain(g,p,ao);uint8_t q[3]={uint8_t(clamp(c.x,0.f,255.f)),uint8_t(clamp(c.y,0.f,255.f)),uint8_t(clamp(c.z,0.f,255.f))};h.c=linear(q);h.e=h.c*m.strength;return;}
 const uint8_t*c=sampleTile(k,h.u,h.v);h.c=linear(c)*m.tint[h.slot];
 if(h.b==GRASS_&&h.slot==1&&tiles[GRASS_][3].pixels){const uint8_t*q=sampleTile(tiles[GRASS_][3],h.u,h.v);h.c=mix(h.c,linear(q)*m.tint[0],q[3]/255.f);}
 if(m.strength>0){
  const Tile&g=m.emap[h.slot];
  if(g.pixels){const uint8_t*q=sampleTile(g,h.u,h.v);h.e=linear(q)*m.tint[h.slot]*(q[3]/255.f*m.strength);}
  else h.e=h.c*(m.strength*ramp(m.lo,m.hi,max(LIN[c[0]],max(LIN[c[1]],LIN[c[2]]))));
 }
}
DFN V ripple(V p,float k){
 float t=env.time,a=p.x*1.7f+t*1.1f,b=p.z*2.1f-t*.9f,x=sinf(a+.7f*sinf(b*.6f))+.5f*sinf(a*2.3f-b*1.1f+t),z=cosf(b+.8f*sinf(a*.5f))+.5f*sinf(b*2.7f+a*.9f-t*1.3f);
 return V{x*k,1,z*k}.unit();
}
struct Rnd{float a,b;};
__device__ V radiance(const Scene&s,V o,V d,int depth,Rnd r,float*dist,bool dry=false){
 Hit3 h;bool a=actors(s,o,d,h,false),g=walk(o,d,h,false,dry);if(dist)*dist=h.t;
 int steps=depth?max(4,int(env.steps)/3):int(env.steps);
 if(!a&&!g)return fogged(o,d,FAR,sky3(o,d,r.a),r.a,true,steps);
 V p=o+d*h.t;
 if(!h.actor&&kinds[h.b]==WATERY){
  bool top=h.n.y>.5f;V n=top?ripple(p,.028f*env.sea):h.n;float cs=max(0.f,-d.dot(n)),F=.025f+.95f*powf(1-cs,5);
  V rd=d-n*(2*d.dot(n));if(top&&rd.y<.015f)rd.y=.015f;V refl=depth<1?radiance(s,p+h.n*.004f,rd.unit(),depth+1,r,nullptr):sky3(p,rd.unit(),r.a);
  float tl=0;V body=env.seaTint*.2f;V td=(d-V{n.x,0,n.z}*.3f).unit();if(depth<2)body=radiance(s,p-h.n*.004f,td,depth+1,r,&tl,true);
  float q[4];volume(p+h.n*.5f,q);V E=V{q[0],q[1],q[2]}*env.gi+env.ambient+env.skylight*q[3];
  size_t cellAt=at(clamp(int(floorf(p.x+h.n.x*.5f))+S,0,D-1),clamp(int(floorf(p.z+h.n.z*.5f))+S,0,D-1),clamp(int(floorf(p.y+h.n.y*.5f))+16,0,H-1));if(sunv&&sunv[cellAt])E=E+env.sunColor*.35f;
  float k=1-expf(-tl*env.seaClarity);V ab{expf(-tl*env.seaClarity*1.5f),expf(-tl*env.seaClarity*.55f),expf(-tl*env.seaClarity*.38f)};
  V out=mix(body*ab+env.seaTint*E*k,refl,F);
  if(!top){const Tile&k2=tiles[h.b][1];float f=.5f;if(k2.pixels){const uint8_t*c=sampleTile(k2,h.u,fract(h.v-env.time*1.9f));f=LIN[c[1]];}float st=cell(int(floorf((h.n.x?p.z:p.x)*16)),int(floorf(p.y*3+env.time*9)),3);out=out+V{.8f,.93f,1}*E*((f*.35f+.28f*st*st));}
  else{float sp=cell(int(floorf(p.x*16)),int(floorf(p.z*16)),int(env.time*2));if(sp>.9965f)out=out+E*.6f;}
  return fogged(o,d,h.t,out,r.a,false,steps);
 }
 surface3(h,p);float ao=h.actor?1:h.leafy?.95f:corner(h,p),q[4];V from=p+h.n*.5f;volume(from,q);
 if(!h.actor&&h.n.y>.5f&&h.t<60)for(int i=0;i<s.nf;i++){V w=s.feet[i]-p;float k=sat(1-(w.x*w.x+w.z*w.z)*5)*sat(1-fabsf(w.y)*1.6f);ao*=1-.55f*k*k;}
 V E=V{max(0.f,q[0]),max(0.f,q[1]),max(0.f,q[2])}*env.gi+env.ambient*(.8f+.2f*h.n.y)+env.skylight*(q[3]*(.74f+.26f*h.n.y));E=E*ao;
 V highlight{};V start=p+(h.actor?h.geom:h.n)*.002f;float nd=h.leafy?.65f:h.n.dot(env.sunDir);
 if(nd>0&&luma(env.sunColor)>.001f){
  V u,v;basis(env.sunDir,u,v);V sd=(env.sunDir+u*((r.a-.5f)*env.sunSize)+v*((r.b-.5f)*env.sunSize)).unit();Hit3 k;k.t=170;
  if(!actors(s,start,sd,k,true)&&!walk(start,sd,k,true)){float w=1;if(env.caustics>0)w=.55f+env.caustics*caustic((p.x+p.y*.4f)*.55f,(p.z+p.y*.3f)*.55f,env.time*.8f);E=E+env.sunColor*(nd*w);}
 }
 for(int j=0;j<numLights;j++){
  const float*l=lamps+j*7;V dir=read(l)-p;float d2=dir.dot(dir),R=l[6];if(d2>=R*R)continue;float dd=sqrtf(d2);dir=dir*(1/max(dd,1e-4f));
  float nl=h.leafy?.6f:dir.dot(h.n);if(nl<=0)continue;float w=1-d2*d2/(R*R*R*R);w=w*w*nl/(d2+.55f);V L=read(l+3)*w;if(luma(L)<.004f)continue;
  Hit3 k;k.t=dd-.05f;if(depth==0&&(walk(start,dir,k,true)||actors(s,start,dir,k,true)))continue;E=E+L;
  if(h.sheen>0){
   float spec=sat(h.n.dot((dir-d).unit()));
   highlight=highlight+L*(h.sheen*powf(spec,32.f));
  }
 }
 if(h.rim>0)E=E+env.keyColor*(h.rim*max(0.f,h.n.dot(env.keyDir)))+env.rimColor*(h.rim*max(0.f,h.n.dot(env.rimDir)));
 if(env.flash>0)E=E+env.flashColor*(env.flash*.8f*q[3]*(.6f+.4f*h.n.y));
 V out=h.c*E+h.e;
 if(h.sheen>0){
  float rim=1.f-sat(-d.dot(h.n));
  float key=sat(h.n.dot((env.keyDir-d).unit()));
  out=out+highlight+(env.rimColor*(.28f*rim*rim*rim*rim)+env.keyColor*(.35f*powf(key,28.f)))*h.sheen;
 }
 float rf=h.actor?h.gloss:mats[h.b].reflect;
 if(rf>0&&depth<1&&h.t<130){
  const Mat&m=h.actor?mats[0]:mats[h.b];V n=h.n;
  if(m.wet>0&&n.y>.5f){float pud=ramp(.36f,.58f,vn({p.x*.33f,3,p.z*.33f})*.7f+vn({p.x*1.1f,5,p.z*1.1f})*.3f);rf*=.22f+.78f*pud;n=mix(n,ripple(p*2.4f,.03f),m.wet*pud).unit();}
  if(m.rough>0){int i=floorf(p.x*16+.01f),j=floorf(p.y*16+.01f),k=floorf(p.z*16+.01f);n=(n+V{cell(i,j,k)-.5f,cell(i,j,k+77)-.5f,cell(i+31,j,k)-.5f}*m.rough).unit();}
  float cs=sat(-d.dot(n)),F=rf+(1-rf)*powf(1-cs,5)*min(1.f,rf*4);V rd=d-n*(2*d.dot(n));float up=rd.dot(h.n);if(up<.02f)rd=rd+h.n*(.02f-up);
  out=mix(out,radiance(s,start+h.n*.002f,rd.unit(),depth+1,r,nullptr),F);
 }
 return fogged(o,d,h.t,out,r.a,false,steps);
}
struct Eye{V o,f,r,u;float lens;};
__global__ void trace(Scene s,Eye e,float lens,float focus,float c10,float c11,int w,int h,int spp,int first,float*out,float*depth){
 int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;if(x>=w||y>=h)return;
 V sum{};float n0=ign(x,y),n1=ign(x+37,y+91);
 for(int k=0;k<spp;k++){
  int j=first+k;float ox=fract(.5f+j*.7548776662f+c10),oy=fract(.5f+j*.5698402910f+c11);Rnd r{fract(n0+j*.61803399f),fract(n1+j*.75487767f)};
  V d=e.f+e.r*((x+ox-w*.5f)*e.lens)+e.u*((h*.5f-y-oy)*e.lens),o=e.o;
  if(lens>0){float a=6.2831853f*r.a,q=sqrtf(r.b)*lens;V off=e.r*(cosf(a)*q)+e.u*(sinf(a)*q);o=o+off;d=d*focus-off;}
  d=d.unit();float t;V c=radiance(s,o,d,0,r,&t);float m=max(c.x,max(c.y,c.z));if(m>40)c=c*(40/m);if(!(m>=0))c={};
  sum=sum+c;if(!k&&depth)depth[y*w+x]=t*d.dot(e.f);
 }
 float*q=out+3*(y*w+x);q[0]+=sum.x/spp;q[1]+=sum.y/spp;q[2]+=sum.z/spp;
}

// ------------------------------------------------------------------ light volume bake (same sweeps as hd::bake)
__device__ uint8_t*skyv;__device__ float*srcv;
__global__ void k_columns(){
 int X=blockIdx.x*blockDim.x+threadIdx.x,Z=blockIdx.y*blockDim.y+threadIdx.y;if(X>=D||Z>=D)return;
 bool sky=true;for(int Y=H-1;Y>=0;Y--){size_t q=at(X,Z,Y);bool o=!lightproof[field[X][Z][Y]];openv[q]=o;if(!o)sky=false;skyv[q]=sky;}
}
__global__ void k_sun(bool sunny){
 size_t q=size_t(blockIdx.x)*blockDim.x+threadIdx.x;if(q>=size_t(D)*D*H)return;int Y=q%H,Z=(q/H)%D,X=q/(size_t(H)*D);
 if(!openv[q]){sunv[q]=0;return;}Hit3 h;h.t=170;V p{X-S+.5f,Y-16+.5f,Z-S+.5f};sunv[q]=sunny&&!walk(p,env.sunDir,h,true)?1:0;
}
__global__ void k_source(){
 size_t q=size_t(blockIdx.x)*blockDim.x+threadIdx.x;if(q>=size_t(D)*D*H)return;int Y=q%H,Z=(q/H)%D,X=q/(size_t(H)*D);
 const V dir[6]={{0,1,0},{0,-1,0},{0,0,1},{0,0,-1},{1,0,0},{-1,0,0}};V s{};
 if(openv[q]){
  s=mats[field[X][Z][Y]].glow;
  for(int k=0;k<6;k++){
   int a=X+int(dir[k].x),b=Z+int(dir[k].z),c=Y+int(dir[k].y);if(unsigned(a)>=unsigned(D)||unsigned(b)>=unsigned(D)||unsigned(c)>=unsigned(H))continue;
   int m=field[a][b][c];if(!lightproof[m])continue;s=s+mats[m].glow;
   float nd=-dir[k].dot(env.sunDir);if(sunv[q]&&nd>0)s=s+mats[m].avg*env.sunColor*(nd*env.bounce);
  }
 }
 srcv[q*3]=s.x;srcv[q*3+1]=s.y;srcv[q*3+2]=s.z;
}
__global__ void k_sweep(int colour,float k,float omega,float wall){
 int X=1+blockIdx.x*blockDim.x+threadIdx.x,Z=1+blockIdx.y*blockDim.y+threadIdx.y,n=blockIdx.z*blockDim.z+threadIdx.z;if(X>=D-1||Z>=D-1)return;
 int Y=1+((X+Z+colour)&1)+2*n;if(Y>=H-1)return;const int off[6]={1,-1,H,-H,D*H,-D*H};
 size_t q=at(X,Z,Y);if(!openv[q])return;float*v=&vol[q*4],s[4]={0,0,0,0};int shut=0;
 for(int j=0;j<6;j++){size_t n2=q+off[j];if(openv[n2]){const float*m=&vol[n2*4];s[0]+=m[0];s[1]+=m[1];s[2]+=m[2];s[3]+=m[3];}else shut++;}
 float add=wall*shut;for(int c=0;c<3;c++)v[c]+=omega*(srcv[q*3+c]+k*(s[c]+add*v[c])/6-v[c]);
 v[3]=skyv[q]?1.f:max(0.f,v[3]+omega*(.965f*(s[3]+.55f*shut*v[3])/6-v[3]));
}
__global__ void k_half(){
 int i=blockIdx.x*blockDim.x+threadIdx.x,k2=blockIdx.y*blockDim.y+threadIdx.y,j=blockIdx.z;if(i>=HD||k2>=HD||j>=HH)return;
 float s[4]={0,0,0,0};int c=0;
 for(int n=0;n<8;n++){size_t q=at(i*2+(n&1),k2*2+(n>>1&1),j*2+(n>>2));if(!openv[q])continue;c++;for(int m=0;m<3;m++)s[m]+=max(0.f,vol[q*4+m]);s[3]+=sunv[q];}
 float*o=&halfvol[((size_t(i)*HD+k2)*HH+j)*4];for(int m=0;m<4;m++)o[m]=c?s[m]/c:0;
}

// ------------------------------------------------------------------ lens post (same passes as hd::finish)
__device__ float GAM[4097];
struct Post{float exposure,bloom,knee,vignette,aberration,grain,saturation,contrast;V lift,gamma,gain;float flash;V flashColor;float fade,swirl,glitch,shimmer,waveX,waveY,waveR,waveW,waveS,streak,bars,time,zoom;float halation,vibrance,bokehAspect,radialBlur;V splitShadow,splitHigh;};
static_assert(sizeof(Post)==sizeof(hd::Post),"Post layout");
struct Pic{int w,h;float*p;};
__global__ void k_shrink(Pic a,Pic b,bool first,float knee){
 int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;if(x>=b.w||y>=b.h)return;const float W[4]={.125f,.375f,.375f,.125f};
 V s{};float t=0;
 for(int j=0;j<4;j++)for(int i=0;i<4;i++){
  int X=clamp(2*x-1+i,0,a.w-1),Y=clamp(2*y-1+j,0,a.h-1);const float*q=&a.p[3*(size_t(Y)*a.w+X)];V c{q[0],q[1],q[2]};float k=W[i]*W[j];
  if(first){float l=max(c.x,max(c.y,c.z));c=c*(max(0.f,l-knee)/max(l,1e-4f));k/=1+.25f*luma(c);}s=s+c*k;t+=k;
 }
 float*o=&b.p[3*(size_t(y)*b.w+x)];s=s*(1/t);o[0]=s.x;o[1]=s.y;o[2]=s.z;
}
__global__ void k_streak(Pic a,Pic b,float streak){
 int y=blockIdx.x*blockDim.x+threadIdx.x;if(y>=a.h)return;V c{};float k=1-6.f/a.w;
 for(int x=0;x<a.w;x++){float*q=&a.p[3*(size_t(y)*a.w+x)],*r=&b.p[3*(size_t(y)*a.w+x)];c=c*k+V{q[0],q[1],q[2]}*(1-k);r[0]=c.x;r[1]=c.y;r[2]=c.z;}c={};
 for(int x=a.w-1;x>=0;x--){float*q=&a.p[3*(size_t(y)*a.w+x)],*r=&b.p[3*(size_t(y)*a.w+x)];c=c*k+V{q[0],q[1],q[2]}*(1-k);r[0]+=c.x;r[1]+=c.y;r[2]+=c.z;}
 for(int x=0;x<a.w;x++){size_t i=size_t(y)*a.w+x;a.p[i*3]+=streak*b.p[i*3]*.45f;a.p[i*3+1]+=streak*b.p[i*3+1]*.7f;a.p[i*3+2]+=streak*b.p[i*3+2]*1.3f;}
}
__device__ V tap(const Pic&a,float x,float y){
 x=clamp(x-.5f,0.f,a.w-1.001f);y=clamp(y-.5f,0.f,a.h-1.001f);int i=x,j=y;x-=i;y-=j;int i1=min(i+1,a.w-1),j1=min(j+1,a.h-1);
 const float*p=&a.p[3*(size_t(j)*a.w+i)],*q=&a.p[3*(size_t(j)*a.w+i1)],*r=&a.p[3*(size_t(j1)*a.w+i)],*s=&a.p[3*(size_t(j1)*a.w+i1)];
 float A=(1-x)*(1-y),B=x*(1-y),C=(1-x)*y,E=x*y;return {p[0]*A+q[0]*B+r[0]*C+s[0]*E,p[1]*A+q[1]*B+r[1]*C+s[1]*E,p[2]*A+q[2]*B+r[2]*C+s[2]*E};
}
__global__ void k_up(Pic a,Pic b){
 int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;if(x>=a.w||y>=a.h)return;
 float X=(x+.5f)*b.w/a.w,Y=(y+.5f)*b.h/a.h;V s=tap(b,X,Y)*.4f+(tap(b,X-.8f,Y)+tap(b,X+.8f,Y)+tap(b,X,Y-.8f)+tap(b,X,Y+.8f))*.15f;
 float*o=&a.p[3*(size_t(y)*a.w+x)];o[0]=o[0]*.45f+s.x*.75f;o[1]=o[1]*.45f+s.y*.75f;o[2]=o[2]*.45f+s.z*.75f;
}
__global__ void k_addbloom(Pic full,Pic m0,float bloom){
 int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;if(x>=full.w||y>=full.h)return;
 V b=tap(m0,(x+.5f)*m0.w/full.w,(y+.5f)*m0.h/full.h)*bloom;float*o=&full.p[3*(size_t(y)*full.w+x)];o[0]+=b.x;o[1]+=b.y;o[2]+=b.z;
}
__device__ V filmic(V c){
 V a{.59719f*c.x+.35458f*c.y+.04823f*c.z,.07600f*c.x+.90834f*c.y+.01566f*c.z,.02840f*c.x+.13383f*c.y+.83777f*c.z};
 auto f=[](float v){return (v*(v+.0245786f)-.000090537f)/(v*(.983729f*v+.4329510f)+.238081f);};a={f(a.x),f(a.y),f(a.z)};
 return {1.60475f*a.x-.53108f*a.y-.07367f*a.z,-.10208f*a.x+1.10813f*a.y-.00605f*a.z,-.00327f*a.x-.07276f*a.y+1.07602f*a.z};
}
__global__ void k_grade(Pic full,const float*depth,Post g,uint8_t*out){
 int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;int w=full.w,h=full.h;if(x>=w||y>=h)return;
 float asp=float(w)/h;int band=g.bars>0?max(0,int((h-w/g.bars)*.5f)):0,tick=int(g.time*24);
 uint8_t*o=out+3*(size_t(y)*w+x);if(y<band||y>=h-band){o[0]=o[1]=o[2]=0;return;}
 float u=(x+.5f)/w-.5f,v=(y+.5f)/h-.5f,r2=u*u*1.35f+v*v,ab=g.aberration;
 if(g.shimmer>0){float far=sat((depth[y*w+x]-6)/30);v+=g.shimmer*far*.0032f*sinf(u*46+g.time*5.2f+3*sinf(v*38-g.time*4.1f));u+=g.shimmer*far*.0026f*sinf(v*64-g.time*7.3f);}
 if(g.waveS>0){float dx=(u-g.waveX)*asp,dy=v-g.waveY,r=sqrtf(dx*dx+dy*dy),k=(r-g.waveR)/g.waveW;if(fabsf(k)<1){float b=(1-k*k);b*=b*g.waveS;u-=dx/max(r,.01f)*b/asp;v-=dy/max(r,.01f)*b;ab+=b*.25f;}}
 if(g.swirl>0){float r=sqrtf(u*u*asp*asp+v*v),a=g.swirl*6*expf(-r*2.6f),c=cosf(a),s=sinf(a),x0=u*asp,k=1-.45f*g.swirl*expf(-r*2);u=(x0*c-v*s)/asp*k;v=(x0*s+v*c)*k;ab+=.02f*g.swirl;}
 if(g.glitch>0){int b=int((v+.5f)*26+7*cell(tick,3,1));float q=cell(b,tick,9);if(q<g.glitch*.55f)u+=(cell(b,tick,4)-.5f)*.16f*g.glitch;ab+=.012f*g.glitch;}
 float zamt=g.zoom+g.radialBlur;
 auto get=[&](float k){float U=(.5f+u*(1+k))*w,W=(.5f+v*(1+k))*h;if(zamt<=0)return tap(full,U,W);V s{};for(int i=0;i<9;i++){float z=1-zamt*.16f*i/9;s=s+tap(full,(.5f+u*(1+k)*z)*w,(.5f+v*(1+k)*z)*h);}return s*(1/9.f);};
 V c=get(0);if(ab>1e-5f){float k=ab*(.4f+3*r2);c.x=get(k).x;c.z=get(-k).z;}
 c=c*(g.exposure*(1-g.vignette*ramp(.06f,.62f,r2)));if(g.flash>0)c=c+g.flashColor*(g.flash*(1.2f-r2));c=c*(1-g.fade);
 c=filmic(c);c={sat(c.x),sat(c.y),sat(c.z)};auto enc=[](float q){return GAM[int(q*4096)];};c={enc(c.x),enc(c.y),enc(c.z)};
 c=c*g.gain+g.lift*V{1-c.x,1-c.y,1-c.z};c={powf(sat(c.x),1/g.gamma.x),powf(sat(c.y),1/g.gamma.y),powf(sat(c.z),1/g.gamma.z)};
 float l=luma(c);
 if(fabsf(g.vibrance)>1e-4f){float mx=max(c.x,max(c.y,c.z)),mn=min(c.x,min(c.y,c.z));c=mix({l,l,l},c,max(0.f,1+g.vibrance*(1-(mx-mn))));}
 c=mix({l,l,l},c,g.saturation);
 if(fabsf(g.splitShadow.x)+fabsf(g.splitShadow.y)+fabsf(g.splitShadow.z)+fabsf(g.splitHigh.x)+fabsf(g.splitHigh.y)+fabsf(g.splitHigh.z)>1e-4f){
  float sw=(1-l)*(1-l),hw=l*l;
  c={sat(c.x+g.splitShadow.x*sw+g.splitHigh.x*hw),sat(c.y+g.splitShadow.y*sw+g.splitHigh.y*hw),sat(c.z+g.splitShadow.z*sw+g.splitHigh.z*hw)};
 }
 auto con=[&](float q){q=sat(q);return q+(q*q*(3-2*q)-q)*g.contrast;};c={con(c.x),con(c.y),con(c.z)};
 float n=cell(x,y,tick*13+5)+cell(x,y,tick*17+11)-1,am=g.grain*(1.1f-l)+.5f/255;for(int k=0;k<3;k++)o[k]=uint8_t(clamp((c.at(k)+n*am)*255+.5f,0.f,255.f));
}

// ------------------------------------------------------------------ particles (same blend order as hd::splat, binned into 16 x 16 tiles)
struct Q{float z0,z1,x,y,hl,hw,c,s,a,soft,edge;V col;int sp;bool add,tiny;int y0,y1,x0,x1;};
const int CELL=32,TILE=16;
__global__ void k_splat(const Q*q,const int*start,const int*list,int tilesX,const uint8_t*atlas,const float*stats,int w,int h,float*out,const float*depth){
 int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;if(x>=w||y>=h)return;
 int t=(y/TILE)*tilesX+x/TILE;float dp=depth[y*w+x];float*o=out+3*(y*w+x);V acc{o[0],o[1],o[2]};
 for(int n=start[t];n<start[t+1];n++){
  const Q&k=q[list[n]];if(x<k.x0||x>k.x1||y<k.y0||y>k.y1)continue;
  const float*st=stats+5*k.sp;const uint8_t*img=atlas+size_t(k.sp)*CELL*CELL*4;bool smooth=st[4]>0;
  float dx=x+.5f-k.x,dy=y+.5f-k.y,u=dx*k.c+dy*k.s,v=-dx*k.s+dy*k.c;if(fabsf(u)>k.hl+.5f||fabsf(v)>k.hw+.5f)continue;
  float z=k.z0+(k.z1-k.z0)*sat(.5f+.5f*u/k.hl);if(z>dp)continue;
  float al=k.a*sat((dp-z)/k.soft)*sat(k.hl+.5f-fabsf(u))*sat(k.hw+.5f-fabsf(v));V col=k.col;
  float su=(u/k.hl*.5f+.5f)*CELL,sv=(v/k.hw*.5f+.5f)*CELL;
  if(k.tiny&&!smooth){al*=min(1.f,st[3]*1.5f);col=col*V{st[0],st[1],st[2]};}
  else if(!smooth){const uint8_t*c=img+4*(clamp(int(sv),0,CELL-1)*CELL+clamp(int(su),0,CELL-1));al*=c[3]/255.f;col=col*linear(c);}
  else{
   su-=.5f;sv-=.5f;int i=floorf(su),j=floorf(sv);float fu=su-i,fv=sv-j,c[4]={0,0,0,0};
   for(int m=0;m<4;m++){int a=i+(m&1),b=j+(m>>1);if(unsigned(a)>=unsigned(CELL)||unsigned(b)>=unsigned(CELL))continue;float W=(m&1?fu:1-fu)*(m>>1?fv:1-fv);const uint8_t*tx=img+4*(b*CELL+a);c[0]+=W*LIN[tx[0]];c[1]+=W*LIN[tx[1]];c[2]+=W*LIN[tx[2]];c[3]+=W*tx[3];}
   al*=c[3]/255.f;col=col*V{c[0],c[1],c[2]};
  }
  if(al<=.001f)continue;float keep=k.add?1:1-al;acc={acc.x*keep+col.x*al,acc.y*keep+col.y*al,acc.z*keep+col.z*al};
 }
 o[0]=acc.x;o[1]=acc.y;o[2]=acc.z;
}
#undef DFN
}

// ------------------------------------------------------------------ host side: keep the device copy in sync
namespace gpu{
static bool ready=false,failed=false;static char name[256]="";
static int seenGrid=0,seenTiles=0,seenLight=0;
template<class T>struct Buf{
 T*p=nullptr;size_t n=0;
 void need(size_t k){
  if(k<=n)return;
  if(p)cudaFree(p);
  p=nullptr;n=0;
  if(cudaMalloc(&p,k*sizeof(T))==cudaSuccess)n=k;
  else failed=true;
 }
};
static Buf<uint16_t>field;static Buf<uint8_t>brick,arena,kinds,lightproof,openv,sunv,frame;static Buf<float>vol,halfvol,lamps,out,depth;
static Buf<dg::TileSet>tiles;static Buf<dg::Mat>mats;static Buf<dg::Surface>maps;static Buf<dg::Part>parts;static Buf<dg::Group>groups;static Buf<dg::V>feet;
static std::unordered_map<const uint8_t*,const uint8_t*>where;
#define CK(x) do{cudaError_t _e=(x);if(_e!=cudaSuccess){fprintf(stderr,"gpu: %s at %s:%d\n",cudaGetErrorString(_e),__FILE__,__LINE__);failed=true;return false;}}while(0)
template<class T>static bool sym(const T&sym_,const void*src,size_t n){CK(cudaMemcpyToSymbol(sym_,src,n));return true;}
static bool init(){
 if(failed)return false;if(ready)return true;int n=0;
 if(cudaGetDeviceCount(&n)!=cudaSuccess||n<1){failed=true;return false;}
 cudaDeviceProp p;CK(cudaGetDeviceProperties(&p,0));snprintf(name,sizeof name,"%s",p.name);
 CK(cudaDeviceSetLimit(cudaLimitStackSize,16384));
 if(!sym(dg::LIN,hd::LIN,sizeof hd::LIN))return false;
 ready=true;return true;
}
static bool syncGrid(){
 if(seenGrid==genGrid)return true;size_t N=size_t(D)*D*H;field.need(N);brick.need(sizeof hd::brick);
 CK(cudaMemcpy(field.p,::field,N*2,cudaMemcpyHostToDevice));CK(cudaMemcpy(brick.p,hd::brick,sizeof hd::brick,cudaMemcpyHostToDevice));
 if(!sym(dg::hasVoxels,&hd::hasVoxels,sizeof(bool)))return false;
 void*a=field.p,*b=brick.p;if(!sym(dg::field,&a,sizeof a)||!sym(dg::brick,&b,sizeof b))return false;seenGrid=genGrid;return true;
}
// Every texture the tracer can read is copied once into one device arena.
static bool syncTiles(){
 if(seenTiles==genTiles)return true;std::unordered_map<const uint8_t*,size_t>size;
 auto want=[&](const ::Tile&t){if(t.pixels){size_t k=size_t(t.size)*t.size*max(1,t.frames)*4;size_t&s=size[t.pixels];s=max(s,k);}};
 for(int b=0;b<2048;b++){for(int i=0;i<4;i++)want(::tiles[b][i]);for(int i=0;i<3;i++)want(hd::mats[b].emap[i]);}
 size_t total=0;std::unordered_map<const uint8_t*,size_t>off;for(auto&kv:size){off[kv.first]=total;total+=(kv.second+255)&~size_t(255);}
 arena.need(max<size_t>(total,256));std::vector<uint8_t>stage(total);
 for(auto&kv:size)memcpy(stage.data()+off[kv.first],kv.first,kv.second);
 CK(cudaMemcpy(arena.p,stage.data(),total,cudaMemcpyHostToDevice));where.clear();for(auto&kv:off)where[kv.first]=arena.p+kv.second;
 auto map=[&](const ::Tile&t){dg::Tile d{t.pixels?where[t.pixels]:nullptr,t.size,t.frames};return d;};
 std::vector<dg::Tile>ts(2048*4);std::vector<dg::Mat>ms(2048);
 for(int b=0;b<2048;b++){
  for(int i=0;i<4;i++)ts[b*4+i]=map(::tiles[b][i]);
  const hd::Mat&m=hd::mats[b];dg::Mat&q=ms[b];q.light=m.light;q.reflect=m.reflect;q.rough=m.rough;q.wet=m.wet;q.strength=m.strength;q.lo=m.lo;q.hi=m.hi;
  for(int i=0;i<3;i++){memcpy(&q.tint[i],&m.tint[i],12);q.emap[i]=map(m.emap[i]);}
  memcpy(&q.avg,&m.avg,12);memcpy(&q.glow,&m.glow,12);q.count=m.count;memcpy(q.box,m.box,sizeof q.box);
 }
 tiles.need(2048);mats.need(2048);kinds.need(2048);lightproof.need(2048);
 CK(cudaMemcpy(tiles.p,ts.data(),2048*sizeof(dg::TileSet),cudaMemcpyHostToDevice));CK(cudaMemcpy(mats.p,ms.data(),2048*sizeof(dg::Mat),cudaMemcpyHostToDevice));
 CK(cudaMemcpy(kinds.p,hd::kinds,2048,cudaMemcpyHostToDevice));CK(cudaMemcpy(lightproof.p,hd::lightproof,2048,cudaMemcpyHostToDevice));
 void*a=tiles.p,*b=mats.p,*c=kinds.p,*d=lightproof.p;
 if(!sym(dg::tiles,&a,sizeof a)||!sym(dg::mats,&b,sizeof b)||!sym(dg::kinds,&c,sizeof c)||!sym(dg::lightproof,&d,sizeof d))return false;
 seenTiles=genTiles;return true;
}
static bool syncLight(){
 if(seenLight==genLight)return true;void*z=nullptr,*a=z,*b=z,*c=z,*d=z;
 if(!hd::vol.empty()){vol.need(hd::vol.size());CK(cudaMemcpy(vol.p,hd::vol.data(),hd::vol.size()*4,cudaMemcpyHostToDevice));a=vol.p;}
 if(!hd::halfvol.empty()){halfvol.need(hd::halfvol.size());CK(cudaMemcpy(halfvol.p,hd::halfvol.data(),hd::halfvol.size()*4,cudaMemcpyHostToDevice));b=halfvol.p;}
 if(!hd::openv.empty()){openv.need(hd::openv.size());CK(cudaMemcpy(openv.p,hd::openv.data(),hd::openv.size(),cudaMemcpyHostToDevice));c=openv.p;}
 if(!hd::sunv.empty()){sunv.need(hd::sunv.size());CK(cudaMemcpy(sunv.p,hd::sunv.data(),hd::sunv.size(),cudaMemcpyHostToDevice));d=sunv.p;}
 if(!sym(dg::vol,&a,sizeof a)||!sym(dg::halfvol,&b,sizeof b)||!sym(dg::openv,&c,sizeof c)||!sym(dg::sunv,&d,sizeof d))return false;
 seenLight=genLight;return true;
}
// Per frame: skins, glow and surfaces (faces and props change every frame), lamps, environment.
// Track uploaded bytes, not source pointers. Facial textures can change
// in-place, and host allocations may reuse addresses between scenes.
struct UploadCache {
 std::vector<uint8_t> mirror;
 bool update(uint8_t* dest,const void* source,size_t bytes,size_t offset=0){
  if(!bytes)return true;
  const auto* src=static_cast<const uint8_t*>(source);
  if(offset+bytes<=mirror.size() && !memcmp(mirror.data()+offset,src,bytes))return true;
  CK(cudaMemcpy(dest+offset,src,bytes,cudaMemcpyHostToDevice));
  if(mirror.size()<offset+bytes)mirror.resize(offset+bytes);
  memcpy(mirror.data()+offset,src,bytes);
  return true;
 }
};
// CPU poses and sorts each shutter sample. Keep capacity across frames and
// remap every texture pointer into the CUDA arena before launching any rays.
static bool syncCast(dg::CastView& view){
 static_assert(sizeof(dg::CastTri)==sizeof(hd::CastTri));
 static_assert(sizeof(dg::CastNode)==sizeof(hd::CastNode));
 static Buf<dg::CastTri> triangles;
 static Buf<dg::CastNode> nodes;
 static Buf<dg::CastImage> images;
 static Buf<uint8_t> pixels;
 view={};
 if(hd::tree.empty())return true;
 triangles.need(hd::tri.size());nodes.need(hd::tree.size());images.need(hd::art.size());
 CK(cudaMemcpy(triangles.p,hd::tri.data(),hd::tri.size()*sizeof(hd::CastTri),cudaMemcpyHostToDevice));
 CK(cudaMemcpy(nodes.p,hd::tree.data(),hd::tree.size()*sizeof(hd::CastNode),cudaMemcpyHostToDevice));
 size_t bytes=0;
 for(auto& im:hd::art)bytes+=size_t(im.w)*im.h*4;
 static UploadCache atlasCache;
 if(bytes>pixels.n)atlasCache.mirror.clear();
 pixels.need(bytes);
 if(!pixels.p)return false;
 std::vector<dg::CastImage> refs;
 size_t offset=0;
 for(auto& im:hd::art){
  size_t n=size_t(im.w)*im.h*4;
  if(!atlasCache.update(pixels.p,im.data,n,offset))return false;
  refs.push_back({pixels.p+offset,im.w,im.h,im.ink});offset+=n;
 }
 CK(cudaMemcpy(images.p,refs.data(),refs.size()*sizeof(dg::CastImage),cudaMemcpyHostToDevice));
 view={triangles.p,nodes.p,int(hd::tree.size()),images.p};
 return true;
}
static bool syncFrame(const uint8_t*skins,size_t skinBytes,const uint8_t*glow,size_t glowBytes,const uint8_t*&dskins,const uint8_t*&dglow){
 std::vector<dg::Surface>ms(4096);std::vector<std::pair<const void*,size_t>>parts_;size_t total=0;std::vector<size_t>offs;
 auto add=[&](const void*p,size_t n){offs.push_back(total);parts_.push_back({p,n});total+=(n+255)&~size_t(255);return offs.back();};
 size_t so=skins?add(skins,skinBytes):0,go=glow?add(glow,glowBytes):0;std::vector<size_t>po(4096,0),uo(4096,0);
 for(int i=0;i<4096;i++){const ::Surface&m=::maps[i];if(m.p&&m.w>0&&m.h>0){po[i]=add(m.p,size_t(m.w)*m.h*4);if(m.uv)uo[i]=add(m.uv,24*4);}}
 static UploadCache frameCache, mapCache;
 static std::vector<uint8_t> stage;
 if(total>frame.n)frameCache.mirror.clear();
 frame.need(max<size_t>(total,256));
 if(!frame.p)return false;
 stage.resize(total);
 for(size_t i=0;i<parts_.size();i++)memcpy(stage.data()+offs[i],parts_[i].first,parts_[i].second);
 if(!frameCache.update(frame.p,stage.data(),total))return false;
 for(int i=0;i<4096;i++){const ::Surface&m=::maps[i];bool ok=m.p&&m.w>0&&m.h>0;ms[i]={m.w,m.h,ok?frame.p+po[i]:nullptr,ok&&m.uv?(const float*)(frame.p+uo[i]):nullptr};}
 maps.need(4096);
 if(!maps.p||!mapCache.update(reinterpret_cast<uint8_t*>(maps.p),ms.data(),4096*sizeof(dg::Surface)))return false;
 void*a=maps.p;if(!sym(dg::maps,&a,sizeof a))return false;
 dskins=skins?frame.p+so:nullptr;dglow=glow?frame.p+go:nullptr;
 lamps.need(max(1,::numLights)*7);if(::numLights)CK(cudaMemcpy(lamps.p,::lamps,::numLights*7*4,cudaMemcpyHostToDevice));
 void*l=lamps.p;if(!sym(dg::lamps,&l,sizeof l)||!sym(dg::numLights,&::numLights,4))return false;
 if(!sym(dg::env,&hd::env,sizeof hd::env)||!sym(dg::tileTime,&::tileTime,4)||!sym(dg::seed,&::seed,4))return false;
 return true;
}
static bool gpuBake=true,gpuPost=true;
static Buf<uint8_t>skyb;static Buf<float>srcb,pics,hdrb,depb;static Buf<uint8_t>outb;
void lightSynced(){seenLight=genLight;}
bool bake(int sweeps,int warm){
 if(!ready||failed||!gpuBake)return false;
 if(!syncGrid()||!syncTiles())return false;if(!sym(dg::env,&hd::env,sizeof hd::env)||!sym(dg::tileTime,&::tileTime,4))return false;
 const size_t N=size_t(D)*D*H;bool fresh=vol.n<N*4;vol.need(N*4);openv.need(N);sunv.need(N);skyb.need(N);srcb.need(N*3);halfvol.need(size_t(dg::HD)*dg::HD*dg::HH*4);
 if(fresh||!warm)CK(cudaMemset(vol.p,0,N*16));
 void*a=vol.p,*b=halfvol.p,*c=openv.p,*d=sunv.p,*e=skyb.p,*f=srcb.p;
 if(!sym(dg::vol,&a,sizeof a)||!sym(dg::halfvol,&b,sizeof b)||!sym(dg::openv,&c,sizeof c)||!sym(dg::sunv,&d,sizeof d)||!sym(dg::skyv,&e,sizeof e)||!sym(dg::srcv,&f,sizeof f))return false;
 bool sunny=hd::luma(hd::env.sunColor)>.001f;
 dg::k_columns<<<dim3((D+15)/16,(D+15)/16),dim3(16,16)>>>();
 dg::k_sun<<<(N+127)/128,128>>>(sunny);dg::k_source<<<(N+255)/256,256>>>();CK(cudaGetLastError());
 float reach=std::max(1.f,hd::env.reach),k=1-1/(6*reach*reach);
 dim3 B(8,8,4),G((D-2+7)/8,(D-2+7)/8,(H/2+3)/4);
 for(int it=0;it<sweeps;it++)for(int colour=0;colour<2;colour++)dg::k_sweep<<<G,B>>>(colour,k,1.55f,.45f);
 dg::k_half<<<dim3((dg::HD+15)/16,(dg::HD+15)/16,dg::HH),dim3(16,16)>>>();
 CK(cudaGetLastError());CK(cudaDeviceSynchronize());
 // The CPU side (particles, probe) reads the same volume.
 hd::vol.resize(N*4);hd::openv.resize(N);hd::sunv.resize(N);hd::skyv.resize(N);hd::halfvol.resize(size_t(dg::HD)*dg::HD*dg::HH*4);
 CK(cudaMemcpy(hd::vol.data(),vol.p,N*16,cudaMemcpyDeviceToHost));CK(cudaMemcpy(hd::openv.data(),openv.p,N,cudaMemcpyDeviceToHost));
 CK(cudaMemcpy(hd::sunv.data(),sunv.p,N,cudaMemcpyDeviceToHost));CK(cudaMemcpy(hd::skyv.data(),skyb.p,N,cudaMemcpyDeviceToHost));
 CK(cudaMemcpy(hd::halfvol.data(),halfvol.p,hd::halfvol.size()*4,cudaMemcpyDeviceToHost));
 return true;
}
bool finish(const float*hdr,const float*depth,int w,int h,const float*params,uint8_t*out){
 if(!ready||failed||!gpuPost)return false;
 static bool gam=false;if(!gam){if(!sym(dg::GAM,hd::GAM,sizeof hd::GAM))return false;gam=true;}
 dg::Post g;memcpy(&g,params,sizeof g);size_t N=size_t(w)*h;
 // Pyramid sizes exactly as hd::finish builds them.
 std::vector<std::pair<int,int>>lv;{int a=w,b=h;int x=std::max(1,a/2),y=std::max(1,b/2);lv.push_back({x,y});while(lv.size()<7&&std::min(lv.back().first,lv.back().second)>8){x=std::max(1,lv.back().first/2);y=std::max(1,lv.back().second/2);lv.push_back({x,y});}}
 size_t tot=0;for(auto&l:lv)tot+=size_t(l.first)*l.second*3;tot+=size_t(lv.size()>1?lv[1].first*lv[1].second*3:0);
 hdrb.need(N*3);depb.need(N);outb.need(N*3);pics.need(std::max<size_t>(tot,1));
 CK(cudaMemcpy(hdrb.p,hdr,N*12,cudaMemcpyHostToDevice));CK(cudaMemcpy(depb.p,depth,N*4,cudaMemcpyHostToDevice));
 dg::Pic full{w,h,hdrb.p};auto grid=[](int a,int b){return dim3((a+15)/16,(b+15)/16);};dim3 B(16,16);
 if(g.bloom>0){
  std::vector<dg::Pic>m;float*p=pics.p;for(auto&l:lv){m.push_back({l.first,l.second,p});p+=size_t(l.first)*l.second*3;}
  dg::k_shrink<<<grid(m[0].w,m[0].h),B>>>(full,m[0],true,g.knee);
  for(size_t i=1;i<m.size();i++)dg::k_shrink<<<grid(m[i].w,m[i].h),B>>>(m[i-1],m[i],false,0);
  if(g.streak>0&&m.size()>2){dg::Pic t{m[1].w,m[1].h,p};dg::k_streak<<<(m[1].h+63)/64,64>>>(m[1],t,g.streak);}
  for(int i=int(m.size())-2;i>=0;i--)dg::k_up<<<grid(m[i].w,m[i].h),B>>>(m[i],m[i+1]);
  // hd::finish adds bloom into a copy; the grade below reads that copy.
  dg::k_addbloom<<<grid(w,h),B>>>(full,m[0],g.bloom);
 }
 dg::k_grade<<<grid(w,h),B>>>(full,depb.p,g,outb.p);
 CK(cudaGetLastError());CK(cudaMemcpy(out,outb.p,N*3,cudaMemcpyDeviceToHost));
 return true;
}
static bool gpuSplat=true;static Buf<dg::Q>qb;static Buf<int>startb,listb;static Buf<float>statb;static Buf<uint8_t>atlasb;
bool splat(const float*P,int n,const uint8_t*atlas,const float*stats,const float*cam,int w,int h,float*out,const float*depth,float focus,float aperture){
 if(!ready||failed||!gpuSplat)return false;
 using namespace hd;const int PROW=hd::PROW;
 // Sprite setup is the CPU code from hd::splat, unchanged.
 Eye e=aim(cam,h);float focal=1/e.lens;std::vector<dg::Q>q;q.reserve(n);
 for(int i=0;i<n;i++,P+=PROW){
  if(P[10]<=.002f||P[6]<=0)continue;::V a=read((float*)P),b=read((float*)P+3),ra=a-e.o,rb=b-e.o;float za=ra.dot(e.f),zb=rb.dot(e.f);
  if(za<.12f&&zb<.12f)continue;if(za<.12f){float k=(.12f-za)/(zb-za);ra=mix(ra,rb,k);za=.12f;}if(zb<.12f){float k=(.12f-zb)/(za-zb);rb=mix(rb,ra,k);zb=.12f;}
  float xa=w*.5f+focal*ra.dot(e.r)/za,ya=h*.5f-focal*ra.dot(e.u)/za,xb=w*.5f+focal*rb.dot(e.r)/zb,yb=h*.5f-focal*rb.dot(e.u)/zb,z=.5f*(za+zb);
  dg::Q k;k.z0=za;k.z1=zb;k.x=.5f*(xa+xb);k.y=.5f*(ya+yb);k.a=P[10];k.sp=int(P[11]);k.add=P[13]>0;k.soft=std::max(.02f,P[15]);::V col=read((float*)P+7);
  float hw=P[6]*.5f*focal/z,dx=xb-xa,dy=yb-ya,len=sqrtf(dx*dx+dy*dy);
  if(len>std::max(1.5f,hw*.7f)){k.hl=len*.5f+hw;k.c=dx/len;k.s=dy/len;if(!P[16])k.sp=0;}else{k.hl=hw*std::max(.05f,P[17]);k.c=cosf(P[12]);k.s=sinf(P[12]);}
  if(aperture>0){float coc=std::min(h*.05f,aperture*h*fabsf(1-focus/z));if(coc>.5f){float s0=std::max(hw,.6f);k.a*=std::max(.03f,(s0*s0)/((s0+coc)*(s0+coc))*1.8f);k.hl+=coc;hw+=coc;}}
  if(hw<.62f){k.a*=std::max(.15f,hw/.62f);hw=.62f;}k.hl=std::max(k.hl,hw*.6f);k.hw=hw;k.a=std::min(k.a,1.f)*sat((z-.12f)*2.2f)*expf(-thick(.5f*(a.y+b.y))*z*.55f);
  if(P[14]>0){float v[4];hd::volume(a,v);::V E=::V{v[0],v[1],v[2]}*env.gi+env.ambient+env.skylight*v[3];size_t c=0;int X=int(floorf(a.x))+S,Y=int(floorf(a.y))+16,Z=int(floorf(a.z))+S;
   if(unsigned(X)<unsigned(D)&&unsigned(Z)<unsigned(D)&&unsigned(Y)<unsigned(H)&&!hd::sunv.empty()){c=hd::at(X,Z,Y);if(hd::sunv[c])E=E+env.sunColor*.75f;}else E=E+env.sunColor*.5f;col=col*mix({1,1,1},E,std::min(1.f,P[14]));}
  memcpy(&k.col,&col,12);
  if(k.a<.002f)continue;k.tiny=hw<2.6f;float ex=fabsf(k.c)*k.hl+fabsf(k.s)*k.hw+1,ey=fabsf(k.s)*k.hl+fabsf(k.c)*k.hw+1;
  k.x0=std::max(0,int(k.x-ex));k.x1=std::min(w-1,int(k.x+ex));k.y0=std::max(0,int(k.y-ey));k.y1=std::min(h-1,int(k.y+ey));if(k.x0>k.x1||k.y0>k.y1)continue;q.push_back(k);
 }
 if(q.empty())return true;
 std::stable_sort(q.begin(),q.end(),[](const dg::Q&a,const dg::Q&b){return a.z0+a.z1>b.z0+b.z1;});
 // Bin far to near so every pixel blends in the same order as the CPU.
 const int T=dg::TILE,tx=(w+T-1)/T,ty=(h+T-1)/T;std::vector<int>count(tx*ty+1,0),start(tx*ty+1,0);int maxsp=0;
 for(auto&k:q){maxsp=std::max(maxsp,k.sp);for(int j=k.y0/T;j<=k.y1/T;j++)for(int i=k.x0/T;i<=k.x1/T;i++)count[j*tx+i]++;}
 for(int t=0;t<tx*ty;t++)start[t+1]=start[t]+count[t];std::vector<int>fill(start.begin(),start.end()-1),list(std::max(1,start[tx*ty]));
 for(int idx=0;idx<int(q.size());idx++){auto&k=q[idx];for(int j=k.y0/T;j<=k.y1/T;j++)for(int i=k.x0/T;i<=k.x1/T;i++)list[fill[j*tx+i]++]=idx;}
 size_t N=size_t(w)*h;qb.need(q.size());startb.need(start.size());listb.need(list.size());statb.need(size_t(maxsp+1)*5);atlasb.need(size_t(maxsp+1)*dg::CELL*dg::CELL*4);hdrb.need(N*3);depb.need(N);
 CK(cudaMemcpy(qb.p,q.data(),q.size()*sizeof(dg::Q),cudaMemcpyHostToDevice));CK(cudaMemcpy(startb.p,start.data(),start.size()*4,cudaMemcpyHostToDevice));
 CK(cudaMemcpy(listb.p,list.data(),list.size()*4,cudaMemcpyHostToDevice));CK(cudaMemcpy(statb.p,stats,size_t(maxsp+1)*20,cudaMemcpyHostToDevice));
 CK(cudaMemcpy(atlasb.p,atlas,size_t(maxsp+1)*dg::CELL*dg::CELL*4,cudaMemcpyHostToDevice));
 CK(cudaMemcpy(hdrb.p,out,N*12,cudaMemcpyHostToDevice));CK(cudaMemcpy(depb.p,depth,N*4,cudaMemcpyHostToDevice));
 dg::k_splat<<<dim3(tx,ty),dim3(T,T)>>>(qb.p,startb.p,listb.p,tx,atlasb.p,statb.p,w,h,hdrb.p,depb.p);
 CK(cudaGetLastError());CK(cudaMemcpy(out,hdrb.p,N*12,cudaMemcpyDeviceToHost));
 return true;
}
}

extern "C" void gpu_options(int bakeOn,int postOn){gpu::gpuBake=bakeOn;gpu::gpuPost=postOn;gpu::gpuSplat=postOn;}

extern "C" int gpu_ok(){return gpu::init()?1:0;}
extern "C" const char*gpu_name(){return gpu::name;}
// Same arguments as render_hdr plus the byte sizes of the skin and glow sheets.
extern "C" int render_hdr_gpu(const float*rows,int count,const uint8_t*skins,int skinBytes,const uint8_t*glow,int glowBytes,const float*cam,int w,int h,int spp,int first,float*out,float*depth,int batch){
 using namespace gpu;if(!init()||!syncGrid()||!syncTiles()||!syncLight())return 0;
 const uint8_t*dskins,*dglow;if(!syncFrame(skins,skinBytes,glow,glowBytes,dskins,dglow))return 0;
 // Upload the hierarchy in preorder. Device rays use the escape indices.
 std::vector<dg::Part>P;P.reserve(count);hd::Scene host;std::vector<dg::V>Fe;dg::V mn{1e5,1e5,1e5},mx{-1e5,-1e5,-1e5};
 auto rd=[](const float*p){return dg::V{p[0],p[1],p[2]};};
 auto grow=[](dg::V&a,dg::V&b,dg::V p,dg::V q){a={std::min(a.x,p.x),std::min(a.y,p.y),std::min(a.z,p.z)};b={std::max(b.x,q.x),std::max(b.y,q.y),std::max(b.z,q.z)};};

 for(int i=0;i<count;i++,rows+=hd::ROW){
  const float*p=rows;dg::Part b;b.pos=rd(p);b.h=rd(p+3);for(int j=0;j<3;j++)b.ax[j]=rd(p+6+3*j);
  b.u=p[15];b.v=p[16];b.w=p[17];b.l=p[18];b.d=p[19];b.layer=p[20];b.face=p[21];b.tex=p[22];b.mirror=p[23];b.voff=p[24];b.emit=p[25];
  b.tint=rd(p+27);b.skin=p[30];b.foot=p[31];b.rim=p[32];b.gloss=p[33];b.bevel=p[34];b.sheen=p[35];

  dg::V e{fabsf(b.ax[0].x)*b.h.x+fabsf(b.ax[1].x)*b.h.y+fabsf(b.ax[2].x)*b.h.z,fabsf(b.ax[0].y)*b.h.x+fabsf(b.ax[1].y)*b.h.y+fabsf(b.ax[2].y)*b.h.z,fabsf(b.ax[0].z)*b.h.x+fabsf(b.ax[1].z)*b.h.y+fabsf(b.ax[2].z)*b.h.z};
  e=e+dg::V{.001f,.001f,.001f};grow(mn,mx,b.pos-e,b.pos+e);
  if(b.foot)Fe.push_back(b.pos-b.ax[1]*b.h.y);
  P.push_back(b);
 }
 static_assert(sizeof(dg::Part)==sizeof(hd::Part));
 static_assert(sizeof(dg::Group)==sizeof(hd::Node7));
 host.parts.resize(P.size());
 if(!P.empty())memcpy(host.parts.data(),P.data(),P.size()*sizeof(dg::Part));
 hd::tree7(host);
 const auto& G=host.nodes;
 static Buf<int> order;
 order.need(std::max<size_t>(1,P.size()));
 if(P.size())CK(cudaMemcpy(order.p,host.order.data(),P.size()*sizeof(int),cudaMemcpyHostToDevice));
 parts.need(std::max<size_t>(1,P.size()));groups.need(std::max<size_t>(1,G.size()));feet.need(std::max<size_t>(1,Fe.size()));
 if(P.size())CK(cudaMemcpy(parts.p,P.data(),P.size()*sizeof(dg::Part),cudaMemcpyHostToDevice));
 if(G.size())CK(cudaMemcpy(groups.p,G.data(),G.size()*sizeof(dg::Group),cudaMemcpyHostToDevice));
 if(Fe.size())CK(cudaMemcpy(feet.p,Fe.data(),Fe.size()*sizeof(dg::V),cudaMemcpyHostToDevice));
 dg::Scene s{parts.p,int(P.size()),groups.p,int(G.size()),order.p,dskins,dglow,(mn+mx)*.5f,(mx-mn)*.5f,feet.p,int(Fe.size()),{}};
 if(!syncCast(s.cast)||failed)return 0;
 hd::Eye he=hd::aim(cam,h);dg::Eye e;memcpy(&e,&he,sizeof e);
 size_t N=size_t(w)*h;gpu::out.need(N*3);
 // Strict mode keeps all shutter samples on device. Only the center
 // sample supplies depth. Optional GPU mode preserves CPU failover.
 if(!batch)CK(cudaMemcpy(gpu::out.p,out,N*12,cudaMemcpyHostToDevice));
 else if(batch&1)CK(cudaMemset(gpu::out.p,0,N*12));
 if(depth)gpu::depth.need(N);
 if(failed)return 0;
 dim3 B(16,8),Gd((w+15)/16,(h+7)/8);
 dg::trace<<<Gd,B>>>(s,e,cam[8],cam[9],cam[10],cam[11],w,h,spp,first,gpu::out.p,depth?gpu::depth.p:nullptr);
 CK(cudaGetLastError());
 if(batch&8)return 1; // resolve_t4 consumes the batch on the same stream
 CK(cudaDeviceSynchronize());
 if(!batch||(batch&2))CK(cudaMemcpy(out,gpu::out.p,N*12,cudaMemcpyDeviceToHost));
 if(depth)CK(cudaMemcpy(depth,gpu::depth.p,N*4,cudaMemcpyDeviceToHost));
 return 1;
}

// Keep center depth and HDR shutter accumulation on device until lens resolve.
namespace dg {
struct Lens {
 int w,h,tw,th;
 float focus,aperture,R,ax;
 __device__ float coc(float z) const {
  return fminf(R,fabsf(1-focus/fmaxf(z,.05f))*aperture*h);
 }
};
__global__ void averageHDR(float *p,int n,int samples){
 int i=blockIdx.x*blockDim.x+threadIdx.x;
 if(i<n)p[i]=__fdiv_rn(p[i],float(samples));
}
__global__ void lensTiles(Lens l,const float*z,float* maxima){
 int i=blockIdx.x*blockDim.x+threadIdx.x;
 if(i>=l.tw*l.th)return;
 int x0=(i%l.tw)*8,y0=(i/l.tw)*8;
 float m=0;
 for(int y=y0;y<y0+8&&y<l.h;y++)
  for(int x=x0;x<x0+8&&x<l.w;x++)m=fmaxf(m,l.coc(z[y*l.w+x]));
 maxima[i]=m;
}
__global__ void lensReach(Lens l,const float* maxima,float* reach,int tr){
 int i=blockIdx.x*blockDim.x+threadIdx.x;
 if(i>=l.tw*l.th)return;
 int x=i%l.tw,y=i/l.tw;
 float m=0;
 for(int j=max(0,y-tr);j<=min(l.th-1,y+tr);j++)
  for(int k=max(0,x-tr);k<=min(l.tw-1,x+tr);k++)
   m=fmaxf(m,maxima[j*l.tw+k]);
 reach[i]=fminf(l.R,m+.5f);
}
__global__ void lensGather(Lens l,const float* src,const float* depth,const float* reach,float* dst){
 int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;
 if(x>=l.w||y>=l.h)return;
 int i=y*l.w+x;
 float z=depth[i],c0=l.coc(z),stop=reach[(y/8)*l.tw+x/8];
 V col{src[3*i],src[3*i+1],src[3*i+2]};
 float tot=1,step=fmaxf(.6f,l.R/14),rad=step;
 for(float a=ign(x,y)*6.2831853f;rad<stop;a+=2.39996323f){
  int u=clamp(int(x+cosf(a)*rad/l.ax+.5f),0,l.w-1);
  int v=clamp(int(y+sinf(a)*rad*l.ax+.5f),0,l.h-1);
  int j=v*l.w+u;
  float zz=depth[j],c=l.coc(zz);
  if(zz>z)c=fminf(c,c0*2);
  float m=ramp(rad-.5f,rad+.5f,c);
  V mean=col*(1/tot),sample{src[3*j],src[3*j+1],src[3*j+2]};
  col=col+mix(mean,sample,m);
  tot+=1;rad+=step*step/rad;
 }
 dst[3*i]=col.x/tot;dst[3*i+1]=col.y/tot;dst[3*i+2]=col.z/tot;
}
}
extern "C" int resolve_t4(float* rgb,float* z,int w,int h,int samples,float focus,float aperture,float limit,float aspect){
 using namespace gpu;
 size_t n=size_t(w)*h;
 if(failed||!rgb||!z||w<=0||h<=0||samples<1||n>INT_MAX/3||gpu::out.n<3*n||gpu::depth.n<n)return 0;
 float *result=gpu::out.p;
 if(samples>1){
  dg::averageHDR<<<(3*n+255)/256,256>>>(result,3*n,samples);
  CK(cudaGetLastError());
 }
 if(aperture!=0){
  dg::Lens l{w,h,(w+7)/8,(h+7)/8,focus,aperture,limit*h,aspect>0?aspect:1.f};
  int tiles=l.tw*l.th,blocks=(tiles+127)/128;
  int tr=int(l.R*std::max(l.ax,1/l.ax)/8)+2;
  static Buf<float> maxima,reach;
  maxima.need(tiles);reach.need(tiles);hdrb.need(3*n);
  if(failed)return 0;
  dg::lensTiles<<<blocks,128>>>(l,gpu::depth.p,maxima.p);
  CK(cudaGetLastError());
  dg::lensReach<<<blocks,128>>>(l,maxima.p,reach.p,tr);
  CK(cudaGetLastError());
  dg::lensGather<<<dim3((w+15)/16,(h+7)/8),dim3(16,8)>>>(l,result,gpu::depth.p,reach.p,hdrb.p);
  CK(cudaGetLastError());
  result=hdrb.p;
 }
 CK(cudaMemcpy(rgb,result,n*12,cudaMemcpyDeviceToHost));
 CK(cudaMemcpy(z,gpu::depth.p,n*4,cudaMemcpyDeviceToHost));
 return 1;
}
