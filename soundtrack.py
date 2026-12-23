"""Original synth score and effects, generated from a cut list with numpy. No samples are used.

Effects are placed from the particle events in each scene, so an explosion in the
JSON is also an explosion on the audio track.
"""
import json,wave
import numpy as np
SR=44100;A4=440.
def hz(n):return A4*2**((n-69)/12)
def t_(d):return np.arange(int(d*SR))/SR
def shape(x,lo=0,hi=1e9,order=4):
    """Zero-phase band shaping in the frequency domain."""
    n=len(x);f=np.fft.rfftfreq(n,1/SR);X=np.fft.rfft(x)
    if hi<SR/2:X/=np.sqrt(1+(f/hi)**(2*order))
    if lo>0:X*=1/np.sqrt(1+(lo/np.maximum(f,1e-3))**(2*order))
    return np.fft.irfft(X,n)
def saw(f,d,detune=0.,phase=0.):
    t=t_(d);p=(t*f*(1+detune)+phase)%1;dt=f/SR;y=2*p-1;a=p<dt;b=p>1-dt;q=p[a]/dt;y[a]-=q+q-q*q-1;q=(p[b]-1)/dt;y[b]-=q*q+q+q+1;return y
def env(d,a=.005,r=.05,curve=0):
    t=t_(d);e=np.minimum(1,t/max(a,1e-4))*np.clip((d-t)/max(r,1e-4),0,1);return e*np.exp(-curve*t)
class Mix:
    def __init__(m,seconds):m.n=int(seconds*SR);m.bus={k:np.zeros((m.n,2)) for k in ('drums','bass','pad','lead','fx')};m.kicks=[]
    def add(m,bus,x,at,gain=1.,pan=0.):
        i=int(at*SR)
        if i>=m.n:return
        if i<0:x=x[-i:];i=0
        x=x[:m.n-i];m.bus[bus][i:i+len(x),0]+=x*gain*np.sqrt(.5*(1-pan));m.bus[bus][i:i+len(x),1]+=x*gain*np.sqrt(.5*(1+pan))
Q=np.random.default_rng(7)
def kick():t=t_(.42);return np.sin(2*np.pi*(46*t+ (150/38)*(1-np.exp(-38*t))/1.0))*np.exp(-7.5*t)*1.0+shape(Q.normal(size=len(t)),2500)*np.exp(-160*t)*.25
def snare():t=t_(.34);return shape(Q.normal(size=len(t)),900,9500)*np.exp(-15*t)*.62+np.sin(2*np.pi*(188*t+3*(1-np.exp(-40*t))))*np.exp(-22*t)*.55
def hat(op=False):t=t_(.22 if op else .06);return shape(Q.normal(size=len(t)),7200)*np.exp(-(14 if op else 70)*t)*.35
def boom(size=1.):t=t_(2.4);x=np.sin(2*np.pi*(31*t+(74/9)*(1-np.exp(-9*t))))*np.exp(-2.3*t/size);n=shape(Q.normal(size=len(t)),40,900)*np.exp(-5.5*t/size);c=shape(Q.normal(size=len(t)),1200,8000)*np.exp(-26*t)*.5;return np.tanh((x*1.1+n*.8+c)*1.6)*.9
def thunder():t=t_(3.);x=shape(Q.normal(size=len(t)),30,420)*np.exp(-1.6*t)*(.6+.4*np.sin(2*np.pi*(5*t+2*np.sin(3*t))));c=shape(Q.normal(size=len(t)),1500,9000)*np.exp(-30*t);return np.tanh(x*2.4+c*1.3)
def whoosh(d=.5,up=True):
    t=t_(d);k=t/d;x=Q.normal(size=len(t));a=shape(x,250,900);b=shape(x,1800,6500);w=k if up else 1-k;return (a*(1-w)+b*w*.8)*np.sin(np.pi*np.clip(k**(1.8 if up else .6),0,1))**2*.8
def riser(d):t=t_(d);k=t/d;x=shape(Q.normal(size=len(t)),900,7000)*k**2.4*.45;f=180*2**(k*2.4);return x+np.sin(2*np.pi*np.cumsum(f)/SR)*k**2*.16
def clang():t=t_(.9);return sum(np.sin(2*np.pi*f*t+i)*np.exp(-(5+i*2.2)*t)*a for i,(f,a) in enumerate(((1240,.4),(1873,.3),(2911,.24),(4177,.2),(6120,.12))))+shape(Q.normal(size=len(t)),3000)*np.exp(-60*t)*.6
def slice_():t=t_(.26);return shape(Q.normal(size=len(t)),3200,11000)*np.sin(np.pi*np.minimum(1,t/.26))**3*.7
def glass():
    t=t_(1.1);y=np.zeros(len(t))
    for _ in range(26):i=int(Q.uniform(0,.35)*SR);f=Q.uniform(2200,8200);d=t[:len(t)-i];y[i:]+=np.sin(2*np.pi*f*d)*np.exp(-Q.uniform(9,26)*d)*Q.uniform(.05,.2)
    return y
def zap():t=t_(.35);return np.tanh(saw(74,.35)*3+shape(Q.normal(size=len(t)),2000,9000)*(Q.random(len(t))>.4))*np.exp(-9*t)*.4
def ring(f=1.):t=t_(1.8);return sum(np.sin(2*np.pi*hz(n)*f*t)*np.exp(-2.6*t)*.16 for n in (81,88,93,100))
def sonic():t=t_(1.6);f=70+520*np.exp(-5*t);return np.tanh(np.sin(2*np.pi*np.cumsum(f)/SR)*2.2)*np.exp(-2.6*t)*.8+boom(.9)[:len(t)]*.7
EFFECTS=dict(explosion=(boom,1.0),lightning=(thunder,.95),sonic_boom=(sonic,1.0),ice_burst=(lambda:boom(.6)[:int(1.4*SR)]*.6+np.pad(glass(),(0,int(1.4*SR)-int(1.1*SR)))*1.0,.9),impact=(clang,.55),petal_burst=(slice_,.8),electric_burst=(zap,.45),magic_burst=(ring,.8),sphere_wave=(ring,.6),teleport=(ring,.6),beam=(lambda:np.tanh(sum(saw(55*k,1.2,.003*i) for i,k in enumerate((1,2,3.01))))*env(1.2,.02,.3)*.5,.8),water_splash=(lambda:whoosh(.6,False),.8),firework=(lambda:np.pad(boom(.35)[:int(.9*SR)]*.5,(int(.75*SR),0)),.6),confetti=(lambda:slice_(),.5),dust_ring=(lambda:boom(.35)[:int(.6*SR)]*.6,.6))
def compose(cuts,seconds,events=(),bpm=120,intro=4.,outro=2.):
    """cuts: section start times. The beat enters after `intro` and stops `outro` seconds before the end."""
    m=Mix(seconds);beat=60/bpm;bar=4*beat;prog=((57,(57,60,64,69)),(53,(53,57,60,69)),(48,(55,60,64,67)),(55,(55,59,62,67)));end=seconds-outro;K,S,HC,HO=kick(),snare(),hat(),hat(True)
    for b in range(int(np.ceil(seconds/bar))):
        t=b*bar;root,ch=prog[b%4];live=intro<=t<end-.01;d=min(bar,seconds-t)
        if d<=.05:continue
        # wide pad
        for i,n in enumerate(ch):
            for j,det in enumerate((-.004,.0035,.0015)):m.add('pad',shape(saw(hz(n),d+.25,det,Q.random()),120,(900 if not live else 2100)+300*i)*env(d+.25,.25 if live else .8,.25),t,.050,(j-1)*.8)
        m.add('pad',np.sin(2*np.pi*hz(root-24)*t_(d))*env(d,.02,.1),t,.16)
        if not live:continue
        for s in range(8):
            at=t+s*beat/2;n=root-12 if s not in (3,7) else root-12+(12 if s==3 else 7);x=np.tanh(shape(saw(hz(n),beat*.46)+.6*saw(hz(n),beat*.46,.006)+.8*saw(hz(n-12),beat*.46),0,620+260*(s%2))*1.5)*env(beat*.46,.004,.04,2.2);m.add('bass',x,at,.30)
        for s in range(4):
            if t+s*beat<end:m.add('drums',K,t+s*beat,.92);m.kicks.append(t+s*beat)
        for s in (1,3):m.add('drums',S,t+s*beat,.55)
        for s in range(16):
            m.add('drums',HO if s%4==2 else HC,t+s*beat/4,.30 if s%4==2 else .20*(.6+.4*(s%2==0)),.25*(-1)**s)
        if b%4==3:
            for s in range(6):m.add('drums',S,t+3*beat+s*beat/6,.18+.07*s)
        arp=[ch[i%4]+12*(1+(i//4)%2) for i in (0,2,1,3,4,6,5,7,0,3,2,5,4,7,6,3)]
        for s,n in enumerate(arp):
            x=shape(saw(hz(n),.20)+.5*np.sign(np.sin(2*np.pi*hz(n)*t_(.20))),200,3400)*env(.20,.002,.05,15)
            for e,(dl,g) in enumerate(((0,1),(beat*.75,.36),(beat*1.5,.15))):m.add('lead',x,t+s*beat/4+dl,.085*g,.5*(-1)**(s+e))
        if t>=intro+2*bar:
            for s,(o,n,l) in enumerate(((0,76,1.5),(1.5,74,.5),(2,72,1),(3,71 if b%2 else 69,1))):x=shape(sum(saw(hz(n),l*beat*.96,q) for q in (-.005,.004,.0)),250,4200)*env(l*beat*.96,.012,.09);m.add('lead',x,t+o*beat,.055,-.15);m.add('lead',x,t+o*beat+beat*.75,.018,.5)
    if intro>1:m.add('fx',riser(min(intro,3.5)),intro-min(intro,3.5),.55)
    for c in cuts:
        if c>.3:m.add('fx',whoosh(.42),c-.40,.34,Q.uniform(-.4,.4))
        if c>=intro-.01:m.add('fx',shape(boom(.5),0,2600)[:int(1.*SR)],c,.30)
    for at,name in events:
        if name in EFFECTS:fn,g=EFFECTS[name];m.add('fx',fn(),at,g*.62,Q.uniform(-.25,.25))
    m.add('fx',boom(1.6),end,.8);m.add('fx',ring(.5),end,.7)
    duck=np.ones(m.n);k=1-.72*np.exp(-t_(.34)*11)
    for q in m.kicks:i=int(q*SR);j=min(m.n,i+len(k));duck[i:j]=np.minimum(duck[i:j],k[:j-i])
    b=m.bus;wet=b['pad']*.45+b['lead']*.55+b['fx']*.40;wet[:,:]+=shape(b['drums'][:,0],500)[:,None]*.16;ir=np.random.default_rng(3).normal(size=(int(2.3*SR),2))*np.exp(-3.1*t_(2.3))[:,None];N=1<<int(np.ceil(np.log2(m.n+len(ir))));verb=np.stack([np.fft.irfft(np.fft.rfft(shape(wet[:,c],220,6500),N)*np.fft.rfft(ir[:,c],N),N)[:m.n] for c in (0,1)],1);verb/=max(1e-6,np.sqrt((ir**2).sum(0)).max())
    out=b['drums']*.85+b['bass']*duck[:,None]*.95+(b['pad']*1.15+b['lead'])*(.35+.65*duck[:,None])+b['fx']+verb*.34*(.5+.5*duck[:,None]);out=np.tanh(out*1.25);out*=.89/max(1e-6,np.abs(out).max());f=int(.02*SR);out[:f]*=np.linspace(0,1,f)[:,None];g=int(min(1.2,outro*.6)*SR);out[-g:]*=np.linspace(1,0,g)[:,None]**1.5;return out
def save(path,x):
    with wave.open(str(path),'wb') as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((np.clip(x,-1,1)*32767).astype('<i2').tobytes())
