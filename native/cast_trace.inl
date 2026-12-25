// Shared CPU and CUDA intersection logic. Included inside each renderer namespace.
struct CastTri { V a,b,c,center; float uv[6]; int material; };
struct CastNode { V mid,half; int start,end,next; };
struct CastImage {const uint8_t* data;int w,h,ink;};
CAST_INLINE bool intersect_cast(const CastTri* tri,const CastNode* tree,int count,const CastImage* art,
                                 V o,V d,Hit3& hit,bool shadow){
 bool found=false;
 auto inv=[](float x){return 1.f/(fabsf(x)<1e-12f?(x<0?-1e-12f:1e-12f):x);};
 const float ix=inv(d.x),iy=inv(d.y),iz=inv(d.z),ax=fabsf(ix),ay=fabsf(iy),az=fabsf(iz);
 for(int n=0;n<count;){
  auto &node=tree[n];
  float cx=(node.mid.x-o.x)*ix,cy=(node.mid.y-o.y)*iy,cz=(node.mid.z-o.z)*iz,hx=node.half.x*ax,hy=node.half.y*ay,hz=node.half.z*az;
  float lo=fmaxf(0.f,fmaxf(cx-hx,fmaxf(cy-hy,cz-hz))),hi=fminf(cx+hx,fminf(cy+hy,cz+hz));
  if(!(lo<=hi*(1+2e-6f)&&lo<=hit.t)){n=node.next;continue;}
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
   hit.t=t;hit.n=e.cross(f).unit()*(det>0?1.f:-1.f);hit.c=linear(pixel);
   if(im.ink){float edge=1.f-fabsf(hit.n.dot(d)),top=fmaxf(0.f,hit.n.y);hit.c=hit.c*(.09f+1.6f*edge*edge*edge+top*top*top);} // glancing silhouette look
   hit.e={};hit.actor=true;hit.leafy=false;hit.b=-1;hit.rim=.6f;hit.gloss=.05f;found=true;
  }
 }
 return found;
}
