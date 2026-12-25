"""Danger Animation 2.0 | six more cast members, painted with the tools in skins.py."""
from skins import Skin,common,CAST
def ember():
    s=Skin(21,True);F=(255,120,28);Y=(255,206,70);R=(120,22,20);D=(38,14,18);common(s,(226,166,128),(92,20,22),(44,20,26),(26,14,18),(60,18,20))
    s.fill('head',F,'top right left back',var=22);s.art('head','front',dict(h=F,y=Y,e=(255,220,90),w=(255,255,240),m=(150,70,60)),'hhyhhhyh hyhhyhhh h.h..h.h ........ .we..ew. ........ ...mm... ........')
    s.fill('hat',F,'back',y1=6,var=26);s.dots('hat','front',Y,(1,0),(4,0),(6,0),(0,1),(7,1),(0,2),(7,3));s.fill('hat',F,'top',var=30);s.fill('hat',F,'right left',y1=4,var=24)
    s.fill('coat',R,var=8);s.art('coat','front',dict(f=F,y=Y,d=D),'d..yy..d d.fyyf.d ..fyyf.. ...ff... ........ dddyyddd ........ ..f..f.. .f....f. f..ff..f .fyffyf. fyyffyyf')
    s.art('coat','back',dict(f=F,y=Y),'........ ...f.... ..ff.f.. ..fyff.. .fyyyf.. .fyyyff. ..fyff.. ...ff... ........ f..ff..f .fyffyf. fyyffyyf')
    for k in 'RL':
        s.fill('sleeve'+k,R,'top right front left back',var=8);s.dots('sleeve'+k,'front',Y,(0,9),(1,9),(2,9));s.dots('sleeve'+k,'front',F,(0,8),(2,8),(1,7));s.dots('boot'+k,'front',F,(0,11),(1,10),(2,11),(3,10),(1,11),(3,11))
    return s
def nova():
    s=Skin(22);W=(226,231,240);G=(92,102,124);B=(40,150,255);A=(246,170,52);R=(232,48,52);common(s,(236,196,164),W,(208,214,226),(74,82,102),(74,82,102))
    s.art('head','front',dict(e=(60,110,190),w=(255,255,255),m=(190,110,96),h=(92,58,36)),'hhhhhhhh hh.hhhhh ........ ........ .we..ew. ........ ...mm... ........');s.fill('head',(92,58,36),'top right left back',var=8)
    s.fill('hat',W,'top right left back bottom',var=5);s.art('hat','front',dict(w=W,a=A,l=(255,226,150),d=(176,108,26)),'wwwwwwww waaaaaaw wallaaaw walaaaaw waaaaadw waaaaddw waaadddw wwwwwwww');s.dots('hat','right',R,(3,3),(4,3),(3,4),(4,4));s.dots('hat','left',R,(3,3),(4,3),(3,4),(4,4))
    s.fill('coat',W,'front back right left',y1=8,var=4);s.art('coat','front',dict(g=G,b=B,r=R,y=A),'........ .gggggg. .gbbrrg. .gbbyyg. .gggggg. ........ ........ ........',1);s.art('coat','back',dict(g=G,b=B),'gggggggg g......g g.gbbg.g g.gbbg.g g......g g.gggg.g g......g gggggggg')
    for k in 'RL':
        s.fill('sleeve'+k,W,'top right front left back',y1=9,var=4)
        for f,n in (('front',4),('right',4),('left',4),('back',4)):s.dots('sleeve'+k,f,R,*[(i,3) for i in range(n)]);s.dots('boot'+k,f,B,*[(i,7) for i in range(n)])
    return s
def hollow():
    s=Skin(23);BO=(222,216,196);DK=(18,16,24);G=(90,255,226);common(s,BO,(26,24,34),(24,22,32),(16,14,22),(196,190,170))
    s.art('head','front',dict(k=(14,12,18),g=G,b=(184,176,154)),'........ ........ ........ .kk..kk. .kg..gk. ...kk... .b.bb.b. .kbkbkb.');s.fill('head',BO,'top right left back',var=6)
    s.fill('hat',DK,'top right left back',var=5);s.fill('hat',DK,'front',y1=2,var=5);s.dots('hat','front',DK,*[(0,j) for j in range(8)],*[(7,j) for j in range(8)],(1,2),(6,2))
    s.art('body','front',dict(b=BO,k=(12,10,16)),'kk.bb.kk k.bbbb.k kb.bb.bk k.bbbb.k kb.bb.bk k..bb..k k.bbbb.k kk.bb.kk');s.fill('coat',DK,'back right left',var=5);s.art('coat','front',dict(k=DK),'kk....kk k......k k......k k......k k......k k......k k......k kk....kk kkk..kkk kkkkkkkk kkkkkkkk k.kk.kkk')
    s.art('coat','back',dict(g=(50,160,146)),'........ ...gg... ..g..g.. ..g..g.. ...gg... ...gg... ..gggg.. ...gg...',1)
    for k in 'RL':s.fill('sleeve'+k,DK,'top right front left back',y1=8,var=5);s.dots('sleeve'+k,'front',DK,(0,8),(2,8),(1,9));s.fill('boot'+k,DK,'right front left back',y1=10,var=5)
    return s
def sable():
    s=Skin(24);K=(24,25,32);R=(206,28,40);M=(78,84,98);common(s,(230,186,152),K,(20,21,28),(14,14,18),(40,42,52));s.fill('head',K,'top right left back',var=5);s.fill('head',K,'front',y1=3,var=5);s.fill('head',K,'front',y0=5,y1=8,var=5);s.dots('head','front',(255,255,255),(1,4),(6,4));s.dots('head','front',(120,20,28),(2,4),(5,4))
    s.fill('hat',R,'right left back',y0=1,y1=3,var=8);s.dots('hat','front',R,*[(i,1) for i in range(8)],*[(i,2) for i in range(8)]);s.dots('hat','front',M,(3,1),(4,1),(3,2),(4,2),(2,1),(5,1));s.dots('hat','back',R,(3,3),(4,3),(3,4),(5,4),(2,5),(5,5),(2,6))
    s.art('coat','front',dict(r=R,m=M,k=(12,12,16)),'k......k .k....k. ..k..k.. ...kk... ...kk... ........ ........ rrrrrrrr rrrmmrrr ........ .r...... .r......');s.fill('coat',R,'right left back',y0=7,y1=9,var=6);s.art('coat','back',dict(r=R),'...rr... ..r..r.. .r.rr.r. ..r..r.. ...rr...',1)
    for k in 'RL':
        s.fill('sleeve'+k,M,'right front left back',y0=6,y1=10,var=9);s.dots('sleeve'+k,'front',R,*[(i,7) for i in range(4)]);s.fill('boot'+k,M,'right front left back',y0=6,y1=9,var=9)
    return s
def aurum():
    s=Skin(25);G=(240,186,62);D=(168,112,24);B=(34,66,168);W=(240,240,246);H=(126,72,34);common(s,(232,186,150),G,(196,142,40),D,G);s.fill('head',H,'top right left back',var=8);s.art('head','front',dict(h=H,w=(255,255,255),e=(40,90,60)),'hhhhhhhh h.hhhh.h ........ ........ .we..ew. h......h hhh..hhh hhhhhhhh')
    s.dots('hat','front',H,(1,7),(2,7),(3,7),(4,7),(5,7),(6,7),(0,6),(7,6));s.fill('coat',G,'front back right left',y1=9,var=10);s.art('coat','front',dict(b=B,d=D,w=W),'dd....dd dbbbbbbd .bwbbwb. .bwwwwb. .bbwwbb. ..bbbb.. ...bb... d......d dddddddd');s.art('coat','back',dict(b=B,w=W),'bbbbbbbb bbbbbbbb bbbwwbbb bbwbbwbb bbwbbwbb bbbwwbbb bbbbbbbb bbbbbbbb bbbbbbbb bbbbbbbb bbbbbbbb bwbwbwbw')
    for k in 'RL':s.fill('sleeve'+k,G,'top right front left back',y1=4,var=12);s.dots('sleeve'+k,'front',B,(0,4),(1,4),(2,4),(3,4));s.fill('sleeve'+k,D,'right front left back',y0=8,y1=11,var=10);s.fill('boot'+k,G,'right front left back',y0=3,y1=6,var=12);s.fill('boot'+k,G,'right front left back',y0=9,y1=12,var=12)
    return s
def moss():
    s=Skin(26,True);L=(84,146,52);DL=(48,92,34);BR=(96,66,40);Y=(196,255,96);common(s,(150,176,120),BR,(72,52,34),(48,36,26),(110,140,84));s.fill('head',L,'top right left back',var=20);s.art('head','front',dict(l=L,d=DL,e=Y,k=(30,44,22),m=(84,106,64)),'ldlldlld lldl.dll l.l..l.l ........ .ke..ek. ........ ...mm... ........')
    s.fill('hat',DL,'top',var=26);s.fill('hat',L,'right left back',y1=5,var=24);s.dots('hat','front',L,(0,0),(2,0),(5,0),(7,0),(0,1),(7,1),(0,3),(7,2));s.dots('hat','back',L,(1,6),(3,7),(4,6),(6,7),(2,5));s.dots('hat','top',(255,150,190),(2,2),(5,4));s.dots('hat','top',(255,230,110),(6,1),(1,6))
    s.fill('coat',DL,'top front back right left',y1=5,var=18);s.art('coat','front',dict(l=L,y=Y,b=(60,42,26)),'l..l..l. .l.ll.l. ..lyyl.. ...ll... ........ ........ bbbbbbbb ...yy... ........ .l....l. l.l..l.l');s.art('coat','back',dict(l=L,y=Y),'........ ...l.... ..lll... .lllll.. ..lyl... ...l.... ...l....')
    for k in 'RL':s.fill('sleeve'+k,DL,'top right front left back',y1=4,var=20);s.dots('sleeve'+k,'front',L,(0,5),(2,6),(1,8));s.dots('sleeve'+k,'right',L,(1,6),(2,5),(0,9));s.dots('boot'+k,'front',L,(0,9),(2,8),(3,10));s.dots('leg'+k,'right' if k=='R' else 'left',Y,(1,3),(2,6))
    return s
CAST.update(ember=ember,nova=nova,hollow=hollow,sable=sable,aurum=aurum,moss=moss)
