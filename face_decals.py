"""Head-local UV windows for the supplied Part textures. Sources are never rewritten."""
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent/'faces/roblox'
# First usable source row for each even Part ID, 2 through 110.
TOP=dict(zip(range(2,111,2),[
 190,134,250,108,211,209,231,220,225,270,
 38,230,260,61,180,264,255,270,220,221,
 113,100,175,100,106,123,234,230,250,222,
 295,550,252,243,120,227,265,128,265,99,
 70,365,120,178,225,135,120,250,125,240,
 250,215,270,155,220]))
# Sloping UV edges for faces where eyes overlap the mouth's row range.
# (y, left, right) in normalized texture coordinates.
SIDES={
 22:[(0,.36,.65),(.40,.36,.65),(.46,.30,.71),(.70,.30,.71),(.75,.23,.80)],
 28:[(.29,.45,.55),(.41,.38,.62),(.45,0,1)],
 42:[(.54,.3,.7),(.60,0,1)],
 46:[(.455,.2,.44),(.485,.2,.70),(.51,0,1)],
 52:[(.58,.37,.57),(.66,.33,.62),(.72,0,1)],
 58:[(.60,.59,.84),(.64,.05,.84),(.68,0,1)],
 68:[(0,.305,.595),(1,.305,.595)],
 72:[(.54,.36,.63),(.61,0,1)],
 82:[(0,.29,.735),(1,.29,.735)],
 84:[(.40,.46,.57),(.48,.36,.66),(.54,.29,.73),(.60,0,1)],
 108:[(.37,.43,.54),(.42,0,1)]}

def geometry(img,key,full=False):
    h,w=img.shape[:2]
    if full or key=='Mogu2':
        cuts=[(0,0,1),(1,0,1)]
        cx=cy=.5
        width=height=7.8
        offset=28.15
    else:
        start=TOP[key]/h
        knots=np.array(SIDES.get(key,[(0,0,1),(1,0,1)]))
        ys=np.r_[start,knots[(knots[:,0]>start)&(knots[:,0]<1),0],1.]
        cuts=list(zip(ys,*[np.interp(ys,knots[:,0],knots[:,i]) for i in [1,2]]))
        y,x=np.nonzero(img[:,:,3]>=100)
        u,v=(x+.5)/w,(y+.5)/h
        valid=(v>=start)&(u>=np.interp(v,knots[:,0],knots[:,1]))&(u<=np.interp(v,knots[:,0],knots[:,2]))
        u,v=u[valid],v[valid]
        cx,cy=(u.min()+u.max())*.5,(v.min()+v.max())*.5
        width=height=min(8,4.2/(np.ptp(u)+1/w),2.18/(np.ptp(v)+1/h))
        offset=25.72
    uv=[]
    for (t,l,r),(b,L,R) in zip(cuts,cuts[1:]):
        uv.extend([(l,t),(r,t),(R,b),(l,t),(R,b),(L,b)])
    uv=np.array(uv)
    xyz=np.column_stack(((uv[:,0]-cx)*width,offset-(uv[:,1]-cy)*height,np.full(len(uv),4.46)))
    return {'face':({},(xyz,uv))},{},False

def prepare(item,texture):
    frames=[]
    for at,key in item.get('faces',[[0,18]]):
        if key!='Mogu2' and (type(key)!=int or key not in TOP):
            raise ValueError('Use an even Part number from 2 to 110 or Mogu2')
        if frames and at<=frames[-1][0]:raise ValueError('Faces need increasing frames')
        path=ROOT/('Mogu2_diff.png' if key=='Mogu2' else f'Part{key}_diff.png')
        img=texture(path)
        frames.append((at,(geometry(img,key,item.get('fullFace',False)),img)))
    return None,frames,[]
