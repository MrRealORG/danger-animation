// Triangle BVH for imported, textured cast. One immutable tree per shutter sample.
#define CAST_INLINE static inline
#include "cast_trace.inl"
#undef CAST_INLINE
static vector<CastTri> tri;
static vector<CastNode> tree;
static vector<CastImage> art;
extern "C" void reset_cast(){tri.clear();tree.clear();art.clear();}
extern "C" void cast_add(float* data,int count,const uint8_t* pixels,int w,int h){
 int id=art.size();art.push_back({pixels,w,h<0?-h:h,h<0});
 for(int j=0;j<count;j++,data+=15){
  V a=read(data),b=read(data+3),c=read(data+6);
  CastTri t{a,b,c,(a+b+c)*(1.f/3),{},id};
  memcpy(t.uv,data+9,sizeof t.uv);tri.push_back(t);
 }
}
extern "C" void cast_normals(float* data,int count){
 if(!data||count<0||size_t(count)>tri.size())return;
 for(size_t j=tri.size()-count;j<tri.size();++j,data+=9){
  tri[j].na=read(data);tri[j].nb=read(data+3);tri[j].nc=read(data+6);
 }
}
static void cast_split(int start,int end){
 V lo{1e8,1e8,1e8},hi=lo*(-1);
 for(int i=start;i<end;i++)for(auto v:{tri[i].a,tri[i].b,tri[i].c}){
  lo={min(lo.x,v.x),min(lo.y,v.y),min(lo.z,v.z)};
  hi={max(hi.x,v.x),max(hi.y,v.y),max(hi.z,v.z)};
 }
 int n=tree.size();V span=hi-lo;
 tree.push_back({(lo+hi)*.5f,span*.5f+V{.0001f,.0001f,.0001f},start,end,0});
 if(end-start>6){
  int k=span.x>span.y?0:1;if(span.z>span.at(k))k=2;
  int m=(start+end)/2;
  nth_element(tri.begin()+start,tri.begin()+m,tri.begin()+end,[k](const CastTri&a,const CastTri&b){return a.center.at(k)<b.center.at(k);});
  tree[n].end=start;
  cast_split(start,m);cast_split(m,end);
 }
 tree[n].next=tree.size();
}
extern "C" void cast_ready(){if(!tri.empty())cast_split(0,tri.size());}
static bool cast_hit(V o,V d,Hit3& hit,bool shadow){
 return intersect_cast(tri.data(),tree.data(),int(tree.size()),art.data(),o,d,hit,shadow);
}
