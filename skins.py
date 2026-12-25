"""Paints the bundled cast as standard 64 x 64 skins. Run: python skins.py --out assets/skins

All four are original designs. Change a palette below and rerun to make your own.
"""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image
def box(x,y,w,h,d):
    """Face rectangles of a skin cuboid: top, bottom, right, front, left, back."""
    return dict(top=(x+d,y,w,d),bottom=(x+d+w,y,w,d),right=(x,y+d,d,h),front=(x+d,y+d,w,h),left=(x+d+w,y+d,d,h),back=(x+2*d+w,y+d,w,h))
def limbs(slim):
    a=3 if slim else 4;return dict(head=box(0,0,8,8,8),hat=box(32,0,8,8,8),body=box(16,16,8,12,4),coat=box(16,32,8,12,4),armR=box(40,16,a,12,4),sleeveR=box(40,32,a,12,4),armL=box(32,48,a,12,4),sleeveL=box(48,48,a,12,4),legR=box(0,16,4,12,4),bootR=box(0,32,4,12,4),legL=box(16,48,4,12,4),bootL=box(0,48,4,12,4))
class Skin:
    def __init__(s,seed,slim=False):s.a=np.zeros((64,64,4),np.uint8);s.q=np.random.default_rng(seed);s.p=limbs(slim)
    def fill(s,part,rgb,sides='top bottom right front left back',y0=0,y1=12,var=9,fade=16):
        for f in sides.split():
            x,y,w,h=s.p[part][f];lo,hi=(0,h) if f in('top','bottom') else (y0,min(h,y1))
            for j in range(lo,hi):
                for i in range(w):k=s.q.integers(-var,var+1)-(fade*j/h if f not in('top','bottom') else 0)-(8 if f in('back','bottom') else 0);s.a[y+j,x+i]=[*np.clip(np.array(rgb)+k,0,255),255]
    def dots(s,part,face,rgb,*pts):
        x,y,w,h=s.p[part][face]
        for i,j in pts:s.a[y+j,x+i]=[*rgb,255]
    def art(s,part,face,colors,text,dy=0):
        x,y,_,_=s.p[part][face]
        for j,row in enumerate(text.split()):
            for i,c in enumerate(row):
                if c!='.':s.a[y+j+dy,x+i]=[*colors[c],255]
def common(s,skin,cloth,pants,boots,gloves):
    s.fill('head',skin,var=4,fade=4);s.fill('body',cloth)
    for k in 'RL':s.fill('arm'+k,cloth);s.fill('arm'+k,gloves,'right front left back bottom',y0=9);s.fill('leg'+k,pants);s.fill('leg'+k,boots,'right front left back bottom',y0=8)
def rime():
    s=Skin(3);ICE=(120,236,255);STEEL=(66,92,132);PLATE=(142,176,212);common(s,(196,214,232),(44,60,92),(38,50,78),(92,122,160),PLATE)
    s.fill('head',(226,238,248),'top right left back',var=8);s.fill('head',(226,238,248),'front',y1=2);s.art('head','front',dict(h=(226,238,248),w=(255,255,255),e=ICE,s=(168,190,214)),'hhhhhhhh hhh..hhh h......h ........ .we..ew. ........ ...ss... ........')
    for f in ('right','front','left','back'):s.fill('hat',STEEL,f,y1=3,var=6)
    s.fill('hat',PLATE,'top',var=6);s.dots('hat','front',ICE,(3,0),(4,0),(3,1),(4,1),(3,2),(4,2),(0,0),(7,0));s.dots('hat','right',ICE,(3,0),(4,0));s.dots('hat','left',ICE,(3,0),(4,0))
    s.fill('coat',PLATE,'front back',y1=7,var=7);s.fill('coat',STEEL,'right left',y1=8);s.art('coat','front',dict(c=ICE,d=STEEL),'d..cc..d ..cccc.. ...cc... d..cc..d d......d',1);s.art('coat','back',dict(c=ICE),'...cc... ..c..c.. .c....c. ..c..c.. ...cc...',1)
    for k in 'RL':s.fill('sleeve'+k,PLATE,'top right front left back',y1=5,var=7);s.dots('sleeve'+k,'front',ICE,(1,4),(2,4));s.fill('boot'+k,PLATE,'right front left back',y0=6,y1=9,var=6);s.dots('boot'+k,'front',ICE,(1,6),(2,6))
    return s
def vex():
    s=Skin(5,True);GLOW=(255,60,230);GOLD=(226,168,52);R=(46,24,74);common(s,(74,50,98),(40,20,64),(30,16,48),(22,12,34),(96,70,124))
    s.art('head','front',dict(e=GLOW,d=(34,18,50),w=(255,190,250)),'dddddddd dddddddd d......d dd....dd .ew..we. ........ ..d..d.. d......d')
    s.fill('hat',R,'top right left back',var=6);s.fill('hat',R,'front',y1=2,var=6);s.dots('hat','front',R,(0,2),(0,3),(0,4),(0,5),(0,6),(0,7),(7,2),(7,3),(7,4),(7,5),(7,6),(7,7),(1,2),(6,2));s.dots('hat','front',GOLD,(3,0),(4,0),(3,1),(4,1));s.dots('hat','right',GOLD,*[(7,j) for j in range(8)]);s.dots('hat','left',GOLD,*[(0,j) for j in range(8)])
    s.fill('coat',R,var=6);s.art('coat','front',dict(g=GOLD,m=GLOW,k=(20,10,32)),'g..gg..g .g.mm.g. ..gmmg.. ...gg... ...kk... gggggggg ...mm... ...kk... ...kk... ...kk... ...kk... g..gg..g');s.art('coat','back',dict(m=GLOW,g=GOLD),'........ ..mmmm.. .m....m. .m.gg.m. .m....m. ..mmmm.. ...mm... ...mm... ........ ........ ........ gggggggg')
    for k in 'RL':
        s.fill('sleeve'+k,R,'top right front left back',var=6);s.dots('sleeve'+k,'front',GOLD,*[(i,8) for i in range(3)]);s.dots('sleeve'+k,'right',GOLD,*[(i,8) for i in range(4)]);s.dots('sleeve'+k,'left',GOLD,*[(i,8) for i in range(4)]);s.dots('sleeve'+k,'back',GOLD,*[(i,8) for i in range(3)])
        s.fill('boot'+k,R,'right front left back',y1=8,var=6);s.dots('boot'+k,'front',GOLD,*[(i,7) for i in range(4)])
    return s
def volt():
    s=Skin(9,True);C=(40,240,255);Y=(255,214,40);K=(26,28,36);common(s,(226,178,146),(34,37,48),(40,43,56),(232,236,244),K)
    H=(36,196,186);s.fill('head',H,'top right left back',var=12);s.art('head','front',dict(h=H,H=(24,150,146),m=(170,110,92)),'hhHhhhHh hhhHhhhh h.h..h.h ........ ........ ........ ...mm... ........')
    s.fill('hat',(18,20,26),'right left',y0=3,y1=6,var=3);s.art('hat','front',dict(c=C,k=(18,20,26),w=(210,255,255)),'........ ........ ........ kccccwck kcccwcck kkkkkkkk');s.fill('hat',H,'back',y1=5,var=12);s.fill('hat',H,'top',var=14)
    s.fill('coat',K,var=5);s.art('coat','front',dict(c=C,y=Y,w=(236,240,248)),'c..ww..c c..ww..c .c.ww.c. ..cwwc.. ...cc... ...cc... yy.cc... yy.cc... ...cc... ...cc... cccccccc ........');s.art('coat','back',dict(y=Y,c=C),'c......c c...yy.c c..yy..c c.yyyy.c c...yy.c c..yy..c c.yy...c c......c c......c cccccccc')
    for k in 'RL':
        s.fill('sleeve'+k,K,'top right front left back',y1=9,var=5)
        for f,w in (('right',4),('left',4)):s.dots('sleeve'+k,f,C,*[(1,j) for j in range(9)]);s.dots('sleeve'+k,f,Y,*[(i,8) for i in range(w)])
        s.dots('leg'+k,'right' if k=='R' else 'left',C,*[(1,j) for j in range(8)]);s.fill('boot'+k,(238,242,250),'right front left back',y0=9,var=5);s.dots('boot'+k,'front',C,(0,11),(1,11),(2,11),(3,11));s.dots('boot'+k,'right',C,*[(i,11) for i in range(4)]);s.dots('boot'+k,'left',C,*[(i,11) for i in range(4)])
    return s
def kori():
    s=Skin(12,True);P=(255,150,186);W=(246,238,236);D=(30,24,40);RD=(196,36,52);common(s,(246,206,180),W,(58,48,84),(36,30,46),(246,206,180))
    H=(34,28,46);s.fill('head',H,'top right left back',var=7);s.art('head','front',dict(h=H,e=(150,54,104),w=(255,255,255),m=(210,110,112),b=(255,176,170)),'hhhhhhhh hhhhhhhh hh.hh.hh h......h .we..ew. b......b ...mm... ........')
    s.fill('hat',H,'top back',var=9);s.fill('hat',H,'right left',y1=6,var=9);s.dots('hat','front',H,(0,0),(1,0),(2,0),(5,0),(6,0),(7,0),(0,1),(7,1),(0,2),(7,2),(0,3),(7,3),(0,4),(7,4));s.dots('hat','right',P,(2,1),(3,1),(2,2),(3,2),(1,2),(4,1));s.dots('hat','top',P,(1,5),(2,5),(1,6))
    s.art('body','front',dict(d=D,r=RD,g=(232,180,70)),'d......d .d....d. ..d..d.. ...dd... ....d... ....d... ....d... rrrrrrrr rrrggrrr rrrrrrrr')
    for f in ('right','left','back'):s.fill('body',RD,f,y0=7,y1=10,var=6)
    s.art('body','back',dict(p=P,r=RD),'...pp... .p.pp.p. ..pppp.. .p.pp.p. ...pp...',1)
    for k in 'RL':
        s.fill('sleeve'+k,W,'top right front left back',y1=9,var=5);s.fill('sleeve'+k,P,'right front left back',y0=7,y1=9,var=10);s.dots('sleeve'+k,'right' if k=='R' else 'left',P,(1,3),(2,3),(1,4),(2,4),(3,2));s.dots('leg'+k,'front',P,(1,2),(2,5));s.dots('leg'+k,'right' if k=='R' else 'left',P,(1,4),(2,6),(1,1))
    return s
CAST=dict(rime=rime,vex=vex,volt=volt,kori=kori)
import sys
if __name__=='__main__':sys.modules['skins']=sys.modules['__main__']
import skins_plus  # 2.0 cast
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,default=Path('assets/skins'));args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    for n,fn in CAST.items():Image.fromarray(fn().a).save(args.out/f'{n}.png');print(args.out/f'{n}.png')
