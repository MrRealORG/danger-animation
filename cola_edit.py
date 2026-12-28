"""Resolution independent ink, skull and beat hits for Last Sip."""
from PIL import Image, ImageDraw, ImageOps, ImageFilter, ImageChops
from functools import lru_cache
import math,random
@lru_cache(1)
def skull():
    # One flat mark with a narrow ink keyline for the white impact frame.
    im=Image.new('RGBA',(600,600))
    d=ImageDraw.Draw(im)
    dark='#080a0f'
    for pad,color in ((14,dark),(0,'white')):
        d.rounded_rectangle((169-pad,338-pad,431+pad,545+pad),radius=39+pad,fill=color)
        d.rounded_rectangle((53-pad,48-pad,547+pad,454+pad),radius=185+pad,fill=color)
    for x in (194,406):
        d.ellipse((x-69,238,x+69,372),fill=dark)
    d.polygon([(300,358),(267,425),(333,425)],fill=dark)
    for x in (254,346):
        d.rounded_rectangle((x-11,473,x+11,569),11,fill=dark)
    return im
def edit(im,f):
    w,h=im.size
    # Lift shadows gently, leave whites and the authored skin tones intact.
    im=im.point([min(255,int(255*(x/255)**.93+.5)) for x in range(256)]*3)
    beat=max(sum([max(0,1-(f-k)/5) if f>=k else 0 for k in [42,95,184,229,269,277,285,300,310]]),0)
    if beat:
        a=int(w*.036*beat);b=int(h*.036*beat)
        im=im.crop((a,b,w-a,h-b)).resize((w,h),Image.Resampling.BICUBIC)
    impact=int(f) in (42,184,269,270,300)
    if impact:
        g=ImageOps.grayscale(im)
        if int(f)%2:g=ImageOps.invert(g)
        im=ImageOps.colorize(g,'#02040a','#fffff3',blackpoint=78,whitepoint=138)
    if 269<=f<310:
        mono=ImageOps.colorize(im.convert('L'),'#05111c','#c6fff1')
        im=Image.blend(im,mono,.58 if not impact else .08)
    if impact or 187<f<227 or 269<=f<310:
        rng=random.Random(int(f)//2);d=ImageDraw.Draw(im,'RGBA')
        for i in range(84):
            angle=rng.random()*math.tau
            reach=rng.uniform(.32,.58) if impact else rng.uniform(.435,.66)
            def pt(t,offset=0):return (w*(.5+math.cos(angle+offset)*t),h*(.49+math.sin(angle+offset)*t))
            d.polygon([pt(reach),pt(.8,-.008),pt(.8,.008)],(255,255,250,228 if impact else 83))
    if beat>.1 or int(f) in (38,39,92,93,265,266,295,296,308,309):
        rng=random.Random(int(f))
        for j in range(3):
            y=int(rng.uniform(.07,.91)*h);b=y+int(rng.uniform(.003,.023)*h)
            im.paste(ImageChops.offset(im.crop((0,y,w,b)),int(rng.uniform(-.035,.035)*w),0),(0,y))
        r,g,b=im.split();offset=max(1,int(w*(.002+.005*beat)))
        im=Image.merge('RGB',(ImageChops.offset(r,offset,0),g,ImageChops.offset(b,-offset,0)))
    if 269<=f<310:
        n=max(1,round(w*(.178+.029*beat)*min(1,(310-f)/4)))
        icon=skull().resize((n,n),Image.Resampling.LANCZOS)
        im.paste(icon,((w-n)//2,round(.714*h-n/2)),icon)
    return im
