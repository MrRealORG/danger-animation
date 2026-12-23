"""Particle presets for the native effects unit (fx.cpp).

A preset is a list of layers. Each layer is one emitter. Particles are a pure
function of scene time, so any frame can be rendered on its own and seeking
backwards gives the same picture.

    {"preset":"fire","at":[0,1,0],"from":0,"to":120,"scale":1.5}
    {"preset":"sparks","attach":{"actor":0,"bone":"handR"},"from":40,"to":48}
    {"preset":"magic","position":[[0,0,1,0],[60,4,3,0]],"color":[[1,0.2,0.4]]}

Every field in FIELDS can be overridden per entry. Colours are 0..1 and may go
above 1 to glow.
"""
import numpy as np

# Order matches struct Emitter in fx.cpp.
FIELDS=('kind add seed start duration rate count life lifeVar shape sx sy sz dx dy dz spread speed speedVar radial '
 'gravity drag wx wy wz turb turbFreq swirl size0 size1 size2 sizeVar stretch spin pixel collide bounce fadeIn fadeOut alpha '
 'soft c0 c1 c2 c3 c4 c5 c6 c7 c8 c9 c10 c11 wrap flicker path pathCount pathStart pathStep lit vary face floorY').split()
INDEX={k:i for i,k in enumerate(FIELDS)}
KINDS=dict(glow=0,pixel=1,smoke=2,flame=3,spark=4,ring=5,star=6,flake=7,petal=8,dot=9,bubble=10,rune=11,square=12,shard=13,confetti=14,
 heart=20,skull=21,note=22,coin=23,spike=24,bolt=25,plus=26,cross=27)
SHAPES=dict(point=0,sphere=1,ring=2,box=3,disc=4,shell=5)
DEFAULT=dict(kind='glow',add=1,rate=30,count=1e6,life=1,lifeVar=.3,shape='point',area=[0,0,0],dir=[0,1,0],spread=.3,speed=1,speedVar=.4,
 radial=0,gravity=0,drag=0,wind=[0,0,0],turb=0,turbFreq=1,swirl=0,size=[.1,.1,.02],sizeVar=.35,stretch=0,spin=0,pixel=0,collide=0,bounce=.35,
 fadeIn=.08,fadeOut=.4,alpha=1,soft=.25,colors=[[1,1,1]],wrap=0,flicker=0,lit=0,vary=0,floorY=-99)
HOT=[[1.9,1.5,.7],[1.8,.72,.12],[1.1,.22,.03],[.25,.05,.03]]
ICE=[[1.2,1.6,1.9],[.45,1.05,1.7],[.2,.5,1.3],[.1,.2,.7]]
VOID=[[1.6,.8,1.9],[.9,.22,1.6],[.42,.08,1.1],[.12,.02,.4]]
RED=[[1.9,.9,.7],[1.8,.14,.12],[1.1,.04,.08],[.3,.01,.03]]
GOLDEN=[[1.9,1.7,1.0],[1.8,1.2,.3],[1.4,.7,.1],[.5,.2,.02]]
SOUL=[[1.2,1.8,1.8],[.25,1.3,1.5],[.05,.7,1.0],[.02,.2,.4]]
TOXIC=[[1.5,1.9,.7],[.6,1.6,.15],[.2,.9,.08],[.05,.3,.05]]
def L(kind,**k):return dict(k,kind=kind)
def burst(kind,count,over=.02,**k):return dict(k,kind=kind,count=count,burst=over)
def flames(c,n=46):
    return [L('flame',rate=n,life=.75,shape='disc',area=[.24,.03,.24],speed=1.15,spread=.14,size=[.30,.27,.05],turb=.10,turbFreq=2.2,colors=c,alpha=.27,fadeIn=.12,fadeOut=.45,pixel=12),
      L('glow',rate=9,life=.6,shape='disc',area=[.12,.02,.12],speed=.5,size=[.62,.72,.4],colors=[c[1]],alpha=.20,flicker=.5)]
def embers(c,n=16,**k):
    return L('pixel',**dict(dict(rate=n,life=1.9,shape='disc',area=[.28,.05,.28],speed=1.3,spread=.42,turb=.34,turbFreq=1.7,size=[.022,.018,.004],colors=c[:3],alpha=1,flicker=.45),**k))
def puff(c,n=8,**k):
    return L('smoke',**dict(dict(add=0,rate=n,life=2.6,shape='disc',area=[.18,.02,.18],speed=.95,spread=.16,drag=.5,turb=.14,size=[.18,.44,.78],colors=c,alpha=.34,fadeIn=.25,fadeOut=.6,spin=.4,soft=.6,lit=.8),**k))
GREY=[[.40,.39,.40],[.24,.24,.26],[.16,.16,.18]]
def slam(c,dust):
    return [burst('spark',90,shape='ring',area=[.3,.04,.3],dir=[0,.7,0],radial=6.5,speed=2.6,spread=.5,gravity=11,life=.8,collide=1,bounce=.4,size=[.036,.030,.010],stretch=.34,colors=c),
      burst('smoke',34,add=0,shape='ring',area=[.5,.05,.5],dir=[0,.35,0],radial=4.6,speed=.7,drag=2.9,life=1.4,size=[.24,.55,.78],alpha=.46,colors=dust,lit=.8,soft=.6,fadeIn=.05,fadeOut=.7),
      burst('glow',3,life=.22,size=[1.6,2.2,2.6],speed=0,colors=[c[1]],alpha=.26,fadeIn=0),
      burst('pixel',46,shape='ring',area=[.5,.05,.5],dir=[0,1,0],radial=3.0,speed=4.4,gravity=13,life=1.1,collide=1,bounce=.3,size=[.045,.04,.02],colors=dust,add=0,lit=.7)]
def aura(c):
    return [L('flame',rate=44,life=.8,shape='ring',area=[.46,.05,.46],speed=2.1,spread=.08,size=[.30,.26,.04],turb=.10,colors=c,alpha=.20,pixel=10),
      L('spark',rate=26,life=.7,shape='ring',area=[.62,.05,.62],speed=3.6,spread=.05,size=[.018,.016,.004],stretch=.42,colors=c[:3]),
      L('pixel',rate=20,life=1.4,shape='ring',area=[.75,.1,.75],speed=1.2,spread=.2,swirl=2.2,size=[.028,.022,.006],colors=c[:3],flicker=.3)]
def weather(kind,n,area,**k):return L(kind,**dict(dict(rate=n,life=4,lifeVar=0,shape='box',area=area,wrap=1,speed=0,spread=0,fadeIn=0,fadeOut=0,sizeVar=.4,soft=.05),**k))

PRESETS={
 # fire and heat
 'fire':[*flames(HOT),embers(HOT),puff(GREY)],
 'campfire':[*flames(HOT,30),embers(HOT,9),puff(GREY,5,life=4,size=[.14,.42,.9])],
 'torch':[L('flame',rate=22,life=.45,area=[.03,.02,.03],shape='disc',speed=.55,spread=.12,size=[.10,.09,.02],colors=HOT,alpha=.8,pixel=8),embers(HOT,4,area=[.03,.02,.03],size=[.012,.01,.003],speed=.6)],
 'soul-fire':[*flames(SOUL),embers(SOUL,20)],
 'void-fire':[*flames(VOID),embers(VOID,20)],
 'red-fire':[*flames(RED),embers(RED,20)],
 'toxic-fire':[*flames(TOXIC),embers(TOXIC,18)],
 'frost-fire':[*flames(ICE),embers(ICE,24)],
 'embers':[embers(HOT,60,shape='box',area=[7,.4,7],life=4.5,speed=.8,turb=.8,turbFreq=.8,size=[.030,.024,.008])],
 'dragon-fire':[L('flame',add=.55,rate=150,life=.75,lifeVar=.25,dir=[0,0,1],speed=9,spread=.13,drag=1.2,turb=.22,turbFreq=1.4,size=[.14,.50,.80],colors=[[1.9,1.1,.18],[1.8,.50,.03],[1.2,.14,.01],[.28,.04,.02]],alpha=.42,pixel=14,fadeOut=.5),
   L('spark',rate=90,life=.9,dir=[0,0,1],speed=11,spread=.24,gravity=3,size=[.022,.02,.006],stretch=.22,colors=HOT[:3],collide=1),
   L('smoke',add=0,rate=30,life=1.4,dir=[0,0,1],speed=6.5,spread=.16,drag=1.4,size=[.2,.7,1.2],colors=[[.5,.22,.1],[.2,.17,.17],[.12,.12,.13]],alpha=.30,soft=.8,lit=.4,fadeIn=.3)],
 'frost-breath':[L('smoke',rate=90,life=.9,dir=[0,0,1],speed=8,spread=.12,drag=1.2,size=[.14,.55,.95],colors=ICE,alpha=.13,soft=.7),
   L('flake',rate=120,life=1.2,dir=[0,0,1],speed=9,spread=.24,drag=.8,gravity=1.5,size=[.05,.045,.02],spin=3,colors=ICE[:2]),
   L('spark',rate=70,life=.8,dir=[0,0,1],speed=11,spread=.2,size=[.018,.018,.005],stretch=.22,colors=ICE)],
 'lava-pops':[L('pixel',rate=9,life=1.4,shape='box',area=[5,.05,5],speed=4.2,spread=.3,gravity=8,size=[.075,.06,.03],colors=HOT[:3]),
   L('glow',rate=9,life=1.4,shape='box',area=[5,.05,5],speed=4.2,spread=.3,gravity=8,size=[.3,.22,.1],colors=[HOT[1]],alpha=.4)],
 # explosions and hits
 'explosion':[burst('smoke',64,shape='sphere',area=[.3,.3,.3],radial=5.4,dir=[0,.4,0],speed=1.2,drag=3.4,life=.85,size=[.28,.72,.62],colors=[[1.6,1.1,.45],[1.5,.55,.10],[.95,.18,.03],[.2,.03,.02]],alpha=.13,fadeOut=.6,fadeIn=.02,pixel=16,spin=.4,soft=.4),
   burst('smoke',46,add=0,shape='sphere',area=[.5,.5,.5],radial=3.6,dir=[0,1,0],speed=.9,drag=2.2,life=2.4,size=[.35,1.0,1.4],colors=[[.34,.2,.14],[.2,.18,.18],[.12,.12,.13]],alpha=.55,soft=.8,lit=.6,fadeIn=.12,fadeOut=.7,spin=.3),
   burst('spark',120,shape='point',radial=9,dir=[0,1,0],speed=2,spread=.7,gravity=9,life=1.2,size=[.030,.026,.008],stretch=.24,colors=HOT[:3],collide=1),
   burst('glow',2,life=.24,speed=0,size=[2.4,3.2,3.8],colors=[HOT[1]],fadeIn=0,alpha=.30),
   burst('pixel',50,radial=6,dir=[0,1,0],speed=2.4,spread=.6,gravity=12,life=1.5,size=[.06,.05,.03],add=0,colors=[[.18,.14,.12]],collide=1,lit=.7)],
 'nova':[burst('spark',150,shape='shell',area=[.2,.2,.2],radial=8,speed=0,drag=1.6,life=1.0,size=[.03,.026,.006],stretch=.30,colors=ICE[:3]),
   burst('star',26,shape='shell',area=[.4,.4,.4],radial=4,speed=0,drag=2,life=1.1,size=[.22,.18,.02],colors=ICE[:2]),
   burst('glow',2,life=.3,speed=0,size=[2.2,3.2,3.8],colors=[ICE[1]],fadeIn=0,alpha=.32)],
 'ground-slam':slam(HOT,[[.42,.36,.31],[.26,.23,.21]]),
 'frost-slam':slam(ICE,[[.75,.85,.95],[.5,.62,.78]]),
 'void-slam':slam(VOID,[[.35,.22,.5],[.2,.14,.32]]),
 'sparks':[L('spark',rate=140,life=.55,dir=[0,.7,0],speed=4.2,spread=.75,gravity=10,size=[.028,.024,.006],stretch=.30,colors=HOT[:3],collide=1)],
 'hit':[burst('spark',46,radial=0,dir=[0,.5,0],speed=5.6,spread=1.0,gravity=8,life=.5,size=[.040,.030,.008],stretch=.34,colors=GOLDEN[:3]),
   burst('star',3,speed=0,life=.18,size=[.9,1.2,.3],colors=[GOLDEN[0]],fadeIn=0,spin=2),burst('ring',1,speed=0,life=.26,lifeVar=0,size=[.2,.8,1.2],sizeVar=0,colors=[GOLDEN[0]],alpha=.7,fadeIn=0,fadeOut=.8)],
 'crimson-hit':[burst('spark',56,dir=[0,.5,0],speed=5.6,spread=1.0,gravity=8,life=.6,size=[.044,.034,.008],stretch=.34,colors=RED[:3]),
   burst('star',3,speed=0,life=.2,size=[1.0,1.4,.3],colors=[RED[0]],fadeIn=0,spin=2),burst('shard',18,add=1,dir=[0,.6,0],speed=4,spread=.9,gravity=9,life=.9,size=[.07,.06,.02],spin=9,colors=RED[1:3])],
 'electric':[L('spark',rate=70,life=.22,shape='sphere',area=[.4,.6,.4],dir=[0,0,0],spread=1,speed=3.4,size=[.02,.02,.005],stretch=.3,colors=[[1.6,1.9,1.9],[.35,1.1,1.9]]),
   L('bolt',rate=10,life=.16,shape='sphere',area=[.45,.7,.45],speed=.2,size=[.12,.13,.10],colors=[[.7,1.5,1.9]],fadeIn=0),
   L('glow',rate=8,life=.2,shape='sphere',area=[.3,.5,.3],speed=0,size=[.4,.5,.3],colors=[[.2,.7,1.8]],alpha=.3,flicker=.7)],
 'shatter-ice':[burst('shard',90,shape='box',area=[.45,.45,.45],dir=[0,.6,0],speed=3.4,spread=.8,radial=1.6,gravity=9.5,life=1.3,size=[.08,.07,.03],spin=8,colors=ICE[:3],collide=1,alpha=.9),
   burst('smoke',26,add=1,shape='box',area=[.4,.4,.4],radial=2,speed=.4,drag=2.5,life=1.1,size=[.2,.55,.8],colors=[[.3,.45,.6]],alpha=.25,soft=.6),burst('star',14,shape='box',area=[.5,.5,.5],radial=2,speed=.3,drag=2,life=.7,size=[.2,.14,.02],colors=[ICE[0]])],
 'debris-dust':[burst('smoke',22,add=0,shape='box',area=[.4,.4,.4],radial=1.6,speed=.5,drag=2,life=1.3,size=[.2,.5,.75],colors=[[.5,.46,.4],[.32,.3,.28]],alpha=.42,lit=.8,soft=.6)],
 # magic
 'magic':[L('star',rate=26,life=1.0,shape='sphere',area=[.3,.3,.3],speed=.5,spread=.8,size=[.03,.13,.01],spin=1.5,colors=[[1.7,1.0,1.9],[.8,.35,1.8],[.3,.4,1.8]]),
   L('pixel',rate=50,life=1.1,shape='sphere',area=[.25,.25,.25],speed=.6,spread=.8,turb=.3,size=[.022,.02,.004],colors=[[1.7,1.0,1.9],[.5,.4,1.8]]),L('glow',rate=10,life=.5,speed=0,size=[.5,.6,.3],colors=[[.5,.2,1.4]],alpha=.28)],
 'enchant':[L('rune',rate=26,life=1.7,shape='ring',area=[1.1,.2,1.1],dir=[0,1,0],speed=.8,spread=.05,swirl=1.0,size=[.05,.055,.02],colors=[[.9,1.5,1.9],[.45,.55,1.9]],alpha=.55),
   L('pixel',rate=22,life=1.2,shape='ring',area=[1.1,.1,1.1],speed=.9,swirl=1.4,size=[.016,.014,.004],colors=[[.6,.9,1.9]])],
 'charge':[L('spark',rate=95,life=.6,lifeVar=.15,shape='shell',area=[1.7,1.7,1.7],radial=-2.8,speed=0,size=[.008,.022,.03],stretch=.26,colors=[[.3,.6,1.8],[.8,1.4,1.9],[1.9,1.9,1.9]],fadeIn=.3,fadeOut=.08),
   L('glow',rate=14,life=.4,speed=0,size=[.3,.5,.3],colors=[[.4,.9,1.9]],alpha=.5,flicker=.4)],
 'red-charge':[L('spark',rate=110,life=.6,lifeVar=.15,shape='shell',area=[1.9,1.9,1.9],radial=-3.1,speed=0,size=[.008,.024,.032],stretch=.26,colors=[[1.5,.05,.1],[1.9,.4,.2],[1.9,1.6,1.2]],fadeIn=.3,fadeOut=.08),
   L('glow',rate=14,life=.4,speed=0,size=[.35,.6,.35],colors=[[1.9,.25,.12]],alpha=.5,flicker=.4)],
 'aura-red':aura(RED),'aura-gold':aura(GOLDEN),'aura-ice':aura(ICE),'aura-void':aura(VOID),'aura-toxic':aura(TOXIC),
 'heal':[L('plus',rate=11,life=1.4,shape='ring',area=[.55,.4,.55],speed=.9,spread=.05,size=[.05,.085,.03],colors=[[.5,1.8,.6],[.15,1.1,.35]]),
   L('pixel',rate=30,life=1.3,shape='ring',area=[.6,.1,.6],speed=1.2,swirl=2.4,size=[.02,.018,.004],colors=[[.8,1.9,.7],[.1,1.1,.3]])],
 'portal':[L('pixel',rate=90,life=1.1,shape='shell',area=[1.5,1.7,.5],radial=-1.4,speed=0,swirl=.6,size=[.035,.03,.006],colors=VOID[:3]),
   L('spark',rate=26,life=.7,shape='ring',area=[1.2,1.2,.1],radial=1.6,speed=.4,size=[.018,.016,.004],stretch=.3,colors=VOID[:2])],
 'black-hole':[L('spark',rate=170,life=1.5,lifeVar=.2,shape='ring',area=[3.2,.12,3.2],radial=-1.9,speed=0,swirl=2.6,size=[.02,.026,.02],stretch=.16,colors=[[.8,.2,1.6],[1.7,.7,1.0],[1.9,1.5,.9]],fadeIn=.25),
   L('pixel',rate=60,life=2,shape='ring',area=[3.6,.3,3.6],radial=-1.6,speed=0,swirl=2.0,size=[.03,.026,.01],colors=VOID[:3])],
 'galaxy':[L('pixel',rate=170,life=5,shape='disc',area=[2.6,.06,2.6],speed=0,swirl=.55,size=[.012,.018,.01],colors=[[.5,.7,1.9],[1.4,.8,1.8],[1.9,1.5,1.0]],flicker=.5,vary=.4),
   L('glow',rate=16,life=2.4,shape='disc',area=[1.2,.04,1.2],speed=0,swirl=.6,size=[.3,.5,.3],colors=[[.5,.25,1.2]],alpha=.14)],
 'teleport':[burst('pixel',150,over=.35,shape='box',area=[.32,.95,.32],dir=[0,1,0],speed=1.6,spread=.12,life=.9,size=[.055,.045,.004],colors=[[.9,1.7,1.9],[.35,.6,1.9],[.8,.2,1.6]]),
   burst('ring',2,over=.15,speed=0,life=.4,size=[.2,1.0,1.7],colors=[[.5,1.1,1.9]],alpha=.6,fadeIn=0)],
 'level-up':[burst('star',60,over=.7,shape='ring',area=[.6,.1,.6],speed=2.6,spread=.1,swirl=2.4,drag=.6,life=1.4,size=[.03,.14,.01],colors=GOLDEN[:3]),
   burst('spark',46,over=.4,shape='ring',area=[.7,.05,.7],speed=5,spread=.04,life=.8,size=[.02,.02,.005],stretch=.4,colors=GOLDEN[:2])],
 'poison':[L('bubble',rate=11,life=1.6,shape='disc',area=[.5,.05,.5],speed=.7,size=[.03,.075,.09],colors=[[.6,1.7,.3]],alpha=.8,fadeOut=.1),puff([[.25,.6,.12],[.15,.36,.1]],14,alpha=.24,size=[.2,.45,.7],lit=.4)],
 'skulls':[L('skull',rate=6,life=2,shape='disc',area=[.6,.1,.6],speed=.7,size=[.05,.12,.10],colors=[[1.5,.3,.4],[.7,.1,.6]],alpha=.85),L('smoke',rate=12,life=1.6,shape='disc',area=[.5,.05,.5],speed=.6,size=[.2,.45,.6],colors=[[.35,.03,.14]],alpha=.24)],
 'wings-dust':[L('star',rate=22,life=1.4,shape='box',area=[1.2,.5,.2],dir=[0,-1,0],speed=.4,spread=.3,size=[.02,.07,.01],colors=GOLDEN[:2])],
 # weather and nature
 'rain':[weather('spark',950,[9,7,9],life=4,wind=[-1.2,-15,0],size=[.011,.011,.011],stretch=.085,colors=[[.78,.90,1.12]],alpha=.40,sizeVar=.2)],
 'storm-rain':[weather('spark',1700,[10,7,10],wind=[-4.2,-18,1],size=[.012,.012,.012],stretch=.085,colors=[[.78,.92,1.15]],alpha=.42,sizeVar=.2)],
 'splash':[L('spark',rate=260,life=.26,shape='box',area=[7,.01,7],dir=[0,1,0],speed=1.5,spread=.5,gravity=9,size=[.018,.014,.005],stretch=.22,colors=[[.8,.95,1.25]],alpha=.6)],
 'snow':[weather('dot',620,[9,6,9],wind=[.3,-1.15,.15],turb=.4,turbFreq=.6,size=[.022,.022,.022],colors=[[1,1,1.05]],alpha=.85,add=0,soft=.2,life=8)],
 'blizzard':[weather('dot',1500,[9,6,9],wind=[7.5,-2.6,1.2],turb=.5,size=[.020,.020,.020],stretch=.10,colors=[[1,1,1.05]],alpha=.6,add=0),weather('smoke',16,[9,5,9],wind=[5,-.5,.5],size=[1.6,1.6,1.6],colors=[[.7,.8,.95]],alpha=.09,soft=2,life=5)],
 'snowflakes':[weather('flake',90,[6,5,6],wind=[.25,-.7,.1],turb=.4,turbFreq=.6,size=[.065,.065,.065],spin=.8,colors=[[1.1,1.35,1.6]],alpha=.75,life=8)],
 'ash':[weather('pixel',170,[8,6,8],wind=[.5,-.45,.2],turb=.6,turbFreq=.7,size=[.018,.018,.018],colors=[[.45,.42,.42]],alpha=.8,add=0,life=8),weather('pixel',70,[8,6,8],wind=[.4,.55,.1],turb=.7,turbFreq=.8,size=[.017,.017,.017],colors=[[1.9,.6,.1]],flicker=.7,life=8)],
 'leaves':[weather('petal',26,[7,5,7],wind=[1.2,-1.0,.3],turb=.7,turbFreq=.6,size=[.07,.07,.07],spin=1.6,colors=[[.62,.36,.08]],vary=.35,add=0,lit=.8,life=8)],
 'sakura':[weather('petal',68,[7,5,7],wind=[.9,-.75,.2],turb=.8,turbFreq=.5,size=[.055,.055,.055],spin=1.5,colors=[[1.0,.62,.76]],vary=.10,add=0,lit=.55,life=9)],
 'fireflies':[weather('glow',16,[6,2.4,6],wind=[.1,.05,0],turb=1.0,turbFreq=.7,size=[.075,.075,.075],colors=[[1.2,1.7,.4]],flicker=.95,life=9),weather('pixel',16,[6,2.4,6],wind=[.1,.05,0],turb=1.0,turbFreq=.7,size=[.014,.014,.014],colors=[[1.8,1.9,.8]],flicker=.6,life=9)],
 'motes':[weather('glow',70,[5,3,5],wind=[.12,.04,.05],turb=.5,turbFreq=.5,size=[.018,.018,.018],colors=[[1.5,1.25,.8]],alpha=.5,flicker=.8,life=9)],
 'sandstorm':[weather('smoke',26,[9,4,9],wind=[7,0,1],size=[1.5,1.5,1.5],colors=[[.72,.52,.30]],alpha=.15,soft=2,add=0,life=5),weather('pixel',800,[9,4,9],wind=[10,-.6,1],size=[.014,.014,.014],stretch=.05,colors=[[.9,.7,.42]],alpha=.7,add=0)],
 'fog-bank':[L('smoke',add=0,rate=5,life=7,shape='box',area=[7,.25,7],speed=.05,spread=.4,size=[1.0,1.9,2.2],colors=[[.62,.68,.78]],alpha=.13,fadeIn=.35,fadeOut=.4,soft=1.6,lit=.6)],
 'tornado':[L('smoke',add=0,rate=80,life=1.9,shape='ring',area=[.35,.05,.35],radial=.9,speed=2.6,spread=.05,swirl=6,size=[.2,.4,.62],colors=[[.86,.80,.72],[.62,.58,.54]],alpha=.42,lit=.7,soft=.5),
   L('pixel',add=0,rate=70,life=1.7,shape='ring',area=[.4,.05,.4],radial=1.1,speed=2.9,swirl=7,size=[.05,.045,.03],colors=[[.4,.32,.22]],lit=.8)],
 'geyser':[L('spark',rate=240,life=1.4,shape='disc',area=[.12,.02,.12],speed=8,spread=.10,gravity=9.5,size=[.04,.05,.03],stretch=.09,colors=[[.6,.95,1.4]],alpha=.5),L('smoke',rate=30,life=1.5,shape='disc',area=[.2,.02,.2],speed=4,drag=1,spread=.1,size=[.2,.55,.9],colors=[[.4,.5,.6]],alpha=.18,soft=.6)],
 'bubbles':[L('bubble',rate=16,life=2.8,shape='disc',area=[.9,.1,.9],speed=.8,spread=.15,turb=.25,size=[.02,.07,.085],colors=[[.7,1.3,1.7]],alpha=.85,fadeOut=.06)],
 # celebration and feedback
 'confetti':[burst('confetti',170,over=.12,dir=[0,1,0],speed=7,spread=.42,drag=1.5,gravity=3.4,life=3.0,size=[.05,.05,.05],spin=5,colors=[[1,1,1]],vary=.95,add=0,turb=.3,fadeOut=.15)],
 'fireworks':[burst('spark',210,over=0,shape='point',radial=6,speed=0,drag=1.5,gravity=2.4,life=1.6,lifeVar=.2,size=[.060,.052,.014],stretch=.22,colors=[[1.9,1.8,1.5],[1.9,.4,.5],[.7,.2,1.6]],flicker=.25),burst('glow',2,over=0,speed=0,life=.22,size=[.7,1.1,1.3],colors=[[1.6,1.2,1.2]],fadeIn=0,alpha=.4)],
 'hearts':[L('heart',rate=7,life=1.7,shape='disc',area=[.45,.1,.45],speed=.9,spread=.12,size=[.03,.10,.08],colors=[[1.7,.25,.45],[1.5,.1,.3]],turb=.12)],
 'notes':[L('note',rate=6,life=1.6,shape='disc',area=[.55,.2,.55],speed=.9,spread=.15,size=[.05,.10,.08],colors=[[1.1,1.1,1.1]],vary=.8,turb=.15)],
 'coins':[burst('coin',34,over=.2,dir=[0,1,0],speed=4.6,spread=.42,gravity=9,life=1.7,size=[.08,.08,.08],colors=GOLDEN[:2],collide=1,bounce=.55)],
 'stars':[L('star',rate=20,life=1.2,shape='sphere',area=[.7,.7,.7],speed=.15,size=[.02,.16,.01],colors=[[1.9,1.8,1.4]],spin=.6)],
 'speed-wind':[L('spark',rate=70,life=.5,shape='box',area=[2.6,1.6,1],dir=[0,0,-1],spread=.02,speed=16,size=[.010,.010,.006],stretch=.10,colors=[[1.2,1.3,1.5]],alpha=.4)],
 'footsteps':[L('smoke',add=0,rate=15,life=.7,shape='disc',area=[.16,.02,.16],speed=.4,spread=.4,drag=1.4,size=[.06,.15,.2],colors=[[.55,.48,.38]],alpha=.32,lit=.8)],
 'neon-trail':[L('pixel',rate=80,life=.8,shape='sphere',area=[.12,.4,.12],speed=.2,spread=.4,size=[.045,.035,.004],colors=[[.4,1.8,1.9],[1.7,.2,1.6]])],
 'glitch-cubes':[L('square',rate=36,life=.3,shape='box',area=[.6,1.0,.6],speed=0,size=[.09,.07,.05],sizeVar=.7,colors=[[.3,1.8,1.9],[1.9,.2,1.2]],alpha=.7,flicker=.8,fadeIn=0)],
 'drip':[L('pixel',rate=5,life=1.1,shape='box',area=[2,.02,2],dir=[0,-1,0],speed=.1,gravity=9,size=[.03,.026,.02],colors=[[.4,.7,1.3]],collide=1)],
}
# Lamps that come with a preset, so an effect lights the set around it.
LAMPS={'fire':([1.9,.78,.24],1.3,7),'campfire':([1.9,.78,.24],1.1,7),'torch':([1.9,.85,.32],.62,5),'soul-fire':([.25,1.3,1.6],1.2,7),'void-fire':([1.1,.3,1.8],1.2,7),'red-fire':([1.9,.18,.16],1.3,7),
 'toxic-fire':([.6,1.7,.2],1.1,7),'frost-fire':([.4,1.0,1.8],1.2,7),'magic':([.8,.35,1.8],.6,5),'charge':([.4,.95,1.9],1.1,7),'red-charge':([1.9,.25,.15],1.2,7),'portal':([.75,.2,1.6],1.1,7),
 'aura-red':([1.9,.16,.14],1.0,6),'aura-gold':([1.9,1.2,.3],1.0,6),'aura-ice':([.4,1.0,1.8],1.0,6),'aura-void':([.8,.2,1.7],1.0,6),'aura-toxic':([.5,1.6,.2],.9,6),'electric':([.3,.9,1.9],1.0,6)}
FLASHES={'explosion':([1.9,.95,.35],3.2,13),'nova':([.6,1.2,1.9],2.8,12),'ground-slam':([1.9,.8,.25],2.3,9),'frost-slam':([.5,1.1,1.9],2.0,9),'void-slam':([.9,.25,1.9],2.2,9),'hit':([1.9,1.4,.7],2.2,6),
 'crimson-hit':([1.9,.2,.18],2.6,6),'fireworks':([1.6,.5,.9],2.5,16),'teleport':([.5,1.1,1.9],2,6),'shatter-ice':([.4,1.0,1.9],1.6,6)}

def ramp(colors):
    c=np.atleast_2d(np.asarray(colors,float));x=np.linspace(0,1,len(c)) if len(c)>1 else np.array([0.])
    return [float(np.interp(k/3,x,c[:,j])) for k in range(4) for j in range(3)]

def rows(entry,seed,fps,horizon):
    """Compile one scene entry into emitter rows. Position data is attached later."""
    name=entry.get('preset');layers=PRESETS.get(name) if name else [{}]
    if layers is None:raise ValueError('Unknown particle preset '+str(name))
    known=set(DEFAULT)|{'count','burst'};extra={k:v for k,v in entry.items() if k in known and k!='rate'}
    scale=entry.get('scale',1);gain=entry.get('amount',1);start=entry.get('from',entry.get('frame',0))/fps
    stop=entry.get('to',horizon)/fps;out=[]
    for j,layer in enumerate(layers):
        d={**DEFAULT,**layer,**extra}
        if 'color' in entry:d['colors']=entry['color'] if isinstance(entry['color'][0],(list,tuple)) else [entry['color']]
        if 'rate' in entry:d['rate']=entry['rate'] if not name else d['rate']*entry['rate']
        v=dict.fromkeys(FIELDS,0.);wrap=d['wrap']
        s=1 if wrap else scale
        v.update({k:float(d[k]) for k in ('add','life','lifeVar','spread','speedVar','drag','turbFreq','swirl','sizeVar','stretch','spin','pixel','collide','bounce','fadeIn','fadeOut','alpha','wrap','flicker','lit','vary','floorY')})
        v.update(kind=KINDS[d['kind']] if isinstance(d['kind'],str) else d['kind'],shape=SHAPES[d['shape']],seed=(entry.get('seed',seed)*131+j*17)%99991,start=start,speed=d['speed']*s,radial=d['radial']*s,gravity=d['gravity']*s**.5,turb=d['turb']*s,soft=d['soft']*s,stretch=d['stretch']/max(s,.01))
        area=d['area'];v.update(zip(('sx','sy','sz'),[max(1e-3,a*s) for a in area]));v.update(zip(('dx','dy','dz'),d['dir']));v.update(zip(('wx','wy','wz'),d['wind']))
        v.update(zip(('size0','size1','size2'),[z*(entry.get('size_scale',1) if wrap else s) for z in d['size']]) if len(d['size'])==3 else ())
        v.update(zip(['c%d'%i for i in range(12)],ramp(d['colors'])))
        if 'burst' in d:v.update(duration=-float(d['burst']),count=round(d['count']*gain),rate=1)
        else:
            v.update(duration=max(.01,stop-start),rate=max(.01,d['rate']*gain),count=d['count'])
            if wrap or entry.get('prewarm'):v['start']-=d['life'];v['duration']+=d['life']*2
        out.append([v[k] for k in FIELDS])
    return out

def lamps(entry,t,fps,horizon,at):
    """Light emitted by an effect at scene frame t, or None."""
    if entry.get('light')==0:return None
    name=entry.get('preset');start=entry.get('from',entry.get('frame',0));s=entry.get('scale',1)
    if name in FLASHES:
        color,power,radius=FLASHES[name];age=(t-start)/fps
        if not 0<=age<.6:return None
        k=(1-age/.6)**2.6
    elif name in LAMPS:
        color,power,radius=LAMPS[name];stop=entry.get('to',horizon)
        if not start<=t<=stop+4:return None
        k=min(1,(t-start+1)/6,(stop+5-t)/5)*(.86+.09*np.sin(t*.9+start)+.07*np.sin(t*2.3))
    else:return None
    if 'color' in entry:
        c=np.atleast_2d(entry['color']).astype(float);color=c[min(1,len(c)-1)]
    return [*at,*(np.array(color)*power*k*entry.get('light',1)),radius*max(.6,s**.5)]
