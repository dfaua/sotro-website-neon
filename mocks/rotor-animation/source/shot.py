from math import cos,sin,pi,radians
from pathlib import Path
import ctypes as c
import json, os, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE=Path(__file__).resolve().parent
ASSETS=HERE.parents[2]/'site/assets'
WORK=Path(os.environ.get('SOTRO_WORK','/tmp/circle')).resolve()
WORK.mkdir(exist_ok=True,parents=True)
lib=c.CDLL(str(WORK/'studio.so'))
def ptr(a):return c.c_void_p(a.ctypes.data)
def load():
    m=json.loads((ASSETS/'bell412.json').read_text())
    b=(ASSETS/'bell412.bin').read_bytes()
    cache=WORK/'visibility.npz'
    z=np.load(cache) if cache.exists() else None
    arrays=[]
    bake={}
    for i,name in enumerate(('fuselage','glass','skids','turbine','tailboom','tailfin','mainrotor','tailrotor')):
        p=m['parts'][name]
        attrs=[np.frombuffer(b,np.float32,p[k+'Len']//4,p[k+'Off']) for k in ('pos','nrm','idx')]
        ao=np.zeros(p['vCount'],np.float32) if z is None else z[name]
        pivot=np.array(m['pivots'].get(name,[0,0,0]),np.float32)
        attrs.extend((ao,pivot))
        arrays.extend(attrs)
        lib.load(i,p['vCount'],p['iCount'],*map(ptr,attrs))
        bake[name]=ao
    if z is None:
        for a,b,n in [(0,6,1500),(6,7,1600),(7,8,580)]:lib.occlusion(a,b,256,n)
        np.savez(cache,**bake)
        print('Baked shading',flush=True)
    return arrays
mesh=load()

W,H=1920,1080
FPS=60
DURATION=9
from mark import START, ARC, INK as ORANGE
def sat(t):return max(0,min(1,t))
def smooth(t,a,b):
    k=sat((t-a)/(b-a))
    return k*k*(3-2*k)
def smoother(t,a,b):
    k=sat((t-a)/(b-a))
    return k**3*(10+k*(6*k-15))
def lerp(x,y,u):return x+(y-x)*u
def face(size,weight=740):
    f=ImageFont.truetype(HERE/'karla.woff2',size)
    f.set_variation_by_axes([weight])
    return f
def decals():
    img=Image.new('L',(4096,1024));d=ImageDraw.Draw(img)
    def xy(x,y):return (round((x+2.1)*1024),round((.4-y)*1024))
    def line(a,b,alpha=140,width=2):d.line([xy(*a),xy(*b)],fill=alpha,width=width)
    d.text(xy(-.95,-.065),'C-STRO',font=face(107),fill=255,anchor='mm')
    d.text(xy(-.063,-.111),'sotro',font=face(109),fill=255,anchor='mm')
    for x in [-1.27,-.65,-.37,.145,.792,1.02,1.311]:
        a,b=(-.114,.075) if x<-.5 else (-.3,.174)
        line((x,a),(x,b),140 if x>.1 else 70,3)
        for n in range(20):
            y=lerp(a,b,n/20)
            line((x-.01,y),(x-.014,y),94,3)
    for x1,x2,y in [(.144,.794,-.222),(.8,1.01,-.217),(1.02,1.31,-.217),(.142,1.32,.129),(-.39,.12,-.182)]:
        line((x1,y),(x2,y+.028*(x2-x1)),132,2)
    for x in [.21,.929,1.11]:
        line((x,-.178),(x+.047,-.178),236,9)
    return np.asarray(img)
labels=decals()
lib.decal(ptr(labels))

# Integrate cubic easing instead of interpolating angles modulo one revolution.
def ramp(t,a,b):
    k=sat((t-a)/(b-a))
    return max(t-b,0)+(b-a)*k**3*(1-.5*k)
# The original approach is unchanged through 2.44 seconds. Brake into the
# first position of the supplied SVG, then make one 85-degree writing pass.
BRAKE,EMIT,SETTLE,STOP=2.44,4.00,5.46,5.81
ANGLE_AT_BRAKE=513.2471428571429
# Keep two extra quarter turns in the unwrapped angle. This also keeps the
# faster tail rotor continuous all the way through the camera move.
FIRST=START+180
ENTRY=2*(ANGLE_AT_BRAKE-FIRST)/(EMIT-BRAKE)-314
CRUISE=(2*ARC-ENTRY*(SETTLE-EMIT))/(STOP-EMIT)
def travel(t):
    # Exact integral of the three smooth changes in angular velocity.
    if t>=STOP:return ARC
    elapsed=t-EMIT
    return (ENTRY*elapsed+(CRUISE-ENTRY)*ramp(t,EMIT,SETTLE)
            -CRUISE*ramp(t,SETTLE,STOP))
def heading(t):
    if t<EMIT:
        return (ANGLE_AT_BRAKE+314*(BRAKE-t)+(314-ENTRY)*ramp(t,BRAKE,EMIT)
                -(314-262)*(1.31-t+ramp(t,.32,2.30)))
    return FIRST-travel(t)
def turn(t):
    return radians(45.43-48-heading(t))
def camera(t):
    yaw=-54+34*smooth(t,-.45,2.14)+68*smoother(t,.89,3.76)
    tilt=9+5*smooth(t,-.25,1.9)+76*smoother(t,1.04,3.68)
    size=349-41*smooth(t,-.65,1.92)-132*smoother(t,.85,3.47)
    center=1-smoother(t,.88,3.68)
    x=960+(-7+102*smooth(t,-.12,2.10))*center
    y=540-(166+8*cos(t*2.3))*(1-smoother(t,.59,3.19))
    return x,y,size,radians(tilt),radians(yaw),.089*(1-smoother(t,1,3.38))
def aircraft(t,ss=2,samples=9):
    x,y,scale,tilt,yaw,focal=camera(t)
    shutter=(turn(t+.5/FPS)-turn(t-.5/FPS))*.37*(1-smooth(t,3.54,4.21))
    props=np.array([x,y,scale,tilt,yaw,turn(t),shutter,focal,smooth(t,3.17,4.01),1-smoother(t,3.13,4.17)],np.float32)
    arr=np.zeros((H,W,4),np.uint8)
    lib.frame(ptr(arr),W,H,ss,samples,ptr(props))
    return Image.fromarray(arr)

horizon=Image.open(ASSETS/'plate-horizon.jpg').convert('RGB').filter(ImageFilter.GaussianBlur(1.12))
def atmosphere():
    rng=np.random.default_rng(8374)
    width,height=2200,1500
    field=0
    for n in range(8):
        layer=Image.fromarray(rng.normal(0.,.65**n,(5<<n,6<<n)).astype('f'))
        field=field+np.asarray(layer.resize((width,height),Image.Resampling.BICUBIC))
    y,x=np.ogrid[-1:1:height*1j,-1:1:width*1j]
    light=np.clip((field-1)*.23+x*.15,-1,1)
    mist=np.clip(.38+field*.17+y*.1,0,1)
    clouds=np.array([230,228,223])+np.array([18,13,8])*light[:,:,None]+np.array([13,10,6])*mist[:,:,None]
    clouds=Image.fromarray(np.uint8(np.clip(clouds,0,255))).filter(ImageFilter.GaussianBlur(3))
    x=x[:,:W];y=y[:H,:]
    grad=(x+.03)**2+(y+.56)**2
    paper=np.array([251.9,250.3,245.6])-np.array([4.3,4.7,5.2])*grad[:,:,None]
    return clouds,Image.fromarray(np.uint8(np.clip(paper+rng.normal(0,.86,(H,W,1)),0,255)))
clouds,paper=atmosphere()
def sky(t):
    if t>=4.66:return paper.copy()
    u=smooth(t,-1.7,3.52)
    if t<2.28:
        w=1160-190*smooth(t,.69,2.4)
        x=18+181*u
        h=w*9/16
        y=82+18*u+(756-h-100)*smooth(t,.87,2.42)
        bg=horizon.resize((W,H),Image.Resampling.BICUBIC,(x,y,x+w,y+h))
    if t>1.29:
        a=smooth(t,1,4.72)
        x=31+220*a
        y=4+392*a
        puff=clouds.resize((W,H),Image.Resampling.BILINEAR,(x,y,x+W,y+H))
        bg=puff if t>=2.28 else Image.blend(bg,puff,smooth(t,1.29,2.28))
    if t>2.56:bg=Image.blend(bg,paper,smoother(t,2.56,4.66))
    return bg
def result(t,ss=2,samples=9):
    bg=sky(t)
    a=aircraft(t,ss,samples)
    bg.paste(a,mask=a.getchannel('A'))
    return bg
if __name__=='__main__':
    for arg in sys.argv[1:]:
        t=float(arg)
        a=time.monotonic()
        result(t).save(WORK/('test'+arg+'.jpg'),quality=96)
        print(arg,time.monotonic()-a,round(heading(t),3),flush=True)
