"""The four physical blades inscribe the actual masked SVG in a quarter turn."""
from shot import *
from mark import BLADES, SPACING, PER_BLADE, RAYS, COUNT

MOVE_START, MOVE_END = 6.41, 7.43
DIAMETER = 830
def placement(t):
    compact=smoother(t,MOVE_START,MOVE_END)
    return 960-284*compact,540,lerp(DIAMETER,236,compact),compact

def rays(t):
    # Each blade crosses the 41° grid in descending order. The long hairline
    # and the shorter, bolder silhouette stroke are deposited as one pair.
    # Deposited paths never rotate, stretch or grow into a different shape.
    data=[]
    cx,cy,size,compact=placement(t)
    distance=travel(t)
    def arm(angle,start,end,r0,r1,alpha=1):
        a=radians(angle)
        data.append([cx+cos(a)*start,cy+sin(a)*start,a,end-start,r0,r1,alpha])
    for i in range(BLADES):
        home=START+90*i
        for j in range(PER_BLADE):
            index=(PER_BLADE*i-j)%COUNT
            outer,core=RAYS[index]
            # At small sizes a subpixel stroke benefits from a coverage
            # floor. Keep the measured cap positions and tapers at all sizes.
            hair0=size*outer.root+.04+.11*compact
            hair1=size*outer.tip+.11+.20*compact
            core0=size*core.root+.025+.05*compact
            core1=size*core.tip+.085+.225*compact
            if j<PER_BLADE-1:
                if t<EMIT:continue
                gap=distance-j*SPACING
                if gap<0:continue
                # The blade covers the new line at contact. Bring the ink to
                # full strength while its trailing edge clears the stroke.
                printed=smooth(gap,0,1.48)
                angle=home-j*SPACING
                arm(angle,size*outer.start,size*outer.end,hair0,hair1,printed)
                arm(angle,size*core.start,size*core.end,core0,core1,printed)
            else:
                # The last ray is the blade itself. Its long and short parts
                # share the moving centreline and meet the original SVG exactly.
                angle=heading(t)-180+i*90
                narrow=smoother(t,3.9,5.6)
                tip=lerp(12.35,3.15,narrow)
                root=lerp(11.3,1.31,narrow)
                lock=smoother(t,5.20,STOP)
                arm(angle,size*outer.start,lerp(403,size*outer.end,lock),
                    lerp(root,hair0,lock),lerp(tip,hair1,lock))
                if lock>0:
                    arm(angle,size*core.start,size*core.end,core0,core1,lock)
    return np.ascontiguousarray(data,dtype='f')

def masks(t,n):
    out=np.zeros((H,W),np.float32)
    for sample in range(n):
        dt=((sample+.5)/n-.5)*.36/FPS
        a=rays(t+dt)
        x,y,size,_=placement(t+dt)
        lib.traces(ptr(out),W,H,ptr(a),len(a),c.c_float(255/n),
                   c.c_float(x),c.c_float(y),c.c_float(size*.5))
    return Image.fromarray(np.clip(out+.5,0,255).astype('uint8'))

def letters():
    glyphs=[]
    f=face(244*4,746)
    for l in 'sotro':
        im=Image.new('L',(880,960))
        ImageDraw.Draw(im).text((8,780),l,fill=255,font=f,anchor='ls')
        glyphs.append((im.crop(im.getbbox()),im.getbbox()[1]))
    return glyphs
glyphs=letters()
def word(im,t):
    pen=830.
    for i,(glyph,top) in enumerate(glyphs):
        a=7.16+.06*i
        p=smoother(t,a,a+.53)
        w,h=glyph.size
        if p:
            mask=glyph.resize((round(w/4),round(h/4)),Image.Resampling.LANCZOS)
            x=round(pen+16*(1-p))
            y=round(608+(top-780)/4+32*(1-p))
            if p<1:
                mask=mask.point(lambda x:x*p)
            im.paste((25,27,25),(x,y,x+mask.width,y+mask.height),mask)
        pen+=w/4+[9,4,12,2,0][i]
def render(frame):
    t=frame/FPS
    p=smoother(t,3.67,4.00)
    bg=paper.copy() if p==1 else Image.open(WORK/'plates'/f'{frame:04}.png').convert('RGB')
    if p==0:return bg
    v=sky(t)
    v.paste(ORANGE,mask=masks(t,7 if t<STOP else 9 if MOVE_START<=t<=MOVE_END else 1))
    if t>=7.16:word(v,t)
    return v if p==1 else Image.blend(bg,v,p)
if __name__=='__main__':
    for arg in sys.argv[1:]:
        render(round(float(arg)*FPS)).save(WORK/('m'+arg+'.jpg'),quality=96,subsampling=0)
