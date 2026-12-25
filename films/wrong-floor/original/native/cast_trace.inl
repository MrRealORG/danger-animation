// Shared CPU and CUDA intersection logic. Included inside each renderer namespace.
struct CastTri { V a,b,c,center; float uv[6]; int material; };
struct CastNode { V mid,half; int start,end,next; };
struct CastImage {const uint8_t* data;int w,h;};
CAST_INLINE bool intersect_cast(const CastTri* tri,const CastNode* tree,int count,const CastImage* art,
                                 V o,V d,Hit3& hit,bool shadow){
 bool found=false;
 for(int n=0;n<count;){
  auto &node=tree[n];float dist;int axis=-1;
  if(!slab(node.mid-o,d,node.half,hit.t,dist,axis)){n=node.next;continue;}
  ++n;
  for(int i=node.start;i<node.end;i++){
   auto &q=tri[i];V e=q.b-q.a,f=q.c-q.a,r=d.cross(f),s=o-q.a;
   float det=e.dot(r);if(fabsf(det)<1.e-10f)continue;
   float inv=1/det,u=s.dot(r)*inv;if(u<0||u>1)continue;
   V p=s.cross(e);float v=d.dot(p)*inv;if(v<0||u+v>1)continue;
   float t=f.dot(p)*inv;if(t<.0001f||t>=hit.t)continue;
   const auto &im=art[q.material];
   auto coord=[&](int j,int sz){return clamp(int((q.uv[j]*(1-u-v)+q.uv[j+2]*u+q.uv[j+4]*v)*sz),0,sz-1);};
   const auto *pixel=im.data+4*(coord(0,im.w)+im.w*coord(1,im.h));
   if(pixel[3]<100)continue;
   if(shadow)return true;
   hit.t=t;hit.n=e.cross(f).unit()*(det>0?1.f:-1.f);// Light Verity as a silhouette with hot glancing highlights.
   float edge=1.f-fabsf(hit.n.dot(d));
   float top=fmaxf(0.f,hit.n.y);
   hit.c=linear(pixel)*(.09f+1.6f*edge*edge*edge+top*top*top);
   hit.e={};hit.actor=true;hit.leafy=false;hit.b=-1;hit.rim=.6f;hit.gloss=.05f;found=true;
  }
 }
 return found;
}
