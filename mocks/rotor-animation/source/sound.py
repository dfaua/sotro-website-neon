"""Nine-second stereo score. The rotor and the 18 soft clicks use the shot's actual timing."""
from math import pi
import numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io.wavfile import write
from scipy.optimize import brentq
from shot import DURATION,WORK,turn,travel,EMIT,STOP
from mark import PER_BLADE, SPACING

rng=np.random.default_rng(412)
sr=48000
dry=np.zeros((round(DURATION*sr),2))
wet=dry.copy()
def time(d):return np.arange(round(d*sr))/sr
def fade(t,a,b):
    s=np.clip((t-a)/(b-a),0,1)
    return s*s*(3-2*s)
def band(t,lo,hi):
    x=sosfilt(butter(2,[lo,hi],fs=sr,btype='bandpass',output='sos'),rng.normal(size=len(t)))
    return x/max(.001,x.std())
def put(at,x,pan=0,reverb=0):
    j=round(at*sr)
    n=min(len(x),len(dry)-j)
    if n<=0:return
    s=x[:n,None]*np.sqrt([.5-.5*pan,.5+.5*pan])
    dry[j:j+n]+=s
    wet[j:j+n]+=s*reverb
def osc(f,t,phi=0):return np.sin(2*pi*f*t+phi)
def bell(at,f,v,rt,pan):
    t=time(3.8)
    shape=1-np.exp(-196*t)
    x=band(t,900,4200)*np.exp(-98*t)*.19
    for k,g,r in [(1,1,2.9),(1.001,.35,3.45),(2.002,.37,5),(3.01,.26,6.9),(4.07,.16,9),(6.14,.12,21),(8.48,.06,29)]:
        x+=osc(f*k,t,rng.random()*.48)*g*np.exp(-t*r/rt)
    put(at,x*v*shape,pan,.4)
def swell(at,dur,v,lo,hi,pan):
    t=time(dur)
    put(at,band(t,lo,hi)*np.sin(pi*t/dur)**3*v,pan,.22)
def harmony(at,dur,tones,v):
    t=time(dur)
    for k,a in enumerate(tones):
        f=440*2**((a-69)/12)
        wave=osc(f,t)+.47*osc(f*1.003,t)+.24*osc(f*2.002,t)
        put(at,wave*np.sin(pi*t/dur)**1.77*v/(1+.34*k),.43*(-1)**k,.54)

t=time(5.27)
pts=np.arange(0,5.3,.001)
phase=np.interp(t,pts,[turn(x) for x in pts])*4
# Slow-motion blade passes, beating air and a distant turbine tone.
rise=fade(t,0,.65)*(1-fade(t,2.9,4.31))
pulse=(.5+.5*np.cos(phase))**5
skin=(.5+.5*np.cos(phase-.72))**13
turb=osc(98,t,.073*np.sin(phase))+.27*osc(196,t,.16*np.sin(phase))+.12*osc(588,t)
for hand in [-1,1]:
    air=.025*band(t,90,380)+.011*band(t,440,1800)+.0034*band(t,2400,7200)
    put(0,air*rise*(.5+1.59*pulse+.42*skin),hand*.89,.11)
    swell(1.24,3.03,.018,154,955,hand*.97)
    swell(2.89,2.16,.006,680,4830,hand*.9)
beat=(osc(61,t,.45*np.cos(phase))+.53*osc(122,t,.8*np.cos(phase)))*(.11+pulse)
put(0,(.07*beat+.062*pulse*band(t,55,140)+.017*turb)*rise,-.1,.12)
harmony(0,5.8,[38,45,57,62,64,69],.061)
bell(.26,220,.066,1.78,-.19)
bell(1.1,329.627,.052,1.6,.24)
bell(2.31,440,.045,1.85,-.11)
harmony(2.47,4.87,[43,50,57,62,66,69],.060)
# The four blades write in unison so that each contact produces one transient.
for k in range(PER_BLADE):
    at=brentq(lambda t:travel(t)-SPACING*k,EMIT,STOP)
    t=time(.123)
    v=.46+.27*k/17
    timbre=980+1000*(1-k/17)
    s=band(t,timbre,5400)*.5+osc(timbre,t)*.67+osc(.46*timbre,t)*.8
    put(at,s*fade(t,0,.0013)*np.exp(-t*104)*.044*v,np.cos(k*.75)*.56,.36)
swell(3.21,1.45,.043,57,177,0)
bell(3.972,293.665,.104,1.53,.15)
bell(4.26,440,.073,1.35,-.23)
bell(4.64,659.255,.069,1.4,.29)
swell(4.24,2.17,.017,270,2000,-.54)
swell(4.19,2.49,.017,270,1800,.54)
harmony(4.74,4.09,[38,50,57,61,64,69],.066)
bell(5.81,493.883,.07,1.16,.10)
swell(5.85,1.44,.031,120,480,-.36)
swell(6.39,1.00,.013,360,1750,.24)
bell(6.84,220,.104,1.26,-.22)
bell(7.16,293.665,.138,1.35,-.1)
bell(7.24,146.832,.103,1.47,.18)
bell(7.34,554.365,.073,1.37,.3)
bell(7.42,659.255,.069,1.28,-.11)
bell(7.50,880,.033,1.11,-.43)
t=time(2.35)
for side in range(2):
    ir=band(t,80,5900)*fade(t,.022,.07)*np.exp(-4.33*t)
    ir/=np.linalg.norm(ir)
    dry[:,side]+=fftconvolve(wet[:,side]*.71+wet[:,1-side]*.29,ir)[:len(dry)]
dry*=fade(time(DURATION),DURATION,8.07)[:,None]
out=np.tanh(dry*2.43)
out*=.82/np.max(np.abs(out))
write(WORK/'score.wav',sr,np.int16(out*32767))
