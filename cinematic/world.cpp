// Danger Animation. Sparse surface detail on a dense voxel grid. No game runtime.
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
V read(float *p){return {p[0],p[1],p[2]};}
float sat(float f){return min(1.f,max(0.f,f));}
V mix(V a,V b,float k){return a*(1-k)+b*k;}
uint32_t seed=0;
uint32_t hash3(int x,int y,int z){
 uint32_t a=uint32_t(x)*374761393u+uint32_t(y)*668265263u+uint32_t(z)*198491317u+seed;
 a=(a^(a>>13))*1274126177u;return a^(a>>16);
}
float noise(int x,int y,int z){return (hash3(x,y,z)&65535)/65535.f;}
const int S=112,H=72,D=2*S;
enum {AIR,GRASS,DIRT,ROCK,LOG,LEAF,WATER,SAND,TRAIL,SNOW,BIRCH,BUSH,DAISY,POPPY,GOLD,PLANK,GLASS,BRICK,LAMP};
static uint16_t field[D][D][H];
struct Tile{const uint8_t *pixels;int size,frames;};
Tile tiles[2048][4]{};
float tileTime=0;
extern "C" void put_tile(int b,int slot,int size,int frames,const uint8_t *pixels){
 if(b>=0&&b<2048&&slot>=0&&slot<4)tiles[b][slot]={pixels,size,frames};
}
const uint8_t *sampleTile(const Tile& t,float u,float v){
 int i=clamp(int(u*t.size),0,t.size-1),j=clamp(int(v*t.size),0,t.size-1);
 int n=t.frames==1?0:int(tileTime*10)%t.frames;
 return t.pixels+4*((n*t.size+j)*t.size+i);
}
V texRGB(const uint8_t *c){return {float(c[0]),float(c[1]),float(c[2])};}
inline int slot(V n){return n.y>0?0:n.y<0?2:1;}
inline V uv(V p,V n){
 float x=p.x-floorf(p.x),y=p.y-floorf(p.y),z=p.z-floorf(p.z);
 return n.y?V{x,z,0}:n.z?V{n.z>0?x:1-x,1-y,0}:V{n.x>0?1-z:z,1-y,0};
}
int heights[D][D];
bool inside(int x,int y,int z){return unsigned(x+S)<D&&unsigned(z+S)<D&&unsigned(y+16)<H;}
int get(int x,int y,int z){return inside(x,y,z)?field[x+S][z+S][y+16]:0;}
void put(int x,int y,int z,int b){if(inside(x,y,z))field[x+S][z+S][y+16]=b;}
bool opaque(int b){return b&&b!=WATER&&(b<BUSH||b>GOLD);}
float ease(float a){return a*a*(3-2*a);}
float hills(float x,float z,int k){
 int i=floorf(x),j=floorf(z);float u=ease(x-i),v=ease(z-j);
 return ((1-u)*noise(i,j,k)+u*noise(i+1,j,k))*(1-v)+((1-u)*noise(i,j+1,k)+u*noise(i+1,j+1,k))*v;
}
extern "C" void generate(unsigned s){
 seed=s;memset(tiles,0,sizeof tiles);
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
struct Hit{float t;V n;int x,y,z,b;V c;};
struct Rig{V pos,h,axis[3];int u,v,w,l,d,layer,face,eye,row,count,dir,blink,mirror,texture,mouth;};
struct Cast{vector<Rig> rigs;const uint8_t *pixels;V mn{1e5,1e5,1e5},mx{-1e5,-1e5,-1e5};};
V normal(int axis,float sign){return axis==0?V{sign,0,0}:axis==1?V{0,sign,0}:V{0,0,sign};}
bool slab(V a,V r,V h,float limit,float &t,int &axis){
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
Surface maps[4096]{};
extern "C" void surface(int i,int w,int h,const uint8_t *p,const float *uv){
 if(i>=0&&i<4096)maps[i]={w,h,p,uv};
}
int numLights=0;float *lamps=nullptr;
extern "C" void lights(int n,float *p){numLights=n;lamps=p;}
bool person(const Cast &cast,V o,V d,Hit& out,bool shadow){
 float t;int a=-1;
 if(!slab((cast.mx+cast.mn)*.5f-o,d,(cast.mx-cast.mn)*.5f,out.t,t,a))return false;
 bool found=false;
 for(auto &b:cast.rigs){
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
  if(a==1){u+=b.d+(side?0:b.w)+px(x,b.w);v+=px(side?z:1-z,b.d);}
  if(b.face&&a==2&&side&&v>=b.row&&v<b.row+b.count&&(u==b.eye||u==b.eye+1||u==22-b.eye||u==23-b.eye)){
   if(b.blink)v=min(15,b.row+b.count);
   else if((b.dir<0&&u<12)||(b.dir>0&&u>=12))u+=(u==b.eye||u==22-b.eye)?1:-1;
  }
  const uint8_t *pcol;
  const Surface& tex=maps[b.texture];
  if(b.texture>=64){
   const float *q=tex.uv+4*(2*a+side);
   if(q[2]==q[0]||q[3]==q[1])continue;
   float s=a==0?(side?1-z:z):a==2&&!side?1-x:x;
   float f=a==1?(side?z:1-z):y;
   pcol=tex.p+4*(px(q[0]+s*(q[2]-q[0]),tex.w)+tex.w*px(q[1]+f*(q[3]-q[1]),tex.h));
  }else if(b.face&&a==2&&side&&tex.p){
   pcol=tex.p+4*(px(x,tex.w)+tex.w*px(y,tex.h));
  }else pcol=cast.pixels+4*(b.texture*4096+v*64+u);
  if(b.layer&&pcol[3]<100)continue;
  if(shadow)return true;
  out.t=t;out.n=b.axis[a]*(r.at(a)<0?1:-1);out.c={float(pcol[0]),float(pcol[1]),float(pcol[2])};if(b.mouth&&b.face&&a==2&&side&&v==15&&(u==11||u==12))out.c={90,30,38};
  out.b=-1;found=true;
 }
 return found;
}
bool sprig(int b,int x,int y,int z,V o,V d,float near,float far,Hit &out){
 for(int sign:{-1,1}){
  float denom=d.x+sign*d.z;if(abs(denom)<1e-6)continue;
  float t=(x+.5f-o.x+sign*(z+.5f-o.z))/denom;
  if(t<near-.0001f||t>far+.0001f||t>=out.t)continue;
  V p=o+d*t;int i=floorf(16*(p.x-x)),j=floorf(16*(p.y-y));
  if(j<0||i<0||i>=16)continue;
  if(tiles[b][1].pixels){
    auto col=sampleTile(tiles[b][1],p.x-x,1-(p.y-y));
    if(col[3]<100)continue;
    out={t,{0,1,0},x,y,z,b,texRGB(col)*(b==BUSH?V{.49f,.8f,.24f}:V{1,1,1})};return true;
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
  out={t,{0,1,0},x,y,z,b,color};return true;
 }
 return false;
}
bool trace(V o,V d,Hit &out,bool shadow,bool skipWater=false){
 int x=floorf(o.x),y=floorf(o.y),z=floorf(o.z),sx=d.x<0?-1:1,sy=d.y<0?-1:1,sz=d.z<0?-1:1;
 float ax=1/max(1e-12f,abs(d.x)),ay=1/max(1e-12f,abs(d.y)),az=1/max(1e-12f,abs(d.z));
 float tx=(sx<0?o.x-x:x+1-o.x)*ax,ty=(sy<0?o.y-y:y+1-o.y)*ay,tz=(sz<0?o.z-z:z+1-o.z)*az;
 float t=0;int side=1;bool water=skipWater||shadow;
 while(inside(x,y,z)&&t<out.t){
  int b=field[x+S][z+S][y+16];
  if(b&&!(b==WATER&&water)){
   if(b>=BUSH&&b<=GOLD){
    if(!shadow&&sprig(b,x,y,z,o,d,t,min(tx,min(ty,tz)),out))return true;
   }else{
    V faceNormal=normal(side,side==0?-sx:side==1?-sy:-sz);
    const Tile& tile=tiles[b][slot(faceNormal)];
    if(tile.pixels&&b!=WATER){
     V coord=uv(o+d*t,faceNormal);
     if(sampleTile(tile,coord.x,coord.y)[3]<100)goto step;
    }else if(b==LEAF){
     V q=o+d*t;
     if((hash3(int(floorf(q.x*16)),int(floorf(q.y*16)),int(floorf(q.z*16)))%19)<3)goto step;
    }
    out.t=t;out.n=normal(side,side==0?-sx:side==1?-sy:-sz);out.x=x;out.y=y;out.z=z;out.b=b;return true;
   }
  }
  step:
  if(tx<ty&&tx<tz){x+=sx;t=tx;tx+=ax;side=0;}
  else if(ty<tz){y+=sy;t=ty;ty+=ay;side=1;}
  else{z+=sz;t=tz;tz+=az;side=2;}
 }
 return false;
}
struct Lighting{V sun;float exposure,warm,intensity,haze,time;};
float fract(float v){return v-floorf(v);}
V terrain(Hit &h,V p,float &ao){
 if(h.b<0|| (h.b>=BUSH&&h.b<=GOLD))return h.c;
 int b=h.b;V n=h.n;
 float u=fract(n.x?p.z:p.x),v=fract(n.y?p.z:p.y);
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
 int x=h.x+int(n.x),y=h.y+int(n.y),z=h.z+int(n.z);
 int su=u>.5f?1:-1,sv=v>.5f?1:-1;
 int ux=n.x?0:su,uz=n.x?su:0,vy=n.y?0:sv,vz=n.y?sv:0;
 float U=sat((abs(u-.5f)-.08f)*2.38f),W=sat((abs(v-.5f)-.08f)*2.38f);
 bool a=opaque(get(x+ux,y,z+uz)),e=opaque(get(x,y+vy,z+vz)),f=opaque(get(x+ux,y+vy,z+uz+vz));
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
 return c*tone;
}
V sky(V d,const Lighting& l){
 V sky=mix({255,228,187},{92,171,247},sat((d.y+.035f)*3));
 float glare=sat(d.dot(l.sun));sky=sky+V{255,196,110}*(powf(glare,21)*.56f+powf(glare,400));
 if(d.y>.035){
  int a=floorf(d.x/d.y*6+l.time*.12f),b=floorf(d.z/d.y*6);
  if(hills(a*.33f,b*.36f,4)>.61)sky=mix(sky,{255,252,242},sat(5*d.y)*.87);
  if(abs(d.x-l.sun.x)<.045&&abs(d.y-l.sun.y)<.045&&glare>.986)sky={364,331,276};
 }
 return sky;
}
V ray(const Cast& cast,V eye,V d,const Lighting &l,bool bounce=false,float *depth=nullptr){
 Hit h{};h.t=167;
 bool actor=person(cast,eye,d,h,false),solid=trace(eye,d,h,false,bounce);
 if(depth)*depth=h.t;
 if(!actor&&!solid)return sky(d,l);
 V p=eye+d*h.t,n=h.n;float ao=1;
 if(h.b==WATER&&n.y>0&&!bounce){
  V refl={d.x+.018f*sinf(floorf(p.z*9)*1.2+l.time),-d.y+.021f*sinf(floorf(p.x*12)+l.time*1.8f),d.z};
  V rc=ray(cast,p+n*.003f,refl.unit(),l,true);
  V pool=V{36,146,182}*(.92f+.12f*noise(int(p.x*8),0,int(p.z*8)));
  if(tiles[WATER][0].pixels)pool=texRGB(sampleTile(tiles[WATER][0],fract(p.x),fract(p.z)))*V{.21,.59,.89};
  return mix(mix(pool,rc,.22f+.68f*powf(1-abs(d.y),3)),{179,209,238},1-expf(-l.haze*max(h.t-6,0.f)));
 }
 V albedo=terrain(h,p,ao);float nd=max(0.f,n.dot(l.sun));float sun=nd;
 if(h.b==-1&&n.y<.4)nd=max(nd,.12f);
 if(nd>0){
  Hit occ{};occ.t=42;V origin=p+n*.0012f;
  if(person(cast,origin,l.sun,occ,true)||trace(origin,l.sun,occ,true))sun=0;
 }
 if(h.b>0&&n.y>.5f&&h.t<18){
  for(const auto &part:cast.rigs){
   if(part.texture>=64||part.layer||part.l!=12||part.w!=4||part.pos.y<p.y)continue;
   V r=part.pos-part.axis[1]*part.h.y-p;
   float weight=sat(1-(r.x*r.x+r.z*r.z)*6)*sat(1-abs(r.y)*2);
   ao*=1-.45f*weight*weight;
  }
 }
 if(h.b==-1)ao*=.83f+.17f*sat((p.y-1)*3);
 float skyAmt=.65f+.14f*n.y+.042f*n.z-.032f*n.x;
 if(h.b==-1)skyAmt+=.105f;
 V ambient=mix({.98,1,1.04},{.84,.95,1.14},l.warm)*skyAmt;
 V direct=mix({1,1,1},{1.18,.92,.56},l.warm)*(sun*l.intensity);
 V extra{};
 for(int j=0;j<numLights;j++){
  float *src=lamps+j*7;V dir=read(src)-p;
  float dist2=dir.dot(dir),radius=src[6];
  if(dist2>=radius*radius||dir.dot(n)<=0)continue;
  float dist=sqrtf(dist2);dir=dir*(1/max(.0001f,dist));
  Hit blocker{};blocker.t=dist-.003f;V origin=p+n*.0015f;
  if(trace(origin,dir,blocker,true)||person(cast,origin,dir,blocker,true))continue;
  float edge=1-dist/radius;
  extra=extra+read(src+3)*(edge*edge*max(0.f,n.dot(dir))/(.45f+.33f*dist2));
 }
 V rgb=albedo*(ambient*ao+direct+extra);
 if(h.b==LAMP)rgb=albedo*V{1.94f,1.6f,1.25f};
 auto roll=[](float c){return c>224?224+(c-224)/(1+.022f*(c-224)):c;};
 rgb={roll(rgb.x),roll(rgb.y),roll(rgb.z)};
 if(h.b==-1)rgb=rgb+V{10,7,5}*(nd*sun);
 float fog=1-expf(-l.haze*max(0.f,h.t-5));
 V air=mix({172,206,240},{255,218,158},powf(sat(d.dot(l.sun)),5));
 return mix(rgb,air,fog);
}
extern "C" void paint(float *parts,int count,uint8_t *tex,float *camera,int w,int h,int spp,float *out,float *depth){
 Cast cast;cast.pixels=tex;tileTime=camera[14];
 for(int i=0;i<count;i++,parts+=30){
  auto &b=cast.rigs.emplace_back();b.pos=read(parts);b.h=read(parts+3);
  for(int j=0;j<3;j++)b.axis[j]=read(parts+6+3*j);
  b.u=parts[15];b.v=parts[16];b.w=parts[17];b.l=parts[18];b.d=parts[19];b.layer=parts[20];b.face=parts[21];b.eye=parts[22];b.row=parts[23];b.count=parts[24];b.dir=parts[25];b.blink=parts[26];b.mirror=parts[27];b.texture=parts[28];b.mouth=parts[29];
  float r=sqrtf(b.h.dot(b.h));V a=b.pos-V{r,r,r},c=b.pos+V{r,r,r};
  cast.mn={min(a.x,cast.mn.x),min(a.y,cast.mn.y),min(a.z,cast.mn.z)};
  cast.mx={max(c.x,cast.mx.x),max(c.y,cast.mx.y),max(c.z,cast.mx.z)};
 }
 V eye=read(camera),forward=(read(camera+3)-eye).unit(),right=forward.cross({0,1,0}).unit(),up=right.cross(forward);
 float lens=2*tanf(camera[6]*.00872664626f)/h;
 Lighting l{read(camera+7).unit(),camera[10],camera[11],camera[12],camera[13],camera[14]};
 #pragma omp parallel for schedule(dynamic,8)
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
// Export the current voxel grid without exposing a writable native pointer.
extern "C" void copy_cells(uint16_t *dst){memcpy(dst,field,sizeof field);}
