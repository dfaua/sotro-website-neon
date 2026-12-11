"""Encode the master and the smaller web version from the same RGB plates."""
import subprocess as sp
from finish import render, FPS, W, H, WORK, DURATION
import time

def encode():
    args=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}',
        '-r',str(FPS),'-i','-','-an','-c:v','libx264','-threads','4','-preset','fast',
        '-crf','12','-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709',
        '-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(WORK/'picture.mp4')]
    tick=time.monotonic()
    enc=sp.Popen(args,stdin=sp.PIPE)
    for i in range(round(FPS*DURATION)):
        if i<=round(7.85*FPS): rgb=render(i).tobytes()
        enc.stdin.write(rgb)
        if i%60==0:print(i,round(time.monotonic()-tick,2),flush=True)
    enc.stdin.close()
    if enc.wait():raise RuntimeError('Encoding failed')

if __name__=='__main__':encode()
