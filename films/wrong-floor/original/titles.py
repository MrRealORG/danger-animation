"""Pixel titles drawn into the HDR frame before bloom, so letters light up like everything else."""
import numpy as np
GLYPHS=dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',"EHHVHHH UHHUHHU EHGGGHE UHHHHHU VGGUGGV VGGUGGG EHGNHHE HHHVHHH E44444E 7222IIC HIKOKIH GGGGGGV HRLLHHH HPLJHHH EHHHHHE UHHUGGG EHHHLID UHHUKIH FGGE11U V444444 HHHHHHE HHHHHA4 HHHLLLA HHA4AHH HHA4444 V1248GV EHJLPHE 4C4444E EH1248V V2421HE 26AIV22 VGU11HE 68GUHHE V124888 EHHEHHE EHHF12C".split()))
GLYPHS.update({' ':'0000000','.':'00000CC','-':'000V000','!':'4444404',':':'0CC0CC0','/':'01248G0','+':'044V440',"'":'4480000'})
def bitmap(text):
    rows=np.zeros((7,max(1,6*len(text)-1)),bool)
    for i,c in enumerate(text.upper()):
        for y,v in enumerate(GLYPHS.get(c,GLYPHS[' '])):
            for x in range(5):rows[y,6*i+x]=int(v,32)>>(4-x)&1
    return rows
def soft(a,k):
    for ax in (0,1):
        for _ in range(2):c=np.cumsum(np.pad(a,[(k+1,k) if i==ax else (0,0) for i in range(2)],mode='edge'),ax);a=(np.take(c,range(2*k+1,c.shape[ax]),ax)-np.take(c,range(0,c.shape[ax]-2*k-1),ax))/(2*k+1)
    return a
def draw(img,t,f,post=None):
    """{"text","frame","until","at":[x,y],"size","color","power","align"}. Pixels assemble in random order, then scatter."""
    H,W,_=img.shape;a=f-t.get('frame',0);b=t.get('until',1e9)-f
    if a<0 or b<0:return
    m=bitmap(t['text']);s=max(1,int(round(t.get('size',.06)*H/7)));h,w=m.shape[0]*s,m.shape[1]*s;x=t.get('at',[.5,.5])[0]*W-{'center':w/2,'left':0,'right':w}[t.get('align','center')];y=t.get('at',[.5,.5])[1]*H-h/2
    q=np.random.default_rng(t.get('seed',5)).random(m.shape)*.7+.3*np.linspace(0,1,m.shape[1])[None,:];on=np.clip((min(a/max(t.get('build',9),1),b/max(t.get('build',9)*.7,1),1.0)*1.25-q)*5,0,1)*m
    big=on.repeat(s,0).repeat(s,1);pad=max(2,2*s);big=np.pad(big,pad);x0,y0=int(x)-pad,int(y)-pad;X0,Y0=max(0,x0),max(0,y0);X1,Y1=min(W,x0+big.shape[1]),min(H,y0+big.shape[0])
    if X0>=X1 or Y0>=Y1:return
    big=big[Y0-y0:Y1-y0,X0-x0:X1-x0];tile=img[Y0:Y1,X0:X1];ex=max(.2,(post or {}).get('exposure',1));shade=np.clip(soft(big,s)*1.3,0,1)[:,:,None];tile*=1-.72*shade
    if s>2:grid=np.ones(big.shape);grid[(np.arange(big.shape[0])+Y0-y0-pad)%s==s-1]*=.62;grid[:,(np.arange(big.shape[1])+X0-x0-pad)%s==s-1]*=.62;big=big*grid
    tile*=1-big[:,:,None];tile+=big[:,:,None]*np.array(t.get('color',[1,1,1]),np.float32)*t.get('power',1.6)/ex
