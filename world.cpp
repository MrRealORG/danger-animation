// Danger Animation 0.3. Sparse brick-grid voxel tracer. No game runtime.
//
// What changed since 0.2
//  * 4x4x4 bricks with 64-bit occupancy masks and a Chebyshev distance field let
//    rays jump over empty air instead of stepping through every cell.
//  * Actors, props and creatures live in a bounding volume hierarchy.
//  * Scenes with a "shader" block use the modern path: HDR output, emissive and
//    reflective blocks, procedural skies, wet ground, height fog and light halos.
//    Scenes without one follow the 0.2 shading path.
#include <cmath>
#include <cstdint>
#include <algorithm>
#include <vector>
#include <cstring>
using namespace std;
struct V{
 float x,y,z;
 float dot(V q)const{return x*q.x+y*q.y+z*q.z;}
 V operator*(float f)const{return {x*f,y*f,z*f};}
 V operator*(V q)const{return {x*q.x,y*q.y,z*q.z};}
 V operator+(V q)const{return {x+q.x,y+q.y,z+q.z};}
 V operator-(V q)const{return {x-q.x,y-q.y,z-q.z};}
 V cross(V q)const{return {y*q.z-z*q.y,z*q.x-x*q.z,x*q.y-y*q.x};}
 V unit()const{return *this*(1/sqrtf(max(dot(*this),1e-15f)));}
 float at(int i)const{return i==0?x:i==1?y:z;}
};
static inline V read(const float *p){return {p[0],p[1],p[2]};}
static inline float sat(float f){return min(1.f,max(0.f,f));}
static inline V mix(V a,V b,float k){return a*(1-k)+b*k;}
static inline float p5(float x){float y=x*x;return y*y*x;}
static inline float smoothstep(float a,float b,float x){float t=sat((x-a)/(b-a));return t*t*(3-2*t);}
static uint32_t seed=0;
static inline uint32_t hash3(int x,int y,int z){
 uint32_t a=uint32_t(x)*374761393u+uint32_t(y)*668265263u+uint32_t(z)*198491317u+seed;
 a=(a^(a>>13))*1274126177u;return a^(a>>16);
}
static inline float noise(int x,int y,int z){return (hash3(x,y,z)&65535)/65535.f;}
const int S=112,H=72,D=2*S;
enum {AIR,GRASS,DIRT,ROCK,LOG,LEAF,WATER,SAND,TRAIL,SNOW,BIRCH,BUSH,DAISY,POPPY,GOLD,PLANK,GLASS,BRICK,LAMP};
static uint16_t field[D][D][H];

// ---- sparse acceleration grid -------------------------------------------
const int NX=D/4,NY=H/4,NB=NX*NX*NY;
struct Sparse{uint64_t bits[NB];uint8_t dist[NB];};
static Sparse seen,shade;              // everything visible / everything that casts a shadow
static vector<int> touched;static bool allDirty=true;
static inline int brick(int gx,int gy,int gz){return ((gx>>2)*NX+(gz>>2))*NY+(gy>>2);}
static inline bool blocks(int b){return b&&b!=WATER&&(b<BUSH||b>GOLD);}
static void refresh(int i){
 int bx=i/NY/NX,bz=i/NY%NX,by=i%NY;uint64_t a=0,s=0;
 for(int x=0;x<4;x++)for(int z=0;z<4;z++){
  const uint16_t *col=&field[bx*4+x][bz*4+z][by*4];
  for(int y=0;y<4;y++)if(col[y]){uint64_t bit=1ull<<(x*16+z*4+y);a|=bit;if(blocks(col[y]))s|=bit;}
 }
 seen.bits[i]=a;shade.bits[i]=s;
}
static void distances(Sparse &g){
 // Three separable passes give the exact Chebyshev distance to an occupied brick.
 const int cap=60;static uint8_t tmp[NB];
 for(int i=0;i<NB;i++)g.dist[i]=g.bits[i]?0:cap;
 auto pass=[&](int stride,int n,int lines,auto start){
  for(int l=0;l<lines;l++){
   uint8_t *p=g.dist+start(l);int v=cap;
   for(int k=0;k<n;k++){v=min(v+1,int(p[k*stride]));tmp[k]=v;}
   v=cap;
   for(int k=n-1;k>=0;k--){v=min(v+1,int(p[k*stride]));p[k*stride]=min(v,int(tmp[k]));}
  }
 };
 // Chebyshev = max over axes, so each later pass combines max(axis offset, best).
 pass(1,NY,NX*NX,[](int l){return l*NY;});
 auto cheb=[&](int stride,int n,int lines,auto start){
  uint8_t src[NX],dst[NX];
  for(int l=0;l<lines;l++){
   uint8_t *p=g.dist+start(l);
   for(int k=0;k<n;k++)src[k]=p[k*stride];
   for(int k=0;k<n;k++){
    int best=src[k];
    for(int r=1;r<best;r++){
     if(k-r>=0)best=min(best,max(r,int(src[k-r])));
     if(k+r<n)best=min(best,max(r,int(src[k+r])));
    }
    dst[k]=best;
   }
   for(int k=0;k<n;k++)p[k*stride]=dst[k];
  }
 };
 cheb(NY,NX,NX*NY,[](int l){return l/NY*NX*NY+l%NY;});
 cheb(NY*NX,NX,NX*NY,[](int l){return l;});
}
static void commit(){
 if(!allDirty&&touched.empty())return;
 if(allDirty){
  #pragma omp parallel for
  for(int i=0;i<NB;i++)refresh(i);
 }else{
  sort(touched.begin(),touched.end());touched.erase(unique(touched.begin(),touched.end()),touched.end());
  for(int i:touched)refresh(i);
 }
 distances(seen);distances(shade);allDirty=false;touched.clear();
}

struct Tile{const uint8_t *pixels;int size,frames;};
static Tile tiles[2048][4]{};
static float glow[2048]{},gloss[2048]{};
static const uint8_t *known[2048][3]{};static bool clear[2048][3]{};
static bool solidTile[2048]{};          // every texel is opaque, so shadow rays can skip the lookup
static float tileTime=0;
extern "C" void put_tile(int b,int slot,int size,int frames,const uint8_t *pixels){
 if(b>=0&&b<2048&&slot>=0&&slot<4)tiles[b][slot]={pixels,size,frames};
}
extern "C" void material(int b,float emit,float reflect){if(b>=0&&b<2048){glow[b]=emit;gloss[b]=reflect;}}
static inline const uint8_t *sampleTile(const Tile& t,float u,float v){
 int i=clamp(int(u*t.size),0,t.size-1),j=clamp(int(v*t.size),0,t.size-1);
 int n=t.frames==1?0:int(tileTime*10)%t.frames;
 return t.pixels+4*((n*t.size+j)*t.size+i);
}
static inline V texRGB(const uint8_t *c){return {float(c[0]),float(c[1]),float(c[2])};}
static inline int slot(V n){return n.y>0?0:n.y<0?2:1;}
static inline V uv(V p,V n){
 float x=p.x-floorf(p.x),y=p.y-floorf(p.y),z=p.z-floorf(p.z);
 return n.y?V{x,z,0}:n.z?V{n.z>0?x:1-x,1-y,0}:V{n.x>0?1-z:z,1-y,0};
}
static int heights[D][D];
static inline bool inside(int x,int y,int z){return unsigned(x+S)<D&&unsigned(z+S)<D&&unsigned(y+16)<H;}
static inline int get(int x,int y,int z){return inside(x,y,z)?field[x+S][z+S][y+16]:0;}
static inline void put(int x,int y,int z,int b){
 if(!inside(x,y,z))return;
 field[x+S][z+S][y+16]=b;
 if(!allDirty)touched.push_back(brick(x+S,y+16,z+S));
}
static inline bool opaque(int b){return b&&b!=WATER&&(b<BUSH||b>GOLD);}
extern "C" int solid_at(int x,int y,int z){return opaque(get(x,y,z));}
// Occupancy lookup that stays inside the small bit grid instead of the 7 MB field.
static inline bool full(int x,int y,int z){
 x+=S;y+=16;z+=S;if(unsigned(x)>=D||unsigned(z)>=D||unsigned(y)>=H)return false;
 return shade.bits[brick(x,y,z)]>>((x&3)*16+(z&3)*4+(y&3))&1;
}
static inline float ease(float a){return a*a*(3-2*a);}
static inline float hills(float x,float z,int k){
 int i=floorf(x),j=floorf(z);float u=ease(x-i),v=ease(z-j);
 return ((1-u)*noise(i,j,k)+u*noise(i+1,j,k))*(1-v)+((1-u)*noise(i,j+1,k)+u*noise(i+1,j+1,k))*v;
}
static inline float fbm(float x,float z,int k,int n){
 float a=.5f,s=0;for(int i=0;i<n;i++){s+=a*hills(x,z,k+i);x=x*2.03f+7.1f;z=z*2.03f+3.7f;a*=.5f;}return s;
}
extern "C" void generate(unsigned s){
 seed=s;memset(tiles,0,sizeof tiles);memset(known,0,sizeof known);memset(glow,0,sizeof glow);memset(gloss,0,sizeof gloss);
 allDirty=true;touched.clear();
 for(int x=-S;x<S;x++)for(int z=-S;z<S;z++){
  float r=sqrtf(x*x+z*z),base=hills(x*.08f,z*.08f,21),ridge=hills(x*.033f,z*.033f,17);
  float meander=1.3f*sinf(z*.26f);
  float river=abs(x-(10+meander))-5+1.7f*(base-.5f);
  float terrain=(base*4+2*hills(x*.19f,z*.19f,8)-1)*sat((r-5)/8)+
    (ridge*20+base*4)*sat((r-15)/30)+hills(x*.062f,z*.062f,96)*13*sat((r-38)/24);
  if(river<2&&r<65)terrain=min(terrain,river*.90f-.88f);
  if(abs(x)<=3&&abs(z)<7)terrain=0;
  int y=floorf(terrain);int top=y<0?SAND:y>=21?SNOW:y>14&&base<.53?ROCK:GRASS;
  if(abs(x+.5f+.8f*sinf(z*.38f))<1.05f+.74f*noise(x,3,z)&&abs(z)<23&&y==0)top=TRAIL;
  heights[x+S][z+S]=y;
  for(int a=-16;a<56;a++)put(x,a,z,a==y?top:a<y?(a<y-3?ROCK:DIRT):a< 0?WATER:AIR);
  if(top==GRASS&&abs(x+.5f)>1.25f&&r<42){
   float f=noise(x,58,z);
   if(f<.33f)put(x,y+1,z,f<.043f?POPPY:f<.08f?DAISY:f<.124f?GOLD:BUSH);
  }
 }
 for(int x=-S+3;x<S-3;x++)for(int z=-S+3;z<S-3;z++){
  int y=heights[x+S][z+S];float r=sqrtf(x*x+z*z);
  bool fixedTree=(x==-5&&z==-3)||(x==-7&&z==3)||(x==4&&z==-6)||(x==-3&&z==-10);
  if(!fixedTree&&(r<8||noise(x,7,z)>.044||abs(x)<2||y>18))continue;
  if(y<0)continue;
  int trunk=noise(x,z,811)<.24f?BIRCH:LOG,h=4+(hash3(x,6,z)%3);
  if(!fixedTree&&get(x,y+3,z))continue;
  for(int j=1;j<=h;j++)put(x,y+j,z,trunk);
  for(int j=h-2;j<=h+1;j++){
   int d=j>=h?1:2;
   for(int u=-d;u<=d;u++)for(int v=-d;v<=d;v++){
    if(abs(u)==d&&abs(v)==d&&(j==h+1||noise(x+u,j,z+v)<.41))continue;
    if(!get(x+u,y+j,z+v))put(x+u,y+j,z+v,LEAF);
   }
  }
 }
 // Keep the walk cycle and approach to camera clear.
 for(int x=-1;x<=0;x++)for(int z=-5;z<=5;z++)for(int y=1;y<5;y++)put(x,y,z,0);
}
extern "C" void patch(int *edits,int n){for(int i=0;i<n;i++,edits+=4)put(edits[0],edits[1],edits[2],edits[3]);}

// ---- actors, props and creatures ----------------------------------------
struct Hit{float t;V n;int x,y,z,b;V c;float emit;};
struct Rig{V pos,h,axis[3];int u,v,w,l,d,layer,face,eye,row,count,dir,blink,mirror,texture,mouth;float emit;V tint;int cap;float flash;};
struct Node{V mn,mx;int left,first,count;};
struct Foot{V p;float top;};
struct Cast{vector<Rig> rigs;vector<Node> nodes;vector<Foot> feet;const uint8_t *pixels;};
static inline V normal(int axis,float sign){return axis==0?V{sign,0,0}:axis==1?V{0,sign,0}:V{0,0,sign};}
static inline bool slab(V a,V r,V h,float limit,float &t,int &axis){
 float end=limit;t=0;
 for(int k=0;k<3;k++){
  float f=r.at(k),q=a.at(k),d=h.at(k);
  if(abs(f)<1e-7){if(abs(q)>d)return false;continue;}
  float b=q/f,delta=d/abs(f);
  if(b-delta>t){t=b-delta;axis=k;}
  end=min(end,b+delta);if(t>=end)return false;
 }
 return true;
}
struct Surface{int w,h;const uint8_t *p;const float *uv;};
static Surface maps[8192]{};
extern "C" void surface(int i,int w,int h,const uint8_t *p,const float *uv){
 if(i>=0&&i<8192)maps[i]={w,h,p,uv};
}
static int numLights=0;static float *lamps=nullptr;
extern "C" void lights(int n,float *p){numLights=n;lamps=p;}
static V reach(const Rig &b){
 auto e=[&](float V::*m){return abs(b.axis[0].*m)*b.h.x+abs(b.axis[1].*m)*b.h.y+abs(b.axis[2].*m)*b.h.z+1e-4f;};
 return {e(&V::x),e(&V::y),e(&V::z)};
}
static int grow(Cast &c,int first,int count){
 int id=c.nodes.size();c.nodes.push_back({});
 V mn{1e9f,1e9f,1e9f},mx{-1e9f,-1e9f,-1e9f},lo=mn,hi=mx;
 for(int i=first;i<first+count;i++){
  const Rig &b=c.rigs[i];V e=reach(b),a=b.pos-e,z=b.pos+e;
  mn={min(mn.x,a.x),min(mn.y,a.y),min(mn.z,a.z)};mx={max(mx.x,z.x),max(mx.y,z.y),max(mx.z,z.z)};
  lo={min(lo.x,b.pos.x),min(lo.y,b.pos.y),min(lo.z,b.pos.z)};hi={max(hi.x,b.pos.x),max(hi.y,b.pos.y),max(hi.z,b.pos.z)};
 }
 Node n{mn,mx,0,first,count};
 if(count>2){
  V s=hi-lo;int k=s.x>s.y&&s.x>s.z?0:s.y>s.z?1:2;int half=count/2;
  nth_element(c.rigs.begin()+first,c.rigs.begin()+first+half,c.rigs.begin()+first+count,[k](const Rig&a,const Rig&b){return a.pos.at(k)<b.pos.at(k);});
  n.count=0;grow(c,first,half);n.left=grow(c,first+half,count-half);
 }
 c.nodes[id]=n;return id;
}
static inline bool enters(const Node &n,V o,V inv,float limit){
 float ax=(n.mn.x-o.x)*inv.x,bx=(n.mx.x-o.x)*inv.x,ay=(n.mn.y-o.y)*inv.y,by=(n.mx.y-o.y)*inv.y,az=(n.mn.z-o.z)*inv.z,bz=(n.mx.z-o.z)*inv.z;
 float a=max(max(min(ax,bx),min(ay,by)),max(min(az,bz),0.f)),b=min(min(max(ax,bx),max(ay,by)),min(max(az,bz),limit));
 return a<=b;
}
static bool person(const Cast &cast,V o,V d,Hit& out,bool shadow){
 if(cast.nodes.empty())return false;
 auto safe=[](float f){return 1/(abs(f)<1e-9f?(f<0?-1e-9f:1e-9f):f);};
 V inv={safe(d.x),safe(d.y),safe(d.z)};
 int stack[48],top=0;stack[top++]=0;bool found=false;float t;int a=-1;
 while(top){
  int id=stack[--top];const Node &node=cast.nodes[id];
  if(!enters(node,o,inv,out.t))continue;
  if(!node.count){stack[top++]=node.left;stack[top++]=id+1;continue;}
  for(int q=node.first;q<node.first+node.count;q++){
   const Rig &b=cast.rigs[q];
   V c=b.pos-o;
   V p={c.dot(b.axis[0]),c.dot(b.axis[1]),c.dot(b.axis[2])},r={d.dot(b.axis[0]),d.dot(b.axis[1]),d.dot(b.axis[2])};
   a=-1;if(!slab(p,r,b.h,out.t,t,a)||a<0||t<.0001f)continue;
   V m=r*t-p;
   float x=.5f+m.x/(2*b.h.x),y=.5f-m.y/(2*b.h.y),z=.5f+m.z/(2*b.h.z);
   bool side=r.at(a)<0;
   if(b.mirror){x=1-x;if(a==0)side=!side;}
   int u=b.u,v=b.v;
   auto px=[](float x,int k){return min(k-1,max(0,int(x*k)));};
   if(a==2){u+=b.d+(side?0:b.d+b.w)+px(side?x:1-x,b.w);v+=b.d+px(y,b.l);}
   if(a==0){u+=(side?b.w+b.d:0)+px(side?1-z:z,b.d);v+=b.d+px(y,b.l);}
   if(a==1){v=b.cap;u+=b.d+(side?0:b.w)+px(x,b.w);v+=px(side?z:1-z,b.d);}
   if(b.face&&a==2&&side&&v>=b.row&&v<b.row+b.count&&(u==b.eye||u==b.eye+1||u==22-b.eye||u==23-b.eye)){
    if(b.blink)v=min(15,b.row+b.count);
    else if((b.dir<0&&u<12)||(b.dir>0&&u>=12))u+=(u==b.eye||u==22-b.eye)?1:-1;
   }
   const uint8_t *pcol;const Surface& tex=maps[b.texture];
   if(b.texture>=64){
    const float *q=tex.uv+4*(2*a+side);
    if(q[2]==q[0]||q[3]==q[1])continue;
    float s=a==0?(side?1-z:z):a==2&&!side?1-x:x;
    float f=a==1?(side?z:1-z):y;
    pcol=tex.p+4*(px(q[0]+s*(q[2]-q[0]),tex.w)+tex.w*px(q[1]+f*(q[3]-q[1]),tex.h));
   }else if(b.face&&a==2&&side&&tex.p){
    pcol=tex.p+4*(px(x,tex.w)+tex.w*px(y,tex.h));
   }else pcol=cast.pixels+4*(b.texture*4096+v*64+u);
   if((b.layer||b.texture>=64)&&pcol[3]<100)continue;
   if(shadow)return true;
   out.t=t;out.n=b.axis[a]*(r.at(a)<0?1:-1);out.c=texRGB(pcol)*b.tint;
   if(b.mouth&&b.face&&a==2&&side&&v==15&&(u==11||u==12))out.c={90,30,38};
   // Texels stored with alpha 250 are self-lit. Used for eyes, runes and lava cracks.
   out.emit=b.emit*.55f+(pcol[3]==250?.62f:0.f);
   if(b.flash>0)out.c=mix(out.c,{255,250,240},b.flash),out.emit=max(out.emit,b.flash);
   out.b=-1;found=true;
  }
 }
 return found;
}
static bool sprig(int b,int x,int y,int z,V o,V d,float near,float far,Hit &out){
 for(int sign:{-1,1}){
  float denom=d.x+sign*d.z;if(abs(denom)<1e-6)continue;
  float t=(x+.5f-o.x+sign*(z+.5f-o.z))/denom;
  if(t<near-.0001f||t>far+.0001f||t>=out.t)continue;
  V p=o+d*t;int i=floorf(16*(p.x-x)),j=floorf(16*(p.y-y));
  if(j<0||i<0||i>=16)continue;
  if(tiles[b][1].pixels){
    auto col=sampleTile(tiles[b][1],p.x-x,1-(p.y-y));
    if(col[3]<100)continue;
    out={t,{0,1,0},x,y,z,b,texRGB(col)*(b==BUSH?V{.49f,.8f,.24f}:V{1,1,1}),0};return true;
  }
  float var=noise(x+i,21,z+sign);
  V color={94,156,44};int dx=abs(i-8),dy=abs(j-9);
  if(b==BUSH){
   if((i%3==0&&j>3)||j>var*8+1||dx>6)continue;
   color=V{96,157,46}*(.83f+.19f*var+.047f*j);
  }else if(dx<=2&&dy<=2&&dx+dy<=3){
   color=b==GOLD?V{255,192,10}:b==DAISY?V{255,251,221}:V{244,43,21};
   if(dx<=1&&dy<=1)color=b==DAISY?V{255,176,17}:color*.86f;
  }else if(!((i==8&&j<=9)||(abs(j-dx-1)<=1&&dx<=3)))continue;
  out={t,{0,1,0},x,y,z,b,color,0};return true;
 }
 return false;
}
template<bool SHADOW> static bool march(V o,V d,Hit &out,bool skipWater){
 const Sparse &g=SHADOW?shade:seen;
 const int sx=d.x<0?-1:1,sy=d.y<0?-1:1,sz=d.z<0?-1:1;
 const float ix=1/(abs(d.x)<1e-12f?sx*1e-12f:d.x),iy=1/(abs(d.y)<1e-12f?sy*1e-12f:d.y),iz=1/(abs(d.z)<1e-12f?sz*1e-12f:d.z);
 float t=0;int side=1;
 int x=int(floorf(o.x))+S,y=int(floorf(o.y))+16,z=int(floorf(o.z))+S;
 if(unsigned(x)>=D||unsigned(z)>=D||unsigned(y)>=H){
  // The camera may sit outside the set. Enter through the nearest face.
  float ax=(-S-o.x)*ix,bx=(S-o.x)*ix,ay=(-16-o.y)*iy,by=(H-16-o.y)*iy,az=(-S-o.z)*iz,bz=(S-o.z)*iz;
  float nx=min(ax,bx),ny=min(ay,by),nz=min(az,bz);
  t=max(nx,max(ny,nz));if(t<0||t>=min(max(ax,bx),min(max(ay,by),max(az,bz)))||t>=out.t)return false;
  side=t==nx?0:t==ny?1:2;V p=o+d*(t+1e-4f);
  x=clamp(int(floorf(p.x))+S,0,D-1);y=clamp(int(floorf(p.y))+16,0,H-1);z=clamp(int(floorf(p.z))+S,0,D-1);
 }
 const float ox=o.x+S,oy=o.y+16,oz=o.z+S,step[3]={abs(ix),abs(iy),abs(iz)};const int dir[3]={sx,sy,sz},hop[3]={sx*16,sy,sz*4};
 while(unsigned(x)<D&&unsigned(y)<H&&unsigned(z)<D&&t<out.t){
  const int bx=x>>2,by=y>>2,bz=z>>2,id=(bx*NX+bz)*NY+by,k=g.dist[id];
  if(k){
   int ex=(sx>0?bx+k:bx-k+1)*4,ey=(sy>0?by+k:by-k+1)*4,ez=(sz>0?bz+k:bz-k+1)*4;
   float tx=(ex-ox)*ix,ty=(ey-oy)*iy,tz=(ez-oz)*iz;
   auto cell=[&](float p,int b){return clamp(int(floorf(p)),(b-k+1)*4,(b+k)*4-1);};
   if(tx<ty&&tx<tz){t=max(t,tx);side=0;x=sx>0?ex:ex-1;y=cell(oy+d.y*t,by);z=cell(oz+d.z*t,bz);}
   else if(ty<tz){t=max(t,ty);side=1;y=sy>0?ey:ey-1;x=cell(ox+d.x*t,bx);z=cell(oz+d.z*t,bz);}
   else{t=max(t,tz);side=2;z=sz>0?ez:ez-1;x=cell(ox+d.x*t,bx);y=cell(oy+d.y*t,by);}
   continue;
  }
  // Inside an occupied brick: step with table lookups instead of branches.
  const uint64_t mask=g.bits[id];
  float T[3]={(x+(sx>0)-ox)*ix,(y+(sy>0)-oy)*iy,(z+(sz>0)-oz)*iz};int L[3]={x&3,y&3,z&3},bit=L[0]*16+L[2]*4+L[1];
  for(;;){
   if(mask>>bit&1){
    const int cx=bx*4+L[0],cy=by*4+L[1],cz=bz*4+L[2],b=field[cx][cz][cy];
    if(!(b==WATER&&(skipWater||SHADOW))){
     if(b>=BUSH&&b<=GOLD){
      if(!SHADOW&&sprig(b,cx-S,cy-16,cz-S,o,d,t,min(T[0],min(T[1],T[2])),out))return true;
     }else{
      V n=normal(side,side==0?-sx:side==1?-sy:-sz);const Tile& tile=tiles[b][slot(n)];bool open=false;
      if(SHADOW&&solidTile[b]){return true;}
      if(tile.pixels&&b!=WATER){V c=uv(o+d*t,n);open=sampleTile(tile,c.x,c.y)[3]<100;}
      else if(b==LEAF){V q=o+d*t;open=(hash3(int(floorf(q.x*16)),int(floorf(q.y*16)),int(floorf(q.z*16)))%19)<3;}
      if(!open){out.t=t;out.n=n;out.x=cx-S;out.y=cy-16;out.z=cz-S;out.b=b;out.emit=0;return true;}
     }
    }
   }
   #define HOP(k) {t=T[k];T[k]+=step[k];side=k;L[k]+=dir[k];bit+=hop[k];if(t>=out.t)return false;if(unsigned(L[k])>3)break;}
   if(T[0]<T[1]&&T[0]<T[2])HOP(0) else if(T[1]<T[2])HOP(1) else HOP(2)
   #undef HOP
  }
  x=bx*4+L[0];y=by*4+L[1];z=bz*4+L[2];
 }
 return false;
}
static inline bool trace(V o,V d,Hit &out,bool shadow,bool skipWater=false){return shadow?march<true>(o,d,out,true):march<false>(o,d,out,skipWater);}

// ---- shading -------------------------------------------------------------
struct Lighting{V sun;float exposure,warm,intensity,haze,time;};
// Modern environment. See skies.py for the field order.
struct Environment{
 V zenith,horizon,ground,sunCol,ambient,fog,cloudCol,auroraA,auroraB;
 float sunSize,stars,aurora,clouds,nebula,stripes,wet,low,lowFall,halo,flash,reflect;
};
static Environment env{};static bool modern=false;
extern "C" void environment(const float *p,int n){
 modern=p!=nullptr;if(!p)return;
 float raw[sizeof(Environment)/4]={};for(int i=0;i<n&&i<int(sizeof(Environment)/4);i++)raw[i]=p[i];
 memcpy(&env,raw,sizeof env);
}
static inline float fract(float v){return v-floorf(v);}
static V terrain(Hit &h,V p,float &ao){
 if(h.b<0|| (h.b>=BUSH&&h.b<=GOLD))return h.c;
 int b=h.b;V n=h.n;
 float u=fract(n.x?p.z:p.x),v=fract(n.y?p.z:p.y);
 int x=h.x+int(n.x),y=h.y+int(n.y),z=h.z+int(n.z);
 int su=u>.5f?1:-1,sv=v>.5f?1:-1;
 int ux=n.x?0:su,uz=n.x?su:0,vy=n.y?0:sv,vz=n.y?sv:0;
 float U=sat((abs(u-.5f)-.08f)*2.38f),W=sat((abs(v-.5f)-.08f)*2.38f);
 bool a=full(x+ux,y,z+uz),e=full(x,y+vy,z+vz),f=full(x+ux,y+vy,z+uz+vz);
 ao*=1-.3f*(U*a+W*e)-.18f*U*W*f;
 const auto& tile=tiles[h.b][slot(n)];
 if(tile.pixels){
  V coord=uv(p,n);V tex=texRGB(sampleTile(tile,coord.x,coord.y));
  if((h.b==GRASS&&n.y>0)||h.b==LEAF)tex=tex*V{.53,.78,.29};
  if(h.b==GRASS&&!n.y&&tiles[GRASS][3].pixels){
   auto overlay=sampleTile(tiles[GRASS][3],coord.x,coord.y);
   tex=mix(tex,texRGB(overlay)*V{.53,.78,.29},overlay[3]/255.f);
  }
  return tex;
 }
 int i=u*16,j=v*16;
 float grain=noise(i,j,31),coarse=noise(i/2,j/2,19),local=noise(h.x,h.y,h.z);
 float tone=.78+.24*grain+.16*coarse+.059*local;
 V c;
 if(b==GRASS&&!n.y&&j<12+int(3*noise(i,0,0)))b=DIRT;
 if(b==GRASS&&n.y<0)b=DIRT;
 switch(b){
  case GRASS:c={112,169,58};c=c*(.91f+.138f*hills(p.x*.14,p.z*.14,14));break;
  case TRAIL:c={191,149,87};if(grain<.07)c=c*.74;break;
  case DIRT:c={140,99,68};if(grain<.056)c={124,115,100};break;
  case LEAF:c=V{65,134,42}*(.57f+.5f*grain+.3f*coarse);break;
  case ROCK:c={124,124,128};break;
  case GLASS:c={160,205,214};break;
  case LAMP:c=V{255,189,91}*(.82f+.33f*grain);break;
  case PLANK:c=V{166,112,61}*(j%4==0?.69f:.93f+.19f*noise(i/6,j,1));break;
  case BRICK:c=j%5==0||(i+4*(j/5))%8==0?V{179,162,142}:V{164,74,53};break;
  case BIRCH:case LOG:
   if(n.y)c=V{177,140,82}*(max(abs(i-8),abs(j-8))%3==1?.76f:1.f);
   else if(b==BIRCH)c=noise(i/4,j,2)<.125?V{55,52,46}:V{218,217,205};
   else c=V{108,77,46}*(.61f+.39f*noise(i,2,1)+.3f*noise(i,j/5,1));
   break;
  case SAND:c={224,208,150};break;
  case SNOW:c={237,248,255};break;
  default:c={151,183,201};
 }
 return c*tone;
}
static V skyBox(V d,const Lighting &l,bool cheap){
 float up=d.y;
 V c=up>0?mix(env.horizon,env.zenith,powf(sat(up*1.25f),.55f)):mix(env.horizon,env.ground,sat(-up*4));
 float g=sat(d.dot(l.sun));
 c=c+env.sunCol*(env.stripes>0?.12f*powf(g,6):.24f*powf(g,9)+.42f*powf(g,90));
 if(env.sunSize>0){
  // A square sun. This is a voxel film after all.
  V r=V{0,1,0}.cross(l.sun).unit(),w=l.sun.cross(r);
  float a=abs(d.dot(r)),b=abs(d.dot(w)),v=d.dot(w)/env.sunSize;
  if(g>0&&a<env.sunSize&&b<env.sunSize){
   bool cut=env.stripes>0&&v<.35f&&fract((v+1)*4.5f)<.18f+.32f*(.35f-v);
   if(!cut)c=env.stripes>0?mix({255,60,160},{255,225,90},sat(v*.5f+.5f))*.95f:env.sunCol*2.f+V{90,90,90};
  }
 }
 if(up>.01f){
  float q=1/(up+.12f),sx=d.x*q,sz=d.z*q;
  if(env.nebula>0){
   float n=fbm(sx*1.1f+3,sz*1.1f,71,4),m=fbm(sx*.7f-4,sz*.8f+9,83,3);
   c=c+mix({120,30,190},{30,120,220},m)*(env.nebula*powf(sat(n*2-.62f),2)*sat(up*3));
  }
  if(env.stars>0&&!cheap){
   V k=d*90;int ix=floorf(k.x),iy=floorf(k.y),iz=floorf(k.z);float s=noise(ix,iy,iz);
   if(s>.9925f){float tw=.6f+.4f*sinf(l.time*3+s*9000);c=c+V{215,228,255}*(env.stars*tw*sat(up*5)*sat((s-.9925f)*260));}
  }
  if(env.aurora>0){
   V sum{};float seen=1;
   for(int i=0;i<14;i++){
    float f=(1.f+i*.055f)/(up+.16f),x=d.x*f,z=d.z*f;
    float w=hills(x*.55f+l.time*.05f,z*.55f,51)*2.4f,r=abs(sinf(x*.9f+w*2.1f+z*.35f+l.time*.12f));
    float band=powf(1-r,7)*(.35f+.65f*hills(x*3.5f+l.time*.3f,z*3.5f,57));
    sum=sum+mix(env.auroraA,env.auroraB,i/13.f)*(band*seen);seen*=.93f;
   }
   c=c+sum*(env.aurora*.34f*sat(up*4));
  }
  if(env.clouds>0){
   float cx=d.x/up*2.2f+l.time*.05f,cz=d.z/up*2.2f;
   float n=hills(floorf(cx*3)*.33f,floorf(cz*3)*.33f,4);
   if(n>1-env.clouds*.62f)c=mix(c,env.cloudCol,sat(6*up-.2f)*.82f);
  }
 }
 return c+V{190,205,255}*(env.flash*(.35f+.65f*fbm(d.x*3+8,d.z*3+d.y*2,91,3)));
}
static V sky(V d,const Lighting& l){
 V sky=mix({255,228,187},{92,171,247},sat((d.y+.035f)*3));
 float glare=sat(d.dot(l.sun));sky=sky+V{255,196,110}*(powf(glare,21)*.56f+powf(glare,400));
 if(d.y>.035){
  int a=floorf(d.x/d.y*6+l.time*.12f),b=floorf(d.z/d.y*6);
  if(hills(a*.33f,b*.36f,4)>.61)sky=mix(sky,{255,252,242},sat(5*d.y)*.87);
  if(abs(d.x-l.sun.x)<.045&&abs(d.y-l.sun.y)<.045&&glare>.986)sky={364,331,276};
 }
 return sky;
}
// Closed-form single scattering around every lamp. Gives soft light halos in haze.
static V halos(V o,V d,float t){
 V sum{};
 for(int j=0;j<numLights;j++){
  const float *s=lamps+7*j;if(s[6]<0)continue;V q=o-read(s);   // negative radius marks a hidden film light
  float b=q.dot(d),c=sqrtf(max(q.dot(q)-b*b,.02f));
  if(c>s[6]*1.4f)continue;
  float f=(atanf((t+b)/c)-atanf(b/c))/c,fade=sat(1-c/(s[6]*1.4f));
  sum=sum+read(s+3)*(f*fade*fade);
 }
 return sum;
}
static V atmosphere(V c,V o,V d,float t,const Lighting &l){
 float dist=1-expf(-l.haze*max(0.f,t-5));
 V air=env.fog+env.sunCol*(.22f*p5(sat(d.dot(l.sun))));
 c=mix(c,air,dist);
 if(env.low>0){
  float k=max(env.lowFall,.02f),dy=abs(d.y)<1e-3f?1e-3f:d.y;
  float a=env.low*expf(-k*(o.y-1))*(1-expf(-k*dy*min(t,90.f)))/(k*dy);
  c=mix(c,air*1.12f,sat(1-expf(-max(a,0.f)))*.92f);
 }
 if(env.halo>0&&numLights)c=c+halos(o,d,min(t,60.f))*(env.halo*34);
 return c;
}
static V lampLight(const Cast &cast,V p,V n){
 V extra{};
 for(int j=0;j<numLights;j++){
  float *src=lamps+j*7;V dir=read(src)-p;
  float dist2=dir.dot(dir),radius=abs(src[6]);
  if(dist2>=radius*radius||dir.dot(n)<=0)continue;
  float dist=sqrtf(dist2);dir=dir*(1/max(.0001f,dist));
  float edge=1-dist/radius,gain=edge*edge*max(0.f,n.dot(dir))/(.45f+.33f*dist2);
  if(modern&&gain*(src[3]+src[4]+src[5])<.012f)continue;
  Hit blocker{};blocker.t=dist-(modern?.35f:.003f);V origin=p+n*.0015f;
  if(blocker.t>0&&(trace(origin,dir,blocker,true)||person(cast,origin,dir,blocker,true)))continue;
  extra=extra+read(src+3)*gain;
 }
 return extra;
}
static V ray(const Cast& cast,V eye,V d,const Lighting &l,bool bounce=false,float *depth=nullptr){
 Hit h{};h.t=modern?240:167;
 bool actor=person(cast,eye,d,h,false),solid=trace(eye,d,h,false,bounce);
 if(depth)*depth=h.t;
 if(!actor&&!solid){
  if(!modern)return sky(d,l);
  V c=skyBox(d,l,bounce);
  if(env.low>0&&d.y<.25f){V f=env.fog;c=mix(c,f,sat(1-d.y*4)*sat(env.low*3)*.8f);}
  return env.halo>0&&!bounce?c+halos(eye,d,60)*(env.halo*34):c;
 }
 V p=eye+d*h.t,n=h.n;float ao=1;
 if(h.b==WATER&&n.y>0&&!bounce){
  V refl={d.x+.018f*sinf(floorf(p.z*9)*1.2+l.time),-d.y+.021f*sinf(floorf(p.x*12)+l.time*1.8f),d.z};
  V rc=ray(cast,p+n*.003f,refl.unit(),l,true);
  V pool=V{36,146,182}*(.92f+.12f*noise(int(p.x*8),0,int(p.z*8)));
  if(tiles[WATER][0].pixels)pool=texRGB(sampleTile(tiles[WATER][0],fract(p.x),fract(p.z)))*V{.21,.59,.89};
  if(modern)return atmosphere(mix(pool*(env.ambient*(.5f)+env.sunCol*(.002f*l.intensity)),rc,.22f+.72f*powf(1-abs(d.y),3)),eye,d,h.t,l);
  return mix(mix(pool,rc,.22f+.68f*powf(1-abs(d.y),3)),{179,209,238},1-expf(-l.haze*max(h.t-6,0.f)));
 }
 V albedo=terrain(h,p,ao);float nd=max(0.f,n.dot(l.sun));float sun=nd;
 if(h.b==-1&&n.y<.4)nd=max(nd,.12f);
 if(nd>0&&(!modern||(l.intensity>.01f&&sun>0))){
  Hit occ{};occ.t=42;V origin=p+n*.0012f;
  if(person(cast,origin,l.sun,occ,true)||trace(origin,l.sun,occ,true))sun=0;
 }
 if(h.b>0&&n.y>.5f&&h.t<18){
  for(const auto &part:cast.feet){
   if(part.top<p.y)continue;
   V r=part.p-p;
   float weight=sat(1-(r.x*r.x+r.z*r.z)*6)*sat(1-abs(r.y)*2);
   ao*=1-.45f*weight*weight;
  }
 }
 if(h.b==-1&&!modern)ao*=.83f+.17f*sat((p.y-1)*3);
 float skyAmt=.65f+.14f*n.y+.042f*n.z-.032f*n.x;
 if(h.b==-1)skyAmt+=.105f;
 if(modern){
  V light=env.ambient*(skyAmt*ao)+env.sunCol*(sun*l.intensity/255.f)+lampLight(cast,p,n)+V{.75f,.8f,1.f}*(env.flash*(.25f+.5f*max(0.f,n.y)));
  V rgb=albedo*light;
  float lum=max(albedo.x,max(albedo.y,albedo.z))/255.f;
  if(h.b==-1){
   float fres=powf(1-abs(d.dot(n)),3);rgb=rgb+env.sunCol*(.10f*fres*(.4f+sun));
   if(h.emit>0)rgb=rgb+albedo*h.emit;
  }else if(glow[h.b]>0){
   rgb=rgb+albedo*(glow[h.b]*.52f*smoothstep(.22f,.86f,lum));
  }
  if(!bounce&&h.b>0){
   float k=gloss[h.b],rough=.012f;
   if(env.wet>0&&n.y>.5f){
    float puddle=smoothstep(.40f,.58f,hills(p.x*.42f+3,p.z*.42f,133)*.72f+.28f*hills(p.x*1.6f,p.z*1.6f,134));
    k=max(k,env.wet*(.30f+.70f*puddle));rough=.030f*(1-puddle)+.004f;
   }
   if(k>.01f){
    float f=k*(.12f+.88f*powf(1-sat(-d.dot(n)),3.2f));
    int a=floorf(p.x*16),b=floorf(p.y*16),c=floorf(p.z*16);
    V r=d-n*(2*d.dot(n));r=r+V{noise(a,b,c)-.5f,noise(c,a,b)-.5f,noise(b,c,a)-.5f}*rough;
    if(env.wet>0&&n.y>.5f)r.x+=.012f*sinf(p.z*21+l.time*9),r.z+=.012f*sinf(p.x*19-l.time*8);
    if(f>.015f)rgb=mix(rgb,ray(cast,p+n*.004f,r.unit(),l,true),sat(f));
   }
  }
  return atmosphere(rgb,eye,d,h.t,l);
 }
 V ambient=mix({.98,1,1.04},{.84,.95,1.14},l.warm)*skyAmt;
 V direct=mix({1,1,1},{1.18,.92,.56},l.warm)*(sun*l.intensity);
 V rgb=albedo*(ambient*ao+direct+lampLight(cast,p,n));
 if(h.b==LAMP)rgb=albedo*V{1.94f,1.6f,1.25f};
 auto roll=[](float c){return c>224?224+(c-224)/(1+.022f*(c-224)):c;};
 rgb={roll(rgb.x),roll(rgb.y),roll(rgb.z)};
 if(h.b==-1)rgb=rgb+V{10,7,5}*(nd*sun);
 float fog=1-expf(-l.haze*max(0.f,h.t-5));
 V air=mix({172,206,240},{255,218,158},p5(sat(d.dot(l.sun))));
 return mix(rgb,air,fog);
}
const int ROW=36;
extern "C" int row_size(){return ROW;}
extern "C" void paint(float *parts,int count,uint8_t *tex,float *camera,int w,int h,int spp,float *out,float *depth){
 commit();
 for(int b=1;b<2048;b++){
  bool ok=true;for(int j=0;j<3&&ok;j++){const Tile&t=tiles[b][j];if(!t.pixels){ok=b!=LEAF&&b!=WATER;continue;}if(t.pixels!=known[b][j]){known[b][j]=t.pixels;clear[b][j]=false;for(int i=0;i<t.size*t.size*t.frames;i++)if(t.pixels[4*i+3]<100){clear[b][j]=true;break;}}ok=!clear[b][j];}
  solidTile[b]=ok;
 }
 Cast cast;cast.pixels=tex;tileTime=camera[14];cast.rigs.reserve(count);
 for(int i=0;i<count;i++,parts+=ROW){
  auto &b=cast.rigs.emplace_back();b.pos=read(parts);b.h=read(parts+3);
  for(int j=0;j<3;j++)b.axis[j]=read(parts+6+3*j);
  b.u=parts[15];b.v=parts[16];b.w=parts[17];b.l=parts[18];b.d=parts[19];b.layer=parts[20];b.face=parts[21];b.eye=parts[22];b.row=parts[23];b.count=parts[24];b.dir=parts[25];b.blink=parts[26];b.mirror=parts[27];b.texture=parts[28];b.mouth=parts[29];
  b.emit=parts[30];b.tint=read(parts+31);b.cap=parts[34];b.flash=parts[35];
 }
 if(count){cast.nodes.reserve(2*count);grow(cast,0,count);}
 for(const auto &b:cast.rigs)if(b.texture<64&&!b.layer&&(b.l==12||b.l==6)&&b.w==4)cast.feet.push_back({b.pos-b.axis[1]*b.h.y,b.pos.y});
 V eye=read(camera),forward=(read(camera+3)-eye).unit(),right=forward.cross({0,1,0}).unit(),up=right.cross(forward);
 if(modern&&camera[17]){float c=cosf(camera[17]),s=sinf(camera[17]);V r=right*c+up*s;up=up*c-right*s;right=r;}
 float lens=2*tanf(camera[6]*.00872664626f)/h;
 Lighting l{read(camera+7).unit(),camera[10],camera[11],camera[12],camera[13],camera[14]};
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  V sum{};
  for(int k=0;k<spp;k++){
   float ox=spp==1?.5f:fract(.375f+.25f*k),oy=spp==1?.5f:fract(.125f+.75f*k);
   if(spp==1){ox=camera[15];oy=camera[16];}
   V d=(forward+right*((x+ox-w*.5f)*lens)+up*((h*.5f-y-oy)*lens)).unit();
   float distance;V c=ray(cast,eye,d,l,false,&distance);sum=sum+c*c;
   if(!k&&depth)depth[y*w+x]=distance*d.dot(forward);
  }
  int i=3*(y*w+x);
  for(int k=0;k<3;k++)out[i+k]+=sum.at(k)*l.exposure*l.exposure/spp;
 }
}
extern "C" int query(int x,int y,int z){return get(x,y,z);}
extern "C" void reset_grid(int mode){
 if(mode==0)return;
 allDirty=true;touched.clear();
 for(int x=-S;x<S;x++)for(int z=-S;z<S;z++){
  int roof=10+int(hills(x*.09f,z*.09f,44)*8);
  for(int y=-16;y<56;y++){
   int mat=AIR;
   if(mode==1&&y<=0)mat=y==0?GRASS:y>=-3?DIRT:ROCK;
   if(mode==3&&(y>=roof||y<=0))mat=ROCK;
   put(x,y,z,mat);
  }
 }
}
