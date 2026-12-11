"""Validate the 3D handoff, the deposited SVG paths, and the actual decoded circle."""
import json
import subprocess as sp
import sys
import numpy as np
from scipy.ndimage import map_coordinates

from finish import rays, placement
from mark import ROOT, ARC, COUNT, SPACING, START, PER_BLADE, RAYS, circular_svg
from shot import FPS, DURATION, heading, EMIT, STOP, travel

def geometry():
    assert (ROOT/'Sotro-Circle.svg').read_text() == circular_svg()
    angles=np.array([heading(t) for t in np.arange(0,STOP+.02,.001)])
    assert np.max(np.diff(angles)) < 1e-8
    assert abs(travel(STOP)-ARC) < 1e-7
    # Every fixed path at an intermediate frame must match its exact final
    # counterpart. Only the leading blade in each sector is allowed to move.
    final=rays(6.1)
    assert final.shape==(2*COUNT,7)
    for t in np.arange(EMIT,STOP,.01):
        rows=rays(t).reshape(4,-1,7)
        for section,stationary in zip(rows,final.reshape(4,-1,7)):
            landed=min(PER_BLADE-1,1+int(travel(t)/SPACING))
            assert np.array_equal(section[:2*landed,:6],stationary[:2*landed,:6])
    for t in [6.1,8.4]:
        cx,cy,size,_=placement(t)
        paths=rays(t).reshape(COUNT,2,7)
        for i,pair in enumerate(paths):
            sector,ordinal=divmod(i,PER_BLADE)
            idx=(sector*PER_BLADE-ordinal)%COUNT
            for row,path in zip(pair,RAYS[idx]):
                x,y,angle,length,root,tip,strength=row
                delta=(np.degrees(float(angle))-START-idx*SPACING+180)%360-180
                assert abs(delta)<.00005
                assert abs(length+np.hypot(x-cx,y-cy)-size*path.end)<.001
                assert strength==1
    print('All 72 path pairs match the source angles and lengths. No drift after deposition.')

def check_circle(signal,t,scale):
    # Sample a band near the outside of the circle where every ray should
    # be present. Work in pixel centres so the same check covers both encodes.
    cx,cy,d,_=placement(t)
    cx,cy,r=cx*scale,cy*scale,d*.5*scale
    def profiles(offset):
        theta=np.deg2rad(START+SPACING*np.arange(COUNT)+offset)
        radii=np.arange(.73*r,r+6,.5)[:,None]
        pixels=map_coordinates(signal,[cy-.5+radii*np.sin(theta),cx-.5+radii*np.cos(theta)],order=1)
        return pixels[(radii[:,0]<r-1.5)].mean(0)
    peaks=profiles(0)
    gaps=profiles(SPACING*.5)
    # Compression can bleed orange into neighbouring pixels. Leave a
    # 3-pixel guard band before checking for anything outside the circle.
    y,x=np.ogrid[:signal.shape[0],:signal.shape[1]]
    radius=np.hypot(x+.5-cx,y+.5-cy)
    spill=signal[(radius>r+3)&(radius<r*1.32)]
    print(f'{t:.1f}s, {np.sum(peaks>gaps+5)} rays. Minimum contrast {min(peaks-gaps):.2f}, peak outside mask {spill.max():.1f}')
    assert np.all(peaks>gaps+5) and spill.max()<25

def validate(filename):
    metadata=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_streams',filename]))
    stream=next(track for track in metadata['streams'] if track['codec_type']=='video')
    w,h=stream['width'],stream['height']
    assert stream['avg_frame_rate']=='60/1'
    assert int(stream['nb_frames'])==int(DURATION*FPS)
    assert any(track['codec_type']=='audio' for track in metadata['streams'])
    print(filename,w,h,flush=True)
    start,stop=219,369
    # Include an extra sample from the small final lockup.
    angles=np.arange(3600)*np.pi/1800
    radius=np.arange(265,385,3)[:,None]*(h/1080)
    polar=[h/2-.5+radius*np.sin(angles),w/2-.5+radius*np.cos(angles)]
    leader,err=[],[]
    for a,b in [(start,stop),(504,505)]:
        p=sp.Popen(['ffmpeg','-v','error','-ss',str(a/FPS),'-i',filename,
            '-frames:v',str(b-a),'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=sp.PIPE)
        for i in range(a,b):
            t=i/FPS
            color=np.frombuffer(p.stdout.read(w*h*3),np.uint8).reshape((h,w,3))
            orange=color[:,:,0].astype('f')-color[:,:,1]
            if i in (366,504):check_circle(orange,t,h/1080)
            if t>5.49:continue
            line=map_coordinates(orange,polar,order=1).mean(0)
            signal=np.maximum(0,line-6)
            expect=heading(t)
            dist=(np.degrees(angles)-expect+45)%90-45
            # Track the leading edge separately from the already printed rays.
            mask=(dist>-4)&(dist<2)&(signal>signal.max()*.44)
            angle=expect+dist[mask].min()
            leader.append(angle)
            if t<EMIT:err.append((signal*dist*(abs(dist)<6)).sum()/signal.sum())
            if t>=EMIT:
                grid=(np.round((START+SPACING*np.arange(COUNT))*10).astype(int)%3600)
                offset=(START-np.degrees(angles[grid]))%90
                offset[np.isclose(offset,90)]=0
                gap=travel(t)-offset
                if np.any(gap>3):
                    assert np.min(signal[grid[gap>3]])>9,('missing stroke',i)
                waiting=(gap < -4)&(gap > -86)
                if waiting.any():assert np.max(signal[grid[waiting]])<22,('premature stroke',i)
        assert p.wait()==0
    delta=np.diff(leader)
    print('Leading edge, degrees per frame',np.round([delta.min(),delta.max()],4))
    print('Largest pre-emission alignment error',round(np.max(np.abs(err)),4),'degrees')
    assert delta.max()<.08 and np.max(np.abs(err))<.25

if __name__=='__main__':
    geometry()
    for arg in sys.argv[1:]:validate(arg)
