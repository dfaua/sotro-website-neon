"""Render linear-time, deterministic camera and rotor motion before compositing the tracery."""
from shot import WORK, FPS, aircraft, sky
from PIL import Image, ImageFilter, ImageChops
import multiprocessing as mp
import time, sys
out=WORK/'plates'
out.mkdir(exist_ok=True)
def plate(i):
    t=i/FPS
    bg=sky(t)
    a=aircraft(t,2,11)
    matte=a.getchannel('A')
    bg.paste(a,mask=matte)
    if t<3.7:
        # Diffusion around metallic highlights.
        glints=ImageChops.multiply(a.convert('L').point(lambda p:max(0,(p-210)*5.6)),matte)
        glints=glints.resize((480,270),Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(4.9))
        glow=glints.point(lambda n:int(n*.58)).resize(bg.size,Image.Resampling.BILINEAR)
        bg.paste((255,241,216),mask=glow)
    bg.save(out/f'{i:04}.png',compress_level=1)
    return i
if __name__=='__main__':
    start,stop=(0,253) if len(sys.argv)==1 else map(int,sys.argv[1:3])
    tick=time.monotonic()
    with mp.get_context('fork').Pool(3) as pool:
        for i in pool.imap(plate,range(start,stop)):
            if i%12==0:print(i,round(time.monotonic()-tick,2),flush=True)
