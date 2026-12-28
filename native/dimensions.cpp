// Danger Animation 1.0 | HDR renderer for dimensions, particles and post effects.
// It includes native/world02.cpp, the 0.2 world.cpp, unchanged: this renderer reads its dense grid
// layout directly. The 0.2 and 0.3 films render through the faster world.cpp in the project root.
#include "world02.cpp"
#include <omp.h>
#include <numeric>
#if defined(__SSE2__) && !defined(__CUDACC__) && !defined(DANGER_SCALAR)
#include <emmintrin.h>
#define DANGER_PAIRS
#endif
namespace hd{
const float FAR=420.f,MARCH=170.f;
enum Kind:uint8_t{AIRY,CUBE,CUT,CROSS,WATERY,BOXES};

// ------------------------------------------------------------------ colour and noise
static float LIN[256],GAM[4097];
static const bool tables=[]{
 for(int i=0;i<256;i++){float c=i/255.f;LIN[i]=c<=.04045f?c/12.92f:powf((c+.055f)/1.055f,2.4f);}
 for(int i=0;i<=4096;i++){float c=i/4096.f;GAM[i]=c<=.0031308f?12.92f*c:1.055f*powf(c,1/2.4f)-.055f;}
 return true;
}();
inline V linear(const uint8_t*c){return {LIN[c[0]],LIN[c[1]],LIN[c[2]]};}
inline float luma(V c){return .2126f*c.x+.7152f*c.y+.0722f*c.z;}
inline float ramp(float a,float b,float x){x=sat((x-a)/(b-a));return x*x*(3-2*x);}
inline float cell(int x,int y,int z){
 uint32_t a=uint32_t(x)*374761393u+uint32_t(y)*668265263u+uint32_t(z)*2246822519u;
 a=(a^(a>>13))*1274126177u;return ((a^(a>>16))&0xffffffu)/16777215.f;
}
float vn(V p){
 int i=floorf(p.x),j=floorf(p.y),k=floorf(p.z);float u=ease(p.x-i),v=ease(p.y-j),w=ease(p.z-k);
 auto q=[&](int a,int b){return cell(i,j+a,k+b)*(1-u)+cell(i+1,j+a,k+b)*u;};
 return (q(0,0)*(1-v)+q(1,0)*v)*(1-w)+(q(0,1)*(1-v)+q(1,1)*v)*w;
}
float fbm(V p,int octaves){
 float s=0,a=.5f;for(;octaves--;a*=.5f){s+=a*vn(p);p=p*2.03f+V{17.1f,3.7f,9.2f};}return s;
}
inline void basis(V w,V&u,V&v){u=(fabsf(w.y)<.99f?V{0,1,0}:V{1,0,0}).cross(w).unit();v=w.cross(u);}
inline float ign(int x,int y){return fract(52.9829189f*fract(.06711056f*x+.00583715f*y));}

// ------------------------------------------------------------------ environment. Order must match hdr.py FIELDS.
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
static Env env;
extern "C" int env_size(){return sizeof(Env)/sizeof(float);}
extern "C" void set_env(const float*p,int n){memcpy((void*)&env,p,min<size_t>(sizeof env,n*sizeof(float)));tileTime=env.time;}

// ------------------------------------------------------------------ materials
struct Box{V a,b;};
struct Mat{
 bool light=false;float reflect=0,rough=0,wet=0,strength=0,lo=0,hi=.01f;
 V tint[3]={{1,1,1},{1,1,1},{1,1,1}},avg{.3f,.3f,.3f},glow{};
 Tile emap[3]={};int count=0;Box box[6];
};
static Mat mats[2048];static uint8_t kinds[2048];static bool lightproof[2048];
static uint8_t brick[D/8][D/8][H/8];
// Conservative presence flag. Deletion may cost extra work but cannot hide cells.
static bool hasVoxels=true;
// Upper envelope over all cells ahead for each horizontal quadrant.
// An ascending ray above the envelope cannot encounter geometry.
static int ceiling92[2][2][D/8][D/8];
static void buildCeiling(){
 int highest[D/8][D/8]{};
 for(int i=0;i<D/8;i++)for(int k=0;k<D/8;k++)
  for(int j=H/8-1;j>=0;j--)if(brick[i][k][j]){highest[i][k]=(j+1)*8;break;}
 for(int a=0;a<2;a++)for(int b=0;b<2;b++){
  auto &m=ceiling92[a][b];
  for(int u=0;u<D/8;u++)for(int v=0;v<D/8;v++){
   int i=a?u:D/8-1-u,k=b?v:D/8-1-v;
   m[i][k]=max(highest[i][k],max(u?m[i+(a?-1:1)][k]:0,v?m[i][k+(b?-1:1)]:0));
  }
 }
}
extern "C" void material(int b,const float*p){
 if(b<=0||b>=2048)return;Mat&m=mats[b];m=Mat();
 kinds[b]=uint8_t(p[0]);lightproof[b]=m.light=p[1]>0;m.reflect=p[2];m.rough=p[3];m.wet=p[4];m.strength=p[5];m.lo=p[6];m.hi=p[7];
 for(int i=0;i<3;i++)m.tint[i]={p[8+3*i],p[9+3*i],p[10+3*i]};
 m.avg={p[17],p[18],p[19]};m.glow={p[20],p[21],p[22]};m.count=clamp(int(p[23]),0,6);
 for(int i=0;i<m.count;i++)m.box[i]={{p[24+6*i]/16,p[25+6*i]/16,p[26+6*i]/16},{p[27+6*i]/16,p[28+6*i]/16,p[29+6*i]/16}};
}
extern "C" void emission(int b,int slot,int size,int frames,const uint8_t*pixels){if(b>0&&b<2048&&slot>=0&&slot<3)mats[b].emap[slot]={pixels,size,frames};}
extern "C" void rebrick(){
 #pragma omp parallel for
 for(int i=0;i<D/8;i++)for(int k=0;k<D/8;k++)for(int j=0;j<H/8;j++){
  bool any=false;for(int x=0;x<8&&!any;x++)for(int z=0;z<8&&!any;z++)for(int y=0;y<8;y++)if(field[i*8+x][k*8+z][j*8+y]){any=true;break;}
  brick[i][k][j]=any;
 }
 buildCeiling();hasVoxels=memchr(brick,1,sizeof brick)!=nullptr;
}
extern "C" void load_grid(const uint16_t*src){memcpy(field,src,sizeof field);rebrick();}
extern "C" void read_grid(uint16_t*dst){memcpy(dst,field,sizeof field);}
extern "C" void edit(int*e,int n){
 patch(e,n);for(int i=0;i<n;i++,e+=4)if(inside(e[0],e[1],e[2])&&e[3])hasVoxels=brick[(e[0]+S)>>3][(e[2]+S)>>3][(e[1]+16)>>3]=1;
 buildCeiling();
}

// ------------------------------------------------------------------ ray against voxels
struct Hit3{float t=FAR;V n{0,1,0};int x=0,y=0,z=0,b=0,slot=1;float u=0,v=0;V c{},e{};bool actor=false,leafy=false;float rim=0,gloss=0;V geom{};float sheen=0;};
inline void put_hit(Hit3&h,float t,V n,int x,int y,int z,int b,int sl,float u,float v){h.t=t;h.n=n;h.x=x;h.y=y;h.z=z;h.b=b;h.slot=sl;h.u=u;h.v=v;h.actor=false;h.leafy=false;h.rim=h.gloss=0;}
bool plant(int b,int x,int y,int z,V o,V d,float near,float far,Hit3&h){
 bool hit=false;const Tile&k=tiles[b][1];if(!k.pixels)return false;
 for(int s:{-1,1}){
  float den=d.x+s*d.z;if(fabsf(den)<1e-6f)continue;
  float t=(x+.5f-o.x+s*(z+.5f-o.z))/den;if(t<near-1e-4f||t>far+1e-4f||t>=h.t||t<1e-3f)continue;
  V p=o+d*t;float u=p.x-x,v=1-(p.y-y);if(u<0||u>=1||v<0||v>=1||sampleTile(k,u,v)[3]<100)continue;
  put_hit(h,t,{0,1,0},x,y,z,b,1,u,v);h.leafy=true;hit=true;
 }
 return hit;
}
bool shapes(int b,int x,int y,int z,V o,V d,Hit3&h,bool shadow){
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
// Two level grid walk. Empty 8x8x8 bricks are skipped in one step.
template<bool shadow> static bool walkRay(V o,V d,Hit3&h,bool dry){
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
   if(sy>0&&int(Y)>=ceiling92[sx<0][sz<0][X>>3][Z>>3])return false;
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

inline bool walk(V o,V d,Hit3&h,bool shadow,bool dry=false){
 return shadow?walkRay<true>(o,d,h,dry):walkRay<false>(o,d,h,dry);
}

// ------------------------------------------------------------------ actors, creatures, items
const int ROW=36;
struct Part{V pos,h,ax[3];int u,v,w,l,d,layer,face,tex,mirror,voff,skin,foot;float emit,rim,gloss;V tint;float bevel,sheen;};
struct Group{V c,h;int a,b;};
struct Node7{V c,h;int a,b,next;};
#ifdef DANGER_PAIRS
// Two child intervals per axis. The high lanes store negated exit times
// so a single vector maximum intersects the three axes.
struct Pair82{__m128 c[3],h[3];};
#endif
struct Scene{
#ifdef DANGER_PAIRS
 vector<Pair82> pairs;
#endif
 vector<Part>parts;vector<Group>groups;vector<Node7>nodes;vector<int>order;const uint8_t*skins=nullptr,*glow=nullptr;V c{},h{};vector<V>feet;};
#include "cast.hpp"
// Bounding tree over every actor, prop and furniture box. Ties resolve to the lowest row index,
// so the picture matches the earlier linear walk.
// Binned surface-area split. Precompute world bounds once per posed box.
struct Bounds8 {
 V lo{1e8f,1e8f,1e8f}, hi{-1e8f,-1e8f,-1e8f};
 int count=0;
 void add(V a,V b,int n=1){
  lo={min(lo.x,a.x),min(lo.y,a.y),min(lo.z,a.z)};
  hi={max(hi.x,b.x),max(hi.y,b.y),max(hi.z,b.z)};
  count+=n;
 }
 void merge(const Bounds8& o){if(o.count)add(o.lo,o.hi,o.count);}
 float cost()const{V v=hi-lo;return count*(v.x*v.y+v.x*v.z+v.y*v.z);}
};
static void grow8(Scene&s,const vector<Bounds8>& boxes,int a,int b,int depth){
 Bounds8 total,centers;
 for(int j=a;j<b;j++){
  int i=s.order[j];total.merge(boxes[i]);V c=s.parts[i].pos;centers.add(c,c);
 }
 int n=s.nodes.size();
 s.nodes.push_back({(total.lo+total.hi)*.5f,(total.hi-total.lo)*.5f,a,b,0});
 constexpr int bins=10;
 if(b-a>2 && depth<48){
  float best=total.cost();int axis=-1,cut=0;
  V span=centers.hi-centers.lo;
  auto bin=[&](int i,int k){
   return clamp(int((s.parts[i].pos.at(k)-centers.lo.at(k))*(bins/span.at(k))),0,bins-1);
  };
  for(int k=0;k<3;k++){
   if(span.at(k)<1e-6f)continue;
   Bounds8 bucket[bins],left,right;float suffix[bins];
   for(int j=a;j<b;j++){int i=s.order[j];bucket[bin(i,k)].merge(boxes[i]);}
   for(int j=bins-1;j>0;j--){right.merge(bucket[j]);suffix[j]=right.cost();}
   for(int j=0;j<bins-1;j++){
    left.merge(bucket[j]);float cost=left.cost()+suffix[j+1];
    if(left.count>0&&left.count<b-a&&cost<best){best=cost;axis=k;cut=j;}
   }
  }
  if(axis>=0){
   int mid=std::partition(s.order.begin()+a,s.order.begin()+b,[&](int i){return bin(i,axis)<=cut;})-s.order.begin();
   if(a<mid&&mid<b){
    s.nodes[n].b=a;
    grow8(s,boxes,a,mid,depth+1);grow8(s,boxes,mid,b,depth+1);
   }
  }
 }
 s.nodes[n].next=int(s.nodes.size());
}
static void tree7(Scene&s){
 s.order.resize(s.parts.size());std::iota(s.order.begin(),s.order.end(),0);
 s.nodes.clear();s.nodes.reserve(s.order.size()*2+1);
 vector<Bounds8> boxes(s.parts.size());
 for(int i:s.order){
  const auto&p=s.parts[i];
  auto extent=[&](int k){
   return fabsf(p.ax[0].at(k))*p.h.x+fabsf(p.ax[1].at(k))*p.h.y+fabsf(p.ax[2].at(k))*p.h.z+.0005f;
  };
  V e{extent(0),extent(1),extent(2)};boxes[i].add(p.pos-e,p.pos+e);
 }
 if(!boxes.empty())grow8(s,boxes,0,int(boxes.size()),0);
#ifdef DANGER_PAIRS
 s.pairs.resize(s.nodes.size());
 for(size_t i=0;i<s.nodes.size();i++)if(s.nodes[i].a==s.nodes[i].b){
  const auto& l=s.nodes[i+1];const auto& r=s.nodes[l.next];
  for(int k=0;k<3;k++){
   s.pairs[i].c[k]=_mm_setr_ps(l.c.at(k),r.c.at(k),l.c.at(k),r.c.at(k));
   s.pairs[i].h[k]=_mm_setr_ps(l.h.at(k),r.h.at(k),l.h.at(k),r.h.at(k));
  }
 }
#endif
}
bool actors(const Scene&s,V o,V d,Hit3&h,bool shadow,int root=0){
 float t;int a=-1;bool found=cast_hit(o,d,h,shadow);
 if((found&&shadow)||root>=int(s.nodes.size())||s.parts.empty()||!slab(s.c-o,d,s.h,h.t,t,a))return found;
 auto px=[](float x,int k){return min(k-1,max(0,int(x*k)));};
 int best=1<<30;
 auto inv=[](float x){return 1.f/(fabsf(x)<1e-12f?(x<0?-1e-12f:1e-12f):x);};
 const V iv{inv(d.x),inv(d.y),inv(d.z)},av{fabsf(iv.x),fabsf(iv.y),fabsf(iv.z)};
 // Entry distance of a node, or a negative number on a miss.
 auto enter=[&](const Node7&g){float x=(g.c.x-o.x)*iv.x,y=(g.c.y-o.y)*iv.y,z=(g.c.z-o.z)*iv.z,X=g.h.x*av.x,Y=g.h.y*av.y,Z=g.h.z*av.z;
  float lo=max(0.f,max(x-X,max(y-Y,z-Z))),hi=min(x+X,min(y+Y,z+Z));return lo<=hi*(1+2e-6f)&&lo<=h.t*(1+2e-6f)?lo:-1.f;};
 // Keep the lower bound so a closer hit can prune pending subtrees.
 struct Entry{int index;float nearT;};
 Entry stack[64];int top=0;
 float first=enter(s.nodes[root]);
 if(first>=0)stack[top++]={root,first};
 while(top){
  Entry item=stack[--top];
  if(item.nearT>h.t*(1+2e-6f))continue;
  const Node7&g=s.nodes[item.index];
  if(g.a==g.b){
   int l=item.index+1,rr=s.nodes[l].next;
#ifdef DANGER_PAIRS
   const auto& pair=s.pairs[item.index];
   auto interval=[&](int k){
    float i=iv.at(k);
    __m128 c=_mm_sub_ps(pair.c[k],_mm_set1_ps(o.at(k)));
    return _mm_sub_ps(_mm_mul_ps(c,_mm_setr_ps(i,i,-i,-i)),
                      _mm_mul_ps(pair.h[k],_mm_set1_ps(av.at(k))));
   };
   alignas(16) float v[4];
   _mm_store_ps(v,_mm_max_ps(interval(0),_mm_max_ps(interval(1),interval(2))));
   float x=max(0.f,v[0]),y=max(0.f,v[1]);
   if(x>min(-v[2],h.t)*(1+2e-6f))x=-1;
   if(y>min(-v[3],h.t)*(1+2e-6f))y=-1;
#else
   float x=enter(s.nodes[l]),y=enter(s.nodes[rr]);
#endif
   if(x>=0&&y>=0){
    if(x<=y){stack[top++]={rr,y};stack[top++]={l,x};}
    else{stack[top++]={l,x};stack[top++]={rr,y};}
   }else if(x>=0)stack[top++]={l,x};
   else if(y>=0)stack[top++]={rr,y};
   continue;
  }
  for(int q=g.a;q<g.b;q++){int i=s.order[q];
   const Part&b=s.parts[i];V c=b.pos-o;
   V p={c.dot(b.ax[0]),c.dot(b.ax[1]),c.dot(b.ax[2])},r={d.dot(b.ax[0]),d.dot(b.ax[1]),d.dot(b.ax[2])};
   a=-1;if(!slab(p,r,b.h,h.t*(1+1e-6f),t,a)||a<0||t<1e-4f||t>h.t||(t==h.t&&i>best))continue;
   V m=r*t-p;float x=.5f+m.x/(2*b.h.x),y=.5f-m.y/(2*b.h.y),z=.5f+m.z/(2*b.h.z);
   bool front=r.at(a)<0;V col,em{};
   if(b.tex<0){
    if(shadow)return true;
    // Untextured parts still get a 16 px grid of soft tone variation.
    int i0=floorf(m.x*16),j0=floorf(m.y*16),k0=floorf(m.z*16);if(a==0)i0=front;if(a==1)j0=front;if(a==2)k0=front;
    col=b.u==7?b.tint:b.tint*(.86f+.28f*cell(i0+i*31,j0,k0+a*17));em=col*b.emit;
   }else if(b.tex>=64){
    const Surface&k=maps[b.tex];const float*q=k.uv+4*(2*a+front);if(q[2]==q[0]||q[3]==q[1])continue;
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

// ------------------------------------------------------------------ light volume: coloured block light, sun bounce, sky exposure
static vector<float>vol,halfvol;static vector<uint8_t>openv,sunv,skyv;
inline size_t at(int X,int Z,int Y){return (size_t(X)*D+Z)*H+Y;}
const int HD=D/2,HH=H/2;
extern "C" void bake(int sweeps,int warm){
 const size_t N=size_t(D)*D*H;const int off[6]={1,-1,H,-H,D*H,-D*H};
 if(vol.size()!=N*4){vol.assign(N*4,0);warm=0;}
 if(!warm)fill(vol.begin(),vol.end(),0.f);
 bool sunny=luma(env.sunColor)>.001f;
 // Exact cold solution for a world with no terrain. Actor and prop
 // intersections, point lights and all camera samples still run normally.
 // No solid neighbours or emitters => zero RGB on every sweep. The sky
 // channel is forced to one in the interior; boundary cells stay zero.
 if(!hasVoxels&&!warm&&sweeps>0){
  openv.assign(N,1);sunv.assign(N,sunny);skyv.assign(N,1);
  #pragma omp parallel for
  for(int x=1;x<D-1;x++)for(int z=1;z<D-1;z++)for(int y=1;y<H-1;y++)
   vol[at(x,z,y)*4+3]=1.f;
  halfvol.assign(size_t(HD)*HD*HH*4,0.f);
  if(sunny)for(size_t i=3;i<halfvol.size();i+=4)halfvol[i]=1.f;
  return;
 }
 openv.resize(N);sunv.resize(N);skyv.resize(N);vector<float>src(N*3);
 #pragma omp parallel for schedule(dynamic,4)
 for(int X=0;X<D;X++)for(int Z=0;Z<D;Z++){
  bool sky=true;
  for(int Y=H-1;Y>=0;Y--){size_t q=at(X,Z,Y);bool o=!lightproof[field[X][Z][Y]];openv[q]=o;if(!o)sky=false;skyv[q]=sky;}
 }
 #pragma omp parallel for schedule(dynamic,4)
 for(int X=0;X<D;X++)for(int Z=0;Z<D;Z++)for(int Y=0;Y<H;Y++){
  size_t q=at(X,Z,Y);if(!openv[q]){sunv[q]=0;continue;}
  Hit3 h;h.t=170;V p{X-S+.5f,Y-16+.5f,Z-S+.5f};sunv[q]=sunny&&!walk(p,env.sunDir,h,true)?1:0;
 }
 const V dir[6]={{0,1,0},{0,-1,0},{0,0,1},{0,0,-1},{1,0,0},{-1,0,0}};
 #pragma omp parallel for
 for(int X=0;X<D;X++)for(int Z=0;Z<D;Z++)for(int Y=0;Y<H;Y++){
  size_t q=at(X,Z,Y);V s{};
  if(openv[q]){
   s=mats[field[X][Z][Y]].glow;
   for(int k=0;k<6;k++){
    int a=X+int(dir[k].x),b=Z+int(dir[k].z),c=Y+int(dir[k].y);if(unsigned(a)>=unsigned(D)||unsigned(b)>=unsigned(D)||unsigned(c)>=unsigned(H))continue;
    int m=field[a][b][c];if(!lightproof[m])continue;s=s+mats[m].glow;
    float nd=-dir[k].dot(env.sunDir);if(sunv[q]&&nd>0)s=s+mats[m].avg*env.sunColor*(nd*env.bounce);
   }
  }
  src[q*3]=s.x;src[q*3+1]=s.y;src[q*3+2]=s.z;
 }
 float reach=max(1.f,env.reach),k=1-1/(6*reach*reach),omega=1.55f,wall=.45f;
 for(int it=0;it<sweeps;it++)for(int colour=0;colour<2;colour++){
  #pragma omp parallel for
  for(int X=1;X<D-1;X++)for(int Z=1;Z<D-1;Z++)for(int Y=1+((X+Z+colour)&1);Y<H-1;Y+=2){
   size_t q=at(X,Z,Y);if(!openv[q])continue;float*v=&vol[q*4],s[4]={0,0,0,0};int shut=0;
   for(int j=0;j<6;j++){size_t n=q+off[j];if(openv[n]){const float*m=&vol[n*4];s[0]+=m[0];s[1]+=m[1];s[2]+=m[2];s[3]+=m[3];}else shut++;}
   float add=wall*shut;for(int c=0;c<3;c++)v[c]+=omega*(src[q*3+c]+k*(s[c]+add*v[c])/6-v[c]);
   v[3]=skyv[q]?1.f:max(0.f,v[3]+omega*(.965f*(s[3]+.55f*shut*v[3])/6-v[3]));
  }
 }
 halfvol.assign(size_t(HD)*HD*HH*4,0);
 #pragma omp parallel for
 for(int i=0;i<HD;i++)for(int k2=0;k2<HD;k2++)for(int j=0;j<HH;j++){
  float s[4]={0,0,0,0};int c=0;
  for(int n=0;n<8;n++){size_t q=at(i*2+(n&1),k2*2+(n>>1&1),j*2+(n>>2));if(!openv[q])continue;c++;for(int m=0;m<3;m++)s[m]+=max(0.f,vol[q*4+m]);s[3]+=sunv[q];}
  if(c)for(int m=0;m<4;m++)halfvol[((size_t(i)*HD+k2)*HH+j)*4+m]=s[m]/c;
 }
}
void volume(V p,float*o){
 float x=p.x+S-.5f,y=p.y+15.5f,z=p.z+S-.5f;int i=clamp(int(floorf(x)),0,D-2),j=clamp(int(floorf(y)),0,H-2),k=clamp(int(floorf(z)),0,D-2);
 x=sat(x-i);y=sat(y-j);z=sat(z-k);float W=0;o[0]=o[1]=o[2]=o[3]=0;if(vol.empty())return;
 for(int c=0;c<8;c++){
  float w=(c&1?x:1-x)*(c&2?y:1-y)*(c&4?z:1-z);if(w<1e-4f)continue;
  size_t q=at(i+(c&1),k+(c>>2),j+(c>>1&1));if(!openv[q])continue;W+=w;for(int n=0;n<4;n++)o[n]+=w*vol[q*4+n];
 }
 if(W>0)for(int n=0;n<4;n++)o[n]/=W;
}
inline void haze(V p,float*o){
 float x=(p.x+S)*.5f-.5f,y=(p.y+16)*.5f-.5f,z=(p.z+S)*.5f-.5f;o[0]=o[1]=o[2]=0;o[3]=1;
 if(x<0||y<0||z<0||x>=HD-1||y>=HH-1||z>=HD-1||halfvol.empty())return;
 int i=x,j=y,k=z;x-=i;y-=j;z-=k;const float*b=&halfvol[((size_t(i)*HD+k)*HH+j)*4];
 const int dx=HD*HH*4,dz=HH*4;o[3]=0;
 for(int n=0;n<4;n++){
  float a=(b[n]*(1-y)+b[4+n]*y)*(1-z)+(b[dz+n]*(1-y)+b[dz+4+n]*y)*z,c=(b[dx+n]*(1-y)+b[dx+4+n]*y)*(1-z)+(b[dx+dz+n]*(1-y)+b[dx+dz+4+n]*y)*z;
  o[n]=a*(1-x)+c*x;
 }
}

// ------------------------------------------------------------------ skies
float starfield(V d){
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
V nebula(V d){
 float w=fbm(d*2.1f+V{3,1,7},3),n=fbm(d*3.1f+V{w*1.9f,w,-w*1.5f},5),m=fbm(d*1.6f+V{9,4,2},3);
 float a=ramp(.36f,.7f,n)*ramp(.28f,.6f,m);
 return mix(env.nebA,env.nebB,ramp(.36f,.58f,w))*(a*1.7f+.10f*ramp(.25f,.7f,m));
}
V northern(V d,float jit){
 V s{};if(d.y<.03f)return s;const int n=18;
 for(int i=0;i<n;i++){
  float k=(i+jit)/n,h=1+k*1.05f;V p=d*(h/(d.y+.10f));
  float x=p.x*.80f+.95f*sinf(p.z*.36f+env.time*.10f)+.32f*sinf(p.z*.95f-env.time*.16f),r=vn({x+env.time*.03f,p.z*.11f,env.time*.05f}),q=vn({x*.62f+9,p.z*.15f+4,env.time*.04f+7});
  r=1-fabsf(2*r-1);q=1-fabsf(2*q-1);r=powf(r,20)+.55f*powf(q,26);float st=.35f+.65f*vn({p.x*5.5f+env.time*.3f,p.z*2.4f,5});
  s=s+mix(env.auA,env.auB,ramp(.1f,.9f,k))*(r*st*expf(-k*1.9f)*ramp(0,.10f,k));
 }
 return s*(env.aurora*5.5f/n*ramp(.03f,.3f,d.y));
}
void giant(V d,V&c){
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
// Shadow, photon ring, lensed halo and a tilted accretion disc.
bool singularity(V d,V&bent,V&add){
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
float caustic(float x,float z,float t){
 float ix=x,iz=z,c=1;const float I=.0052f;
 for(int n=0;n<4;n++){float s=t*(1-3.5f/(n+1));float a=x+cosf(s-ix)+sinf(s+iz),b=z+sinf(s-iz)+cosf(s+ix);ix=a;iz=b;float p=x/(sinf(ix+s)/I),q=z/(cosf(iz+s)/I);c+=1/sqrtf(p*p+q*q+1e-9f);}
 c=1.17f-powf(c/4,1.4f);return min(2.5f,powf(fabsf(c),8.f));
}
V sky3(V o,V d,float jit){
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

// ------------------------------------------------------------------ fog, volumetric glow and sun shafts
inline float thick(float y){return env.density*expf(-max(0.f,y-env.base)/max(.5f,env.falloff));}
inline float mistAt(V p){
 if(env.mistDensity<=0)return 0;
 float h=max(.25f,env.mistHeight>0?env.mistHeight:4.5f);
 float band=expf(-max(0.f,p.y-env.base)/h);
 if(band<.01f)return 0;
 float drift=vn({p.x*.18f+env.time*.32f,p.y*.22f,p.z*.18f-env.time*.21f});
 return env.mistDensity*band*(.45f+.95f*drift);
}
V fogged(V o,V d,float t,V c,float jit,bool open,int steps){
 float L=min(t,MARCH),T=1,prev=0,cs=d.dot(env.sunDir),mu=sat(.5f+.5f*cs);
 float gAn=clamp(env.volAniso,0.f,.88f);
 float hg=gAn>1e-4f?((1-gAn*gAn)/powf(max(.08f,1+gAn*gAn-2*gAn*cs),1.5f)*.32f):(.18f+1.6f*powf(mu,7));
 V s{},in=env.fog+env.sunColor*(env.fogSun*powf(mu,5))+env.flashColor*(env.flash*.12f);
 bool lit=env.glow>0||env.shafts>0||env.rainStreak>0;
 // With no emission or scattering source variation, integrate optical
 // depth at the same sample positions, then apply transmittance once.
 if(!lit && env.mistDensity<=0 && steps==14){
  float tau=0;
  #pragma omp simd reduction(+:tau)
  for(int i=0;i<14;i++){
   float u=(i+1.f)/14.f,v=float(i)/14.f;
   float prev=L*v*(.3f+.7f*v),ds=L*u*(.3f+.7f*u)-prev;
   tau+=thick(o.y+d.y*(prev+ds*jit))*ds;
  }
  if(open)tau+=min(d.y>.003f?thick(o.y+d.y*MARCH)*env.falloff/d.y:env.density*300,30.f);
  float tr=expf(-tau);
  return c*tr+in*(1-tr);
 }
 for(int i=0;i<steps;i++){
  float u=(i+1.f)/steps,q=L*u*(.3f+.7f*u),ds=q-prev,m=prev+ds*jit;prev=q;V p=o+d*m;
  float den=thick(p.y)+mistAt(p);
  float a=1-expf(-den*ds);V add{};
  if(lit){
   float g[4];haze(p,g);
   if(env.glow>0)add=add+V{g[0],g[1],g[2]}*(env.glow*ds);
   if(env.shafts>0)add=add+env.sunColor*(env.shafts*g[3]*hg*ds*expf(-max(0.f,p.y-env.base)/(env.falloff*3)));
   if(env.rainStreak>0&&m>1.2f&&m<28.f){
    float rx=floorf(p.x*5.5f),rz=floorf(p.z*5.5f),ry=floorf((p.y+env.time*24.f)*1.15f);
    float drop=cell(int(rx),int(ry),int(rz)+41);
    if(drop>.965f){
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
inline bool dark(int x,int y,int z){return inside(x,y,z)&&lightproof[field[x+S][z+S][y+16]];}
float corner(const Hit3&h,V p){
 V n=h.n;float u=fract(n.x?p.z:p.x),v=fract(n.y?p.z:p.y);int x=h.x+int(n.x),y=h.y+int(n.y),z=h.z+int(n.z),su=u>.5f?1:-1,sv=v>.5f?1:-1;
 int ux=n.x?0:su,uz=n.x?su:0,vy=n.y?0:sv,vz=n.y?sv:0;float U=sat((fabsf(u-.5f)-.03f)*2.1f),W=sat((fabsf(v-.5f)-.03f)*2.1f);
 bool a=dark(x+ux,y,z+uz),e=dark(x,y+vy,z+vz),f=dark(x+ux,y+vy,z+uz+vz);
 return max(.2f,1-.42f*(U*U*a+W*W*e)-.24f*U*W*(f&&!a&&!e));
}
void surface3(Hit3&h,V p){
 if(h.actor)return;const Mat&m=mats[h.b];const Tile&k=tiles[h.b][h.slot];
 if(!k.pixels){Hit g{};g.n=h.n;g.x=h.x;g.y=h.y;g.z=h.z;g.b=h.b;float ao=1;V c=terrain(g,p,ao);uint8_t q[3]={uint8_t(clamp(c.x,0.f,255.f)),uint8_t(clamp(c.y,0.f,255.f)),uint8_t(clamp(c.z,0.f,255.f))};h.c=linear(q);h.e=h.c*m.strength;return;}
 const uint8_t*c=sampleTile(k,h.u,h.v);h.c=linear(c)*m.tint[h.slot];
 if(h.b==GRASS&&h.slot==1&&tiles[GRASS][3].pixels){const uint8_t*q=sampleTile(tiles[GRASS][3],h.u,h.v);h.c=mix(h.c,linear(q)*m.tint[0],q[3]/255.f);}
 if(m.strength>0){
  const Tile&g=m.emap[h.slot];
  if(g.pixels){const uint8_t*q=sampleTile(g,h.u,h.v);h.e=linear(q)*m.tint[h.slot]*(q[3]/255.f*m.strength);}
  else h.e=h.c*(m.strength*ramp(m.lo,m.hi,max(LIN[c[0]],max(LIN[c[1]],LIN[c[2]]))));
 }
}
V ripple(V p,float k){
 float t=env.time,a=p.x*1.7f+t*1.1f,b=p.z*2.1f-t*.9f,x=sinf(a+.7f*sinf(b*.6f))+.5f*sinf(a*2.3f-b*1.1f+t),z=cosf(b+.8f*sinf(a*.5f))+.5f*sinf(b*2.7f+a*.9f-t*1.3f);
 return V{x*k,1,z*k}.unit();
}
struct Rnd{float a,b;};
V radiance(const Scene&s,V o,V d,int depth,Rnd r,float*dist,bool dry=false,int root=0){
 Hit3 h;bool a=actors(s,o,d,h,false,root),g=walk(o,d,h,false,dry);if(dist)*dist=h.t;
 int steps=depth?max(4,int(env.steps)/3):int(env.steps);
 if(!a&&!g)return fogged(o,d,FAR,sky3(o,d,r.a),r.a,true,steps);
 V p=o+d*h.t;
 if(!h.actor&&kinds[h.b]==WATERY){
  bool top=h.n.y>.5f;V n=top?ripple(p,.028f*env.sea):h.n;float cs=max(0.f,-d.dot(n)),F=.025f+.95f*powf(1-cs,5);
  V rd=d-n*(2*d.dot(n));if(top&&rd.y<.015f)rd.y=.015f;V refl=depth<1?radiance(s,p+h.n*.004f,rd.unit(),depth+1,r,nullptr):sky3(p,rd.unit(),r.a);
  float tl=0;V body=env.seaTint*.2f;V td=(d-V{n.x,0,n.z}*.3f).unit();if(depth<2)body=radiance(s,p-h.n*.004f,td,depth+1,r,&tl,true);
  float q[4];volume(p+h.n*.5f,q);V E=V{q[0],q[1],q[2]}*env.gi+env.ambient+env.skylight*q[3];
  size_t cellAt=at(clamp(int(floorf(p.x+h.n.x*.5f))+S,0,D-1),clamp(int(floorf(p.z+h.n.z*.5f))+S,0,D-1),clamp(int(floorf(p.y+h.n.y*.5f))+16,0,H-1));if(sunv.size()>cellAt&&sunv[cellAt])E=E+env.sunColor*.35f;
  float k=1-expf(-tl*env.seaClarity);V ab{expf(-tl*env.seaClarity*1.5f),expf(-tl*env.seaClarity*.55f),expf(-tl*env.seaClarity*.38f)};
  V out=mix(body*ab+env.seaTint*E*k,refl,F);
  if(!top){const Tile&k2=tiles[h.b][1];float f=.5f;if(k2.pixels){const uint8_t*c=sampleTile(k2,h.u,fract(h.v-env.time*1.9f));f=LIN[c[1]];}float st=cell(int(floorf((h.n.x?p.z:p.x)*16)),int(floorf(p.y*3+env.time*9)),3);out=out+V{.8f,.93f,1}*E*((f*.35f+.28f*st*st));}
  else{float sp=cell(int(floorf(p.x*16)),int(floorf(p.z*16)),int(env.time*2));if(sp>.9965f)out=out+E*.6f;}
  return fogged(o,d,h.t,out,r.a,false,steps);
 }
 surface3(h,p);float ao=h.actor?1:h.leafy?.95f:corner(h,p),q[4];V from=p+h.n*.5f;
 if(env.gi==0 && env.skylight.x==0 && env.skylight.y==0 && env.skylight.z==0 && env.flash==0)
  q[0]=q[1]=q[2]=q[3]=0;
 else volume(from,q);
 if(!h.actor&&h.n.y>.5f&&h.t<60)for(V f:s.feet){V w=f-p;float k=sat(1-(w.x*w.x+w.z*w.z)*5)*sat(1-fabsf(w.y)*1.6f);ao*=1-.55f*k*k;}
 V E=V{max(0.f,q[0]),max(0.f,q[1]),max(0.f,q[2])}*env.gi+env.ambient*(.8f+.2f*h.n.y)+env.skylight*(q[3]*(.74f+.26f*h.n.y));E=E*ao;
 V highlight{};V start=p+(h.actor?h.geom:h.n)*.002f;float nd=h.leafy?.65f:h.n.dot(env.sunDir);
 if(nd>0&&luma(env.sunColor)>.001f){
  V u,v;basis(env.sunDir,u,v);V sd=(env.sunDir+u*((r.a-.5f)*env.sunSize)+v*((r.b-.5f)*env.sunSize)).unit();Hit3 k;k.t=170;
  if(!actors(s,start,sd,k,true)&&!walk(start,sd,k,true)){float w=1;if(env.caustics>0)w=.55f+env.caustics*caustic((p.x+p.y*.4f)*.55f,(p.z+p.y*.3f)*.55f,env.time*.8f);E=E+env.sunColor*(nd*w);}
 }
 for(int j=0;j<numLights;j++){
  float*l=lamps+j*7;V dir=read(l)-p;float d2=dir.dot(dir),R=l[6];if(d2>=R*R)continue;float dd=sqrtf(d2);dir=dir*(1/max(dd,1e-4f));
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
Eye aim(const float*c,int h){
 Eye e;e.o=read((float*)c);e.f=(read((float*)c+3)-e.o).unit();V r=e.f.cross({0,1,0}).unit(),u=r.cross(e.f);float k=c[7]*.0174532925f,cs=cosf(k),sn=sinf(k);
 e.r=r*cs+u*sn;e.u=u*cs-r*sn;e.lens=2*tanf(c[6]*.00872664626f)/h;return e;
}
// cam: eye, target, vertical fov, roll, lens radius, focus distance, sample offset u, v
extern "C" void render_hdr(const float*rows,int count,const uint8_t*skins,const uint8_t*glow,const float*cam,int w,int h,int spp,int first,float*out,float*depth){
 Scene s;s.skins=skins;s.glow=glow;V mn{1e5,1e5,1e5},mx{-1e5,-1e5,-1e5};int last=-1;
 auto grow=[](V&a,V&b,V p,V q){a={min(a.x,p.x),min(a.y,p.y),min(a.z,p.z)};b={max(b.x,q.x),max(b.y,q.y),max(b.z,q.z)};};V ga,gb;
 auto shut=[&]{if(!s.groups.empty()){Group&g=s.groups.back();g.b=s.parts.size();g.c=(ga+gb)*.5f;g.h=(gb-ga)*.5f;}};
 for(int i=0;i<count;i++,rows+=ROW){
  float*p=(float*)rows;Part b;b.pos=read(p);b.h=read(p+3);for(int j=0;j<3;j++)b.ax[j]=read(p+6+3*j);
  b.u=p[15];b.v=p[16];b.w=p[17];b.l=p[18];b.d=p[19];b.layer=p[20];b.face=p[21];b.tex=p[22];b.mirror=p[23];b.voff=p[24];b.emit=p[25];
  int grp=p[26];b.tint=read(p+27);b.skin=p[30];b.foot=p[31];b.rim=p[32];b.gloss=p[33];b.bevel=p[34];b.sheen=p[35];
  if(grp!=last){shut();s.groups.push_back({{},{},int(s.parts.size()),0});ga={1e5,1e5,1e5};gb={-1e5,-1e5,-1e5};last=grp;}
  V e{fabsf(b.ax[0].x)*b.h.x+fabsf(b.ax[1].x)*b.h.y+fabsf(b.ax[2].x)*b.h.z,fabsf(b.ax[0].y)*b.h.x+fabsf(b.ax[1].y)*b.h.y+fabsf(b.ax[2].y)*b.h.z,fabsf(b.ax[0].z)*b.h.x+fabsf(b.ax[1].z)*b.h.y+fabsf(b.ax[2].z)*b.h.z};
  e=e+V{.001f,.001f,.001f};grow(ga,gb,b.pos-e,b.pos+e);grow(mn,mx,b.pos-e,b.pos+e);
  if(b.foot)s.feet.push_back(b.pos-b.ax[1]*b.h.y);
  s.parts.push_back(b);
 }
 shut();s.c=(mn+mx)*.5f;s.h=(mx-mn)*.5f;tree7(s);Eye e=aim(cam,h);float lens=cam[8],focus=cam[9];
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  V sum{};float n0=ign(x,y),n1=ign(x+37,y+91);
  for(int k=0;k<spp;k++){
   int j=first+k;float ox=fract(.5f+j*.7548776662f+cam[10]),oy=fract(.5f+j*.5698402910f+cam[11]);Rnd r{fract(n0+j*.61803399f),fract(n1+j*.75487767f)};
   V d=e.f+e.r*((x+ox-w*.5f)*e.lens)+e.u*((h*.5f-y-oy)*e.lens),o=e.o;
   if(lens>0){float a=6.2831853f*r.a,q=sqrtf(r.b)*lens;V off=e.r*(cosf(a)*q)+e.u*(sinf(a)*q);o=o+off;d=d*focus-off;}
   d=d.unit();float t;V c=radiance(s,o,d,0,r,&t);float m=max(c.x,max(c.y,c.z));if(m>40)c=c*(40/m);if(!(m>=0))c={};
   sum=sum+c;if(!k&&depth)depth[y*w+x]=t*d.dot(e.f);
  }
  float*q=out+3*(y*w+x);q[0]+=sum.x/spp;q[1]+=sum.y/spp;q[2]+=sum.z/spp;
 }
}
// Blood receives read-only primary colour/depth and writes one byte per pixel.
using SampleBudget = uint64_t (*)(const float*,size_t,const float*,size_t,uint64_t,uint8_t*,size_t);
// Conservative primary-ray BVH entry points per 8x8 tile. A box intersecting
// the near plane occupies every tile. Secondary rays always start at the root.
using TilePass = uint64_t (*)(const float*,size_t,const uint32_t*,size_t,uint64_t,uint32_t*,size_t);
struct PrimaryTiles {
 int cols;
 vector<uint32_t> roots;
 PrimaryTiles(TilePass pass,const Scene& s,const Eye& e,int w,int h,float lens):cols((w+7)/8){
  if(!pass||lens>0||s.nodes.empty()||e.lens<=0)return;
  vector<float> boxes;
  vector<uint32_t> jump;
  boxes.reserve(s.nodes.size()*4);jump.reserve(s.nodes.size());
  for(size_t i=0;i<s.nodes.size();++i){
   const Node7& g=s.nodes[i];
   jump.push_back(g.a==g.b?s.nodes[i+1].next:0);
   float l=w,r=0,t=h,b=0;
   for(int k=0;k<8;k++){
    V p=g.c-e.o+V{k&1?g.h.x:-g.h.x,k&2?g.h.y:-g.h.y,k&4?g.h.z:-g.h.z};
    float z=p.dot(e.f);
    if(z<.001f){l=t=0;r=w;b=h;break;}
    float x=.5f*w+p.dot(e.r)/(z*e.lens),y=.5f*h-p.dot(e.u)/(z*e.lens);
    l=min(l,x);r=max(r,x);t=min(t,y);b=max(b,y);
   }
   boxes.insert(boxes.end(),{l-1,t-1,-r-1,-b-1});
  }
  roots.resize(size_t(cols)*((h+7)/8));
  if(pass(boxes.data(),boxes.size(),jump.data(),jump.size(),cols,roots.data(),roots.size())!=roots.size())roots.clear();
 }
 int at(int x,int y)const{return roots.empty()?0:roots[(y/8)*cols+x/8];}
};
extern "C" void render_hdr_budget(const float*rows,int count,const uint8_t*skins,const uint8_t*glow,const float*cam,int w,int h,int spp,int first,float*out,float*depth,float thresh,SampleBudget budget,TilePass pass){
 if(spp<=1){render_hdr(rows,count,skins,glow,cam,w,h,1,first,out,depth);return;}
 Scene s;s.skins=skins;s.glow=glow;V mn{1e5,1e5,1e5},mx{-1e5,-1e5,-1e5};int last=-1;
 auto grow=[](V&a,V&b,V p,V q){a={min(a.x,p.x),min(a.y,p.y),min(a.z,p.z)};b={max(b.x,q.x),max(b.y,q.y),max(b.z,q.z)};};V ga,gb;
 auto shut=[&]{if(!s.groups.empty()){Group&g=s.groups.back();g.b=s.parts.size();g.c=(ga+gb)*.5f;g.h=(gb-ga)*.5f;}};
 for(int i=0;i<count;i++,rows+=ROW){
  float*p=(float*)rows;Part b;b.pos=read(p);b.h=read(p+3);for(int j=0;j<3;j++)b.ax[j]=read(p+6+3*j);
  b.u=p[15];b.v=p[16];b.w=p[17];b.l=p[18];b.d=p[19];b.layer=p[20];b.face=p[21];b.tex=p[22];b.mirror=p[23];b.voff=p[24];b.emit=p[25];
  int grp=p[26];b.tint=read(p+27);b.skin=p[30];b.foot=p[31];b.rim=p[32];b.gloss=p[33];b.bevel=p[34];b.sheen=p[35];
  if(grp!=last){shut();s.groups.push_back({{},{},int(s.parts.size()),0});ga={1e5,1e5,1e5};gb={-1e5,-1e5,-1e5};last=grp;}
  V e{fabsf(b.ax[0].x)*b.h.x+fabsf(b.ax[1].x)*b.h.y+fabsf(b.ax[2].x)*b.h.z,fabsf(b.ax[0].y)*b.h.x+fabsf(b.ax[1].y)*b.h.y+fabsf(b.ax[2].y)*b.h.z,fabsf(b.ax[0].z)*b.h.x+fabsf(b.ax[1].z)*b.h.y+fabsf(b.ax[2].z)*b.h.z};
  e=e+V{.001f,.001f,.001f};grow(ga,gb,b.pos-e,b.pos+e);grow(mn,mx,b.pos-e,b.pos+e);
  if(b.foot)s.feet.push_back(b.pos-b.ax[1]*b.h.y);
  s.parts.push_back(b);
 }
 shut();s.c=(mn+mx)*.5f;s.h=(mx-mn)*.5f;tree7(s);Eye e=aim(cam,h);float lens=cam[8],focus=cam[9];
 PrimaryTiles primary(pass,s,e,w,h,lens);
 vector<float>base(size_t(w)*h*3),zb(size_t(w)*h);
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  float n0=ign(x,y),n1=ign(x+37,y+91);int j=first;
  float ox=fract(.5f+j*.7548776662f+cam[10]),oy=fract(.5f+j*.5698402910f+cam[11]);Rnd r{fract(n0+j*.61803399f),fract(n1+j*.75487767f)};
  V d=e.f+e.r*((x+ox-w*.5f)*e.lens)+e.u*((h*.5f-y-oy)*e.lens),o=e.o;
  if(lens>0){float a=6.2831853f*r.a,q=sqrtf(r.b)*lens;V off=e.r*(cosf(a)*q)+e.u*(sinf(a)*q);o=o+off;d=d*focus-off;}
  d=d.unit();float t;V c=radiance(s,o,d,0,r,&t,false,primary.at(x,y));float m=max(c.x,max(c.y,c.z));if(m>40)c=c*(40/m);if(!(m>=0))c={};
  size_t idx=size_t(y)*w+x;base[idx*3]=c.x;base[idx*3+1]=c.y;base[idx*3+2]=c.z;zb[idx]=t*d.dot(e.f);if(depth)depth[idx]=zb[idx];
 }
 vector<uint8_t> mask;
 if(budget){
  mask.resize(zb.size());
  if(budget(base.data(),base.size(),zb.data(),zb.size(),w,mask.data(),mask.size())!=mask.size())
   mask.clear(); // fall back to the legacy edge test if the callback rejects the frame
 }
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  size_t idx=size_t(y)*w+x;V c0{base[idx*3],base[idx*3+1],base[idx*3+2]};float z0=zb[idx],diff=0;
  if(mask.empty()){
  for(int dy=-1;dy<=1;dy+=2){int yy=clamp(y+dy,0,h-1);size_t i2=size_t(yy)*w+x;diff=max(diff,fabsf(luma(c0)-luma({base[i2*3],base[i2*3+1],base[i2*3+2]}))+fabsf(z0-zb[i2])*.15f);}
  for(int dx=-1;dx<=1;dx+=2){int xx=clamp(x+dx,0,w-1);size_t i2=size_t(y)*w+xx;diff=max(diff,fabsf(luma(c0)-luma({base[i2*3],base[i2*3+1],base[i2*3+2]}))+fabsf(z0-zb[i2])*.15f);}
  }
  const int target = mask.empty() ? (diff>thresh?spp:1)
                    : mask[idx]==2?spp:mask[idx]==1?(spp+1)/2:1;
  V sum=c0;int cnt=1;
  if(target>1){
   float n0=ign(x,y),n1=ign(x+37,y+91);
   for(int k=1;k<target;k++){
    int j=first+k;float ox=fract(.5f+j*.7548776662f+cam[10]),oy=fract(.5f+j*.5698402910f+cam[11]);Rnd r{fract(n0+j*.61803399f),fract(n1+j*.75487767f)};
    V d=e.f+e.r*((x+ox-w*.5f)*e.lens)+e.u*((h*.5f-y-oy)*e.lens),o=e.o;
    if(lens>0){float a=6.2831853f*r.a,q=sqrtf(r.b)*lens;V off=e.r*(cosf(a)*q)+e.u*(sinf(a)*q);o=o+off;d=d*focus-off;}
    d=d.unit();float t;V c=radiance(s,o,d,0,r,&t,false,primary.at(x,y));float m=max(c.x,max(c.y,c.z));if(m>40)c=c*(40/m);if(!(m>=0))c={};
    sum=sum+c;cnt++;
   }
  }
  float*q=out+3*idx;q[0]+=sum.x/cnt;q[1]+=sum.y/cnt;q[2]+=sum.z/cnt;
 }
}

// ------------------------------------------------------------------ particles. Rows are world space sprites or line segments.
const int PROW=18,CELL=32;
extern "C" void render_hdr_adaptive(const float*rows,int count,const uint8_t*skins,const uint8_t*glow,const float*cam,int w,int h,int spp,int first,float*out,float*depth,float thresh){
 render_hdr_budget(rows,count,skins,glow,cam,w,h,spp,first,out,depth,thresh,nullptr,nullptr);
}
extern "C" void splat(const float*P,int n,const uint8_t*atlas,const float*stats,const float*cam,int w,int h,float*out,const float*depth,float focus,float aperture){
 Eye e=aim(cam,h);float focal=1/e.lens;
 struct Q{float z0,z1,x,y,hl,hw,c,s,a,soft,edge;V col;int sp;bool add,tiny;int y0,y1,x0,x1;};vector<Q>q;q.reserve(n);
 for(int i=0;i<n;i++,P+=PROW){
  if(P[10]<=.002f||P[6]<=0)continue;V a=read((float*)P),b=read((float*)P+3),ra=a-e.o,rb=b-e.o;float za=ra.dot(e.f),zb=rb.dot(e.f);
  if(za<.12f&&zb<.12f)continue;if(za<.12f){float k=(.12f-za)/(zb-za);ra=mix(ra,rb,k);za=.12f;}if(zb<.12f){float k=(.12f-zb)/(za-zb);rb=mix(rb,ra,k);zb=.12f;}
  float xa=w*.5f+focal*ra.dot(e.r)/za,ya=h*.5f-focal*ra.dot(e.u)/za,xb=w*.5f+focal*rb.dot(e.r)/zb,yb=h*.5f-focal*rb.dot(e.u)/zb,z=.5f*(za+zb);
  Q k;k.z0=za;k.z1=zb;k.x=.5f*(xa+xb);k.y=.5f*(ya+yb);k.a=P[10];k.sp=int(P[11]);k.add=P[13]>0;k.soft=max(.02f,P[15]);k.col=read((float*)P+7);
  float hw=P[6]*.5f*focal/z,dx=xb-xa,dy=yb-ya,len=sqrtf(dx*dx+dy*dy);
  if(len>max(1.5f,hw*.7f)){k.hl=len*.5f+hw;k.c=dx/len;k.s=dy/len;if(!P[16])k.sp=0;}else{k.hl=hw*max(.05f,P[17]);k.c=cosf(P[12]);k.s=sinf(P[12]);}
  if(aperture>0){float coc=min(h*.05f,aperture*h*fabsf(1-focus/z));if(coc>.5f){float s0=max(hw,.6f);k.a*=max(.03f,(s0*s0)/((s0+coc)*(s0+coc))*1.8f);k.hl+=coc;hw+=coc;}}
  if(hw<.62f){k.a*=max(.15f,hw/.62f);hw=.62f;}k.hl=max(k.hl,hw*.6f);k.hw=hw;k.a=min(k.a,1.f)*sat((z-.12f)*2.2f)*expf(-thick(.5f*(a.y+b.y))*z*.55f);
  if(P[14]>0){float v[4];volume(a,v);V E=V{v[0],v[1],v[2]}*env.gi+env.ambient+env.skylight*v[3];size_t c=0;int X=int(floorf(a.x))+S,Y=int(floorf(a.y))+16,Z=int(floorf(a.z))+S;
   if(unsigned(X)<unsigned(D)&&unsigned(Z)<unsigned(D)&&unsigned(Y)<unsigned(H)&&!sunv.empty()){c=at(X,Z,Y);if(sunv[c])E=E+env.sunColor*.75f;}else E=E+env.sunColor*.5f;k.col=k.col*mix({1,1,1},E,min(1.f,P[14]));}
  if(k.a<.002f)continue;k.tiny=hw<2.6f;float ex=fabsf(k.c)*k.hl+fabsf(k.s)*k.hw+1,ey=fabsf(k.s)*k.hl+fabsf(k.c)*k.hw+1;
  k.x0=max(0,int(k.x-ex));k.x1=min(w-1,int(k.x+ex));k.y0=max(0,int(k.y-ey));k.y1=min(h-1,int(k.y+ey));if(k.x0>k.x1||k.y0>k.y1)continue;q.push_back(k);
 }
 sort(q.begin(),q.end(),[](const Q&a,const Q&b){return a.z0+a.z1>b.z0+b.z1;});
 #pragma omp parallel
 {
  int id=omp_get_thread_num(),T=omp_get_num_threads();
  for(const Q&k:q){
   const float*st=stats+5*k.sp;const uint8_t*img=atlas+size_t(k.sp)*CELL*CELL*4;bool smooth=st[4]>0;
   for(int y=k.y0;y<=k.y1;y++){
    if((y>>3)%T!=id){y|=7;continue;}
    for(int x=k.x0;x<=k.x1;x++){
     float dx=x+.5f-k.x,dy=y+.5f-k.y,u=dx*k.c+dy*k.s,v=-dx*k.s+dy*k.c;if(fabsf(u)>k.hl+.5f||fabsf(v)>k.hw+.5f)continue;
     float z=k.z0+(k.z1-k.z0)*sat(.5f+.5f*u/k.hl),dp=depth[y*w+x];if(z>dp)continue;
     float al=k.a*sat((dp-z)/k.soft)*sat(k.hl+.5f-fabsf(u))*sat(k.hw+.5f-fabsf(v));V col=k.col;
     float su=(u/k.hl*.5f+.5f)*CELL,sv=(v/k.hw*.5f+.5f)*CELL;
     if(k.tiny&&!smooth){al*=min(1.f,st[3]*1.5f);col=col*V{st[0],st[1],st[2]};}
     else if(!smooth){const uint8_t*c=img+4*(clamp(int(sv),0,CELL-1)*CELL+clamp(int(su),0,CELL-1));al*=c[3]/255.f;col=col*linear(c);}
     else{
      su-=.5f;sv-=.5f;int i=floorf(su),j=floorf(sv);float fu=su-i,fv=sv-j,c[4]={0,0,0,0};
      for(int m=0;m<4;m++){int a=i+(m&1),b=j+(m>>1);if(unsigned(a)>=unsigned(CELL)||unsigned(b)>=unsigned(CELL))continue;float W=(m&1?fu:1-fu)*(m>>1?fv:1-fv);const uint8_t*t=img+4*(b*CELL+a);c[0]+=W*LIN[t[0]];c[1]+=W*LIN[t[1]];c[2]+=W*LIN[t[2]];c[3]+=W*t[3];}
      al*=c[3]/255.f;col=col*V{c[0],c[1],c[2]};
     }
     if(al<=.001f)continue;float*o=out+3*(y*w+x);float keep=k.add?1:1-al;o[0]=o[0]*keep+col.x*al;o[1]=o[1]*keep+col.y*al;o[2]=o[2]*keep+col.z*al;
    }
   }
  }
 }
}

// ------------------------------------------------------------------ lens and post
// Single pass gather after Dennis Gustafsson. Highlights open into discs.
extern "C" void bokeh_v6(float*img,const float*depth,int w,int h,float focus,float aperture,float limit,float aspect){
 vector<float>src(img,img+size_t(w)*h*3);float R=limit*h;float ax=aspect>0?aspect:1.f;
 auto coc=[&](float z){return min(R,fabsf(1-focus/max(z,.05f))*aperture*h);};
 const int TS=8;int tw=(w+TS-1)/TS,th=(h+TS-1)/TS,tr=int(R*max(ax,1/ax)/TS)+2;vector<float>tm(tw*th,0.f),tn(tw*th,0.f),reachMap(tw*th,0.f);
 #pragma omp parallel for
 for(int j=0;j<th;j++)for(int i=0;i<tw;i++){float m=0;for(int y=j*TS;y<min(h,(j+1)*TS);y++)for(int x=i*TS;x<min(w,(i+1)*TS);x++)m=max(m,coc(depth[y*w+x]));tm[j*tw+i]=m;}
 #pragma omp parallel for
 for(int j=0;j<th;j++)for(int i=0;i<tw;i++){float m=0;for(int q=max(0,i-tr);q<=min(tw-1,i+tr);q++)m=max(m,tm[j*tw+q]);tn[j*tw+i]=m;}
 #pragma omp parallel for
 for(int j=0;j<th;j++)for(int i=0;i<tw;i++){float m=0;for(int q=max(0,j-tr);q<=min(th-1,j+tr);q++)m=max(m,tn[q*tw+i]);reachMap[j*tw+i]=m+.5f;}
 // Keep the exact spiral footprint for the current lens across frames.
 // Cache only addresses, never depth, visibility, color or the focus decision.
 struct LensCache { int w=0,h=0;float radius=0,aspect=0;vector<int> address; };
 static thread_local LensCache cache;
 const float stride=max(.6f,R/14);
 int taps=0;
 for(float rad=stride;rad<R && taps<256;rad+=stride*stride/rad)++taps;
 const size_t entries=size_t(taps)*w*h;
 bool use=taps>0&&taps<256&&entries<=12*1024*1024;
 if(use&&(cache.w!=w||cache.h!=h||cache.radius!=R||cache.aspect!=ax)){
  cache.address.assign(entries,-1);
  cache.w=w;cache.h=h;cache.radius=R;cache.aspect=ax;
 }
 int* indices=use?cache.address.data():nullptr;
 #pragma omp parallel for schedule(dynamic,8)
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  float z=depth[y*w+x],c0=coc(z),stop=min(R,reachMap[(y/TS)*tw+x/TS]);const float*p=&src[3*(size_t(y)*w+x)];V col{p[0],p[1],p[2]};float tot=1,step=max(.6f,R/14),rad=step;
  int k=0;
  for(float a=ign(x,y)*6.2831853f;rad<stop;a+=2.39996323f,++k){
   int* slot=indices&&k<taps?indices+(size_t(y)*w+x)*taps+k:nullptr;
   int ix=slot?*slot:-1;
   if(ix<0){
    int i=clamp(int(x+cosf(a)*rad/ax+.5f),0,w-1),j=clamp(int(y+sinf(a)*rad*ax+.5f),0,h-1);
    ix=j*w+i;
    if(slot)*slot=ix;
   }
   const float*q=&src[3*size_t(ix)];float zz=depth[ix],c=coc(zz);if(zz>z)c=min(c,c0*2);
   float m=ramp(rad-.5f,rad+.5f,c);V v{q[0],q[1],q[2]};col=col+mix(col*(1/tot),v,m);tot+=1;rad+=step*step/rad*1.0f;
  }
  float*o=img+3*(size_t(y)*w+x);o[0]=col.x/tot;o[1]=col.y/tot;o[2]=col.z/tot;
 }
}
extern "C" void bokeh(float*img,const float*depth,int w,int h,float focus,float aperture,float limit){bokeh_v6(img,depth,w,h,focus,aperture,limit,1.f);}
struct Post{float exposure,bloom,knee,vignette,aberration,grain,saturation,contrast;V lift,gamma,gain;float flash;V flashColor;float fade,swirl,glitch,shimmer,waveX,waveY,waveR,waveW,waveS,streak,bars,time,zoom;float halation,vibrance,bokehAspect,radialBlur;V splitShadow,splitHigh;};
extern "C" int post_size(){return sizeof(Post)/sizeof(float);}
struct Pic{int w=0,h=0;vector<float>p;};
Pic shrink(const Pic&a,bool first,float knee){
 Pic b;b.w=max(1,a.w/2);b.h=max(1,a.h/2);b.p.resize(size_t(b.w)*b.h*3);const float W[4]={.125f,.375f,.375f,.125f};
 #pragma omp parallel for if(b.w*b.h>=8192)
 for(int y=0;y<b.h;y++)for(int x=0;x<b.w;x++){
  V s{};float t=0;
  for(int j=0;j<4;j++)for(int i=0;i<4;i++){
   int X=clamp(2*x-1+i,0,a.w-1),Y=clamp(2*y-1+j,0,a.h-1);const float*q=&a.p[3*(size_t(Y)*a.w+X)];V c{q[0],q[1],q[2]};float k=W[i]*W[j];
   if(first){float l=max(c.x,max(c.y,c.z));c=c*(max(0.f,l-knee)/max(l,1e-4f));k/=1+.25f*luma(c);}s=s+c*k;t+=k;
  }
  float*o=&b.p[3*(size_t(y)*b.w+x)];s=s*(1/t);o[0]=s.x;o[1]=s.y;o[2]=s.z;
 }
 return b;
}
inline V tap(const Pic&a,float x,float y){
 x=clamp(x-.5f,0.f,a.w-1.001f);y=clamp(y-.5f,0.f,a.h-1.001f);int i=x,j=y;x-=i;y-=j;int i1=min(i+1,a.w-1),j1=min(j+1,a.h-1);
 const float*p=&a.p[3*(size_t(j)*a.w+i)],*q=&a.p[3*(size_t(j)*a.w+i1)],*r=&a.p[3*(size_t(j1)*a.w+i)],*s=&a.p[3*(size_t(j1)*a.w+i1)];
 float A=(1-x)*(1-y),B=x*(1-y),C=(1-x)*y,E=x*y;return {p[0]*A+q[0]*B+r[0]*C+s[0]*E,p[1]*A+q[1]*B+r[1]*C+s[1]*E,p[2]*A+q[2]*B+r[2]*C+s[2]*E};
}
V filmic(V c){
 V a{.59719f*c.x+.35458f*c.y+.04823f*c.z,.07600f*c.x+.90834f*c.y+.01566f*c.z,.02840f*c.x+.13383f*c.y+.83777f*c.z};
 auto f=[](float v){return (v*(v+.0245786f)-.000090537f)/(v*(.983729f*v+.4329510f)+.238081f);};a={f(a.x),f(a.y),f(a.z)};
 return {1.60475f*a.x-.53108f*a.y-.07367f*a.z,-.10208f*a.x+1.10813f*a.y-.00605f*a.z,-.00327f*a.x-.07276f*a.y+1.07602f*a.z};
}
extern "C" void finish(const float*hdr,const float*depth,int w,int h,const float*params,uint8_t*out){
 Post g;memcpy((void*)&g,params,sizeof g);Pic full;full.w=w;full.h=h;full.p.assign(hdr,hdr+size_t(w)*h*3);
 if(g.bloom>0){
  vector<Pic>m;m.push_back(shrink(full,true,g.knee));while(m.size()<7&&min(m.back().w,m.back().h)>8)m.push_back(shrink(m.back(),false,0));
  if(g.streak>0&&m.size()>2){
   Pic&a=m[1];Pic b=a;
   #pragma omp parallel for if(a.w*a.h>=8192)
   for(int y=0;y<a.h;y++){V c{};float k=1-6.f/a.w;for(int x=0;x<a.w;x++){float*q=&a.p[3*(size_t(y)*a.w+x)],*r=&b.p[3*(size_t(y)*a.w+x)];c=c*k+V{q[0],q[1],q[2]}*(1-k);r[0]=c.x;r[1]=c.y;r[2]=c.z;}c={};for(int x=a.w-1;x>=0;x--){float*q=&a.p[3*(size_t(y)*a.w+x)],*r=&b.p[3*(size_t(y)*a.w+x)];c=c*k+V{q[0],q[1],q[2]}*(1-k);r[0]+=c.x;r[1]+=c.y;r[2]+=c.z;}}
   #pragma omp parallel for
   for(size_t i=0;i<a.p.size()/3;i++){a.p[i*3]+=g.streak*b.p[i*3]*.45f;a.p[i*3+1]+=g.streak*b.p[i*3+1]*.7f;a.p[i*3+2]+=g.streak*b.p[i*3+2]*1.3f;}
  }
  for(int i=int(m.size())-2;i>=0;i--){
   Pic&a=m[i];const Pic&b=m[i+1];
   #pragma omp parallel for if(a.w*a.h>=8192)
   for(int y=0;y<a.h;y++)for(int x=0;x<a.w;x++){
    float X=(x+.5f)*b.w/a.w,Y=(y+.5f)*b.h/a.h;V s=tap(b,X,Y)*.4f+(tap(b,X-.8f,Y)+tap(b,X+.8f,Y)+tap(b,X,Y-.8f)+tap(b,X,Y+.8f))*.15f;
    float*o=&a.p[3*(size_t(y)*a.w+x)];o[0]=o[0]*.45f+s.x*.75f;o[1]=o[1]*.45f+s.y*.75f;o[2]=o[2]*.45f+s.z*.75f;
   }
  }
  #pragma omp parallel for
  for(int y=0;y<h;y++)for(int x=0;x<w;x++){
   V b=tap(m[0],(x+.5f)*m[0].w/w,(y+.5f)*m[0].h/h);
   float*o=&full.p[3*(size_t(y)*w+x)];
   o[0]+=b.x*g.bloom;o[1]+=b.y*g.bloom;o[2]+=b.z*g.bloom;
   if(g.halation>0&&m.size()>2){
    V h2=tap(m[2],(x+.5f)*m[2].w/w,(y+.5f)*m[2].h/h);
    float hl=max(0.f,luma(h2)-.05f)*g.halation;
    o[0]+=hl*1.35f;o[1]+=hl*.32f;o[2]+=hl*.06f;
   }
  }
 }
 float asp=float(w)/h;int band=g.bars>0?max(0,int((h-w/g.bars)*.5f)):0,tick=int(g.time*24);
 #pragma omp parallel for
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  uint8_t*o=out+3*(size_t(y)*w+x);if(y<band||y>=h-band){o[0]=o[1]=o[2]=0;continue;}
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
  if(fabsf(g.vibrance)>1e-4f){float mx=max(c.x,max(c.y,c.z)),mn=min(c.x,min(c.y,c.z)),sc=mx-mn;float vb=1+g.vibrance*(1-sc);c=mix({l,l,l},c,max(0.f,vb));}
  c=mix({l,l,l},c,g.saturation);
  if(luma(g.splitShadow)+luma(g.splitHigh)>1e-4f||fabsf(g.splitShadow.x)+fabsf(g.splitShadow.y)+fabsf(g.splitShadow.z)+fabsf(g.splitHigh.x)+fabsf(g.splitHigh.y)+fabsf(g.splitHigh.z)>1e-4f){
   float sw=(1-l)*(1-l),hw=l*l;
   c={sat(c.x+g.splitShadow.x*sw+g.splitHigh.x*hw),sat(c.y+g.splitShadow.y*sw+g.splitHigh.y*hw),sat(c.z+g.splitShadow.z*sw+g.splitHigh.z*hw)};
  }
  auto con=[&](float q){q=sat(q);return q+(q*q*(3-2*q)-q)*g.contrast;};c={con(c.x),con(c.y),con(c.z)};
  float n=cell(x,y,tick*13+5)+cell(x,y,tick*17+11)-1,am=g.grain*(1.1f-l)+.5f/255;for(int k=0;k<3;k++)o[k]=uint8_t(clamp((c.at(k)+n*am)*255+.5f,0.f,255.f));
 }
}
extern "C" void probe(float x,float y,float z,float*o){volume({x,y,z},o);}
extern "C" float raycast_solid(float ox,float oy,float oz,float dx,float dy,float dz,float maxd){
 float len=sqrtf(dx*dx+dy*dy+dz*dz);if(len<1e-6f||maxd<=0)return maxd;
 dx/=len;dy/=len;dz/=len;
 int ix=int(floorf(ox)),iy=int(floorf(oy)),iz=int(floorf(oz));
 int sx=dx>0?1:-1,sy=dy>0?1:-1,sz=dz>0?1:-1;
 float tx=fabsf(dx)>1e-6f?((ix+(dx>0?1:0)-ox)/dx):1e9f;
 float ty=fabsf(dy)>1e-6f?((iy+(dy>0?1:0)-oy)/dy):1e9f;
 float tz=fabsf(dz)>1e-6f?((iz+(dz>0?1:0)-oz)/dz):1e9f;
 float dtx=fabsf(dx)>1e-6f?fabsf(1.f/dx):1e9f;
 float dty=fabsf(dy)>1e-6f?fabsf(1.f/dy):1e9f;
 float dtz=fabsf(dz)>1e-6f?fabsf(1.f/dz):1e9f;
 float t=0;
 for(int step=0;step<256&&t<maxd;step++){
  if(inside(ix,iy,iz)){int b=field[ix+S][iz+S][iy+16];if(b&&(kinds[b]==CUBE||kinds[b]==BOXES))return t;}
  if(tx<ty&&tx<tz){t=tx;tx+=dtx;ix+=sx;}
  else if(ty<tz){t=ty;ty+=dty;iy+=sy;}
  else{t=tz;tz+=dtz;iz+=sz;}
 }
 return maxd;
}
}

namespace hd {
// Reconstruct a visible character matte from central-sample camera-space depth.
// Works with CPU and CUDA depth buffers and keeps foreground geometry opaque.
// Limb tag and surface normal per pixel for v7 ink contours. Smaller overshoot wins where boxes overlap.
extern "C" void part_normals(const float* parts,const int* tags,int count,const float* cam,int w,int h,const float* depth,int* id,float* nrm) {
    Eye e=aim(cam,h);
    #pragma omp parallel for schedule(static)
    for(int y=0;y<h;y++) for(int x=0;x<w;x++) {
        int i=y*w+x;float z=depth[i],best=1e9f;id[i]=0;
        V p=e.o+(e.f+e.r*((x+.5f-w*.5f)*e.lens)+e.u*((h*.5f-y-.5f)*e.lens))*z;
        float eps=min(.022f,z*e.lens*.84f+.001f);
        for(int k=0;k<count;k++){
            float *b=(float*)parts+k*ROW;V delta=p-read(b);float gap=-1e9f;int ax=0;float sg=1;
            for(int j=0;j<3;j++){float q=delta.dot(read(b+6+3*j)),d=fabsf(q)-b[3+j];if(d>gap){gap=d;ax=j;sg=q<0?-1.f:1.f;}}
            if(gap>eps)continue;
            float score=fabsf(gap);if(score<best){best=score;id[i]=tags[k];V n=read(b+6+3*ax)*sg;nrm[3*i]=n.x;nrm[3*i+1]=n.y;nrm[3*i+2]=n.z;}
        }
    }
}
extern "C" void subject_matte(const float* parts,int count,const float* cam,
                             int w,int h,const float* depth,unsigned char* mask) {
    Eye e=aim(cam,h);
    #pragma omp parallel for schedule(static)
    for(int y=0;y<h;y++) for(int x=0;x<w;x++) {
        int i=y*w+x;
        float z=depth[i];
        V p=e.o+(e.f+e.r*((x+.5f-w*.5f)*e.lens)+e.u*((h*.5f-y-.5f)*e.lens))*z;
        float eps=min(.022f,z*e.lens*.84f+.001f);
        for(int k=0;k<count;k++){
            float *b=(float*)parts+k*ROW;
            V delta=p-read(b);
            if(fabsf(delta.dot(read(b+6)))>b[3]+eps)continue;
            if(fabsf(delta.dot(read(b+9)))>b[4]+eps)continue;
            if(fabsf(delta.dot(read(b+12)))<=b[5]+eps){mask[i]=255;break;}
        }
    }
}
}
